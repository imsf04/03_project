"""Scan non-forced root candidates at the 11 comparison positions.

The 27-candidate comparison only checks moves V6 already marked as forced.  To
look for a forcing structure V6 missed, this probe takes each of the 11
positions, enumerates the hypergraph's four/three/double-four entry moves, skips
the moves V6 already called forced, and runs a short VCT proof on the rest.
A proof here is a *candidate*, not a verdict: the prover still ignores some
defender counter-play.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from dev import threat_probe
from dev.hypergraph_threat import WindowGraph, bits
from dev.hypergraph_vct import Proof, VCTProver
from dev.scan_forcing_positions import iter_positions
from dev.scan_missed_vcf import bitboard

COMPARE_JSON = Path("dev/hypergraph_forcing_compare.json")
OUT = Path("dev/hypergraph_extra_compare.json")
REPORT = Path("docs/hypergraph-extra-compare.md")


@dataclass(frozen=True, slots=True)
class Extra:
    game: str
    index: int
    color: int
    move: tuple[int, int]
    outcome: str
    nodes: int


def _outcome(proof: Proof) -> str:
    if proof.forced:
        return "proven"
    return proof.reason


def main() -> None:
    threat_probe.ENV_ONLY = True
    compared = json.loads(COMPARE_JSON.read_text(encoding="utf-8"))
    wanted: dict[tuple[str, int], set[int]] = {}
    for row in compared:
        key = (row["game"], row["index"])
        r, c = row["move"]
        wanted.setdefault(key, set()).add(r * 13 + c)

    rows: list[Extra] = []
    for (game, index), forced in wanted.items():
        path = Path(game)
        for _path, idx, color, board, edge_h, edge_v in iter_positions(path):
            if idx != index:
                continue
            me, opp = bitboard(board, color)
            graph = WindowGraph(board.shape[0], board.shape[1], edge_h, edge_v)
            analysis = graph.analyze(me, opp)
            candidates = (
                analysis.four_moves | analysis.three_moves | analysis.double_four_moves
            )
            for move in bits(candidates):
                if move in forced or (me | opp) & (1 << move):
                    continue
                proof = VCTProver(
                    graph, max_nodes=10_000, max_depth=6, time_limit=0.15
                ).prove(me, opp, move)
                r, c = divmod(move, board.shape[1])
                rows.append(
                    Extra(
                        game=game,
                        index=index,
                        color=color,
                        move=(r, c),
                        outcome=_outcome(proof),
                        nodes=proof.nodes,
                    )
                )
            break

    OUT.write_text(
        json.dumps([asdict(row) for row in rows], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    counts = Counter(row.outcome for row in rows)
    lines = [
        "# 超图额外候选扫描",
        "",
        "在 11 个对比局面上，检查 V6 未标为强制、但超图给出四/三/双四入口的着法，"
        "每个用 0.15s/10k nodes 的 bounded VCT 证明。证明是候选，不是裁决。",
        "",
        f"- 额外候选：{len(rows)}",
        f"- 结果：{dict(counts)}",
        "",
        "| 游戏 | 手 | 颜色 | 候选 | 结果 | nodes |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| {Path(row.game).name} | {row.index} | {row.color:+d} | "
            f"{row.move} | {row.outcome} | {row.nodes} |"
        )
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"extra_candidates={len(rows)} outcomes={dict(counts)}")
    for row in rows:
        if row.outcome == "proven":
            print("PROVEN", Path(row.game).name, row.index, row.color, row.move)


if __name__ == "__main__":
    main()
