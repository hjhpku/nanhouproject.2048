"""CPU-only timed matches between the released Arena players."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

from . import official
from .shared import BASE, DEFAULT_START, SOURCE_PATHS, TIME_LIMIT_NS, duel, sha, verify_sources


for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[key] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import numpy as np

from legacy import champion
from zero.src import features, player


clock = time.perf_counter_ns
OPENING_ROUNDS = (150, 250)
OPPONENTS = ("zero", "old")


def _new_player(name, first, sequence):
    if name == "old":
        return champion.Player(first, sequence)

    features.tables.cache_clear()
    model = player.Player(SOURCE_PATHS["final.npz"])
    if model.profile != "gain" or model.depth != 3 or int(model.weights["generation"]) != 500:
        raise ValueError("expected the generation-500 Zero model with the gain profile and depth 3")
    return model


def _board(chessboard):
    grid = [0] * 32
    for (row, column), tile in chessboard.board.items():
        grid[row * 8 + column] = tile.value if tile.belong else -tile.value
    return tuple(grid)


def _referee_step(ref, side, round_index, placement, action):
    if action == -1:
        if placement:
            assert not (ref.getNone(True) or ref.getNone(False))
        else:
            assert not any(ref.copy().move(side, direction) for direction in range(4))
        decision = ()
    elif placement:
        decision = divmod(action, 8)
        assert ref.getValue(decision) == 0
        assert ref.getBelong(decision) != side or ref.getNext(side, round_index) == decision
        ref.add(side, decision)
    else:
        assert ref.move(side, action)
        decision = (action,)
    ref.updateDecision(side, decision)


def _seconds(nanoseconds):
    return [value / 1e9 for value in nanoseconds]


def _play(seed, first, opponent, cut=None):
    state = duel.new_game(seed)
    ref = official.Chessboard(state.sequence)
    names = ("zero" if cut is None else "hybrid", opponent)
    start = clock()
    main = _new_player("zero" if cut is None else "old", first, state.sequence)
    spends = [clock() - start]
    start = clock()
    rival = _new_player(opponent, not first, state.sequence)
    spends.append(clock() - start)
    init = spends.copy()

    actions = []
    skipped = [0, 0]
    fault = None
    mid = None
    for ply in range(2000):
        side = ply % 2 == 0
        seat = int(first != side)
        round_index, phase = divmod(ply, 4)
        placement = phase < 2

        if cut is not None and ply == 4 * cut:
            mid = dict(ply=ply, board=state.board, times=_seconds(spends),
                       lead=duel.outcome(state.board) * (1 if first else -1))
            start = clock()
            main = _new_player("zero", first, state.sequence)
            init.append(clock() - start)
            spends[0] += init[-1]
            if spends[0] >= TIME_LIMIT_NS:
                fault = dict(player=names[0], ply=ply, reason="timeout_setup")
                break

        if spends[seat] >= TIME_LIMIT_NS:
            fault = dict(player=names[seat], ply=ply, reason="timeout_setup")
            break

        is_old = (cut is not None and round_index < cut) if seat == 0 else opponent == "old"
        current = main if seat == 0 else rival
        legal = duel.legal(state)
        skip = legal == (-1,)
        if skip:
            skipped[seat] += 1

        remaining = (TIME_LIMIT_NS - spends[seat]) / 1e9
        ref.updateTime(side, remaining)
        mode = ("_" if skip else "") + ("position" if placement else "direction")
        argument = ref.copy() if is_old else state
        start = clock()
        try:
            if is_old:
                action = current.output(round_index, argument, mode)
            else:
                action = current.choose(argument, remaining)
        except Exception as exc:
            spends[seat] += clock() - start
            frames = traceback.extract_tb(exc.__traceback__, limit=-5)
            trace = [f"{Path(frame.filename).name}:{frame.lineno} in {frame.name}" for frame in frames]
            fault = dict(player=names[seat], ply=ply, reason="exception",
                         error=type(exc).__name__, trace=trace)
            break
        spends[seat] += clock() - start
        if spends[seat] >= TIME_LIMIT_NS:
            fault = dict(player=names[seat], ply=ply, reason="timeout")
            break

        if is_old:
            if skip:
                action = -1
            elif placement:
                if not (type(action) is tuple and len(action) == 2
                        and all(type(pos) is int for pos in action)
                        and 0 <= action[0] < 4 and 0 <= action[1] < 8):
                    fault = dict(player=names[seat], ply=ply, reason="bad_position", action=repr(action))
                    break
                action = action[0] * 8 + action[1]

        if type(action) is not int or action not in legal:
            fault = dict(player=names[seat], ply=ply, reason="illegal",
                         action=repr(action), legal=legal)
            break

        _referee_step(ref, side, round_index, placement, action)
        state = duel.step(state, action)
        assert state.board == _board(ref), (seed, first, ply)
        actions.append(action)

    raw = duel.outcome(state.board)
    a, b = tuple(reversed(ref.getScore(True))), tuple(reversed(ref.getScore(False)))
    assert raw == int(a > b) - int(a < b)
    if fault is None:
        result = raw if first else -raw
    else:
        result = 1 if fault["player"] == opponent else -1

    rec = dict(seed=seed, result=result, fault=fault, n=len(actions), times=_seconds(spends),
               init=_seconds(init), skipped=skipped, board=state.board, actions=actions)
    if cut is None:
        rec.update(zero_A=first)
    else:
        rec.update(hybrid_A=first, opponent=opponent, cut=cut, mid=mid)
    return rec


def _record(destination, seed, first, cut=None, opponent="old"):
    rec = _play(seed, first, opponent, cut)
    ending = f"{seed}-{'A' if first else 'B'}.json"
    name = ending if cut is None else f"{cut}-{opponent}-{ending}"
    with (destination / name).open("x", encoding="utf-8") as stream:
        json.dump(rec, stream, separators=(",", ":"))
    return {key: value for key, value in rec.items() if key not in ("board", "actions", "mid")}


def parser(description):
    def positive(value):
        value = int(value)
        if value < 1:
            raise argparse.ArgumentTypeError("expected a positive integer")
        return value

    args = argparse.ArgumentParser(description=description)
    args.add_argument("folder", type=Path, help="new output directory")
    args.add_argument("--start", type=int, default=DEFAULT_START, help="first sequence seed")
    args.add_argument("--pairs", type=positive, default=64, help="number of seeds")
    args.add_argument("--workers", type=positive, default=4, help="CPU worker processes")
    return args


def run(args, runner, crossover=False):
    if not __debug__:
        raise RuntimeError("run without -O so both referees are checked")
    sources = verify_sources()
    destination = args.folder.resolve()
    destination.mkdir(exist_ok=False)
    spec = dict(folder=destination.name, start=args.start, pairs=args.pairs, workers=args.workers,
                sources=sources, python=sys.version, numpy=np.__version__, platform=platform.platform(),
                runner=sha(runner), runner_support={name: sha(BASE / name) for name in ("contest.py", "shared.py")},
                time_limit_ns=TIME_LIMIT_NS, includes_setup=True,
                start_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    if crossover:
        spec.update(opening_rounds=list(OPENING_ROUNDS), opponents=list(OPPONENTS))
    (destination / "spec.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")

    start = time.monotonic()
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = []
        for index in range(args.pairs):
            seed = args.start + index
            sides = (True, False) if index % 2 == 0 else (False, True)
            if crossover:
                cuts = OPENING_ROUNDS if index % 2 == 0 else OPENING_ROUNDS[::-1]
                opponents = OPPONENTS if index % 4 < 2 else OPPONENTS[::-1]
                for cut in cuts:
                    for opponent in opponents:
                        for first in sides:
                            futures.append(pool.submit(_record, destination, seed, first, cut, opponent))
            else:
                for first in sides:
                    futures.append(pool.submit(_record, destination, seed, first))

        for future in as_completed(futures):
            rec = future.result()
            results.append(rec["result"])
            if len(results) <= 2 or rec["fault"] or len(results) % 16 == 0 or len(results) == len(futures):
                print(len(results), "elapsed", round(time.monotonic() - start, 2),
                      "WDL", [results.count(value) for value in (1, 0, -1)],
                      "last", rec, flush=True)
