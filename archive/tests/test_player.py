import unittest
from itertools import count
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from archive.players import uct as game


class PlayerTests(unittest.TestCase):
    def setUp(self) -> None:
        random_state = np.random.get_state()
        self.addCleanup(np.random.set_state, random_state)
        np.random.seed(5002)
        # One simulated millisecond per clock reading, for repeatable UCT decisions.
        clock = count(1000)
        self.enterContext(
            patch.object(
                game, "time", SimpleNamespace(perf_counter=lambda: next(clock) / 1000)
            )
        )
        self.enterContext(patch.object(game.best_move, "budget", 0.032, create=True))

    def test_only_legal_move_on_an_unfamiliar_rectangle(self) -> None:
        board = np.array([[1, -1, 1], [-1, 1, 0]])
        state = board, np.zeros((2, 2), bool), np.ones((1, 3), bool)
        for array in state:
            array.flags.writeable = False
        for side in (1, -1):
            with self.subTest(side=side):
                self.assertEqual(tuple(game.best_move(state, side)), (1, 2))

    def test_search_prefers_the_only_black_win_to_a_white_draw(self) -> None:
        board = np.array([[1, 1, 1, 1, 0, -1, 0]])
        state = board, np.ones((1, 6), bool), np.empty((0, 7), bool)
        observations = []
        with (
            patch.object(game.best_move, "tactics", False, create=True),
            patch.object(game.best_move, "observe", observations.append, create=True),
        ):
            self.assertEqual(tuple(game.best_move(state, 1)), (0, 4))
        decision, roots = observations.pop()
        self.assertEqual(decision, "uct")
        wins, win_mean = roots[(0, 4)]
        draws, draw_mean = roots[(0, 6)]
        self.assertGreater(wins, draws)
        self.assertEqual(win_mean, 1)
        self.assertEqual(draw_mean, 0)

    def test_tactics_prioritize_wins_and_respect_edge_cuts(self) -> None:
        board = np.zeros((2, 7), int)
        horizontal = np.ones((2, 6), bool)
        state = board, horizontal, np.ones((1, 7), bool)
        board[0, :4] = 1
        board[1, 2:6] = -1
        horizontal[1, 1] = False
        observations = []
        with patch.object(game.best_move, "observe", observations.append, create=True):
            for side, point in ((1, (0, 4)), (-1, (1, 6))):
                self.assertEqual(game.best_move(state, side), point)
                self.assertEqual(observations.pop(), ("win", {}))
            horizontal[0, 1] = False
            self.assertEqual(game.best_move(state, 1), (1, 6))
            self.assertEqual(observations.pop(), ("block", {}))
            horizontal[1, 1] = True
            point = game.best_move(state, 1)
            self.assertEqual(board[point], 0)
            self.assertEqual(observations.pop()[0], "uct")
