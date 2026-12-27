"""Paired CPU evaluation of frozen Duel 2048 players."""

import argparse
import hashlib
import json
import multiprocessing
import os
import platform
import random
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path


# Each worker runs its own match; BLAS parallelism would distort the clocks.
_THREAD_ENV = (
    "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS",
)
for _variable in _THREAD_ENV:
    os.environ[_variable] = "1"

import numpy as np

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))
from src import duel


FINAL_SEED_START = 910_000_000
RANDOM_PLAYER_SEED_OFFSET = 0x2D65EF38
BOOTSTRAP_SEED = 0x691B3ABD
BOOTSTRAP_REPLICATES = 10_000
CLOCK_NS = 5_000_000_000
NS_PER_SECOND = 1_000_000_000
COLORS = ("A", "B")
FAULTS = ("illegal", "exception", "timeout")


@dataclass(frozen=True)
class Match:
    seed: int
    final_side: str
    final_path: Path
    opponent: str
    opponent_path: Path | None


class RandomPlayer:
    def __init__(self, seed):
        self.rng = random.Random(seed + RANDOM_PLAYER_SEED_OFFSET)

    def choose(self, state, remaining_seconds):
        return self.rng.choice(duel.legal(state))


def _json_sha256(value):
    data = json.dumps(value, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def _file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _peak_worker_bytes():
    """Process high-water mark, including both players and the referee."""
    if sys.platform in ("linux", "darwin"):
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak if sys.platform == "darwin" else peak * 1024

    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        current_process = kernel32.GetCurrentProcess
        current_process.argtypes = ()
        current_process.restype = wintypes.HANDLE

        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        memory_info = psapi.GetProcessMemoryInfo
        memory_info.argtypes = (
            wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD,
        )
        memory_info.restype = wintypes.BOOL
        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        if memory_info(current_process(), ctypes.byref(counters), counters.cb):
            return counters.PeakWorkingSetSize

    return None


def play_game(seed, player_a, player_b, *, clock=time.perf_counter_ns):
    """Apply reference rules and charge each invocation to the acting player's clock."""
    start_game = time.perf_counter_ns()
    state = duel.new_game(seed)
    referee_ns = time.perf_counter_ns() - start_game

    choose = (player_a.choose, player_b.choose)
    elapsed_ns = [0, 0]
    choose_calls = [0, 0]
    skips = [0, 0]
    applied_actions = []
    fault = None

    while state.ply < duel.MAX_PLY:
        side = state.ply % 2
        remaining_ns = CLOCK_NS - elapsed_ns[side]
        remaining_seconds = remaining_ns / NS_PER_SECOND
        choose_calls[side] += 1

        start = clock()
        try:
            action = choose[side](state, remaining_seconds)
        except (Exception, SystemExit) as error:
            spent_ns = clock() - start
            error_record = {"type": type(error).__name__, "message": str(error)[:512]}
        else:
            spent_ns = clock() - start
            error_record = None
        elapsed_ns[side] += spent_ns

        if elapsed_ns[side] > CLOCK_NS:
            fault = {"reason": "timeout", "choose_exception": error_record}
        elif error_record is not None:
            fault = {"reason": "exception", "choose_exception": error_record}
        else:
            start = time.perf_counter_ns()
            if type(action) is not int:
                fault = {"reason": "illegal", "returned_type": type(action).__name__}
            elif not duel.SKIP <= action < duel.ROWS * duel.COLS:
                fault = {"reason": "illegal", "returned_type": "int"}
                if action.bit_length() <= 64:
                    fault["returned_action"] = action
            else:
                try:
                    next_state = duel.step(state, action)
                except ValueError:
                    fault = {"reason": "illegal", "returned_type": "int", "returned_action": action}
            referee_ns += time.perf_counter_ns() - start

        if fault is not None:
            fault.update({"side": COLORS[side], "ply": state.ply, "choose_ns": spent_ns})
            break

        state = next_state
        applied_actions.append(action)
        if action == duel.SKIP:
            skips[side] += 1

    start = time.perf_counter_ns()
    board_a_outcome = duel.outcome(state.board)
    end = time.perf_counter_ns()
    referee_ns += end - start
    a_outcome = board_a_outcome
    if fault is not None:
        a_outcome = -1 if fault["side"] == "A" else 1

    return {
        "seed": seed,
        "sequence_sha256": _json_sha256(state.sequence),
        "applied_actions": applied_actions,
        "actions_sha256": _json_sha256(applied_actions),
        "final_board": state.board,
        "board_a_outcome": board_a_outcome,
        "a_outcome": a_outcome,
        "fault": fault,
        "completed": state.ply == duel.MAX_PLY,
        "plies": state.ply,
        "skips": dict(zip(COLORS, skips)),
        "choose_calls": dict(zip(COLORS, choose_calls)),
        "choose_ns": dict(zip(COLORS, elapsed_ns)),
        "referee_ns": referee_ns,
        "game_wall_ns": end - start_game,
        "peak_worker_bytes": _peak_worker_bytes(),
    }


def _run_match(match):
    from src.player import Player

    final = Player(match.final_path)
    if match.opponent == "random":
        opponent = RandomPlayer(match.seed)
    else:
        opponent = Player(match.opponent_path)

    if match.final_side == "A":
        result = play_game(match.seed, final, opponent)
    else:
        result = play_game(match.seed, opponent, final)

    return {**result, "final_side": match.final_side, "opponent": match.opponent}


def _paired_score(pairs):
    scores = np.asarray(pairs, dtype=np.float64)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    resampled_means = np.empty(BOOTSTRAP_REPLICATES, dtype=np.float64)
    for start in range(0, BOOTSTRAP_REPLICATES, 128):
        rows = resampled_means[start:start + 128]
        indices = rng.integers(scores.size, size=(rows.size, scores.size))
        rows[:] = scores[indices].mean(axis=1)
    return {
        "mean": float(scores.mean()),
        "bootstrap_95_ci": np.quantile(resampled_means, [0.025, 0.975]).tolist(),
    }


def _wdl(results):
    return {"wins": results.count(1), "draws": results.count(0), "losses": results.count(-1)}


def _stats(values):
    return {
        "min": min(values), "mean": statistics.mean(values),
        "median": statistics.median(values), "max": max(values),
    }


def _breakdown(games):
    outcome = []
    board = []
    faults = {role: dict.fromkeys(FAULTS, 0) for role in ("final", "opponent")}
    seconds = {"final": [], "opponent": []}
    skips = {"final": 0, "opponent": 0}

    for game in games:
        final_side = game["final_side"]
        opponent_side = "B" if final_side == "A" else "A"
        sign = 1 if final_side == "A" else -1
        outcome.append(sign * game["a_outcome"])
        if game["completed"]:
            board.append(sign * game["board_a_outcome"])
        if game["fault"] is not None:
            role = "final" if game["fault"]["side"] == final_side else "opponent"
            faults[role][game["fault"]["reason"]] += 1
        for role, color in (("final", final_side), ("opponent", opponent_side)):
            seconds[role].append(game["choose_ns"][color] / NS_PER_SECOND)
            skips[role] += game["skips"][color]

    peaks = [game["peak_worker_bytes"] for game in games if game["peak_worker_bytes"] is not None]
    return {
        "games": len(games),
        "adjudicated_wdl": _wdl(outcome),
        "completed_board_wdl": _wdl(board),
        "completed_games": len(board),
        "faults": faults,
        "plies": _stats([game["plies"] for game in games]),
        "skips": skips,
        "choose_seconds": {role: _stats(values) for role, values in seconds.items()},
        "referee_seconds": _stats([game["referee_ns"] / NS_PER_SECOND for game in games]),
        "game_wall_seconds": _stats([game["game_wall_ns"] / NS_PER_SECOND for game in games]),
        "max_peak_worker_bytes": max(peaks, default=None),
    }


def summarize_opponent(games):
    by_seed = {}
    for game in games:
        by_seed.setdefault(game["seed"], {})[game["final_side"]] = game
    if 2 * len(by_seed) != len(games) or any(set(pair) != set(COLORS) for pair in by_seed.values()):
        raise ValueError("each seed must have exactly one match per color")

    paired_scores = []
    for seed, pair in sorted(by_seed.items()):
        if pair["A"]["sequence_sha256"] != pair["B"]["sequence_sha256"]:
            raise ValueError(f"seed {seed} has mismatched public sequences")
        paired_scores.append({
            "seed": seed,
            "score": (2 + pair["A"]["a_outcome"] - pair["B"]["a_outcome"]) / 4,
        })

    return {
        "overall": _breakdown(games),
        "by_final_color": {
            color: _breakdown([game for game in games if game["final_side"] == color])
            for color in COLORS
        },
        "pairs": len(paired_scores),
        "paired_scores": paired_scores,
        "paired_score": _paired_score([pair["score"] for pair in paired_scores]),
    }


def _positive_int(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True, help="final frozen weights")
    parser.add_argument("--early", type=Path, required=True, help="early frozen weights")
    parser.add_argument("--middle", type=Path, help="optional middle frozen weights")
    parser.add_argument("--pairs", type=_positive_int, default=32, help="paired seeds per opponent")
    parser.add_argument("--workers", type=_positive_int, default=4, help="spawned worker processes")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    args = parser.parse_args()

    opponents = {"random": None, "early": args.early.resolve()}
    if args.middle is not None:
        opponents["middle"] = args.middle.resolve()
    final_path = args.model.resolve()

    inputs = {"weights_final": final_path, "weights_early": opponents["early"]}
    if "middle" in opponents:
        inputs["weights_middle"] = opponents["middle"]
    inputs.update({
        "arena": Path(__file__).resolve(),
        "rules": _ROOT / "RULES.md",
        "duel": _ROOT / "src" / "duel.py",
        "player": _ROOT / "src" / "player.py",
    })
    for path in inputs.values():
        if not path.is_file():
            parser.error(f"missing file {path}")
    input_hashes = {
        name: {"path": str(path), "sha256": _file_sha256(path)}
        for name, path in inputs.items()
    }

    games_path = args.out / "games.jsonl"
    summary_path = args.out / "summary.json"
    if games_path.exists() or summary_path.exists():
        parser.error(f"output already exists in {args.out}")
    args.out.mkdir(parents=True, exist_ok=True)

    jobs = [
        Match(seed, color, final_path, name, path)
        for seed in range(FINAL_SEED_START, FINAL_SEED_START + args.pairs)
        for name, path in opponents.items()
        for color in COLORS
    ]
    games = {name: [] for name in opponents}
    start = time.perf_counter()
    with games_path.open("x", encoding="utf-8", newline="\n") as stream:
        context = multiprocessing.get_context("spawn")
        with context.Pool(processes=args.workers) as pool:
            for count, record in enumerate(pool.imap(_run_match, jobs), 1):
                games[record["opponent"]].append(record)
                stream.write(json.dumps(record, ensure_ascii=True, separators=(",", ":")) + "\n")
                stream.flush()
                if count == 1 or count % 8 == 0 or count == len(jobs):
                    print(f"{count}/{len(jobs)} games recorded", flush=True)

    for name, path in inputs.items():
        if _file_sha256(path) != input_hashes[name]["sha256"]:
            raise RuntimeError(f"input changed during evaluation: {path}")

    summary = {
        "format_version": 1,
        "configuration": {
            "seed_start": FINAL_SEED_START,
            "pairs_per_opponent": args.pairs,
            "workers": args.workers,
            "choose_budget_seconds_per_side": CLOCK_NS / NS_PER_SECOND,
            "plies_per_game": duel.MAX_PLY,
            "bootstrap_replicates": BOOTSTRAP_REPLICATES,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "random_player_seed_offset": RANDOM_PLAYER_SEED_OFFSET,
            "clock": "wall time across choose calls only, assessed on return or exception",
            "peak_memory": "lifetime process high-water mark including both players and referee",
            "python": platform.python_version(),
            "numpy": np.__version__,
            "platform": platform.platform(),
            "thread_environment": {name: os.environ[name] for name in _THREAD_ENV},
        },
        "inputs": input_hashes,
        "games": {"path": games_path.name, "sha256": _file_sha256(games_path), "count": len(jobs)},
        "evaluation_wall_seconds": time.perf_counter() - start,
        "by_opponent": {name: summarize_opponent(records) for name, records in games.items()},
    }
    with summary_path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(summary, stream, indent=2, ensure_ascii=True)
        stream.write("\n")
    print(f"Summary written to {summary_path}", flush=True)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
