import unittest

import numpy as np

from gomoku import check_result

type State = tuple[np.ndarray, np.ndarray, np.ndarray]
type Points = set[tuple[int, int]]


def empty_state(rows: int, cols: int) -> State:
    return (
        np.zeros((rows, cols), dtype=int),
        np.ones((rows, cols - 1), dtype=bool),
        np.ones((rows - 1, cols), dtype=bool),
    )


class ResultTests(unittest.TestCase):
    def assert_result(
        self, state: State, finished: bool, winning: Points | None = None
    ) -> None:
        gameover, line = check_result(state)
        self.assertEqual(gameover, finished)
        self.assertIsInstance(line, np.ndarray)
        self.assertEqual(line.shape, (5, 2))
        if winning is None:
            np.testing.assert_array_equal(line, np.full((5, 2), -1))
        else:
            self.assertEqual(set(map(tuple, line)), winning)
            stones = state[0][line[:, 0], line[:, 1]]
            np.testing.assert_array_equal(stones, np.full(5, stones[0]))

    def test_assignment_figure_six(self) -> None:
        board = np.array(
            [
                [1, 1, 1, 1, -1],
                [1, 1, 0, -1, 0],
                [1, 0, 1, 0, 0],
                [1, 0, 0, -1, -1],
                [-1, -1, -1, -1, -1],
            ]
        )
        horizontal = np.array(
            [[1, 1, 0, 0], [0, 1, 1, 1], [1, 0, 1, 1], [1, 1, 1, 1], [1, 1, 1, 1]],
            dtype=bool,
        )
        vertical = np.array(
            [[1, 0, 1, 1, 1], [1, 0, 1, 1, 0], [1, 0, 0, 0, 1], [0, 1, 1, 0, 0]],
            dtype=bool,
        )
        state = board, horizontal, vertical
        for array in state:
            array.flags.writeable = False
        self.assert_result(state, True, {(4, col) for col in range(5)})

    def test_all_directions_on_rectangles(self) -> None:
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            for color in (1, -1):
                with self.subTest(direction=(dr, dc), color=color):
                    state = empty_state(9, 13)
                    board, horizontal, vertical = state
                    horizontal.fill(dr == 0)
                    vertical.fill(dc == 0)
                    points = [(2 + i * dr, 6 + i * dc) for i in range(6)]
                    for row, col in points[:4]:
                        board[row, col] = color
                    self.assert_result(state, False)
                    board[points[4]] = color
                    self.assert_result(state, True, set(points[:5]))
                    board[points[5]] = color
                    self.assert_result(state, False)

    def test_orthogonal_runs_end_at_each_missing_edge(self) -> None:
        for upright in (False, True):
            for cut in range(5):
                with self.subTest(vertical=upright, cut=cut):
                    board, horizontal, vertical = empty_state(3, 8)
                    board[1, 1:7] = -1
                    horizontal[1, 1 + cut] = False
                    state = (board, horizontal, vertical)
                    if upright:
                        state = board.T, vertical.T, horizontal.T
                    expected = None
                    if cut in (0, 4):
                        start = 2 if cut == 0 else 1
                        expected = {
                            (pos, 1) if upright else (1, pos)
                            for pos in range(start, start + 5)
                        }
                    self.assert_result(state, expected is not None, expected)

    def test_mixed_stones_separate_segments(self) -> None:
        state = empty_state(3, 11)
        state[0][1] = [1, -1, -1, -1, -1, -1, 1, -1, -1, -1, -1]
        self.assert_result(state, True, {(1, col) for col in range(1, 6)})
        state[0][1, 3] = 0
        self.assert_result(state, False)

    def test_overline_and_exact_five_on_same_move(self) -> None:
        state = empty_state(7, 8)
        state[0][3, 1:7] = 1
        state[0][1:6, 4] = 1
        self.assert_result(state, True, {(row, 4) for row in range(1, 6)})

    def test_empty_ongoing_full_draw_and_last_move_win(self) -> None:
        state = empty_state(2, 5)
        self.assert_result(state, False)
        state[0][:] = [[1, -1, 1, -1, 1], [-1, 1, -1, 1, -1]]
        self.assert_result(state, True)
        state[0][1] = [-1, -1, 0, -1, -1]
        self.assert_result(state, False)
        state[0][1, 2] = -1
        self.assert_result(state, True, {(1, col) for col in range(5)})
