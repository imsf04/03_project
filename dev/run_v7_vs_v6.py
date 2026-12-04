"""Play V7 against V6 on three fresh seeds, both colors."""

from __future__ import annotations

import json
import time
from pathlib import Path

from dev.arena import record, replay

ROOT = Path(__file__).resolve().parents[1]
V6 = ROOT / "gomoku.py"
V7 = Path("/home/hx/下载/gomoku_v7.py")
SEEDS = (8101, 8102, 8103)
OUT = ROOT / "candidates" / "results" / "2026-12-04" / "v7-vs-v6"


def timing(match: dict) -> dict[str, float]:
    seconds = [move["seconds"] for move in match["moves"]]
    if not seconds:
        return {"max": 0.0, "mean": 0.0, "total": 0.0}
    return {
        "max": max(seconds),
        "mean": sum(seconds) / len(seconds),
        "total": sum(seconds),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    summary = []
    for seed in SEEDS:
        for black, white, label in (
            (V7, V6, "v7-black"),
            (V6, V7, "v6-black"),
        ):
            started = time.perf_counter()
            match = record(black, white, seed)
            replay(match)
            elapsed = time.perf_counter() - started
            match["match_label"] = label
            match["wall_seconds"] = elapsed
            path = OUT / f"{label}-s{seed}.json"
            path.write_text(json.dumps(match, indent=2), encoding="utf-8")
            row = {
                "label": label,
                "seed": seed,
                "winner": match["result"]["competition_winner"],
                "moves": len(match["moves"]),
                "max_move_s": timing(match)["max"],
                "mean_move_s": timing(match)["mean"],
                "total_move_s": timing(match)["total"],
                "wall_s": elapsed,
                "file": str(path.relative_to(ROOT)),
            }
            summary.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
