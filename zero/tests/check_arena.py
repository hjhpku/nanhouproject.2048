"""Bounded CPU checks with fake players and a development-only sequence."""

import multiprocessing
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import arena
from src import duel


SMOKE_SEED = 230_001_006


class FakeClock:
    def __init__(self):
        self.ns = 0

    def __call__(self):
        return self.ns


class ScriptedPlayer:
    def __init__(self, clock=None, script=()):
        self.clock = clock
        self.script = iter(script)
        self.remaining = []

    def choose(self, state, remaining_seconds):
        self.remaining.append(remaining_seconds)
        spent, action = next(self.script, (0, None))
        if self.clock is not None:
            self.clock.ns += spent
        if isinstance(action, Exception):
            raise action
        if action is None:
            return duel.legal(state)[0]
        return action


def _smoke_match(final_side):
    final = ScriptedPlayer()
    random = arena.RandomPlayer(SMOKE_SEED)
    players = (final, random) if final_side == "A" else (random, final)
    record = arena.play_game(SMOKE_SEED, *players)
    return {**record, "final_side": final_side}


class ArenaChecks(unittest.TestCase):
    def test_spawn_paired_complete_matches_and_replay(self):
        context = multiprocessing.get_context("spawn")
        with context.Pool(2) as pool:
            games = pool.map(_smoke_match, arena.COLORS)
        self.assertEqual(games[0]["sequence_sha256"], games[1]["sequence_sha256"])

        for game in games:
            self.assertTrue(game["completed"])
            self.assertEqual(game["plies"], duel.MAX_PLY)
            self.assertIsNone(game["fault"])
            self.assertEqual(game["choose_calls"], {"A": duel.MAX_PLY // 2, "B": duel.MAX_PLY // 2})
            state = duel.new_game(SMOKE_SEED)
            skips = dict.fromkeys(arena.COLORS, 0)
            for action in game["applied_actions"]:
                if action == duel.SKIP:
                    skips[arena.COLORS[state.ply % 2]] += 1
                state = duel.step(state, action)
            self.assertEqual(state.board, game["final_board"])
            self.assertEqual(skips, game["skips"])
            self.assertEqual(duel.outcome(state.board), game["a_outcome"])
            self.assertLessEqual(sum(game["choose_ns"].values()) + game["referee_ns"], game["game_wall_ns"])
            if sys.platform in ("win32", "linux", "darwin"):
                self.assertGreater(game["peak_worker_bytes"], 0)

        summary = arena.summarize_opponent(games)
        self.assertEqual(summary["pairs"], 1)
        expected_score = (2 + games[0]["a_outcome"] - games[1]["a_outcome"]) / 4
        self.assertEqual(summary["paired_score"]["mean"], expected_score)
        self.assertEqual(summary["paired_score"]["bootstrap_95_ci"], [expected_score] * 2)
        self.assertEqual(summary["overall"]["completed_games"], 2)

    def test_paired_random_uses_a_reproducible_legal_stream(self):
        first = arena.RandomPlayer(SMOKE_SEED)
        second = arena.RandomPlayer(SMOKE_SEED)
        state = duel.new_game(SMOKE_SEED)
        for _ in range(8):
            action = first.choose(state, 5.0)
            self.assertEqual(action, second.choose(state, 5.0))
            self.assertIn(action, duel.legal(state))
            state = duel.step(state, action)

    def test_timeout_counts_only_choose_and_overrides_an_exception(self):
        clock = FakeClock()
        player_a = ScriptedPlayer(clock, [(3_000_000_000, None), (2_000_000_001, RuntimeError("late"))])
        player_b = ScriptedPlayer(clock, [(250_000_000, None)])
        game = arena.play_game(SMOKE_SEED, player_a, player_b, clock=clock)
        self.assertEqual(game["plies"], 2)
        self.assertFalse(game["completed"])
        self.assertEqual(game["fault"]["side"], "A")
        self.assertEqual(game["fault"]["reason"], "timeout")
        self.assertEqual(game["fault"]["choose_exception"]["type"], "RuntimeError")
        self.assertEqual(game["a_outcome"], -1)
        self.assertEqual(game["choose_ns"], {"A": 5_000_000_001, "B": 250_000_000})
        self.assertEqual(player_a.remaining, [5.0, 2.0])
        self.assertEqual(player_b.remaining, [5.0])

    def test_exception_fault_goes_to_the_acting_color(self):
        a = ScriptedPlayer()
        b = ScriptedPlayer(script=[(0, ValueError("failed"))])
        game = arena.play_game(SMOKE_SEED, a, b)
        self.assertEqual(game["fault"]["side"], "B")
        self.assertEqual(game["fault"]["reason"], "exception")
        self.assertEqual(game["a_outcome"], 1)
        self.assertEqual(game["plies"], 1)
        self.assertEqual(game["choose_calls"], {"A": 1, "B": 1})

    def test_illegal_id_and_noninteger_are_immediate_faults(self):
        for action in (True, -1, 32, 10 ** 4_500):
            with self.subTest(returned_type=type(action).__name__):
                a = ScriptedPlayer(script=[(0, action)])
                b = ScriptedPlayer()
                game = arena.play_game(SMOKE_SEED, a, b)
                self.assertEqual(game["fault"]["side"], "A")
                self.assertEqual(game["fault"]["reason"], "illegal")
                self.assertEqual(game["board_a_outcome"], 0)
                self.assertEqual(game["a_outcome"], -1)
                self.assertEqual(game["plies"], 0)
                self.assertEqual(game["choose_calls"], {"A": 1, "B": 0})


if __name__ == "__main__":
    multiprocessing.freeze_support()
    unittest.main()
