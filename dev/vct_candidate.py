"""Candidate-level VCF probe for the b13 root position.

The crucial rule: after a root candidate it is the **defender's** turn.
A candidate is a proven VCF win only if it leaves at least two immediate
winning points (the defender can occupy only one), or exactly one winning
point that the defender must block and the resulting attacker-to-move
position has a bounded VCF proof.  It is not enough to call VCF on the
position after the candidate: that would give the attacker two moves.

Run with ``uv run --locked python -m dev.vct_candidate``.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from dev import threat_probe

ROOT = Path(__file__).resolve().parents[1]
GAME = (
    ROOT
    / "candidates/results/2026-12-03/formal6/games/"
    "yPeng-black-vs-kWang-white-s2026.json"
)
PLY = 12
CANDIDATES = ((11, 8), (12, 4), (12, 6), (13, 4), (12, 2))
VCF_SECONDS = 0.8


def load_position() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    record = json.loads(GAME.read_text())
    board = np.zeros((threat_probe.NUM_OF_ROWS, threat_probe.NUM_OF_COLS), dtype=np.int8)
    for move in record["moves"][:PLY]:
        row, col = move["point"]
        board[row, col] = move["color"]
    edge_h = np.array(record["horizontal_edges"], dtype=bool)
    edge_v = np.array(record["vertical_edges"], dtype=bool)
    return board, edge_h, edge_v


def bits(board: np.ndarray) -> tuple[int, int]:
    black = int.from_bytes(np.packbits(board == 1, bitorder="little"), "little")
    white = int.from_bytes(np.packbits(board == -1, bitorder="little"), "little")
    return black, white


def points(mask: int, nc: int) -> list[tuple[int, int]]:
    return [divmod(i, nc) for i in range(nc * 17) if (mask >> i) & 1]


def main() -> None:
    board, edge_h, edge_v = load_position()
    threat_probe.THREAT_DIAG = False
    threat_probe.best_move((board, edge_h, edge_v), 1)
    threat_probe.THREAT_DIAG = True
    threat_probe.best_move((board, edge_h, edge_v), 1)
    rows = threat_probe.best_move.threat_rows
    by_point = {(row["r"], row["c"]): row for row in rows}
    black, white = bits(board)
    nc = board.shape[1]

    analyzed = getattr(threat_probe.best_move, "analyze", None)
    solver = getattr(threat_probe.best_move, "solve_vcf", None)
    if analyzed is None or solver is None:
        raise RuntimeError("best_move did not expose analyze/solve_vcf")

    print(f"b13 after {PLY} plies; candidate-level VCF budget {VCF_SECONDS:.2f}s")
    print("candidate | after wins | opp wins | vcf | move | seconds | label")
    for row, col in CANDIDATES:
        info = by_point.get((row, col))
        if info is None:
            continue
        bit = 1 << (row * nc + col)
        after_black = black | bit
        # The candidate itself may make five.
        trial = board.copy()
        trial[row, col] = 1
        finished, _ = threat_probe.check_result((trial, edge_h, edge_v))
        if finished:
            print(f"({row:2d},{col:2d}) | WIN | - | - | - | 0.000 | WIN")
            continue
        wins = analyzed(after_black, white)[0]
        opp_wins = analyzed(white, after_black)[0]
        label = "NO_IMMEDIATE_WIN"
        proof_label = "-"
        elapsed = 0.0
        if opp_wins:
            label = "OPPONENT_WIN_NOW"
        elif wins.bit_count() >= 2:
            label = "FORCED_WIN_IN_2"
        elif wins.bit_count() == 1:
            block = (wins & -wins).bit_length() - 1
            t0 = time.perf_counter()
            proof = solver(
                after_black,
                white | (1 << block),
                time.perf_counter() + VCF_SECONDS,
            )
            elapsed = time.perf_counter() - t0
            if proof is None:
                label = "VCF_CUTOFF"
            elif proof >= 0:
                label = "FORCED_VCF"
                proof_label = f"({proof // nc},{proof % nc})"
            else:
                label = "FORCING_FOUR_ONLY"
        print(
            f"({row:2d},{col:2d}) | {wins.bit_count():2d} | "
            f"{opp_wins.bit_count():2d} | {proof_label:7s} | "
            f"{elapsed:.3f} | {label}"
        )
        print(
            f"    after wins={points(wins, nc)} opp_wins={points(opp_wins, nc)}"
        )

    print("\nroot candidates from the earlier diagnostic:")
    for row, col in CANDIDATES:
        info = by_point.get((row, col))
        if info is not None:
            print(
                f"  ({row:2d},{col:2d}) root wins={len(info['wins'])} "
                f"fours={len(info['fours'])} doubles={len(info['doubles'])} "
                f"threes={len(info['threes'])} crosses={len(info['crosses'])}"
            )


if __name__ == "__main__":
    main()
