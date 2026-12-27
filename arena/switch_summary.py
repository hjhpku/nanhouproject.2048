"""Replay handoff records and compare seed-paired rates with the pure Zero baseline."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

if not __package__:
    import shared  # Add the repository root for direct script execution.

from arena.recordings import has_game, read_game, verify_runner
from arena.shared import BASE, duel, verify_sources, verify_time_limit


BOOTSTRAPS = 50000
CUTS = (150, 250)
OPPONENTS = ("zero", "old")


def filename(cut, opponent, seed, side):
    return f"{cut}-{opponent}-{seed}-{side}.json"


def verify(rec, time_limit):
    sign = 1 if rec["hybrid_A"] else -1
    state = duel.new_game(rec["seed"])
    entry = rec["cut"] * 4
    assert rec["n"] == len(rec["actions"])
    mid = rec["mid"]

    def check_entry():
        assert mid["ply"] == entry and list(state.board) == mid["board"]
        assert mid["lead"] == sign * duel.outcome(state.board)
        assert len(rec["init"]) == 3
        assert rec["times"][0] >= mid["times"][0] + rec["init"][2] - 1e-8

    for ply, action in enumerate(rec["actions"]):
        if ply == entry:
            check_entry()
        state = duel.step(state, action)
    if state.ply == entry and mid is not None:
        check_entry()
    if state.ply < entry:
        assert mid is None and len(rec["init"]) == 2
    assert list(state.board) == rec["board"]

    fault = rec["fault"]
    if fault is None:
        assert state.ply == 2000 and max(rec["times"]) < time_limit
        assert rec["result"] == sign * duel.outcome(state.board)
    else:
        assert fault["player"] in ("hybrid", rec["opponent"])
        assert fault["ply"] == rec["n"]
        assert rec["result"] == (-1 if fault["player"] == "hybrid" else 1)
        if fault["reason"].startswith("timeout"):
            assert rec["times"][int(fault["player"] != "hybrid")] >= time_limit


def wdl(values):
    return [sum(int(value) == result for value in values) for result in (1, 0, -1)]


def summarize(folder, baseline_folder, output, current=False):
    spec = json.loads((folder / "spec.json").read_bytes())
    baseline_spec = json.loads((baseline_folder / "spec.json").read_bytes())
    verify_sources(spec["sources"])
    verify_time_limit(spec)
    verify_runner(folder, "crossover.py")
    verify_runner(baseline_folder, "match.py")
    verify_time_limit(baseline_spec)
    if baseline_spec["sources"] != spec["sources"]:
        raise ValueError("the handoff and pure-player baseline require the same frozen sources")
    if set(spec["opening_rounds"]) != set(CUTS) or set(spec["opponents"]) != set(OPPONENTS):
        raise ValueError("expected the 150- and 250-round handoffs against each frozen player")

    conditions = [(cut, opponent) for opponent in OPPONENTS for cut in CUTS]
    seeds = [
        seed for seed in range(spec["start"], spec["start"] + spec["pairs"])
        if all(has_game(folder, filename(cut, opponent, seed, side))
               for cut, opponent in conditions for side in "AB")
    ]
    n = len(seeds)
    if not current and n != spec["pairs"]:
        raise ValueError(f"incomplete handoff records: found {n} of {spec['pairs']} seed blocks")
    if n == 0:
        raise ValueError("no complete handoff seed blocks")
    print("complete blocks", n)

    for seed in seeds:
        if not baseline_spec["start"] <= seed < baseline_spec["start"] + baseline_spec["pairs"]:
            raise ValueError(f"pure-player baseline does not cover seed {seed}")
    baseline_results = []
    for seed in seeds:
        for side in "AB":
            rec = read_game(baseline_folder, f"{seed}-{side}.json")
            assert (rec["seed"], rec["zero_A"]) == (seed, side == "A")
            assert rec["result"] in (1, 0, -1)
            baseline_results.append(rec["result"] == 1)
    baseline = np.array(baseline_results, dtype=float)

    counts = np.random.default_rng(20482026).multinomial(n, [1 / n] * n, BOOTSTRAPS)

    def stat(values):
        averaged = np.array(values, dtype=float).reshape(n, 2).mean(axis=1)
        interval = np.quantile((counts @ averaged) / n, [.025, .975])
        return [float(averaged.mean()), *interval.tolist()]

    rows = []
    stats = dict(seeds=seeds, bootstrap=BOOTSTRAPS, by_condition={}, paired_differences={})
    win_rates = {}
    time_limit = spec["time_limit_ns"] / 1e9
    for cut, opponent in conditions:
        records = []
        for seed in seeds:
            for side in "AB":
                game = read_game(folder, filename(cut, opponent, seed, side))
                assert (game["seed"], game["hybrid_A"], game["opponent"], game["cut"]) == (seed, side == "A", opponent, cut)
                verify(game, time_limit)
                records.append(game)
                lead = game["mid"]["lead"] if game["mid"] is not None else None
                fault = json.dumps(game["fault"]) if game["fault"] is not None else ""
                rows.append([seed, side, cut, opponent, game["result"], lead, *game["times"], game["n"], fault])

        results = np.array([game["result"] for game in records])
        win_rates[cut, opponent] = (results == 1).astype(float)
        leads = np.array([game["mid"]["lead"] if game["mid"] is not None else -99 for game in records])
        tab = dict(wdl=wdl(results), a=wdl(results[::2]), b=wdl(results[1::2]), rate_ci=stat(results == 1),
                   completed=wdl([game["result"] for game in records if not game["fault"]]),
                   faults=[dict(seed=game["seed"], first=game["hybrid_A"], fault=game["fault"], times=game["times"])
                           for game in records if game["fault"]],
                   at_switch={str(lead): wdl(results[leads == lead]) for lead in (1, 0, -1, -99)},
                   max_times=np.max([game["times"] for game in records], axis=0).tolist(),
                   mean_times=np.mean([game["times"] for game in records], axis=0).tolist())
        print(cut, opponent, tab["wdl"], tab["a"], tab["b"], tab["rate_ci"], tab["at_switch"],
              "faults", len(tab["faults"]), flush=True)
        stats["by_condition"][f"{cut}-{opponent}"] = tab
        assert sum(tab["wdl"]) == 2 * n and sum(tab["completed"]) + len(tab["faults"]) == 2 * n

    for opponent in OPPONENTS:
        diff = stat(win_rates[250, opponent] - win_rates[150, opponent])
        stats["paired_differences"][opponent] = diff
        print("250-150", opponent, diff)
    for cut in CUTS:
        diff = stat(win_rates[cut, "old"] - baseline)
        stats["paired_differences"][f"{cut}-vs-baseline"] = diff
        print("vs old relative to pure Zero", cut, diff)

    output.mkdir(parents=True, exist_ok=True)
    out = output / ("partial.json" if current else "summary.json")
    out.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    if not current:
        with (output / "results.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["seed", "hybrid_side", "opener_rounds", "opponent", "hybrid_result",
                             "hybrid_lead_at_switch", "hybrid_seconds", "rival_seconds", "plies", "fault"])
            writer.writerows(rows)
    print("verified", len(rows), "games", sum(row[8] for row in rows), "phases")
    return stats


def main():
    if not __debug__:
        raise RuntimeError("run without -O to check the replays")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", nargs="?", type=Path, default=BASE / "switch-paired",
                      help="handoff records directory")
    args.add_argument("--baseline", type=Path, default=BASE / "paired", help="pure-player records directory")
    args.add_argument("--out", type=Path, help="output directory (defaults to the handoff input directory)")
    args.add_argument("--current", action="store_true", help="use complete seed blocks only and write partial.json")
    options = args.parse_args()
    summarize(options.folder, options.baseline, options.out or options.folder, options.current)


if __name__ == "__main__":
    main()
