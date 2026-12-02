import os
import unittest
from unittest.mock import patch

import numpy as np
import pygame as pg

import gomoku as game


class RenderingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(patch.dict(os.environ, SDL_VIDEODRIVER="dummy"))
        self.enterContext(
            patch.multiple(
                game,
                NUM_OF_ROWS=3,
                NUM_OF_COLS=4,
                WINDOW_WIDTH=100,
                WINDOW_HEIGHT=90,
                PAD_x=11,
                PAD_y=13,
                SEP_x=23,
                SEP_y=29,
                STONE_RADIUS=8,
            )
        )
        pg.display.init()
        pg.font.init()
        self.addCleanup(pg.quit)

    def test_board_shows_intersections_and_only_present_edges(self) -> None:
        horizontal = np.array([[1, 0, 1], [0, 1, 1], [1, 1, 0]], dtype=bool)
        vertical = np.array([[0, 1, 0, 1], [1, 0, 1, 1]], dtype=bool)

        surface = game.draw_board((np.zeros((3, 4)), horizontal, vertical))
        self.assertEqual(surface.get_size(), (100, 90))
        self.assertEqual(pg.display.get_caption()[0], game.WINDOW_CAPTION)

        def pixel(x: int, y: int, edge: bool) -> None:
            color = game.COLOR_EDGE if edge else game.COLOR_BOARD
            self.assertEqual(surface.get_at((x, y))[:3], tuple(color), (x, y))

        for row, y in enumerate((13, 42, 71)):
            for col, x in enumerate((11, 34, 57, 80)):
                pixel(x + 2, y + 2, True)
                pixel(x + 5, y + 5, False)
                if col:
                    pixel(x - 12, y, horizontal[row, col - 1])
                    pixel(x - 12, y + 1, horizontal[row, col - 1])
                    pixel(x - 12, y + 2, False)
                if row:
                    pixel(x, y - 14, vertical[row - 1, col])
                    pixel(x + 1, y - 14, vertical[row - 1, col])
                    pixel(x + 2, y - 14, False)
        pixel(2, 13, False)
        pixel(11, 2, False)

    def test_each_stone_keeps_its_color_and_highlights_its_rim(self) -> None:
        surface = pg.display.set_mode((100, 90))
        surface.fill(game.COLOR_BOARD)
        for color, col, x in ((1, 1, 34), (-1, 2, 57)):
            for options, rim in (
                ({}, game.COLOR_BORDER[color]),
                ({"highlight": True}, game.COLOR_HIGHLIGHT),
            ):
                with self.subTest(color=color, options=options):
                    game.draw_stone(surface, 1, col, color, **options)
                    self.assertEqual(
                        surface.get_at((x, 42))[:3], tuple(game.COLOR_STONE[color])
                    )
                    self.assertEqual(surface.get_at((x + 7, 42))[:3], tuple(rim))
                    self.assertEqual(
                        surface.get_at((x + 8, 42))[:3], tuple(game.COLOR_BOARD)
                    )

    def test_result_shows_the_expected_label_color_and_position(self) -> None:
        surface = pg.display.set_mode((240, 70))
        font = pg.font.Font("freesansbold.ttf", 32)
        for winner, caption, color in (
            (0, "Draw!", game.COLOR_EDGE),
            (1, "Black wins!", game.COLOR_STONE[1]),
            (-1, "White wins!", game.COLOR_STONE[-1]),
        ):
            with self.subTest(caption=caption):
                surface.fill(game.COLOR_BOARD)
                expected = surface.copy()
                expected.blit(font.render(caption, True, color), (0, 0))
                game.print_result(surface, winner)
                np.testing.assert_array_equal(
                    pg.surfarray.array3d(surface), pg.surfarray.array3d(expected)
                )
