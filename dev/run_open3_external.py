"""Open3 vs weak opponents, black only, with V6 black baseline on the same seeds."""

from __future__ import annotations

import json
import time
from pathlib import Path

from dev.arena import record, replay

ROOT = Path(__file__).resolve().parents[1]
V6 = ROOT / "gomoku.py"
OPEN3 = ROOT / "dev" / "spike_open3.py"
OPPONENTS = {
    "zhZhang": ROOT / "candidates" / "zhZhang.py",
    "kWang": ROOT / "candidates" / "kWang.py",
}
SEEDS = (8201, 8202, 8203)
OUT = ROOT / "candidates" / "results" / "2026-12-04" / "open3-external"


def black_result(match: dict) -> dict[str, object]:
    winner = match["result"]["board_winner"]
    moves = len(match["moves"])
    return {
        "win": winner == 1,
        "draw": winner == 0,
        "loss": winner == -1,
        "win_moves": moves if winner == 1 else None,
        "moves": moves,
        "black_s": sum(m["seconds"] for m in match["moves"] if m["color"] == 1),
        "white_s": sum(m["seconds"] for m in match["moves"] if m["color"] == -1),
        "max_move_s": max(m["seconds"] for m in match["moves"]),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for opponent_name, opponent in OPPONENTS.items():
        for black_name, black in (("open3", OPEN3), ("v6", V6)):
            for seed in SEEDS:
                started = time.perf_counter()
                match = record(black, opponent, seed)
                replay(match)
                elapsed = time.perf_counter() - started
                path = OUT / f"{black_name}-black-vs-{opponent_name}-s{seed}.json"
                path.write_text(json.dumps(match, indent=2), encoding="utf-8")
                row = {
                    "black": black_name,
                    "opponent": opponent_name,
                    "seed": seed,
                    **black_result(match),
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
