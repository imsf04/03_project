import os
import unittest
from collections.abc import Iterable, Iterator, Sequence
from unittest.mock import patch

import numpy as np
import pygame as pg

import gomoku as game

Point = tuple[int, int]


def pixel(row: int, col: int) -> Point:
    return round(game.PAD_x + col * game.SEP_x), round(game.PAD_y + row * game.SEP_y)


def click(row: int, col: int) -> pg.event.Event:
    return pg.event.Event(pg.MOUSEBUTTONDOWN, pos=pixel(row, col), button=1)


class WindowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(
            patch.dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        )
        self.addCleanup(pg.quit)

    def play(
        self, human: int, events: Sequence[pg.event.Event], computer: Iterable[Point]
    ) -> tuple[np.ndarray, pg.Surface]:
        pg.display.init()
        pg.display.set_mode((game.WINDOW_WIDTH, game.WINDOW_HEIGHT))
        pg.event.clear()
        inputs = iter([*events, pg.event.Event(pg.QUIT)])
        wait = pg.event.wait
        received = []

        def wait_for_input() -> pg.event.Event:
            if not pg.event.peek((pg.MOUSEBUTTONDOWN, pg.QUIT)):
                pg.event.post(next(inputs))
            event = wait()
            received.append(event.type)
            return event

        frame = []
        quit_window = pg.quit
        scripted_moves = iter(computer)

        def computer_move(state: tuple[np.ndarray, ...], color: int) -> Point:
            board, _, _ = state
            self.assertEqual(color, -human)
            self.assertEqual(
                np.count_nonzero(board == 1) - np.count_nonzero(board == -1),
                int(color == -1),
            )
            return next(scripted_moves)

        def save_window() -> None:
            if human in (-1, 1):
                self.assertEqual(received[-1], pg.QUIT, "window closed before QUIT")
            frame.append(pg.display.get_surface().copy())
            quit_window()

        with (
            patch.object(game, "best_move", side_effect=computer_move),
            patch.object(pg.event, "wait", side_effect=wait_for_input),
            patch.object(pg, "quit", side_effect=save_window),
        ):
            board, _, _ = game.main(human)
        self.assertFalse(pg.display.get_init())
        return board, frame[0]

    def test_black_moves_first_and_only_latest_stone_keeps_highlight(self) -> None:
        board, frame = self.play(1, [click(2, 3)], [(4, 5)])
        self.assertEqual(int(board[2, 3]), 1)
        self.assertEqual(int(board[4, 5]), -1)
        self.assertEqual(np.count_nonzero(board), 2)
        for cell, color, border in (
            ((2, 3), game.COLOR_STONE[1], game.COLOR_BORDER[1]),
            ((4, 5), game.COLOR_STONE[-1], game.COLOR_HIGHLIGHT),
        ):
            x, y = pixel(*cell)
            self.assertEqual(frame.get_at((x, y))[:3], tuple(color))
            self.assertEqual(
                frame.get_at((x + int(game.STONE_RADIUS) - 2, y))[:3], tuple(border)
            )

    def test_only_empty_grid_points_start_a_turn(self) -> None:
        board, _ = self.play(
            1,
            [
                click(-1, 0),
                click(0, -1),
                click(game.NUM_OF_ROWS, 0),
                click(0, game.NUM_OF_COLS),
                click(2, 3),
                click(2, 3),
                click(4, 5),
            ],
            [(4, 5)],
        )
        self.assertEqual(int(board[2, 3]), 1)
        self.assertEqual(int(board[4, 5]), -1)
        self.assertEqual(np.count_nonzero(board), 2)

    def test_invalid_color_closes_without_a_move(self) -> None:
        board, _ = self.play(0, [click(0, 0)], [])
        self.assertFalse(board.any())

    def test_edge_sizes_and_connectivity_thresholds(self) -> None:
        horizontal = np.array([[0.8, 0.85, 0.9], [0.1, 0.3, 0.5], [0.5, 0.9, 0.85]])
        vertical = np.array([[0.5, 0.7, 0.9, 0.3], [0.7, 0.5, 0.8, 0.2]])

        def random_grid(shape: tuple[int, int]) -> np.ndarray:
            self.assertIn(shape, (horizontal.shape, vertical.shape))
            return {horizontal.shape: horizontal, vertical.shape: vertical}[shape]

        with (
            patch.object(game, "NUM_OF_ROWS", 3),
            patch.object(game, "NUM_OF_COLS", 4),
            patch.object(game, "CONNECTIVITY_HORIZONTAL", 0.85),
            patch.object(game, "CONNECTIVITY_VERTICAL", 0.7),
            patch.object(np.random, "random", side_effect=random_grid),
        ):
            board, edges_h, edges_v = game.main(0)
        np.testing.assert_array_equal(board, np.zeros((3, 4), dtype=int))
        np.testing.assert_array_equal(edges_h, horizontal < 0.85)
        np.testing.assert_array_equal(edges_v, vertical < 0.7)

    def test_closing_ignores_later_events(self) -> None:
        board, _ = self.play(1, [pg.event.Event(pg.QUIT), click(1, 2)], [])
        self.assertFalse(board.any())

    def test_click_during_computer_turn_is_discarded_and_quit_is_kept(self) -> None:
        def computer() -> Iterator[Point]:
            pg.event.post(click(2, 2))
            pg.event.post(pg.event.Event(pg.QUIT))
            yield 0, 0
            yield 0, 1

        board, _ = self.play(-1, [click(3, 3)], computer())
        self.assertEqual(board[0, 0], 1)
        self.assertEqual(np.count_nonzero(board), 1)

    def test_winning_line_is_highlighted_and_further_clicks_are_locked(self) -> None:
        line = [(index, index + 1) for index in range(5)]
        reply = [(10, index * 2) for index in range(5)]
        for human in (1, -1):
            with (
                self.subTest(human=human),
                patch.object(game, "print_result", wraps=game.print_result) as announce,
            ):
                board, frame = self.play(
                    human,
                    [*(click(*point) for point in line), click(8, 1)],
                    reply[: 4 if human == 1 else 5],
                )
                self.assertEqual(announce.call_count, 1)
                self.assertEqual(announce.call_args.args[1], human)
                self.assertEqual(np.count_nonzero(board), 9 if human == 1 else 10)
                self.assertEqual(board[8, 1], 0)
                for point in line:
                    self.assertEqual(board[point], human)
                    x, y = pixel(*point)
                    self.assertEqual(
                        frame.get_at((x + int(game.STONE_RADIUS) - 2, y))[:3],
                        tuple(game.COLOR_HIGHLIGHT),
                    )

    def test_full_board_draw_shows_a_draw_and_keeps_the_window_locked(self) -> None:
        with (
            patch.object(game, "NUM_OF_ROWS", 2),
            patch.object(game, "NUM_OF_COLS", 2),
            patch.object(game, "print_result", wraps=game.print_result) as announce,
        ):
            board, _ = self.play(
                1, [click(0, 0), click(1, 0), click(0, 1)], [(0, 1), (1, 1)]
            )
        np.testing.assert_array_equal(board, [[1, -1], [1, -1]])
        self.assertEqual(announce.call_count, 1)
        self.assertEqual(announce.call_args.args[1], 0)
