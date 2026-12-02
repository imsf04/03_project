import unittest
from collections.abc import Iterable
from itertools import count
from unittest.mock import patch

import numpy as np

from archive.players import uct as game

type Point = tuple[int, int]
type State = tuple[np.ndarray, np.ndarray, np.ndarray]
type RootStats = dict[Point, tuple[int, float]]


def replay_payoff(state: State, side: int, moves: Iterable[Point]) -> int:
    """Score a played line with the course referee and white's tournament draw."""
    board, horizontal, vertical = state
    board = board.copy()
    turn = side
    for move in moves:
        board[move] = turn
        ended, line = game.check_result((board, horizontal, vertical))
        if ended:
            if line[0, 0] == -1:
                return int(side == -1)
            return int(turn == side)
        turn = -turn
    raise AssertionError("fixture did not play to a terminal position")


class SearchTests(unittest.TestCase):
    def search(
        self, state: State, side: int, iterations: int
    ) -> tuple[Point, RootStats]:
        # Integer clock ticks exercise the real deadline including exact equality.
        observations = []
        with (
            patch.object(game.best_move, "tactics", False, create=True),
            patch.object(game.best_move, "observe", observations.append, create=True),
            patch.object(game.best_move, "budget", iterations, create=True),
            patch.object(game.time, "perf_counter", side_effect=count()),
            patch.object(game.np.random, "shuffle", lambda moves: None),
        ):
            played = game.best_move(state, side)
        [(kind, roots)] = observations
        self.assertEqual(kind, "uct")
        self.assertEqual(sum(visits for visits, _ in roots.values()), iterations)
        return played, roots

    def test_two_empty_points_have_referee_payoffs_and_ucb_visits(self) -> None:
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            board = 2 * (np.indices((7, 9))[0] % 2) - 1
            horizontal = np.zeros((7, 8), bool)
            vertical = np.zeros((6, 9), bool)
            state = board, horizontal, vertical
            start_col = 6 if dc < 0 else 1
            line = [(1 + i * dr, start_col + i * dc) for i in range(5)]
            for point in line[:-1]:
                board[point] = 1
                if dr == 0:
                    horizontal[point] = True
                if dc == 0:
                    vertical[point] = True
            target, spare = line[-1], (6, 8)
            board[target] = board[spare] = 0
            self.assertFalse(game.check_result(state)[0])

            for side in (1, -1):
                with self.subTest(direction=(dr, dc), side=side):
                    played, roots = self.search(state, side, 32)
                    for move, reply in ((target, spare), (spare, target)):
                        payoff = replay_payoff(state, side, (move, reply))
                        # Two deterministic UCB1 arms (payoffs 1 and 0) get
                        # 28 and 4 visits respectively by the 32nd iteration.
                        self.assertEqual(roots[move], (28 if payoff else 4, payoff))
                    self.assertEqual(played, target)

    def test_opponents_learn_to_refute_a_winning_random_rollout(self) -> None:
        board = np.array([[0, -1, 1, -1, 1, -1], [1, 1, 1, 1, 0, 0]])
        state = board, np.array([[0] * 5, [1, 1, 1, 1, 0]]), np.zeros((1, 6), bool)
        # With shuffling disabled the last point expands. Its rollout tries
        # the remaining points in row order, first for White, then for Black.
        moves = ((1, 5), (0, 0), (1, 4))
        expected = replay_payoff(state, 1, moves)
        self.assertEqual(expected, 1)
        played, roots = self.search(state, 1, 1)
        self.assertEqual(played, moves[0])
        self.assertEqual(roots, {played: (1, expected)})

        refutation = moves[0], moves[2], moves[1]
        self.assertEqual(replay_payoff(state, 1, refutation), 0)
        played, roots = self.search(state, 1, 64)
        self.assertEqual(played, moves[2])
        self.assertEqual(roots[played][1], 1.0)
        # The original rollout still counts, but White is now more likely
        # to have blocked Black's winning point when this root arm was tried.
        self.assertGreater(roots[moves[0]][1], 0)
        self.assertLess(roots[moves[0]][1], 0.5)

    def test_filling_a_gap_in_six_succeeds_only_with_a_cut(self) -> None:
        board = np.array([[0, 1, 1, 0, 1, 1, 1]])
        horizontal = np.ones((1, 6), bool)
        state = board, horizontal, np.empty((0, 7), bool)
        for cut in (False, True):
            with self.subTest(cut=cut):
                horizontal[0, -1] = not cut
                played, roots = self.search(state, 1, 1)
                self.assertEqual(played, (0, 3))
                payoff = replay_payoff(state, 1, (played, (0, 0)))
                self.assertEqual(payoff, int(cut))
                self.assertEqual(roots[played], (1, payoff))

    def test_diagonal_cannot_continue_across_the_right_edge(self) -> None:
        board = np.zeros((6, 4), int)
        for point in ((0, 2), (1, 3), (3, 0), (4, 1)):
            board[point] = 1
        for point in ((0, 0), (0, 1), (4, 3), (5, 3)):
            board[point] = -1
        state = board, np.zeros((6, 3), bool), np.zeros((5, 4), bool)
        played, roots = self.search(state, 1, 1)
        self.assertEqual(played, (5, 2))
        # At most four points fit on any diagonal, and every orthogonal
        # edge is cut. Every continuation must finish as a White draw.
        self.assertEqual(roots[played], (1, 0.0))
