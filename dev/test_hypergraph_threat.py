import json
import unittest
from pathlib import Path

import numpy as np

from dev.hypergraph_threat import WindowGraph, minimal_hitting_sets
from dev.hypergraph_vct import VCTProver
from dev.probe_hypergraph import load_position, to_bitboards


class WindowGraphTest(unittest.TestCase):
    def test_single_connected_row_has_one_window(self) -> None:
        graph = WindowGraph(
            nr=1,
            nc=5,
            edge_h=np.ones((1, 4), dtype=bool),
            edge_v=np.ones((0, 5), dtype=bool),
        )
        self.assertEqual(len(graph.windows), 1)
        self.assertEqual(graph.windows[0].cells, (0, 1, 2, 3, 4))

    def test_shared_completion_point_counts_once(self) -> None:
        # Two fours finish at the same point: one move blocks both.
        hitting = minimal_hitting_sets((0b00110, 0b00100))
        self.assertEqual(hitting, (0b00100,))

    def test_hitting_sets_are_inclusion_minimal(self) -> None:
        # Every returned set hits all masks, and no proper subset does.
        masks = (0b110, 0b101, 0b011)
        hitting = minimal_hitting_sets(masks, limit=100)
        self.assertEqual(set(hitting), {0b011, 0b101, 0b110})

    def test_b13_has_live_three_entries(self) -> None:
        path = (
            "candidates/results/2026-12-03/formal6/games/"
            "yPeng-black-vs-kWang-white-s2026.json"
        )
        board, edge_h, edge_v, _moves = load_position(Path(path), 12)
        graph = WindowGraph(board.shape[0], board.shape[1], edge_h, edge_v)
        me, opp = to_bitboards(board, 1)
        analysis = graph.analyze(me, opp)
        self.assertEqual(analysis.four_points, 0)
        self.assertTrue(analysis.three_moves & (1 << (12 * 13 + 4)))
        self.assertFalse(analysis.four_moves & (1 << (11 * 13 + 8)))

    def test_known_vcf_is_proven(self) -> None:
        case = json.loads(Path("dev/forcing_proofs.json").read_text(encoding="utf-8"))[
            0
        ]
        game = json.loads(Path(case["game"]).read_text(encoding="utf-8"))
        color = int(game["moves"][case["index"]]["color"])
        board, edge_h, edge_v, _moves = load_position(Path(case["game"]), case["index"])
        graph = WindowGraph(board.shape[0], board.shape[1], edge_h, edge_v)
        me, opp = to_bitboards(board, color)
        row, col = case["move"]
        proof = VCTProver(graph, max_nodes=20_000, max_depth=8, time_limit=0.5).prove(
            me, opp, row * board.shape[1] + col
        )
        self.assertTrue(proof.forced, proof.reason)


if __name__ == "__main__":
    unittest.main()
