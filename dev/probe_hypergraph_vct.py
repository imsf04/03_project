from pathlib import Path

from dev.hypergraph_threat import WindowGraph
from dev.hypergraph_vct import VCTProver
from dev.probe_hypergraph import load_position, to_bitboards

CANDIDATES = ((11, 8), (12, 4), (12, 6), (13, 4), (12, 2))


def main() -> None:
    path = Path(
        "candidates/results/2026-12-03/formal6/games/"
        "yPeng-black-vs-kWang-white-s2026.json"
    )
    board, edge_h, edge_v, _moves = load_position(path, 12)
    graph = WindowGraph(board.shape[0], board.shape[1], edge_h, edge_v)
    me, opp = to_bitboards(board, 1)
    prover = VCTProver(graph, max_nodes=20_000, max_depth=8, time_limit=0.5)
    for row, col in CANDIDATES:
        proof = prover.prove(me, opp, row * board.shape[1] + col)
        print(
            f"({row},{col}): forced={proof.forced} "
            f"nodes={proof.nodes} reason={proof.reason} line={proof.line}"
        )


if __name__ == "__main__":
    main()
