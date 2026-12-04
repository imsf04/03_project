"""Open3-only spike vs V6: six games, both colors, with white timing metrics."""

from __future__ import annotations

import json
import time
from pathlib import Path

from dev.arena import record, replay

ROOT = Path(__file__).resolve().parents[1]
V6 = ROOT / "gomoku.py"
OPEN3 = ROOT / "dev" / "spike_open3.py"
SEEDS = (8101, 8102, 8103)
OUT = ROOT / "candidates" / "results" / "2026-12-04" / "open3-vs-v6"


def white_metrics(match: dict) -> dict[str, int | float]:
    whites = [
        (i + 1, move["seconds"])
        for i, move in enumerate(match["moves"])
        if move["color"] == -1
    ]
    total = sum(seconds for _, seconds in whites)
    fast = [(i, seconds) for i, seconds in whites if seconds < 0.01]
    early = [(i, seconds) for i, seconds in fast if i > 20]
    return {
        "white_total_s": total,
        "white_fast_moves": len(fast),
        "white_fast_first": early[0][0] if early else -1,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for seed in SEEDS:
        for black, white, label in (
            (OPEN3, V6, "open3-black"),
            (V6, OPEN3, "v6-black"),
        ):
            started = time.perf_counter()
            match = record(black, white, seed)
            replay(match)
            elapsed = time.perf_counter() - started
            path = OUT / f"{label}-s{seed}.json"
            path.write_text(json.dumps(match, indent=2), encoding="utf-8")
            times = {1: 0.0, -1: 0.0}
            for move in match["moves"]:
                times[move["color"]] += move["seconds"]
            open3_s = times[1] if label == "open3-black" else times[-1]
            v6_s = times[1] if label == "v6-black" else times[-1]
            row = {
                "label": label,
                "seed": seed,
                "board_winner": match["result"]["board_winner"],
                "competition_winner": match["result"]["competition_winner"],
                "moves": len(match["moves"]),
                "open3_s": open3_s,
                "v6_s": v6_s,
                "max_move_s": max(move["seconds"] for move in match["moves"]),
                "wall_s": elapsed,
                **white_metrics(match),
                "file": str(path.relative_to(ROOT)),
            }
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    (OUT / "summary.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
