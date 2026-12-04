"""Print V6 threat planes for every root move in a recorded position.

Run with ``uv run --locked python -m dev.run_threat_diag``.  This is a
diagnostic only: it pauses ``best_move`` before search and dumps the
``analyze`` planes after each candidate move.  It never edits gomoku.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from dev import threat_probe

ROOT = Path(__file__).resolve().parents[1]
GAME = (
    ROOT / "candidates/results/2026-12-03/formal6/games/"
    "yPeng-black-vs-kWang-white-s2026.json"
)
WANTED = {(11, 8), (12, 6), (13, 4), (12, 4), (12, 2)}
PLY = 12


def load_position() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    record = json.loads(GAME.read_text())
    board = np.zeros(
        (threat_probe.NUM_OF_ROWS, threat_probe.NUM_OF_COLS), dtype=np.int8
    )
    for move in record["moves"][:PLY]:
        row, col = move["point"]
        board[row, col] = move["color"]
    edge_h = np.array(record["horizontal_edges"], dtype=bool)
    edge_v = np.array(record["vertical_edges"], dtype=bool)
    return board, edge_h, edge_v


def fmt(points: list[tuple[int, int]]) -> str:
    return " ".join(f"({r},{c})" for r, c in points) or "-"


def main() -> None:
    board, edge_h, edge_v = load_position()
    threat_probe.THREAT_DIAG = True
    threat_probe.best_move((board, edge_h, edge_v), 1)
    rows: list[dict] = threat_probe.best_move.threat_rows

    print(f"position: {GAME.name} after {PLY} plies; {len(rows)} legal moves")
    print(
        "columns: wins=immediate winning points | fours=points creating a four | "
        "doubles=points creating two fours | threes=points creating a three | "
        "crosses=points creating a cross | owin/opfour/opdouble=opponent planes"
    )
    for row in rows:
        point = (row["r"], row["c"])
        if point not in WANTED:
            continue
        print(
            f"move {point}: wins={fmt(row['wins'])} fours={fmt(row['fours'])} "
            f"doubles={fmt(row['doubles'])} threes={fmt(row['threes'])} "
            f"crosses={fmt(row['crosses'])} | owin={fmt(row['opp_wins'])} "
            f"opfour={fmt(row['opp_fours'])} opdouble={fmt(row['opp_doubles'])}"
        )

    board_counts = sorted(
        rows,
        key=lambda row: (
            len(row["wins"]),
            len(row["doubles"]),
            len(row["fours"]),
            len(row["threes"]),
            len(row["crosses"]),
        ),
        reverse=True,
    )[:12]
    print("\ntop candidates by immediate wins / doubles / fours:")
    for row in board_counts:
        print(
            f"  ({row['r']:2d},{row['c']:2d}) wins={len(row['wins']):2d} "
            f"doubles={len(row['doubles']):2d} fours={len(row['fours']):2d} "
            f"threes={len(row['threes']):2d} crosses={len(row['crosses']):2d} "
            f"owin={len(row['opp_wins'])}"
        )

    print("\nrow counts (wins/doubles/fours/threes/crosses/opp_wins):")
    for point in sorted(WANTED):
        row = next((r for r in rows if (r["r"], r["c"]) == point), None)
        if row is not None:
            print(
                f"  {point}: {len(row['wins'])}/{len(row['doubles'])}/"
                f"{len(row['fours'])}/{len(row['threes'])}/"
                f"{len(row['crosses'])}/{len(row['opp_wins'])}"
            )


if __name__ == "__main__":
    main()
