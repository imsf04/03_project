from __future__ import annotations

import time
from dataclasses import dataclass, field

from dev.hypergraph_threat import WindowGraph, bits


@dataclass(frozen=True, slots=True)
class Proof:
    forced: bool
    nodes: int
    reason: str
    line: tuple[int, ...] = ()


class _Abort(Exception):
    pass


@dataclass
class _Budget:
    max_nodes: int
    deadline: float | None
    nodes: int = 0
    line: list[int] = field(default_factory=list)

    def tick(self) -> None:
        self.nodes += 1
        if self.nodes > self.max_nodes:
            raise _Abort
        if self.deadline is not None and time.perf_counter() >= self.deadline:
            raise _Abort


class VCTProver:
    """Bounded VCT search over a connected-window hypergraph.

    The attacker may only play moves that create a four or a live three. The
    defender must answer the resulting four/three threat; if the defender has
    an immediate win or a counter-four, the proof fails conservatively.
    """

    def __init__(
        self,
        graph: WindowGraph,
        *,
        max_nodes: int = 20_000,
        max_depth: int = 8,
        time_limit: float | None = 0.5,
        strict: bool = False,
    ) -> None:
        self.graph = graph
        self.max_nodes = max_nodes
        self.max_depth = max_depth
        self.time_limit = time_limit
        self.strict = strict

    def _has_five(self, me: int, opp: int) -> bool:
        return self.graph.has_five(me, opp)

    def _opp_win_now(self, me: int, opp: int) -> bool:
        return bool(self.graph.four_points(opp, me))

    def _candidate(self, me: int, opp: int, move: int) -> Proof:
        start = time.perf_counter()
        budget = _Budget(
            max_nodes=self.max_nodes,
            deadline=start + self.time_limit if self.time_limit else None,
        )
        bit = 1 << move
        if (me | opp) & bit:
            return Proof(False, 0, "occupied")
        me2 = me | bit
        budget.line.append(move)
        try:
            if self._has_five(me2, opp):
                return Proof(True, budget.nodes, "five", tuple(budget.line))
            if self._defender(me2, opp, self.max_depth, budget):
                return Proof(True, budget.nodes, "vct", tuple(budget.line))
            return Proof(False, budget.nodes, "no proof")
        except _Abort:
            return Proof(False, budget.nodes, "aborted")

    def _attacker(self, me: int, opp: int, depth: int, budget: _Budget) -> bool:
        budget.tick()
        if self._has_five(me, opp):
            return True
        if self._opp_win_now(me, opp):
            return False
        if self.graph.four_points(me, opp):
            return True
        if self.strict and self.graph.analyze(opp, me, doubles=False).four_moves:
            return False
        if depth <= 0:
            return False

        analysis = self.graph.analyze(me, opp, doubles=False)

        # Fours first: the opponent is forced to a single reply.
        for move in bits(analysis.four_moves):
            me2 = me | (1 << move)
            if self._has_five(me2, opp):
                return True
            if self._defender(me2, opp, depth - 1, budget):
                return True

        # A live three has two different four-making points; the defender
        # must block one, and the attacker continues with the other.
        for move in bits(analysis.three_moves):
            me2 = me | (1 << move)
            after = self.graph.analyze(me2, opp, doubles=False)
            if after.four_points:
                continue
            if after.four_moves.bit_count() < 2:
                continue
            if self._defender(me2, opp, depth - 1, budget):
                return True
        return False

    def _defender(self, me: int, opp: int, depth: int, budget: _Budget) -> bool:
        budget.tick()
        if self._has_five(opp, me):
            return False
        if self._opp_win_now(me, opp):
            return False

        wins = self.graph.four_points(me, opp)
        count = wins.bit_count()
        if count >= 2:
            return True
        if self.strict and self.graph.analyze(opp, me, doubles=False).four_moves:
            return False
        if count == 1:
            block = (wins & -wins).bit_length() - 1
            return self._attacker(me, opp | (1 << block), depth - 1, budget)

        analysis = self.graph.analyze(me, opp, doubles=False)
        if analysis.four_moves.bit_count() < 1:
            return False

        # A live three: the defender must block one of the four-making points.
        for block in bits(analysis.four_moves):
            if not self._attacker(me, opp | (1 << block), depth - 1, budget):
                return False
        return True

    def prove(self, me: int, opp: int, move: int) -> Proof:
        return self._candidate(me, opp, move)
