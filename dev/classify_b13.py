"""Candidate-level forced-threat classifier for the b13 position.

The labels are deliberately conservative:

* ``WIN``: the candidate itself makes five.
* ``FORCED_WIN_IN_2``: after the candidate there are at least two immediate
  winning points and the opponent has no immediate win.  The opponent can
  occupy only one point, so we win next move.
* ``FORCING_FOUR``: after the candidate there is exactly one immediate
  winning point; the opponent must block, but this is not yet a proof.
* ``*_NOT_FORCED``: a one-ply threat inventory only.  ``doubles`` means the
  next move would create two fours; the opponent can occupy that point now.
"""

from __future__ import annotations

import numpy as np

from dev import threat_probe
from dev.run_threat_diag import WANTED, load_position


def candidate_win(
    board: np.ndarray,
    row: int,
    col: int,
    edge_h: np.ndarray,
    edge_v: np.ndarray,
) -> bool:
    after = board.copy()
    after[row, col] = 1
    finished, line = threat_probe.check_result((after, edge_h, edge_v))
    return bool(finished and line is not None and int(line[0][0]) >= 0)


def classify(row: dict, winner: bool) -> str:
    if winner:
        return "WIN"
    wins = len(row["wins"])
    opp_wins = len(row["opp_wins"])
    doubles = len(row["doubles"])
    fours = len(row["fours"])
    if opp_wins:
        return "OPPONENT_WIN_NOW"
    if wins >= 2:
        return "FORCED_WIN_IN_2"
    if wins == 1:
        return "FORCING_FOUR"
    if doubles:
        return "DOUBLE_FOUR_SETUP_NOT_FORCED"
    if fours >= 2:
        return "TWO_FOUR_SETUP_NOT_FORCED"
    if fours == 1:
        return "ONE_FOUR_SETUP_NOT_FORCED"
    if row["threes"] or row["crosses"]:
        return "QUIET_SHAPE_NOT_PROOF"
    return "QUIET"


def main() -> None:
    board, edge_h, edge_v = load_position()
    threat_probe.THREAT_DIAG = True
    threat_probe.best_move((board, edge_h, edge_v), 1)
    rows: list[dict] = threat_probe.best_move.threat_rows

    for row in rows:
        row["label"] = classify(
            row,
            candidate_win(board, row["r"], row["c"], edge_h, edge_v),
        )

    print(f"b13 after 12 plies: {len(rows)} candidates")
    print("candidate | label | wins | doubles | fours | threes | opp_wins | opp_fours")
    for row in rows:
        point = (row["r"], row["c"])
        if point not in WANTED:
            continue
        print(
            f"{point} | {row['label']} | {len(row['wins'])} | "
            f"{len(row['doubles'])} | {len(row['fours'])} | "
            f"{len(row['threes'])} | {len(row['opp_wins'])} | "
            f"{len(row['opp_fours'])}"
        )

    forced = [row for row in rows if row["label"] in {"WIN", "FORCED_WIN_IN_2"}]
    print(f"\nforced candidates: {len(forced)}")
    for row in forced:
        print(f"  ({row['r']},{row['c']}) {row['label']} wins={row['wins']}")

    print("\nall non-quiet labels:")
    for row in rows:
        if row["label"] != "QUIET":
            print(f"  ({row['r']:2d},{row['c']:2d}) {row['label']}")


if __name__ == "__main__":
    main()
