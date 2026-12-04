"""Play the V6 8-ply rollout spike against V6 on three fresh seeds."""

from __future__ import annotations

import json
import time
from pathlib import Path

from dev.arena import record, replay

ROOT = Path(__file__).resolve().parents[1]
V6 = ROOT / "gomoku.py"
SPIKE = ROOT / "dev" / "spike_8ply.py"
SEEDS = (8101, 8102, 8103)
OUT = ROOT / "candidates" / "results" / "2026-12-04" / "8ply-vs-v6"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for seed in SEEDS:
        for black, white, label in (
            (SPIKE, V6, "spike-black"),
            (V6, SPIKE, "v6-black"),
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
            spike_s = times[1] if label == "spike-black" else times[-1]
            v6_s = times[1] if label == "v6-black" else times[-1]
            row = {
                "label": label,
                "seed": seed,
                "board_winner": match["result"]["board_winner"],
                "competition_winner": match["result"]["competition_winner"],
                "moves": len(match["moves"]),
                "spike_s": spike_s,
                "v6_s": v6_s,
                "max_move_s": max(move["seconds"] for move in match["moves"]),
                "wall_s": elapsed,
                "file": str(path.relative_to(ROOT)),
            }
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    (OUT / "summary.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
