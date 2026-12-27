"""Replay a paired tournament and compute score and gameplay diagnostics."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import statistics

import numpy as np

if not __package__:
    import shared  # Add the repository root for direct script execution.

from arena.recordings import read_game, verify_runner
from arena.shared import BASE, duel, verify_sources, verify_time_limit


METER_ROUNDS = (25, 50, 100, 150, 200, 250, 300, 350, 400, 450, 500)
BOOTSTRAPS = 50000


def tally(results):
    counts = Counter(results)
    return [counts[1], counts[0], counts[-1]]


def material(board, side):
    return sum((1 << abs(tile)) * (1 if tile * side > 0 else -1) for tile in board if tile)


def maximum(board, side):
    return max((1 << abs(tile) for tile in board if tile * side > 0), default=0)


def pack(board):
    return "".join(chr(75 + tile) for tile in board)


def replay(rec, seed, side, meter, time_limit):
    assert rec["seed"] == seed and rec["zero_A"] == (side == "A")
    state = duel.new_game(seed)
    sign = 1 if side == "A" else -1
    skip = [0, 0]
    away = [0, 0]
    choice = [0, 0]
    capture = [0, 0]
    last_move = [0, 0]
    gifts = [0, 0]
    spawn = [0, 0]
    blocked = [0, 0]
    early_blocked = [0, 0]
    both_skip = 0
    photos = [pack(state.board)]
    actions = rec["actions"]
    result = rec["result"]

    for ply, action in enumerate(actions):
        round_index, phase = divmod(ply, 4)
        actor = 1 - 2 * (phase % 2)
        seat = int(sign != actor)
        if phase < 2:
            own = any(tile == 0 and (i % 8 < 4) == (actor == 1) for i, tile in enumerate(state.board))
            opp = any(tile == 0 and (i % 8 < 4) != (actor == 1) for i, tile in enumerate(state.board))
            if action >= 0:
                other = int((action % 8 < 4) != (actor == 1))
                spawn[seat ^ other] += 2
                gifts[seat] += other
                if own and opp:
                    choice[seat] += 1
                    away[seat] += other
        elif action == -1:
            skip[seat] += 1
        else:
            last_move[seat] = round_index + 1

        if phase == 3:
            flags = [actions[ply - 1] == -1, action == -1]
            if sign == -1:
                flags.reverse()
            if all(flags):
                both_skip += 1
            elif any(flags):
                blocked[flags.index(True)] += 1
                if round_index < 250:
                    early_blocked[flags.index(True)] += 1

        previous = state.board
        state = duel.step(state, action)
        if phase >= 2 and action >= 0:
            diff = material(state.board, actor) - material(previous, actor)
            assert diff >= 0 and diff % 2 == 0
            capture[seat] += diff // 2
        photos.append(pack(state.board))
        if phase == 3 and round_index + 1 in meter:
            board = state.board
            meter[round_index + 1].append(
                [duel.outcome(board) * sign, material(board, sign),
                 maximum(board, sign), maximum(board, -sign), result]
            )

    assert list(state.board) == rec["board"] and state.ply == rec["n"]
    fault = rec["fault"]
    if fault is None:
        assert state.ply == 2000 and result == sign * duel.outcome(state.board)
        assert max(rec["times"]) < time_limit
    else:
        assert fault["ply"] == rec["n"] and fault["player"] in ("zero", "old")
        assert result == (-1 if fault["player"] == "zero" else 1)
        if fault["reason"].startswith("timeout"):
            assert rec["times"][int(fault["player"] == "old")] >= time_limit

    locked = next((i // 4 + 1 for i in range(0, len(actions), 4) if actions[i:i + 4] == [-1] * 4), None)
    if locked:
        assert all(action == -1 for action in actions[locked * 4:])
    delta = material(state.board, sign)
    assert delta == spawn[0] - spawn[1] + 2 * (capture[0] - capture[1])

    row = dict(zero_gift=gifts[0], old_gift=gifts[1], zero_spawn=spawn[0], old_spawn=spawn[1],
               zero_blocked=blocked[0], old_blocked=blocked[1], both_skip=both_skip,
               zero_first250=early_blocked[0], old_first250=early_blocked[1], locked=locked,
               seed=seed, zero_side=side, zero_result=result, phases=state.ply,
               fault="" if fault is None else str(fault), zero_s=rec["times"][0], old_s=rec["times"][1],
               setup_zero_s=rec["init"][0], setup_old_s=rec["init"][1],
               zero_top=maximum(state.board, sign), old_top=maximum(state.board, -sign), material_delta=delta,
               zero_skipped_moves=skip[0], old_skipped_moves=skip[1],
               zero_last_move=last_move[0], old_last_move=last_move[1],
               zero_away=away[0], old_away=away[1], zero_placement_choices=choice[0], old_placement_choices=choice[1],
               zero_capture_mass=capture[0], old_capture_mass=capture[1])
    frame = dict(seed=seed, side=side, result=result, frames="".join(photos), actions=actions,
                 times=rec["times"], fault=None if fault is None else fault["reason"])
    return row, frame


def summarize(games, groups, meter):
    paired = np.array(groups)
    score = (1 + paired.mean(axis=1)) / 2
    boot = np.random.default_rng(7182026).choice(score, size=(BOOTSTRAPS, len(groups)), replace=True).mean(axis=1)
    summary = dict(seeds=len(groups), zero_WDL=tally(paired.ravel().tolist()),
                   zero_as_A=tally(paired[:, 0].tolist()), zero_as_B=tally(paired[:, 1].tolist()),
                   paired_counts=Counter("/".join(map(str, group)) for group in groups),
                   score=float(score.mean()), ci_95=np.quantile(boot, [.025, .975]).tolist(),
                   phases=sum(row["phases"] for row in games),
                   faults=Counter(row["fault"] for row in games if row["fault"]))
    for player in ("zero", "old"):
        times = [row[player + "_s"] for row in games]

        def total(key):
            return sum(row[player + "_" + key] for row in games)

        choices = total("placement_choices")
        summary[player] = dict(seconds=statistics.mean(times), p95=float(np.quantile(times, .95)),
                               longest=max(times), mean_setup=statistics.mean(row["setup_" + player + "_s"] for row in games),
                               away=total("away"), placement_choices=choices,
                               away_rate=total("away") / choices if choices else None,
                               forced_away=total("gift") - total("away"), all_gifts=total("gift"),
                               mean_only_skip=total("blocked") / len(games),
                               mean_first250=total("first250") / len(games),
                               avg_spawn=total("spawn") / len(games),
                               avg_capture_mass=total("capture_mass") / len(games),
                               mean_skipped_moves=total("skipped_moves") / len(games),
                               top=Counter(row[player + "_top"] for row in games))

    summary["timeline"] = {}
    for round_number, items in meter.items():
        if not items:
            continue
        leads, deltas, zero_top, old_top, finals = zip(*items)
        summary["timeline"][round_number] = dict(
            lead_tie_trail=tally(leads), mean_material_delta=statistics.mean(deltas),
            median_material_delta=statistics.median(deltas),
            lead_lost=sum(lead > 0 and result < 0 for lead, result in zip(leads, finals)),
            trail_won=sum(lead < 0 and result > 0 for lead, result in zip(leads, finals)),
        )
    summary["locked_both"] = sum(row["locked"] is not None for row in games)
    summary["locked_by_450"] = sum(row["locked"] is not None and row["locked"] <= 450 for row in games)
    summary["first_move_stop"] = Counter(
        ("zero" if row["zero_last_move"] < row["old_last_move"] else "old") + ":" + str(row["zero_result"])
        for row in games if abs(row["zero_last_move"] - row["old_last_move"]) >= 20
    )
    summary["locked_wdl"] = tally(row["zero_result"] for row in games if row["locked"] is not None)
    summary["same_max"] = tally(row["zero_result"] for row in games if row["zero_top"] == row["old_top"])
    return summary


def _embedded_json(value):
    return json.dumps(value, separators=(",", ":")).replace("<", "\\u003c")


def analyze(folder, output):
    spec = json.loads((folder / "spec.json").read_bytes())
    verify_sources(spec["sources"])
    verify_time_limit(spec)
    verify_runner(folder, "match.py")
    if spec["pairs"] < 1:
        raise ValueError("spec.json must specify at least one seed pair")

    games = []
    frames = []
    groups = []
    meter = {round_number: [] for round_number in METER_ROUNDS}
    time_limit = spec["time_limit_ns"] / 1e9
    for seed in range(spec["start"], spec["start"] + spec["pairs"]):
        pair = []
        for side in ("A", "B"):
            rec = read_game(folder, f"{seed}-{side}.json")
            row, frame = replay(rec, seed, side, meter, time_limit)
            games.append(row)
            frames.append(frame)
            pair.append(row["zero_result"])
        groups.append(pair)

    summary = summarize(games, groups, meter)
    output.mkdir(parents=True, exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with (output / "results.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(games[0]))
        writer.writeheader()
        writer.writerows(games)
    template = (BASE / "viewer.html").read_text(encoding="utf-8")
    page = template.replace("__GAMES__", _embedded_json(frames)).replace("__STATS__", _embedded_json(summary))
    (output / "replay.html").write_text(page, encoding="utf-8")
    return summary


def main():
    if not __debug__:
        raise RuntimeError("run without -O to check the replay")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", type=Path, help="tournament records directory")
    args.add_argument("--out", type=Path, help="output directory (defaults to the input directory)")
    options = args.parse_args()
    summary = analyze(options.folder, options.out or options.folder)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
