"""
test_contract.py - PARALLEL CONTRACT VERIFIER
=============================================
Run this before every Git push to guarantee your code still obeys contracts.py!

Examples:
  python test_contract.py                    # Verifies stubs + starter wiring
  python test_contract.py --real-engine      # Member 1 verifies engine.py
  python test_contract.py --real-ai          # Member 2 verifies ai.py against StubEngine
  python test_contract.py --all-real         # Full integration verification
"""

from __future__ import annotations

import argparse
import sys
import unittest

from contracts import BOARD_SIZE, HARD_AI_TIME_LIMIT_SEC, INITIAL_WALLS, Move
from stubs import StubQuoridorAI, StubQuoridorEngine

USE_REAL_ENGINE = False
USE_REAL_AI = False


def get_engine():
    if USE_REAL_ENGINE:
        from engine import QuoridorEngine
        return QuoridorEngine()
    return StubQuoridorEngine()


def get_ai(level: str):
    if USE_REAL_AI:
        from main import QuoridorAIAdapter
        return QuoridorAIAdapter(level)  # type: ignore[arg-type]
    return StubQuoridorAI(level=level)


class TestQuoridorContract(unittest.TestCase):
    def test_initial_state(self) -> None:
        eng = get_engine()
        self.assertEqual(eng.get_current_player(), 0)
        self.assertEqual(eng.get_pawn_position(0), (0, 4))
        self.assertEqual(eng.get_pawn_position(1), (8, 4))
        self.assertEqual(eng.get_walls_left(0), INITIAL_WALLS)
        self.assertEqual(eng.get_walls_left(1), INITIAL_WALLS)
        self.assertFalse(eng.is_game_over())
        self.assertIsNone(eng.get_winner())
        self.assertEqual(eng.get_shortest_path_length(0), BOARD_SIZE - 1)
        self.assertEqual(eng.get_shortest_path_length(1), BOARD_SIZE - 1)

    def test_clone_independence(self) -> None:
        eng = get_engine()
        cloned = eng.clone()
        legal = cloned.get_legal_pawn_moves()
        self.assertTrue(len(legal) > 0)
        self.assertTrue(cloned.apply_move(legal[0]))
        # Original engine MUST NOT change when clone is mutated
        self.assertEqual(eng.get_current_player(), 0)
        self.assertEqual(eng.get_pawn_position(0), (0, 4))

    def test_snapshot_shape(self) -> None:
        eng = get_engine()
        snap = eng.get_snapshot()
        self.assertEqual(snap.pawns, ((0, 4), (8, 4)))
        self.assertEqual(snap.walls_left, (10, 10))
        self.assertEqual(snap.current_player, 0)
        self.assertIsNone(snap.winner)

    def test_apply_valid_pawn_and_wall(self) -> None:
        eng = get_engine()
        self.assertTrue(eng.apply_move(Move.pawn(1, 4)))
        self.assertEqual(eng.get_pawn_position(0), (1, 4))
        self.assertEqual(eng.get_current_player(), 1)

        self.assertTrue(eng.apply_move(Move.wall(3, 3, "H")))
        self.assertEqual(eng.get_walls_left(1), INITIAL_WALLS - 1)
        self.assertEqual(eng.get_current_player(), 0)

    def test_ai_levels_return_legal_moves_and_respect_time_limit(self) -> None:
        for level in ("easy", "medium", "hard"):
            eng = get_engine()
            ai = get_ai(level)
            before_snap = eng.get_snapshot()
            move, stats = ai.choose_move(eng)

            # AI must not mutate the engine passed to it
            self.assertEqual(eng.get_snapshot(), before_snap)
            self.assertTrue(eng.is_valid_move(move), f"{level} AI returned illegal move {move}")
            if level == "hard":
                self.assertLessEqual(
                    stats.elapsed_sec,
                    HARD_AI_TIME_LIMIT_SEC,
                    f"Hard AI exceeded 2.0s time limit: {stats.elapsed_sec:.3f}s",
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--real-engine", action="store_true")
    parser.add_argument("--real-ai", action="store_true")
    parser.add_argument("--all-real", action="store_true")
    args, remaining = parser.parse_known_args()

    USE_REAL_ENGINE = args.real_engine or args.all_real
    USE_REAL_AI = args.real_ai or args.all_real

    print(
        f"Running contract tests | Engine={'REAL' if USE_REAL_ENGINE else 'STUB'} | "
        f"AI={'REAL' if USE_REAL_AI else 'STUB'}"
    )
    unittest.main(argv=[sys.argv[0]] + remaining, verbosity=2)
