"""
main.py - INTEGRATION SWITCHBOARD
=================================
Run the app with any combination of real or stub modules so nobody ever waits:

  Member 3 (GUI only, Day 1):      python main.py --all-stubs
  Member 1 (Real Engine + Stub AI): python main.py --stub-ai
  Member 2 (Stub Engine + Real AI): python main.py --stub-engine
  Final Integrated App:             python main.py
"""

from __future__ import annotations

import argparse

from contracts import QuoridorEngineInterface
from gui import QuoridorGUI


def build_engine(use_stub: bool) -> QuoridorEngineInterface:
    if use_stub:
        from stubs import StubQuoridorEngine
        return StubQuoridorEngine()
    from engine import QuoridorEngine
    return QuoridorEngine()


def build_ai_factory(use_stub: bool):
    if use_stub:
        from stubs import StubQuoridorAI
        return lambda level: StubQuoridorAI(level=level)
    from ai import create_ai
    return lambda level: create_ai(level)


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch CSE472s Quoridor")
    parser.add_argument("--stub-engine", action="store_true", help="Use StubQuoridorEngine")
    parser.add_argument("--stub-ai", action="store_true", help="Use StubQuoridorAI")
    parser.add_argument("--all-stubs", action="store_true", help="Use both stubs (Member 3 Day-1 mode)")
    args = parser.parse_args()

    use_stub_engine = args.stub_engine or args.all_stubs
    use_stub_ai = args.stub_ai or args.all_stubs

    engine = build_engine(use_stub_engine)
    ai_factory = build_ai_factory(use_stub_ai)
    app = QuoridorGUI(engine=engine, ai_factory=ai_factory)
    app.run()


if __name__ == "__main__":
    main()
