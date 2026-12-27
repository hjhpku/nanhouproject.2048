"""Compare the browser Zero to the frozen NumPy player. Run from the repository root."""
import base64
import json
import os
from pathlib import Path
import random
import subprocess
import sys
from unittest.mock import patch

for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "1"

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "zero"))
from src import duel, features, player

NODE = r"""
const fs = require('node:fs');
require('./web/rules.js');
require('./web/zero.js');
const {weights, cases} = JSON.parse(fs.readFileSync(0, 'utf8'));
globalThis.ZERO_WEIGHTS = weights;
const {ZeroAI, Duel} = globalThis;
const begin = performance.now();
const results = cases.map(({board, ply, seq}, index) => {
    Object.freeze(board);
    const start = performance.now();
    const action = ply === 2000 ? null : ZeroAI.choose(board, ply, seq);
    const milliseconds = performance.now() - start;
    if (action !== null && !Duel.legal(board, ply, seq).includes(action)) {
        throw Error('Illegal action in case ' + index);
    }
    return {
        value: ZeroAI.value(board, ply),
        action,
        milliseconds,
        features: index % 3 === 0 ? [...ZeroAI.inputFeatures(board, ply)] : null,
    };
});
process.stdout.write(JSON.stringify({results, elapsed: performance.now() - begin}));
"""


def cases():
    output = []
    rng = random.Random(20711450)
    for seed in (4011, 4605, 973161005, 20481227):
        state = duel.new_game(seed)
        for ply in range(500):
            actions = duel.legal(state)
            if ply in (0, 1, 7, 499) or (len(actions) > 1 and rng.random() < .085):
                output.append(state)
            if ply in (12, 35, 58, 99):
                for phase in range(4):
                    end_ply = 1988 + 4 * phase + ply % 4
                    if end_ply >= 2000:
                        end_ply = 2000
                    output.append(duel.State(state.board, state.sequence, end_ply))
            state = duel.step(state, rng.choice(actions))
        output.append(duel.State(state.board, state.sequence, 2000))
    return output


def reference_margin(model, state, chosen, expected):
    """Capture the NumPy player's backed-up values for disputed actions."""
    values = []
    original_value = features.value

    class ScoredActions(np.ndarray):
        def argmin(self, *args, **kwargs):
            values.extend(self.tolist())
            return super().argmin(*args, **kwargs)

        def argmax(self, *args, **kwargs):
            values.extend(self.tolist())
            return super().argmax(*args, **kwargs)

    def trace_value(*args):
        return original_value(*args).view(ScoredActions)

    with patch("src.player.time.perf_counter", return_value=0.0), patch(
        "src.player.F.value", side_effect=trace_value
    ):
        assert model.choose(state, 5.0) == expected
    actions = duel.legal(state)
    assert len(values) == len(actions)
    return abs(values[actions.index(chosen)] - values[actions.index(expected)])


def main():
    states = cases()
    model = player.Player()
    weights = {
        name: {
            "shape": list(values.shape),
            "data": base64.b64encode(values.astype("<f4").tobytes()).decode("ascii"),
        }
        for name, values in model.weights.items()
        if name in {f"{prefix}{i}" for prefix in ("w", "b") for i in range(5)}
    }
    inputs = {
        "weights": weights,
        "cases": [dict(board=s.board, ply=s.ply, seq=s.sequence) for s in states],
    }
    done = subprocess.run(
        ["node", "-e", NODE],
        input=json.dumps(inputs, separators=(",", ":")),
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    result = json.loads(done.stdout)
    max_value_error = 0.0
    max_feature_error = 0.0
    action_differences = []
    for index, (state, js) in enumerate(zip(states, result["results"], strict=True)):
        codes = features.encode([state.board])
        expected_value = features.value(codes, state.ply, model.weights, model.profile, model.table)[0]
        max_value_error = max(max_value_error, abs(float(expected_value) - js["value"]))
        if js["features"] is not None:
            x = features.inputs(codes, state.ply, model.table).ravel()
            max_feature_error = max(max_feature_error, float(np.max(np.abs(x - js["features"]))))
        if state.ply == 2000:
            assert js["action"] is None
            continue
        with patch("src.player.time.perf_counter", return_value=0.0):
            expected = model.choose(state, 5.0)
        if js["action"] != expected:
            margin = reference_margin(model, state, js["action"], expected)
            action_differences.append((index, state.ply, js["action"], expected, margin))

    times = [js["milliseconds"] for js in result["results"][1:] if js["action"] is not None]
    print(f"{len(states)} positions, max feature error {max_feature_error:.8g}, max value error {max_value_error:.8g}")
    print(f"Action differences (case, ply, JS, NumPy, NumPy margin): {action_differences}")
    print(
        f"Node median/p95/max warm call: "
        f"{np.median(times):.2f}/{np.percentile(times, 95):.2f}/{max(times):.2f} ms; "
        f"{result['elapsed']:.0f} ms total"
    )
    assert max_feature_error == 0.0
    assert max_value_error < 1e-5
    # BLAS float32 and JavaScript accumulations need not break nearly equal
    # root values identically. Catch disagreements with a meaningful margin.
    assert all(margin < 2e-6 for *_, margin in action_differences)


if __name__ == "__main__":
    main()
