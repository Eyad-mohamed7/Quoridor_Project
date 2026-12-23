"""
main.py - INTEGRATION SWITCHBOARD
=================================
Run the app with any combination of real or stub modules:

  Member 3 (GUI only, Day 1):        python main.py --all-stubs
  Member 1 (Real Engine + Stub AI):  python main.py --stub-ai
  Member 2 (Stub Engine + Real AI):  python main.py --stub-engine
  Final Integrated App:              python main.py
"""

from __future__ import annotations

import argparse
from typing import Callable, Optional

from contracts import (
    Difficulty,
    Move,
    QuoridorAIInterface,
    QuoridorEngineInterface,
    SearchStats,
)


class QuoridorAIAdapter(QuoridorAIInterface):
    """
    Adapts Member 2's QuoridorAI (ai.py) to the shared QuoridorAIInterface contract
    so GUI and contract tests receive (Move, SearchStats) consistently.
    """

    _ALGO_LABELS = {
        "random": "random",
        "easy": "greedy",
        "greedy": "greedy",
        "medium": "minimax-d3",
        "hard": "alpha-beta-id-tt",
    }

    def __init__(self, level: Difficulty, seed: Optional[int] = None) -> None:
        from ai import QuoridorAI

        self.level = level.lower()
        self._agent = QuoridorAI(difficulty=self.level, seed=seed)
        self.last_hits: int = 0
        self.last_cutoffs: int = 0

    def choose_move(self, engine: QuoridorEngineInterface) -> tuple[Move, SearchStats]:
        move = self._agent.choose_move(engine)
        if move is None:
            raise RuntimeError(f"AI ({self.level}) returned None on an active board.")

        self.last_hits = int(getattr(self._agent, "hits", 0))
        self.last_cutoffs = int(getattr(self._agent, "cutoffs", 0))

        nodes = int(getattr(self._agent, "nodes", 0))
        depth = int(getattr(self._agent, "depth", 0))
        elapsed = float(getattr(self._agent, "elapsed", 0.0))

        stats = SearchStats(
            nodes_explored=max(1, nodes),
            depth_reached=max(1, depth),
            elapsed_sec=elapsed,
            score=0.0,
            algorithm=self._ALGO_LABELS.get(self.level, self.level),
        )
        return move, stats


def build_engine(use_stub: bool) -> QuoridorEngineInterface:
    if use_stub:
        from stubs import StubQuoridorEngine

        return StubQuoridorEngine()
    from engine import QuoridorEngine

    return QuoridorEngine()


def build_ai_factory(use_stub: bool) -> Callable[[Difficulty], QuoridorAIInterface]:
    if use_stub:
        from stubs import StubQuoridorAI

        return lambda level: StubQuoridorAI(level=level)
    return lambda level: QuoridorAIAdapter(level=level)


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch CSE472s Quoridor")
    parser.add_argument("--stub-engine", action="store_true", help="Use StubQuoridorEngine")
    parser.add_argument("--stub-ai", action="store_true", help="Use StubQuoridorAI")
    parser.add_argument("--all-stubs", action="store_true", help="Use both stubs")
    args = parser.parse_args()

    use_stub_engine = args.stub_engine or args.all_stubs
    use_stub_ai = args.stub_ai or args.all_stubs

    from gui import QuoridorGUI

    engine = build_engine(use_stub_engine)
    ai_factory = build_ai_factory(use_stub_ai)
    app = QuoridorGUI(engine=engine, ai_factory=ai_factory)
    app.run()


if __name__ == "__main__":
    main()
