"""Probe the threat hypergraph on the b13 position and known VCF roots."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from dev.hypergraph_threat import WindowGraph


def load_position(
    path: Path, upto: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[dict]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    nr, nc = data["size"]
    edge_h = np.asarray(data["horizontal_edges"], dtype=bool)
    edge_v = np.asarray(data["vertical_edges"], dtype=bool)
    board = np.zeros((nr, nc), dtype=np.int8)
    for move in data["moves"][:upto]:
        r, c = move["point"]
        board[r, c] = move["color"]
    return board, edge_h, edge_v, data["moves"]


def to_bitboards(board: np.ndarray, color: int) -> tuple[int, int]:
    nr, nc = board.shape
    me = 0
    opp = 0
    for r in range(nr):
        for c in range(nc):
            value = int(board[r, c])
            if value == color:
                me |= 1 << (r * nc + c)
            elif value == -color:
                opp |= 1 << (r * nc + c)
    return me, opp


def show(label: str, graph: WindowGraph, me: int, opp: int) -> None:
    analysis = graph.analyze(me, opp)
    print(f"{label}: {graph.describe(analysis)}")
    if analysis.four_points:
        print(
            "  four-point hit sets:", [bin(x) for x in graph.four_points_sets(me, opp)]
        )


def main() -> None:
    path = Path(
        "candidates/results/2026-12-03/formal6/games/yPeng-black-vs-kWang-white-s2026.json"
    )
    board, edge_h, edge_v, _moves = load_position(path, 12)
    graph = WindowGraph(*board.shape, edge_h, edge_v)
    me, opp = to_bitboards(board, 1)
    print(f"windows={len(graph.windows)}")
    show("b13", graph, me, opp)
    for r, c in ((11, 8), (12, 6), (13, 4), (12, 4), (12, 2)):
        index = r * board.shape[1] + c
        show(f"after {(r, c)}", graph, me | (1 << index), opp)

    proofs = json.loads(Path("dev/forcing_proofs.json").read_text(encoding="utf-8"))
    print(f"known proofs={len(proofs)}")
    for item in proofs[:3]:
        game = Path(item["game"])
        board, edge_h, edge_v, _ = load_position(game, item["index"])
        graph = WindowGraph(*board.shape, edge_h, edge_v)
        color = int(
            json.loads(game.read_text(encoding="utf-8"))["moves"][item["index"]][
                "color"
            ]
        )
        me, opp = to_bitboards(board, color)
        print(
            item["game"],
            item["index"],
            "vcf=",
            graph.prove_vcf(me, opp, depth=10, nodes=5000),
        )


if __name__ == "__main__":
    main()
