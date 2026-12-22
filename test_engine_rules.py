"""
test_engine_rules.py - MEMBER 1: UNIT TESTS FOR QUORIDOR RULES
==============================================================
Verifies every rule in Section 2 of CSE472s_Quoridor_Project_Fall2026.pdf:
  - Orthogonal pawn movement & wall blocking
  - Straight jumping over adjacent opponent pawn
  - Diagonal jumping (wall behind opponent, partial wall block, board edge)
  - No jumping through a wall between pawns
  - Wall duplicate, crossing, and overlap rejection
  - BFS path-rule enforcement (cannot completely trap a player)
  - Wall limit (10 walls) and win condition
"""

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
        self.assertIn(Move.pawn(6, 4), moves)       # Straight jump allowed
        self.assertNotIn(Move.pawn(5, 4), moves)    # Cannot land on opponent
        self.assertNotIn(Move.pawn(5, 3), moves)    # Diagonal not allowed when straight is open
        self.assertNotIn(Move.pawn(5, 5), moves)

    def test_diagonal_jump_when_wall_blocks_straight_jump(self) -> None:
        eng = QuoridorEngine()
        eng._pawns = [(4, 4), (5, 4)]
        eng._current_player = 0
        # Place wall behind opponent at (5, 4)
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
        # Vertical wall blocks right side of opponent: (5, 4) <-> (5, 5)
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

        # Duplicate, crossing, and overlapping H-walls must be rejected
        self.assertFalse(eng.is_valid_move(Move.wall(3, 3, "H")))
        self.assertFalse(eng.is_valid_move(Move.wall(3, 3, "V")))
        self.assertFalse(eng.is_valid_move(Move.wall(3, 2, "H")))
        self.assertFalse(eng.is_valid_move(Move.wall(3, 4, "H")))

        # Non-overlapping neighboring H-walls are allowed
        self.assertTrue(eng.is_valid_move(Move.wall(3, 1, "H")))
        self.assertTrue(eng.is_valid_move(Move.wall(3, 5, "H")))

        # Vertical wall overlap and crossing
        self.assertTrue(eng.apply_move(Move.wall(5, 5, "V")))
        self.assertFalse(eng.is_valid_move(Move.wall(4, 5, "V")))
        self.assertFalse(eng.is_valid_move(Move.wall(6, 5, "V")))
        self.assertFalse(eng.is_valid_move(Move.wall(5, 5, "H")))

    def test_path_rule_prevents_complete_block(self) -> None:
        eng = QuoridorEngine()
        eng._pawns = [(0, 0), (8, 4)]
        self.assertTrue(eng.apply_move(Move.wall(0, 1, "V")))

        # H-wall at (0, 0) would completely seal Player 0 inside (0,0)-(0,1)
        self.assertFalse(eng.is_valid_move(Move.wall(0, 0, "H")))
        self.assertFalse(eng.apply_move(Move.wall(0, 0, "H")))
        # Verify temporary wall check cleaned up properly
        self.assertEqual(eng.get_shortest_path_length(0), 8)

    def test_wall_count_limit_and_win_condition(self) -> None:
        eng = QuoridorEngine()
        eng._walls_left = [0, 10]
        eng._current_player = 0
        self.assertEqual(eng.get_legal_wall_moves(0), [])
        self.assertFalse(eng.is_valid_move(Move.wall(2, 2, "H")))

        # Reaching opposite base line ends the game
        eng._pawns = [(7, 4), (1, 4)]
        self.assertTrue(eng.apply_move(Move.pawn(8, 4)))
        self.assertTrue(eng.is_game_over())
        self.assertEqual(eng.get_winner(), 0)
        self.assertEqual(eng.get_legal_moves(), [])
        self.assertFalse(eng.apply_move(Move.pawn(0, 4)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
