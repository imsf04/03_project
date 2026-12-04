"""Smoke the bounded VCT spike on six fixed, real midgame positions."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import gomoku as v6  # noqa: E402
import dev.spike_vct as spike  # noqa: E402

RESULTS = ROOT / "candidates" / "results" / "2026-12-03"

POSITIONS = [
    ("formal6-2026-b13", RESULTS / "formal6/games/yPeng-black-vs-kWang-white-s2026.json", 12),
    ("threeway-2026-b13", RESULTS / "three-way-spread/games/yPeng-black-vs-kWang-white-s2026.json", 12),
    ("formal6-s42-b13", RESULTS / "formal6/games/yPeng-black-vs-zhZhang-white-s42.json", 12),
    ("seed10-7101-b13", RESULTS / "seed10/games/yPeng-black-vs-zhZhang-white-s7101.json", 12),
    ("seed10-7102-b13", RESULTS / "seed10/games/zhZhang-black-vs-yPeng-white-s7102.json", 12),
    ("threeway-s79-w72", RESULTS / "three-way-spread/games/zhZhang-black-vs-yPeng-white-s79.json", 71),
]


def load_position(path: Path, plies: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    record = json.loads(path.read_text())
    board = np.zeros(record["size"], dtype=int)
    edge_h = np.array(record["horizontal_edges"], dtype=bool)
    edge_v = np.array(record["vertical_edges"], dtype=bool)
    for turn, move in enumerate(record["moves"][:plies], start=1):
        color = 1 if turn % 2 else -1
        if move["color"] != color:
            raise ValueError(f"{path.name}: unexpected color at move {turn}")
        board[tuple(move["point"])] = color
    color = 1 if plies % 2 == 0 else -1
    return board, edge_h, edge_v, color


def run(module, state, color):
    started = time.perf_counter()
    point = module.best_move(state, color)
    elapsed = time.perf_counter() - started
    trace = getattr(module.best_move, "vct_trace", None)
    return [int(point[0]), int(point[1])], elapsed, trace


def main() -> None:
    print(f"v6 budget: 2.40s, spike budget: 5.00s; positions={len(POSITIONS)}")
    for name, path, plies in POSITIONS:
        board, edge_h, edge_v, color = load_position(path, plies)
        state = (board, edge_h, edge_v)
        v6_point, v6_time, _ = run(v6, state, color)
        spike_point, spike_time, trace = run(spike, state, color)
        print(
            json.dumps(
                {
                    "name": name,
                    "source": str(path.relative_to(ROOT)),
                    "plies": plies,
                    "color": color,
                    "v6": {"point": v6_point, "seconds": round(v6_time, 3)},
                    "spike": {"point": spike_point, "seconds": round(spike_time, 3)},
                    "vct_trace": trace,
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
