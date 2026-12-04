"""Scan recorded forcing positions for forced moves V6 did not play."""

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


def forced_moves(
    me: int, opp: int, nc: int, total_deadline: float
) -> list[tuple[int, str, int | None]]:
    fours = best_move.analyze(me, opp)[1]
    out: list[tuple[int, str, int | None]] = []
    for move in bits(fours):
        if time.perf_counter() >= total_deadline:
            break
        after = me | (1 << move)
        wins = best_move.analyze(after, opp)[0]
        opp_wins = best_move.analyze(opp, after)[0]
        opp_fours = best_move.analyze(opp, after)[1]
        if opp_wins or opp_fours:
            continue
        if wins.bit_count() >= 2:
            out.append((move, "double-win", None))
            continue
        if wins.bit_count() != 1:
            continue
        block = (wins & -wins).bit_length() - 1
        proof = best_move.solve_vcf(
            after, opp | (1 << block), time.perf_counter() + 0.02
        )
        if proof is not None and proof >= 0:
            out.append((move, "vcf", proof))
    return out


def main() -> None:
    threat_probe.ENV_ONLY = True
    games = load_games()
    hits = 0
    misses: list[dict] = []
    tested_positions = 0
    tested_moves = 0
    start = time.perf_counter()

    for path in games:
        data = json.loads(path.read_text(encoding="utf-8"))
        moves = data["moves"]
        black_is_v6 = "yPeng" in data["black"]["source"]
        white_is_v6 = "yPeng" in data["white"]["source"]
        for _path, index, color, board, edge_h, edge_v in iter_positions(path):
            if index >= len(moves):
                break
            actual = tuple(moves[index]["point"])
            if not ((color == 1 and black_is_v6) or (color == -1 and white_is_v6)):
                continue
            if moves[index]["color"] != color:
                raise RuntimeError(f"{path}: color mismatch at {index}")
            trial = board.copy()
            trial[actual] = color
            finished, _line = threat_probe.check_result((trial, edge_h, edge_v))
            if finished:
                continue
            me, opp = bitboard(board, color)
            tested_positions += 1
            forced = forced_moves(me, opp, board.shape[1], time.perf_counter() + 0.12)
            if not forced:
                continue
            tested_moves += len(forced)
            forced_points = {
                divmod(move, board.shape[1]) for move, _kind, _proof in forced
            }
            if actual in forced_points:
                hits += 1
                continue
            kind = "vcf" if any(k == "vcf" for _m, k, _p in forced) else "double-win"
            misses.append(
                {
                    "game": str(path),
                    "index": index,
                    "moves_played": index,
                    "color": color,
                    "actual": actual,
                    "forced": sorted(forced_points),
                    "kind": kind,
                }
            )
            if len(misses) >= 20 or time.perf_counter() - start > 60:
                break
        if len(misses) >= 20 or time.perf_counter() - start > 60:
            break

    print(
        f"positions={tested_positions} forced_moves={tested_moves} hits={hits} misses={len(misses)} elapsed={time.perf_counter() - start:.2f}s"
    )
    for item in misses:
        print(
            f"{Path(item['game']).name} idx={item['index']:03d} color={item['color']:+d} "
            f"actual={item['actual']} forced={item['forced']} kind={item['kind']}"
        )
    Path("dev/missed_vcf.json").write_text(
        json.dumps(misses, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
