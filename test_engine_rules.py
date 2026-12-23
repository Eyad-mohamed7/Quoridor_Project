"""
test_engine_rules.py - MEMBER 1: UNIT TESTS FOR QUORIDOR RULES & BONUS
======================================================================
Verifies every rule in Section 2 and Member 1's Section 5 bonus features:
  - Orthogonal pawn movement & wall blocking
  - Straight & diagonal jumping edge cases
  - Wall duplicate, crossing, and overlap rejection
  - BFS path-rule enforcement (cannot completely trap a player)
  - Wall limit and win condition
  - Bonus: Custom board sizes & wall counts
  - Bonus: Undo and Redo (including after winning and clearing redo on new move)
  - Bonus: JSON game state Save & Load (including corruption rejection)
"""

import os
import tempfile
import unittest

from contracts import Move
from engine import QuoridorEngine


class TestQuoridorRules(unittest.TestCase):
    def test_orthogonal_movement_blocked_by_wall(self) -> None:
        eng = QuoridorEngine()
        # Horizontal wall at (0, 4) blocks moving down from (0, 4) to (1, 4)
        self.assertTrue(eng.apply_move(Move.wall(0, 4, "H")))
        self.assertTrue(eng.apply_move(Move.pawn(7, 4)))

        pawn_moves = eng.get_legal_pawn_moves(0)
        self.assertNotIn(Move.pawn(1, 4), pawn_moves)
        self.assertIn(Move.pawn(0, 3), pawn_moves)
        self.assertIn(Move.pawn(0, 5), pawn_moves)
        self.assertEqual(eng.get_shortest_path_length(0), 9)

    def test_straight_jump_over_opponent(self) -> None:
        eng = QuoridorEngine()
        eng._pawns = [(4, 4), (5, 4)]
        eng._current_player = 0

        moves = eng.get_legal_pawn_moves(0)
        self.assertIn(Move.pawn(6, 4), moves)
        self.assertNotIn(Move.pawn(5, 4), moves)
        self.assertNotIn(Move.pawn(5, 3), moves)
        self.assertNotIn(Move.pawn(5, 5), moves)

    def test_diagonal_jump_when_wall_blocks_straight_jump(self) -> None:
        eng = QuoridorEngine()
        eng._pawns = [(4, 4), (5, 4)]
        eng._current_player = 0
        eng._placed_walls.add((5, 4, "H"))
        eng._add_wall_edges(5, 4, "H")

        moves = eng.get_legal_pawn_moves(0)
        self.assertNotIn(Move.pawn(6, 4), moves)
        self.assertIn(Move.pawn(5, 3), moves)
        self.assertIn(Move.pawn(5, 5), moves)

    def test_diagonal_jump_blocked_on_one_side_by_wall(self) -> None:
        eng = QuoridorEngine()
        eng._pawns = [(4, 4), (5, 4)]
        eng._current_player = 0
        eng._placed_walls.add((5, 4, "H"))
        eng._add_wall_edges(5, 4, "H")
        eng._placed_walls.add((4, 4, "V"))
        eng._add_wall_edges(4, 4, "V")

        moves = eng.get_legal_pawn_moves(0)
        self.assertIn(Move.pawn(5, 3), moves)
        self.assertNotIn(Move.pawn(5, 5), moves)

    def test_diagonal_jump_at_board_edge(self) -> None:
        eng = QuoridorEngine()
        eng._pawns = [(7, 4), (8, 4)]
        eng._current_player = 0

        moves = eng.get_legal_pawn_moves(0)
        self.assertIn(Move.pawn(8, 3), moves)
        self.assertIn(Move.pawn(8, 5), moves)

    def test_no_jump_when_wall_between_pawns(self) -> None:
        eng = QuoridorEngine()
        eng._pawns = [(4, 4), (5, 4)]
        eng._current_player = 0
        eng._placed_walls.add((4, 4, "H"))
        eng._add_wall_edges(4, 4, "H")

        moves = eng.get_legal_pawn_moves(0)
        self.assertNotIn(Move.pawn(6, 4), moves)
        self.assertNotIn(Move.pawn(5, 3), moves)
        self.assertNotIn(Move.pawn(5, 5), moves)

    def test_wall_duplicate_crossing_and_overlap_rejected(self) -> None:
        eng = QuoridorEngine()
        self.assertTrue(eng.apply_move(Move.wall(3, 3, "H")))

        self.assertFalse(eng.is_valid_move(Move.wall(3, 3, "H")))
        self.assertFalse(eng.is_valid_move(Move.wall(3, 3, "V")))
        self.assertFalse(eng.is_valid_move(Move.wall(3, 2, "H")))
        self.assertFalse(eng.is_valid_move(Move.wall(3, 4, "H")))

        self.assertTrue(eng.is_valid_move(Move.wall(3, 1, "H")))
        self.assertTrue(eng.is_valid_move(Move.wall(3, 5, "H")))

        self.assertTrue(eng.apply_move(Move.wall(5, 5, "V")))
        self.assertFalse(eng.is_valid_move(Move.wall(4, 5, "V")))
        self.assertFalse(eng.is_valid_move(Move.wall(6, 5, "V")))
        self.assertFalse(eng.is_valid_move(Move.wall(5, 5, "H")))

    def test_path_rule_prevents_complete_block(self) -> None:
        eng = QuoridorEngine()
        eng._pawns = [(0, 0), (8, 4)]
        self.assertTrue(eng.apply_move(Move.wall(0, 1, "V")))

        self.assertFalse(eng.is_valid_move(Move.wall(0, 0, "H")))
        self.assertFalse(eng.apply_move(Move.wall(0, 0, "H")))
        self.assertEqual(eng.get_shortest_path_length(0), 8)

    def test_wall_count_limit_and_win_condition(self) -> None:
        eng = QuoridorEngine()
        eng._walls_left = [0, 10]
        eng._current_player = 0
        self.assertEqual(eng.get_legal_wall_moves(0), [])
        self.assertFalse(eng.is_valid_move(Move.wall(2, 2, "H")))

        eng._pawns = [(7, 4), (1, 4)]
        self.assertTrue(eng.apply_move(Move.pawn(8, 4)))
        self.assertTrue(eng.is_game_over())
        self.assertEqual(eng.get_winner(), 0)
        self.assertEqual(eng.get_legal_moves(), [])
        self.assertFalse(eng.apply_move(Move.pawn(0, 4)))

    # ------------------------------------------------------------------
    # Bonus Feature Tests
    # ------------------------------------------------------------------
    def test_custom_board_size_and_wall_counts(self) -> None:
        eng = QuoridorEngine(board_size=7, initial_walls=6)
        self.assertEqual(eng.get_board_size(), 7)
        self.assertEqual(eng.get_initial_walls(), 6)
        self.assertEqual(eng.get_pawn_position(0), (0, 3))
        self.assertEqual(eng.get_pawn_position(1), (6, 3))
        self.assertEqual(eng.get_goal_row(0), 6)
        self.assertEqual(eng.get_goal_row(1), 0)
        self.assertEqual(eng.get_walls_left(0), 6)
        self.assertEqual(eng.get_shortest_path_length(0), 6)
        # Wall anchor (6, 6) is out of bounds on a 7x7 board (valid anchors: 0..5)
        self.assertFalse(eng.is_valid_move(Move.wall(6, 6, "H")))
        self.assertTrue(eng.is_valid_move(Move.wall(5, 5, "H")))

        # Reconfigure dynamically to 5x5 with 3 walls
        eng.configure(board_size=5, initial_walls=3)
        self.assertEqual(eng.get_pawn_position(0), (0, 2))
        self.assertEqual(eng.get_pawn_position(1), (4, 2))
        self.assertEqual(eng.get_walls_left(1), 3)

        with self.assertRaises(ValueError):
            QuoridorEngine(board_size=2, initial_walls=5)
        with self.assertRaises(ValueError):
            QuoridorEngine(board_size=9, initial_walls=-1)

    def test_undo_and_redo_pawn_and_wall_moves(self) -> None:
        eng = QuoridorEngine()
        self.assertFalse(eng.can_undo())
        self.assertFalse(eng.can_redo())
        self.assertFalse(eng.undo())
        self.assertFalse(eng.redo())

        # Move 1 (P0 pawn), Move 2 (P1 wall), Move 3 (P0 pawn)
        self.assertTrue(eng.apply_move(Move.pawn(1, 4)))
        self.assertTrue(eng.apply_move(Move.wall(3, 3, "H")))
        self.assertTrue(eng.apply_move(Move.pawn(2, 4)))
        snap_after_3 = eng.get_snapshot()

        # Undo all 3 moves
        self.assertTrue(eng.undo())
        self.assertEqual(eng.get_pawn_position(0), (1, 4))
        self.assertEqual(eng.get_current_player(), 0)

        self.assertTrue(eng.undo())
        self.assertEqual(eng.get_placed_walls(), [])
        self.assertEqual(eng.get_walls_left(1), 10)
        self.assertEqual(eng.get_current_player(), 1)

        self.assertTrue(eng.undo())
        self.assertEqual(eng.get_pawn_position(0), (0, 4))
        self.assertFalse(eng.can_undo())
        self.assertTrue(eng.can_redo())

        # Redo all 3 moves -> exact same state
        self.assertTrue(eng.redo())
        self.assertTrue(eng.redo())
        self.assertTrue(eng.redo())
        self.assertEqual(eng.get_snapshot(), snap_after_3)
        self.assertFalse(eng.can_redo())

        # Undoing then making a NEW move must clear the redo stack
        self.assertTrue(eng.undo())
        self.assertTrue(eng.can_redo())
        self.assertTrue(eng.apply_move(Move.pawn(1, 3)))
        self.assertFalse(eng.can_redo())

    def test_undo_and_redo_winning_move(self) -> None:
        eng = QuoridorEngine(board_size=5, initial_walls=2)
        eng._pawns = [(3, 2), (1, 2)]
        self.assertTrue(eng.apply_move(Move.pawn(4, 2)))
        self.assertTrue(eng.is_game_over())
        self.assertEqual(eng.get_winner(), 0)

        # Undo winning move -> game resumes
        self.assertTrue(eng.undo())
        self.assertFalse(eng.is_game_over())
        self.assertIsNone(eng.get_winner())
        self.assertEqual(eng.get_pawn_position(0), (3, 2))

        # Redo winning move -> winner restored
        self.assertTrue(eng.redo())
        self.assertTrue(eng.is_game_over())
        self.assertEqual(eng.get_winner(), 0)

    def test_save_and_load_game_json(self) -> None:
        eng = QuoridorEngine(board_size=7, initial_walls=5)
        self.assertTrue(eng.apply_move(Move.pawn(1, 3)))
        self.assertTrue(eng.apply_move(Move.wall(2, 2, "H")))
        self.assertTrue(eng.apply_move(Move.pawn(2, 3)))
        self.assertTrue(eng.undo())  # Keep 1 item in redo stack too!
        expected_snap = eng.get_snapshot()

        with tempfile.TemporaryDirectory() as tmpdir:
            save_path = os.path.join(tmpdir, "saved_quoridor.json")
            eng.save_game(save_path)

            loaded = QuoridorEngine()  # Default 9x9 before loading
            loaded.load_game(save_path)

            self.assertEqual(loaded.get_board_size(), 7)
            self.assertEqual(loaded.get_initial_walls(), 5)
            self.assertEqual(loaded.get_snapshot(), expected_snap)
            self.assertTrue(loaded.can_undo())
            self.assertTrue(loaded.can_redo())
            # Wall edges were rebuilt properly
            self.assertEqual(len(loaded._blocked_edges), 4)
            # Redo still works after loading
            self.assertTrue(loaded.redo())
            self.assertEqual(loaded.get_pawn_position(0), (2, 3))

            # Corrupted state must be rejected without crashing the original engine
            bad_path = os.path.join(tmpdir, "bad.json")
            with open(bad_path, "w", encoding="utf-8") as f:
                f.write('{"board_size": 7, "initial_walls": 5, "pawns": [[0, 0], [0, 0]], "walls_left": [5, 5], "placed_walls": [], "current_player": 0}')
            with self.assertRaises(ValueError):
                loaded.load_game(bad_path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
