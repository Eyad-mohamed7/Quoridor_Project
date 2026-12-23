"""
test_integration.py - MEMBER 3: END-TO-END GUI & INTEGRATION TESTS
==================================================================
Verifies Member 1 (engine.py), Member 2 (ai.py via QuoridorAIAdapter),
and Member 3 (gui.py) working together end-to-end, including bonus features.
"""

from __future__ import annotations

import os
import tempfile
import time
import unittest

from contracts import HARD_AI_TIME_LIMIT_SEC, Move
from engine import QuoridorEngine
from gui import QuoridorGUI
from main import QuoridorAIAdapter, build_ai_factory
from stubs import StubQuoridorEngine


class TestQuoridorIntegration(unittest.TestCase):
    def _pump_until_ai_done(self, app: QuoridorGUI, timeout: float = 5.0) -> None:
        t0 = time.perf_counter()
        while app.ai_thinking and (time.perf_counter() - t0) < timeout:
            app.root.update()
            time.sleep(0.02)
        self.assertFalse(app.ai_thinking, "AI worker thread did not finish before timeout.")

    def test_hvh_pawn_wall_and_undo_redo(self) -> None:
        app = QuoridorGUI(QuoridorEngine(), build_ai_factory(False))
        try:
            app.mode_var.set("HvH")
            app._reset_game()

            self.assertTrue(app.engine.apply_move(Move.pawn(1, 4)))
            app._append_move_log(0, Move.pawn(1, 4))
            self.assertTrue(app.engine.apply_move(Move.wall(3, 3, "H")))
            app._append_move_log(1, Move.wall(3, 3, "H"))
            app._redraw()

            self.assertEqual(app.engine.get_snapshot().turn_count, 2)
            self.assertEqual(app.move_listbox.size(), 2)

            app._undo_move()
            self.assertEqual(app.engine.get_snapshot().turn_count, 1)
            self.assertEqual(app.engine.get_placed_walls(), [])
            self.assertEqual(app.move_listbox.size(), 1)

            app._redo_move()
            self.assertEqual(app.engine.get_snapshot().turn_count, 2)
            self.assertEqual(app.engine.get_placed_walls(), [(3, 3, "H")])
            self.assertEqual(app.move_listbox.size(), 2)
        finally:
            app.root.destroy()

    def test_hvc_all_ai_levels_and_smart_undo_redo(self) -> None:
        for level in ("easy", "medium", "hard"):
            with self.subTest(level=level):
                app = QuoridorGUI(QuoridorEngine(), build_ai_factory(False))
                try:
                    app.mode_var.set("HvC")
                    app.level_var.set(level)
                    app._reset_game()

                    self.assertTrue(app.engine.apply_move(Move.pawn(1, 4)))
                    app._append_move_log(0, Move.pawn(1, 4))
                    app._after_move_update()
                    self._pump_until_ai_done(app)

                    # Both Human (turn 1) and Computer (turn 2) played
                    self.assertEqual(app.engine.get_snapshot().turn_count, 2)
                    self.assertEqual(app.engine.get_current_player(), 0)

                    # Smart Undo steps back both AI + Human so Human gets their turn back
                    app._undo_move()
                    self.assertEqual(app.engine.get_snapshot().turn_count, 0)
                    self.assertEqual(app.engine.get_current_player(), 0)

                    # Smart Redo steps forward both moves
                    app._redo_move()
                    self.assertEqual(app.engine.get_snapshot().turn_count, 2)
                    self.assertEqual(app.engine.get_current_player(), 0)
                finally:
                    app.root.destroy()

    def test_custom_board_and_save_load_roundtrip(self) -> None:
        app = QuoridorGUI(QuoridorEngine(), build_ai_factory(False))
        try:
            app.mode_var.set("HvH")
            app.board_size_var.set(7)
            app.initial_walls_var.set(4)
            app._apply_custom_board()

            self.assertEqual(app.engine.get_board_size(), 7)
            self.assertEqual(app.engine.get_walls_left(0), 4)
            self.assertEqual(app.engine.get_pawn_position(0), (0, 3))
            self.assertEqual(app.engine.get_pawn_position(1), (6, 3))

            self.assertTrue(app.engine.apply_move(Move.pawn(1, 3)))
            app._append_move_log(0, Move.pawn(1, 3))
            self.assertTrue(app.engine.apply_move(Move.wall(2, 2, "V")))
            app._append_move_log(1, Move.wall(2, 2, "V"))
            snap_before = app.engine.get_snapshot()

            with tempfile.TemporaryDirectory() as tmpdir:
                save_file = os.path.join(tmpdir, "match.json")
                app._save_game(save_file)

                # Reconfigure to 5x5 then load the 7x7 save back
                app.board_size_var.set(5)
                app.initial_walls_var.set(2)
                app._apply_custom_board()
                self.assertEqual(app.engine.get_board_size(), 5)

                app._load_game(save_file)
                self.assertEqual(app.engine.get_board_size(), 7)
                self.assertEqual(app.board_size_var.get(), 7)
                self.assertEqual(app.initial_walls_var.get(), 4)
                self.assertEqual(app.engine.get_snapshot(), snap_before)
                self.assertEqual(app.move_listbox.size(), 2)
        finally:
            app.root.destroy()

    def test_ai_adapter_respects_time_limit_on_custom_board(self) -> None:
        eng = QuoridorEngine(board_size=7, initial_walls=5)
        ai = QuoridorAIAdapter("hard", seed=7)
        move, stats = ai.choose_move(eng)
        self.assertTrue(eng.is_valid_move(move))
        self.assertLessEqual(stats.elapsed_sec, HARD_AI_TIME_LIMIT_SEC)

    def test_gui_runs_with_stubs(self) -> None:
        app = QuoridorGUI(StubQuoridorEngine(), build_ai_factory(True))
        try:
            app.root.update_idletasks()
            self.assertEqual(app._get_board_size(), 9)
        finally:
            app.root.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
