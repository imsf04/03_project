"""Find candidate-level VCF proofs in recorded forcing positions."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from dev import threat_probe
from dev.scan_forcing_positions import iter_positions, load_games
from dev.threat_probe import best_move


def bits(mask: int) -> Iterator[int]:
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def bitboard(board: np.ndarray, color: int) -> tuple[int, int]:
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


def main() -> None:
    threat_probe.ENV_ONLY = True
    games = load_games()
    all_rows = json.loads(Path("dev/forcing_scan.json").read_text(encoding="utf-8"))[
        "rows"
    ]
    # Highest fours first; enough to find whether the machinery catches anything.
    all_rows.sort(key=lambda row: (row["fours"], row["doubles"]), reverse=True)
    wanted = {(row["game"], row["move_index"]): row for row in all_rows[:200]}
    found: list[dict] = []
    tested = 0
    start = time.perf_counter()

    for path in games:
        name = str(path)
        rows_here = {idx: row for (g, idx), row in wanted.items() if g == name}
        if not rows_here:
            continue
        for _path, index, color, board, _edge_h, _edge_v in iter_positions(path):
            if index not in rows_here:
                continue
            row = rows_here[index]
            me, opp = bitboard(board, color)
            fours = best_move.analyze(me, opp)[1]
            if not fours:
                continue
            for move in bits(fours):
                tested += 1
                after = me | (1 << move)
                wins = best_move.analyze(after, opp)[0]
                opp_wins = best_move.analyze(opp, after)[0]
                if opp_wins:
                    continue
                if wins.bit_count() >= 2:
                    found.append(
                        {
                            "game": name,
                            "index": index,
                            "move": divmod(move, board.shape[1]),
                            "kind": "double-win",
                            "fours": row["fours"],
                        }
                    )
                    break
                if wins.bit_count() != 1:
                    continue
                block = (wins & -wins).bit_length() - 1
                proof = best_move.solve_vcf(
                    after, opp | (1 << block), time.perf_counter() + 0.03
                )
                if proof is not None and proof >= 0:
                    found.append(
                        {
                            "game": name,
                            "index": index,
                            "move": divmod(move, board.shape[1]),
                            "kind": "vcf",
                            "proof": divmod(proof, board.shape[1]),
                            "fours": row["fours"],
                        }
                    )
                    break
            if len(found) >= 10 or time.perf_counter() - start > 60:
                break
        if len(found) >= 10 or time.perf_counter() - start > 60:
            break

    print(
        f"tested={tested} found={len(found)} elapsed={time.perf_counter() - start:.2f}s"
    )
    for item in found:
        print(item)
    Path("dev/forcing_proofs.json").write_text(
        json.dumps(found, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
