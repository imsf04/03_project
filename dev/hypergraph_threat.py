"""A small, explicit threat hypergraph for the connected-board gomoku variant.

The board is a 5-uniform hypergraph: vertices are cells, hyperedges are the
connected five-cell winning windows.  A threat is a window with four attacker
stones (one completion point) or three attacker stones (two completion points).
This module keeps the incidence structure that V6's flat ``analyze`` planes
throw away.  It is a diagnostic spike only; the course player is untouched.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Iterator

import numpy as np


def bits(mask: int) -> Iterator[int]:
    """Yield set-bit indices, low to high, without allocating a list."""
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def lowbit_index(mask: int) -> int:
    return (mask & -mask).bit_length() - 1


@dataclass(frozen=True, slots=True)
class Window:
    """One connected five-cell winning path."""

    cells: tuple[int, ...]
    mask: int
    guard: int


@dataclass(frozen=True, slots=True)
class Analysis:
    """Threat layers of a position, all as bitmasks of board cells."""

    four_points: int  # play here and win now
    four_moves: int  # play here and create a four
    three_moves: int  # play here and create a three
    double_four_moves: int  # play here and create two or more fours
    three_windows: tuple[tuple[int, int], ...]  # (mask, empty_mask)


class WindowGraph:
    """Connected five-cell windows plus a few bit-parallel queries."""

    __slots__ = ("nr", "nc", "n_cells", "windows", "at")

    def __init__(
        self, nr: int, nc: int, edge_h: np.ndarray, edge_v: np.ndarray
    ) -> None:
        self.nr = nr
        self.nc = nc
        self.n_cells = nr * nc
        self.windows = self._build_windows(edge_h, edge_v)
        at: list[list[int]] = [[] for _ in range(self.n_cells)]
        for index, window in enumerate(self.windows):
            for cell in window.cells:
                at[cell].append(index)
        self.at = at

    # Geometry ---------------------------------------------------------
    def _build_windows(
        self, edge_h: np.ndarray, edge_v: np.ndarray
    ) -> tuple[Window, ...]:
        nr, nc = self.nr, self.nc

        def conn(r: int, c: int, dr: int, dc: int) -> bool:
            rr, cc = r + dr, c + dc
            if not (0 <= rr < nr and 0 <= cc < nc):
                return False
            if dr == 0:
                return bool(edge_h[r, c] if dc == 1 else edge_h[r, c - 1])
            if dc == 0:
                return bool(edge_v[r, c] if dr == 1 else edge_v[r - 1, c])
            return True

        out: list[Window] = []
        for r in range(nr):
            for c in range(nc):
                for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                    cells: list[tuple[int, int]] = []
                    rr, cc = r, c
                    for _ in range(5):
                        if not (0 <= rr < nr and 0 <= cc < nc):
                            break
                        cells.append((rr, cc))
                        rr += dr
                        cc += dc
                    if len(cells) != 5:
                        continue
                    if any(
                        not conn(cells[i][0], cells[i][1], dr, dc) for i in range(4)
                    ):
                        continue
                    mask = sum(1 << (r0 * nc + c0) for r0, c0 in cells)
                    guard = 0
                    pr, pc = cells[0][0] - dr, cells[0][1] - dc
                    qr, qc = cells[4][0] + dr, cells[4][1] + dc
                    if 0 <= pr < nr and 0 <= pc < nc and conn(pr, pc, dr, dc):
                        guard |= 1 << (pr * nc + pc)
                    if (
                        0 <= qr < nr
                        and 0 <= qc < nc
                        and conn(cells[4][0], cells[4][1], dr, dc)
                    ):
                        guard |= 1 << (qr * nc + qc)
                    out.append(
                        Window(tuple(r0 * nc + c0 for r0, c0 in cells), mask, guard)
                    )
        return tuple(out)

    # Analysis ----------------------------------------------------------
    def four_points(self, me: int, opp: int) -> int:
        """Points where ``me`` wins immediately."""
        points = 0
        occupied = me | opp
        for window in self.windows:
            if window.guard & me:
                continue
            if window.mask & opp:
                continue
            if (window.mask & me).bit_count() == 4:
                points |= window.mask & ~occupied
        return points

    def has_five(self, me: int, opp: int) -> bool:
        """Whether ``me`` has completed a connected five-cell window."""
        return any(
            not (window.guard & me) and (me & window.mask) == window.mask
            for window in self.windows
        )

    def four_points_sets(self, me: int, opp: int) -> tuple[int, ...]:
        """Minimal hitting sets of the immediate winning points."""
        points = self.four_points(me, opp)
        return minimal_hitting_sets(1 << index for index in bits(points))

    def analyze(self, me: int, opp: int, *, doubles: bool = True) -> Analysis:
        """Return the four/three layers and (optionally) double-four moves."""
        occupied = me | opp
        four_points = 0
        four_moves = 0
        three_moves = 0
        three_windows: list[tuple[int, int]] = []

        for window in self.windows:
            if window.guard & me:
                continue
            if window.mask & opp:
                continue
            mine = window.mask & me
            count = mine.bit_count()
            empty = window.mask & ~occupied
            if count == 4:
                four_points |= empty
            elif count == 3:
                four_moves |= empty
                three_windows.append((window.mask, empty))
            elif count == 2:
                three_moves |= empty

        double_four_moves = 0
        if doubles and four_moves:
            for move in bits(four_moves):
                after = me | (1 << move)
                if self.four_points(after, opp).bit_count() >= 2:
                    double_four_moves |= 1 << move

        return Analysis(
            four_points=four_points,
            four_moves=four_moves,
            three_moves=three_moves,
            double_four_moves=double_four_moves,
            three_windows=tuple(three_windows),
        )

    # Proof search ------------------------------------------------------
    def prove_vcf(
        self,
        me: int,
        opp: int,
        *,
        depth: int = 8,
        nodes: int = 2000,
        deadline: float | None = None,
    ) -> bool:
        """Bounded candidate-level VCF proof for the side to move.

        This is deliberately small: it only follows fours, checks the defender's
        forced block, and rejects lines where the defender can win immediately.
        A False result means "not proved", never "not provable".
        """
        import time

        remaining = [nodes]

        def prove(a: int, d: int, ply: int) -> bool:
            if remaining[0] <= 0 or (
                deadline is not None and time.perf_counter() >= deadline
            ):
                return False
            remaining[0] -= 1
            if self.four_points(a, d):
                return True
            if ply <= 0:
                return False
            if self.four_points(d, a):
                return False
            for move in bits(self.analyze(a, d, doubles=False).four_moves):
                after = a | (1 << move)
                if self.four_points(d, after):
                    continue
                wins = self.four_points(after, d)
                if wins.bit_count() >= 2:
                    return True
                if wins.bit_count() == 1:
                    block = wins
                    if prove(after, d | block, ply - 1):
                        return True
            return False

        return prove(me, opp, depth)

    def describe(self, analysis: Analysis, width: int | None = None) -> str:
        def points(mask: int) -> list[tuple[int, int]]:
            return [divmod(index, self.nc) for index in bits(mask)]

        parts = [
            f"four_points={points(analysis.four_points)}",
            f"four_moves={points(analysis.four_moves)}",
            f"three_moves={points(analysis.three_moves)}",
            f"double_four_moves={points(analysis.double_four_moves)}",
        ]
        if width is not None:
            parts = [part[:width] for part in parts]
        return " ".join(parts)


def minimal_hitting_sets(masks: Iterable[int], *, limit: int = 16) -> tuple[int, ...]:
    """Minimal sets of points that hit every completion mask.

    For fours each mask is a singleton, so a result larger than one means the
    defender cannot block all fours with one move.  The function is generic so
    three-threats can be inspected with the same vocabulary.
    """
    pending = tuple(mask for mask in masks if mask)
    if not pending:
        return (0,)
    out: list[int] = []

    def visit(chosen: int, rest: tuple[int, ...]) -> None:
        if len(out) >= limit:
            return
        if not rest:
            redundant = any(
                all((chosen & ~(1 << bit)) & mask for mask in pending)
                for bit in bits(chosen)
            )
            if not redundant:
                out.append(chosen)
            return
        smallest = min(rest, key=int.bit_count)
        for bit in bits(smallest):
            chosen2 = chosen | (1 << bit)
            rest2 = tuple(mask for mask in rest if not (mask & (1 << bit)))
            visit(chosen2, rest2)

    visit(0, pending)
    return tuple(out)
