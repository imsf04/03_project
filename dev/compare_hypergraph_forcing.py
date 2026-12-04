"""Compare the hypergraph VCT prover with V6's forced-move scan.

The scan in ``dev/scan_missed_vcf.py`` found 11 positions with 27 forced
candidate moves.  This script replays those positions, records what V6 called
each move, and asks the bounded hypergraph prover whether it can prove the same
move.  It also runs a deliberately strict mode which refuses any proof when the
defender has an unhandled counter-four; strict mode is expected to prove less.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from dev import threat_probe
from dev.hypergraph_threat import WindowGraph
from dev.hypergraph_vct import Proof, VCTProver
from dev.scan_forcing_positions import iter_positions, load_games
from dev.scan_missed_vcf import bitboard, forced_moves

OUT = Path("dev/hypergraph_forcing_compare.json")
REPORT = Path("docs/hypergraph-forcing-compare.md")


@dataclass(frozen=True, slots=True)
class Row:
    game: str
    index: int
    color: int
    move: tuple[int, int]
    v6_kind: str
    hypergraph: str
    strict: str
    nodes: int
    strict_nodes: int


def _vct_outcome(proof: Proof) -> str:
    if proof.forced:
        return "proven"
    return proof.reason


def main() -> None:
    threat_probe.ENV_ONLY = True
    rows: list[Row] = []
    positions = 0
    forced_total = 0
    started_games = 0

    for path in load_games():
        data = json.loads(path.read_text(encoding="utf-8"))
        black_is_v6 = "yPeng" in data["black"]["source"]
        white_is_v6 = "yPeng" in data["white"]["source"]
        moves = data["moves"]
        started_games += 1
        for _path, index, color, board, edge_h, edge_v in iter_positions(path):
            if index >= len(moves):
                break
            if not ((color == 1 and black_is_v6) or (color == -1 and white_is_v6)):
                continue
            actual = tuple(moves[index]["point"])
            if moves[index]["color"] != color:
                raise RuntimeError(f"{path}: color mismatch at {index}")
            trial = board.copy()
            trial[actual] = color
            finished, _line = threat_probe.check_result((trial, edge_h, edge_v))
            if finished:
                continue
            me, opp = bitboard(board, color)
            forced = forced_moves(
                me, opp, board.shape[1], total_deadline=time.perf_counter() + 0.5
            )
            if not forced:
                continue
            positions += 1
            graph = WindowGraph(board.shape[0], board.shape[1], edge_h, edge_v)
            for move, kind, _proof in forced:
                forced_total += 1
                proof = VCTProver(graph, max_nodes=20_000, max_depth=8).prove(
                    me, opp, move
                )
                strict = VCTProver(
                    graph, max_nodes=20_000, max_depth=8, strict=True
                ).prove(me, opp, move)
                row, col = divmod(move, board.shape[1])
                rows.append(
                    Row(
                        game=str(path),
                        index=index,
                        color=color,
                        move=(row, col),
                        v6_kind=kind,
                        hypergraph=_vct_outcome(proof),
                        strict=_vct_outcome(strict),
                        nodes=proof.nodes,
                        strict_nodes=strict.nodes,
                    )
                )
            print(
                f"{path.name} idx={index:03d} forced={len(forced)} "
                f"positions={positions} moves={forced_total}",
                flush=True,
            )

    OUT.write_text(
        json.dumps([asdict(row) for row in rows], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    def counts(field: str) -> Counter[str]:
        return Counter(getattr(row, field) for row in rows)

    by_hyper = counts("hypergraph")
    by_strict = counts("strict")
    by_v6 = counts("v6_kind")
    mismatches = [
        row for row in rows if row.hypergraph == "proven" and row.strict != "proven"
    ]
    lines = [
        "# 超图 VCT 对拍：27 个 V6 强制候选",
        "",
        f"- 扫描游戏：{started_games}",
        f"- 有强制候选的局面：{positions}",
        f"- 强制候选：{forced_total}",
        f"- V6 分类：{dict(by_v6)}",
        f"- 超图 VCT：{dict(by_hyper)}",
        f"- strict 模式：{dict(by_strict)}",
        f"- 超图证明但 strict 不证明：{len(mismatches)}",
        "",
        "| 游戏 | 手 | 颜色 | 候选 | V6 | 超图 | strict | nodes |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        game = Path(row.game).name
        lines.append(
            f"| {game} | {row.index} | {row.color:+d} | {row.move} | "
            f"{row.v6_kind} | {row.hypergraph} | {row.strict} | {row.nodes} |"
        )
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT} and {REPORT}")


if __name__ == "__main__":
    main()
