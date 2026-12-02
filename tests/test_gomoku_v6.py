"""V6 turn-order and pairing regressions."""

import unittest

import numpy as np

import gomoku as game

Point = tuple[int, int]
State = tuple[np.ndarray, np.ndarray, np.ndarray]


def position(seed: int, black: list[Point], white: list[Point]) -> State:
    rng = np.random.RandomState(seed)
    board = np.zeros((17, 13), dtype=int)
    for point in black:
        board[point] = 1
    for point in white:
        board[point] = -1
    return board, rng.rand(17, 12) < 0.85, rng.rand(16, 13) < 0.70


class GomokuV6Tests(unittest.TestCase):
    def test_force_a_block_without_giving_white_two_finishes(self) -> None:
        state = position(
            5057,
            [(5, 0), (5, 1), (5, 2), (4, 3), (3, 3), (3, 2)],
            [(6, 4), (7, 4), (8, 4), (14, 1), (14, 7), (10, 11)],
        )
        self.assertEqual(game.best_move(state, 1), (5, 4))

    def test_white_retains_the_turn_after_black_blocks(self) -> None:
        state = position(
            118,
            [(2, 1), (2, 3), (2, 4), (1, 2), (3, 2), (4, 2), (5, 5), (4, 5), (4, 6)],
            [(0, 0), (1, 1), (3, 3), (3, 4), (5, 8), (6, 9), (5, 6), (6, 5)],
        )
        self.assertEqual(game.best_move(state, -1), (2, 2))
        state[0][2, 2], state[0][4, 4] = -1, 1
        self.assertEqual(game.best_move(state, -1), (4, 7))

    def test_white_follows_the_existing_pair_on_a_copied_board(self) -> None:
        # Each row has one window. Black's third stone is not an immediate threat.
        board = np.array(
            [[1, 1, 0, 0, 0, -1, -1], [1, 1, 0, 0, 0, -1, -1], [1, 1, 0, 0, 0, -1, 0]]
        )
        horizontal = np.zeros((3, 6), dtype=bool)
        horizontal[:, :4] = True
        vertical = np.zeros((2, 7), dtype=bool)
        for col in (2, 3):
            with self.subTest(col=col):
                state = board.copy(), horizontal, vertical
                first = game.best_move(state, -1)
                self.assertEqual(first, (0, 2))
                state[0][first] = -1
                state[0][2, col] = 1
                copied = tuple(a.copy() for a in state)
                # A fresh cover would play in row 1 instead of answering row 2.
                self.assertEqual(game.best_move(copied, -1), (2, 5 - col))
