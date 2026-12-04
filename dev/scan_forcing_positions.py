"""Scan every recorded game for root positions with a four or live-three entry.

This is a diagnostic only: it reconstructs each recorded position, calls V6's
threat analyzer from the side to move, and reports positions where the mover
has at least one move that creates a four or a three. It does not modify the
course player.
"""

from __future__ import annotations

import glob
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from dev import threat_probe
from dev.threat_probe import best_move


@dataclass
class Position:
    game: str
    move_index: int
    color: int
    moves_played: int
    fours: int
    threes: int
    doubles: int
    crosses: int


def load_games(root: str = "candidates/results") -> list[Path]:
    return sorted(Path(p) for p in glob.glob(f"{root}/**/games/*.json", recursive=True))


def iter_positions(
    path: Path,
) -> Iterator[tuple[Path, int, int, np.ndarray, np.ndarray, np.ndarray]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    nr, nc = data["size"]
    edge_h = np.asarray(data["horizontal_edges"], dtype=bool)
    edge_v = np.asarray(data["vertical_edges"], dtype=bool)
    board = np.zeros((nr, nc), dtype=np.int8)
    # Build this game's geometry once; ENV_ONLY returns without searching.
    init_board = board.copy()
    init_board[0, 0] = 1
    init_board[0, 1] = -1
    threat_probe.best_move((init_board, edge_h, edge_v), 1)

    for index, move in enumerate(data["moves"]):
        color = int(move["color"])
        r, c = move["point"]
        if board[r, c] != 0:
            raise RuntimeError(f"{path}: move {index} lands on an occupied point")
        yield path, index, color, board.copy(), edge_h, edge_v
        board[r, c] = color


def analyze_position(color: int, board: np.ndarray) -> tuple[int, int, int, int]:
    bb_me = 0
    bb_opp = 0
    nr, nc = board.shape
    for r in range(nr):
        for c in range(nc):
            value = int(board[r, c])
            if value == color:
                bb_me |= 1 << (r * nc + c)
            elif value == -color:
                bb_opp |= 1 << (r * nc + c)
    wins, fours, doubles, threes, crosses = best_move.analyze(bb_me, bb_opp)[:5]
    return (
        int(fours).bit_count(),
        int(threes).bit_count(),
        int(doubles).bit_count(),
        int(crosses).bit_count(),
    )


def main() -> None:
    games = load_games()
    threat_probe.ENV_ONLY = True
    positions = 0
    with_fours = 0
    with_threes = 0
    with_both = 0
    by_color = {1: 0, -1: 0}
    rows: list[Position] = []

    for path in games:
        for _, index, color, board, _edge_h, _edge_v in iter_positions(path):
            positions += 1
            fours, threes, doubles, crosses = analyze_position(color, board)
            if fours == 0 and threes == 0 and doubles == 0 and crosses == 0:
                continue
            rows.append(
                Position(
                    game=str(path),
                    move_index=index,
                    color=color,
                    moves_played=index,
                    fours=fours,
                    threes=threes,
                    doubles=doubles,
                    crosses=crosses,
                )
            )
            if fours:
                with_fours += 1
                by_color[color] += 1
            if threes:
                with_threes += 1
            if fours and threes:
                with_both += 1

    print(f"games={len(games)} positions={positions} entries={len(rows)}")
    print(
        f"fours={with_fours} threes={with_threes} both={with_both} by_color={by_color}"
    )
    rows.sort(
        key=lambda row: (row.fours + row.threes, row.fours, row.threes), reverse=True
    )
    print("top positions by fours+threes:")
    for row in rows[:30]:
        name = Path(row.game).name
        print(
            f"{name} idx={row.move_index:03d} color={row.color:+d} "
            f"moves={row.moves_played:03d} fours={row.fours} threes={row.threes} "
            f"doubles={row.doubles} crosses={row.crosses}"
        )

    out = {
        "games": len(games),
        "positions": positions,
        "entries": len(rows),
        "with_fours": with_fours,
        "with_threes": with_threes,
        "with_both": with_both,
        "by_color": by_color,
        "rows": [row.__dict__ for row in rows],
    }
    Path("dev/forcing_scan.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("wrote dev/forcing_scan.json")


if __name__ == "__main__":
    main()
