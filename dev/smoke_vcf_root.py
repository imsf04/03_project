"""Smoke the candidate-level VCF root filter on the six fixed positions."""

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
import dev.spike_vcf_root as spike  # noqa: E402
from dev.smoke_vct import POSITIONS, load_position  # noqa: E402


def run(module, state, color):
    started = time.perf_counter()
    point = module.best_move(state, color)
    elapsed = time.perf_counter() - started
    return [int(point[0]), int(point[1])], round(elapsed, 3)


def main() -> None:
    print(f"positions={len(POSITIONS)}; v6 budget 2.40s; spike budget 2.40s + VCF")
    for name, path, plies in POSITIONS:
        board, edge_h, edge_v, color = load_position(path, plies)
        state = (board.copy(), edge_h, edge_v)
        v6_point, v6_time = run(v6, state, color)
        state = (board.copy(), edge_h, edge_v)
        spike_point, spike_time = run(spike, state, color)
        print(
            json.dumps(
                {
                    "name": name,
                    "plies": plies,
                    "color": color,
                    "v6": {"point": v6_point, "seconds": v6_time},
                    "spike": {"point": spike_point, "seconds": spike_time},
                    "changed": v6_point != spike_point,
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
