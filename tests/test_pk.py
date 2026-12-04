"""Regressions for dev/pk.py: precheck gates, scoring and output guards."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dev import pk

STUB = """import numpy as np


def best_move(state, color):
    return (0, 0)


def check_result(state):
    return False, np.zeros(0, dtype=int)


def main(human_color):
    return None
"""

STUB_OVERLINE_WIN = """import numpy as np


def best_move(state, color):
    return (0, 0)


def check_result(state):
    row = state[0][8]
    return bool((row == 1).sum() >= 5), np.zeros(0, dtype=int)


def main(human_color):
    return None
"""


def write_stub(directory: Path, name: str, body: str) -> Path:
    path = directory / name
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(body)
    return path


def fake_game(
    black: str,
    white: str,
    seed: int,
    winner: str,
    draw: bool,
    seconds: dict[str, float],
) -> dict:
    return {
        "seed": seed,
        "black": black,
        "white": white,
        "winner": winner,
        "draw": draw,
        "seconds": seconds,
        "file": "games/fake.json",
    }


class PrecheckTests(unittest.TestCase):
    def test_stub_candidate_runs_but_is_not_adoptable(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            stub = write_stub(Path(folder), "stub.py", STUB)
            report = pk.precheck(stub)
        self.assertTrue(report["load"])
        self.assertTrue(report["best_move_legal"])
        self.assertTrue(report["runnable"])
        self.assertFalse(report["adoptable"])
        self.assertFalse(report["crlf"])
        self.assertFalse(report["protected"])
        self.assertIs(report["check_win"], False)

    def test_overline_win_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            stub = write_stub(Path(folder), "overline.py", STUB_OVERLINE_WIN)
            report = pk.precheck(stub)
        self.assertIs(report["check_win"], True)
        self.assertIs(report["check_four"], False)
        self.assertIs(report["check_six"], True)
        self.assertFalse(report["adoptable"])

    def test_real_candidate_stays_adoptable(self) -> None:
        report = pk.precheck(pk.ROOT / "candidates" / "yPeng.py")
        self.assertTrue(report["runnable"])
        self.assertIs(report["check_six"], False)
        self.assertTrue(report["adoptable"])


class RunPairTests(unittest.TestCase):
    def pair(self, games: list[dict]) -> dict:
        a = Path("/fake/a.py")
        b = Path("/fake/b.py")
        with mock.patch.object(pk, "run_game", side_effect=games):
            with tempfile.TemporaryDirectory() as folder:
                return pk.run_pair(a, b, Path(folder), 1, 2)

    def test_sweep_decides_without_the_clock(self) -> None:
        games = [
            fake_game("a", "b", 1, "a", False, {"a": 30.0, "b": 5.0}),
            fake_game("b", "a", 2, "a", False, {"b": 30.0, "a": 5.0}),
        ]
        result = self.pair(games)
        self.assertEqual(result["a_wins"], 2)
        self.assertEqual(result["winner"], "a")

    def test_draws_score_as_white_wins_and_time_breaks_the_tie(self) -> None:
        games = [
            fake_game("a", "b", 1, "b", True, {"a": 10.0, "b": 5.0}),
            fake_game("b", "a", 2, "a", True, {"b": 20.0, "a": 40.0}),
        ]
        result = self.pair(games)
        self.assertEqual(result["a_wins"], 1)
        self.assertEqual(result["b_wins"], 1)
        self.assertEqual(result["draws"], 2)
        self.assertEqual(result["a_seconds"], 50.0)
        self.assertEqual(result["b_seconds"], 25.0)
        self.assertEqual(result["winner"], "b")

    def test_equal_seconds_split_the_match(self) -> None:
        games = [
            fake_game("a", "b", 1, "b", True, {"a": 10.0, "b": 10.0}),
            fake_game("b", "a", 2, "a", True, {"b": 10.0, "a": 10.0}),
        ]
        result = self.pair(games)
        self.assertIsNone(result["winner"])


class RunGameTests(unittest.TestCase):
    def test_max_seconds_flag_slow_moves(self) -> None:
        match = {
            "moves": [
                {"color": 1, "seconds": 2.0},
                {"color": -1, "seconds": 6.5},
                {"color": 1, "seconds": 1.0},
            ],
            "result": {"board_winner": 1},
        }
        a = Path("/fake/a.py")
        b = Path("/fake/b.py")
        with mock.patch.object(pk.arena, "record", return_value=match):
            with mock.patch.object(pk.arena, "replay"):
                with tempfile.TemporaryDirectory() as folder:
                    result = pk.run_game(a, b, 7, Path(folder))
                    record = json.loads(
                        (Path(folder) / result["file"].split("/")[-1]).read_text()
                    )
        self.assertEqual(result["winner"], "a")
        self.assertEqual(result["max_seconds"], {"a": 2.0, "b": 6.5})
        self.assertEqual(record["result"]["board_winner"], 1)


class FreshOutTests(unittest.TestCase):
    def test_existing_directory_is_refused_without_force(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "results"
            target.mkdir()
            (target / "summary.json").write_text("{}")
            with self.assertRaises(SystemExit):
                pk.ensure_fresh_out(target, force=False)
            pk.ensure_fresh_out(target, force=True)

    def test_empty_or_missing_directory_passes(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            empty = Path(folder) / "empty"
            empty.mkdir()
            pk.ensure_fresh_out(empty, force=False)
            missing = Path(folder) / "missing"
            pk.ensure_fresh_out(missing, force=False)
