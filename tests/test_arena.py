import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from dev import arena

SCRIPTED_PLAYER = """
def best_move(state, color):
    point = next(zip(*(state[0] == 0).nonzero()))
    label = 'block' if best_move.tactics else 'uct'
    best_move.observe((label, {point: (2, best_move.budget)}))
    return point
"""


class ArenaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.addCleanup(np.random.set_state, np.random.get_state())
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.uct = self.folder / "uct.py"
        self.uct.write_text(SCRIPTED_PLAYER)
        self.enterContext(patch.object(arena.game, "NUM_OF_ROWS", 3))
        self.enterContext(patch.object(arena.game, "NUM_OF_COLS", 2))

    def draw(self, budget: float = 0.125) -> dict:
        with (
            patch.object(arena, "UCT", self.uct.resolve()),
            patch.object(arena, "perf_counter", side_effect=range(12)),
        ):
            return arena.record(self.uct, self.uct, 5002, budget)

    def test_record_keeps_board_players_root_rewards_and_whole_turn_duration(
        self,
    ) -> None:
        match = self.draw()
        reference = np.random.RandomState(5002)
        self.assertEqual(
            match["horizontal_edges"], (reference.random((3, 1)) < 0.85).tolist()
        )
        self.assertEqual(
            match["vertical_edges"], (reference.random((2, 2)) < 0.70).tolist()
        )
        self.assertEqual(
            (match["size"], match["seed"], match["seconds_per_move"]),
            ([3, 2], 5002, 0.125),
        )
        self.assertEqual(
            match["black"],
            {
                "strategy": "pure UCT",
                "source": "uct.py",
                "sha256": sha256(self.uct.read_bytes()).hexdigest(),
                "seconds_per_move": 0.125,
            },
        )
        self.assertEqual(
            match["white"],
            {
                "strategy": "UCT + root tactics",
                "source": "uct.py",
                "sha256": sha256(self.uct.read_bytes()).hexdigest(),
                "seconds_per_move": 0.125,
            },
        )
        self.assertEqual(len(match["moves"]), 6)
        for index, move in enumerate(match["moves"]):
            row, col = divmod(index, 2)
            color = 1 if index % 2 == 0 else -1
            self.assertEqual(
                move,
                {
                    "color": color,
                    "point": [row, col],
                    "seconds": 1,
                    "decision": "uct" if color == 1 else "block",
                    "simulations": 2,
                    "children": [[row, col, 2, 0.125]],
                },
            )
        self.assertEqual(
            match["result"],
            {"board_winner": 0, "competition_winner": -1, "winning_line": []},
        )
        self.assertEqual(arena.replay(json.loads(json.dumps(match))), match["result"])

    def test_edges_at_the_probability_cutoff_are_disconnected(self) -> None:
        with patch.object(
            np.random,
            "random",
            side_effect=(np.array([[0.85, 0.84]]), np.array([[0.70, 0.69]])),
        ):
            _, horizontal, vertical = arena.initial_state()
        np.testing.assert_array_equal(horizontal, [[False, True]])
        np.testing.assert_array_equal(vertical, [[False, True]])

    def test_illegal_points_report_the_move(self) -> None:
        state = arena.initial_state()
        arena.place(state, 1, (0, 1))
        for point in ((0, 1), (0, -1), (3, 1)):
            with self.subTest(point=point), self.assertRaises(ValueError) as error:
                arena.place(state, -1, point)
            self.assertIn(repr(point), str(error.exception))

    def test_replay_rejects_illegal_turns_or_false_results(self) -> None:
        match = self.draw()
        early = deepcopy(match)
        early["moves"] = early["moves"][:-1]
        early["result"] = None
        extra = deepcopy(match)
        extra["moves"].append({"color": 1, "point": [0, 0]})
        wrong_color = deepcopy(match)
        wrong_color["moves"][0]["color"] = -1
        wrong_result = deepcopy(match)
        wrong_result["result"]["competition_winner"] = 1
        for malformed in (early, extra, wrong_color, wrong_result):
            with (
                self.subTest(moves=len(malformed["moves"])),
                self.assertRaises(ValueError),
            ):
                arena.replay(malformed)

    def test_replay_confirms_exact_five_with_recorded_edges(self) -> None:
        line = [[0, column] for column in range(5)]
        moves = []
        for index in range(4):
            moves.extend(
                [{"color": 1, "point": line[index]}, {"color": -1, "point": [1, index]}]
            )
        moves.append({"color": 1, "point": line[-1]})
        match = {
            "size": [2, 5],
            "horizontal_edges": [[True] * 4] * 2,
            "vertical_edges": [[False] * 5],
            "moves": moves,
            "result": {
                "board_winner": 1,
                "competition_winner": 1,
                "winning_line": line,
            },
        }
        self.assertEqual(arena.replay(match), match["result"])
        match["horizontal_edges"][0][2] = False
        with self.assertRaises(ValueError):
            arena.replay(match)

    def test_play_and_replay_commands_preserve_the_first_record(self) -> None:
        path = self.folder / "game.json"
        with (
            patch.object(sys, "argv", ["arena", "play", str(path)]),
            patch.object(arena, "record", return_value=self.draw()) as record,
            redirect_stdout(io.StringIO()),
        ):
            arena.main()
            record.assert_called_once_with(
                Path(arena.game.__file__), Path(arena.game.__file__), 5002, 0.20
            )
            with self.assertRaises(FileExistsError):
                arena.main()
            record.assert_called_once()
        with (
            patch.object(sys, "argv", ["arena", "replay", str(path)]),
            redirect_stdout(io.StringIO()) as output,
        ):
            arena.main()
        self.assertEqual(
            json.loads(output.getvalue()), json.loads(path.read_text())["result"]
        )

    def test_replaying_a_bundle_checks_every_game(self) -> None:
        path = self.folder / "bundle.json"
        games = [self.draw(), self.draw()]
        self.enterContext(patch.object(sys, "argv", ["arena", "replay", str(path)]))
        path.write_text(json.dumps({"games": games}))
        with redirect_stdout(io.StringIO()) as output:
            arena.main()
        self.assertEqual(json.loads(output.getvalue()), {"replayed": 2})
        games[1]["moves"].pop()
        path.write_text(json.dumps({"games": games}))
        with self.assertRaises(ValueError):
            arena.main()

    def test_v6_can_play_and_replay_without_search_observations(self) -> None:
        path = self.folder / "v6.json"
        args = ["arena", "play", str(path)]
        with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()):
            arena.main()
        record = json.loads(path.read_text())
        self.assertEqual(record["black"]["source"], "gomoku.py")
        self.assertEqual(record["white"], record["black"])
        self.assertNotIn("seconds_per_move", record)
        self.assertEqual(len(record["moves"]), 6)
        self.assertTrue(all("simulations" not in move for move in record["moves"]))
        self.assertEqual(arena.replay(record)["competition_winner"], -1)

    def test_only_uct_moves_in_a_mixed_game_carry_search_statistics(self) -> None:
        v6 = Path(arena.game.__file__)
        for black, white in ((arena.UCT, v6), (v6, arena.UCT)):
            with self.subTest(black=black.name):
                match = arena.record(black, white, 5002, 0.005)
                self.assertNotIn("seconds_per_move", match)
                for color, name in ((1, "black"), (-1, "white")):
                    observed = match[name]["source"] == "uct.py"
                    self.assertEqual("seconds_per_move" in match[name], observed)
                    if observed:
                        self.assertEqual(match[name]["strategy"], "UCT + root tactics")
                    moves = [m for m in match["moves"] if m["color"] == color]
                    for move in moves:
                        self.assertEqual("children" in move, observed)
                        if observed:
                            self.assertIn(
                                move["point"], [c[:2] for c in move["children"]]
                            )
                self.assertEqual(arena.replay(match), match["result"])

    def test_cli_requires_an_action(self) -> None:
        with (
            patch.object(sys, "argv", ["arena"]),
            patch.object(sys, "stderr", io.StringIO()),
            self.assertRaises(SystemExit),
        ):
            arena.main()

    def test_budget_is_positive_and_within_the_course_limit(self) -> None:
        for budget in (float("nan"), float("inf"), -1.0, 0.0, 5.5):
            with (
                self.subTest(budget=budget),
                patch.object(arena, "initial_state") as setup,
            ):
                with self.assertRaises(ValueError):
                    arena.record(self.uct, self.uct, 5002, budget)
                setup.assert_not_called()
        for budget in (0.1, 5.0):
            record = self.draw(budget)
            self.assertEqual(record["seconds_per_move"], budget)

    def test_play_publishes_only_a_complete_verified_match(self) -> None:
        path = self.folder / "game.json"
        self.enterContext(patch.object(sys, "argv", ["arena", "play", str(path)]))
        with (
            patch.object(arena, "record", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            arena.main()
        self.assertFalse(path.exists())
        invalid = self.draw()
        invalid["moves"].pop()
        with (
            patch.object(arena, "record", return_value=invalid),
            self.assertRaises(ValueError),
        ):
            arena.main()
        self.assertFalse(path.exists())

    def test_simultaneous_creation_preserves_the_first_writer(self) -> None:
        path = self.folder / "game.json"
        match = self.draw()

        def competitor(*args: object) -> dict:
            path.write_text("first")
            return match

        with (
            patch.object(sys, "argv", ["arena", "play", str(path)]),
            patch.object(arena, "record", side_effect=competitor),
            self.assertRaises(FileExistsError),
        ):
            arena.main()
        self.assertEqual(path.read_text(), "first")
