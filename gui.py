"""
gui.py - MEMBER 3: GRAPHICAL USER INTERFACE (GUI)
=================================================
Interactive Tkinter GUI for CSE472s Quoridor communicating strictly through
contracts.py (with optional support for engine bonus APIs).
"""

from __future__ import annotations

import json
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Optional

from contracts import (
    BOARD_SIZE,
    HARD_AI_TIME_LIMIT_SEC,
    INITIAL_WALLS,
    Difficulty,
    Move,
    Orientation,
    QuoridorAIInterface,
    QuoridorEngineInterface,
    SearchStats,
)

# Color palette — modern dark slate studio theme
BG_ROOT = "#151922"
BG_PANEL = "#1E2430"
BG_CARD = "#252C3B"
BG_BOARD_FRAME = "#12161F"
BORDER_SUBTLE = "#333D52"

TEXT_PRIMARY = "#F1F5F9"
TEXT_MUTED = "#94A3B8"
TEXT_ACCENT = "#38BDF8"

CELL_DEFAULT = "#E8EEF5"
CELL_ALT = "#DFE7F0"
CELL_LEGAL = "#A7F3D0"
CELL_GOAL_P0 = "#BFDBFE"
CELL_GOAL_P1 = "#FECDD3"
CELL_OUTLINE = "#94A3B8"

PAWN_P0 = "#2563EB"       # Royal Blue (starts top, goes down)
PAWN_P0_LIGHT = "#60A5FA"
PAWN_P1 = "#E11D48"       # Coral Red (starts bottom, goes up)
PAWN_P1_LIGHT = "#FB7185"

WALL_PLACED = "#F59E0B"
WALL_BORDER = "#B45309"
WALL_LAST = "#FDE047"
WALL_PREVIEW_OK = "#10B981"
WALL_PREVIEW_BAD = "#EF4444"
CELL_HOVER = "#6EE7B7"
LAST_PAWN_RING = "#FACC15"

STATUS_INFO = "#38BDF8"
STATUS_ERROR = "#F87171"
STATUS_WIN = "#34D399"


class QuoridorGUI:
    """Interactive Quoridor GUI communicating through contracts.py."""

    TARGET_BOARD_PX = 620
    MARGIN = 30

    def __init__(
        self,
        engine: QuoridorEngineInterface,
        ai_factory: Callable[[Difficulty], QuoridorAIInterface],
    ) -> None:
        self.engine = engine
        self.ai_factory = ai_factory

        self.root = tk.Tk()
        self.root.title("CSE472s Quoridor — Classical AI")
        self.root.configure(bg=BG_ROOT)
        self.root.resizable(False, False)

        # Core UI state
        self.mode_var = tk.StringVar(value="HvC")       # "HvH" or "HvC"
        self.level_var = tk.StringVar(value="hard")     # "easy", "medium", "hard"
        self.action_var = tk.StringVar(value="pawn")    # "pawn", "wall_H", "wall_V"
        self.board_size_var = tk.IntVar(value=self._get_board_size())
        self.initial_walls_var = tk.IntVar(value=self._get_initial_walls())
        self.status_var = tk.StringVar(value="Player 1 (Blue) to move.")

        self.ai_agent: Optional[QuoridorAIInterface] = None
        self.ai_thinking: bool = False
        self._ai_request_id: int = 0
        self._ai_queue: queue.Queue[
            tuple[int, Optional[Move], Optional[SearchStats], int, int, Optional[Exception]]
        ] = queue.Queue()
        self.telemetry_var = tk.StringVar(value="AI idle — waiting for HvC move.")

        # Hover preview & move history state
        self._hover_wall: Optional[tuple[int, int, Orientation]] = None
        self._hover_cell: Optional[tuple[int, int]] = None
        self._wall_validity_cache: dict[tuple[int, int, Orientation, int], bool] = {}
        self._last_move: Optional[Move] = None
        self._move_log: list[str] = []

        # Dynamic board geometry (updated whenever board size changes)
        self.cell_size = 54
        self.gap_size = 10
        self.board_px = self.TARGET_BOARD_PX
        self._recompute_geometry()

        self._configure_styles()
        self._build_layout()
        self._bind_shortcuts()
        self._init_ai_if_needed()
        self._redraw()

    # ------------------------------------------------------------------
    # Dynamic Board Geometry Helpers
    # ------------------------------------------------------------------
    def _get_board_size(self) -> int:
        if hasattr(self.engine, "get_board_size"):
            return int(self.engine.get_board_size())
        return BOARD_SIZE

    def _get_initial_walls(self) -> int:
        if hasattr(self.engine, "get_initial_walls"):
            return int(self.engine.get_initial_walls())
        return INITIAL_WALLS

    def _get_wall_grid_size(self) -> int:
        return self._get_board_size() - 1

    def _recompute_geometry(self) -> None:
        n = self._get_board_size()
        usable = self.TARGET_BOARD_PX - 2 * self.MARGIN
        self.gap_size = max(7, min(12, usable // (n * 6)))
        self.cell_size = max(28, (usable - (n - 1) * self.gap_size) // n)
        self.board_px = 2 * self.MARGIN + n * self.cell_size + (n - 1) * self.gap_size

    def _cell_bounds(self, r: int, c: int) -> tuple[int, int, int, int]:
        step = self.cell_size + self.gap_size
        x1 = self.MARGIN + c * step
        y1 = self.MARGIN + r * step
        return x1, y1, x1 + self.cell_size, y1 + self.cell_size

    # ------------------------------------------------------------------
    # Theme & Layout Construction
    # ------------------------------------------------------------------
    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("Root.TFrame", background=BG_ROOT)
        style.configure("Panel.TFrame", background=BG_PANEL)
        style.configure("Card.TFrame", background=BG_CARD)

        style.configure(
            "Title.TLabel",
            background=BG_ROOT,
            foreground=TEXT_PRIMARY,
            font=("Segoe UI", 16, "bold"),
        )
        style.configure(
            "SubTitle.TLabel",
            background=BG_ROOT,
            foreground=TEXT_MUTED,
            font=("Segoe UI", 9),
        )
        style.configure(
            "CardTitle.TLabel",
            background=BG_CARD,
            foreground=TEXT_ACCENT,
            font=("Segoe UI", 9, "bold"),
        )
        style.configure(
            "CardBody.TLabel",
            background=BG_CARD,
            foreground=TEXT_PRIMARY,
            font=("Segoe UI", 9),
        )
        style.configure(
            "CardMuted.TLabel",
            background=BG_CARD,
            foreground=TEXT_MUTED,
            font=("Segoe UI", 8),
        )
        style.configure(
            "Card.TRadiobutton",
            background=BG_CARD,
            foreground=TEXT_PRIMARY,
            font=("Segoe UI", 9),
        )
        style.map("Card.TRadiobutton", background=[("active", BG_CARD)])

        style.configure(
            "Accent.TButton",
            background="#2563EB",
            foreground="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            padding=(10, 5),
        )
        style.map("Accent.TButton", background=[("active", "#1D4ED8")])

        style.configure(
            "Secondary.TButton",
            background="#334155",
            foreground="#F8FAFC",
            font=("Segoe UI", 9),
            padding=(8, 4),
        )
        style.map(
            "Secondary.TButton",
            background=[("active", "#475569"), ("disabled", "#1E293B")],
            foreground=[("disabled", "#64748B")],
        )

    def _build_layout(self) -> None:
        # Header bar
        header = ttk.Frame(self.root, style="Root.TFrame", padding=(16, 12, 16, 6))
        header.pack(fill="x")
        ttk.Label(header, text="QUORIDOR", style="Title.TLabel").pack(side="left")
        ttk.Label(
            header,
            text="  |  CSE472s Artificial Intelligence — Classical Search",
            style="SubTitle.TLabel",
        ).pack(side="left", pady=(4, 0))

        # Main two-column body
        body = ttk.Frame(self.root, style="Root.TFrame", padding=(16, 4, 16, 10))
        body.pack(fill="both", expand=True)

        # Left column: Board canvas + status banner
        left_col = ttk.Frame(body, style="Root.TFrame")
        left_col.pack(side="left", anchor="n")

        board_wrapper = tk.Frame(
            left_col,
            bg=BG_BOARD_FRAME,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=2,
            padx=4,
            pady=4,
        )
        board_wrapper.pack()

        self.canvas = tk.Canvas(
            board_wrapper,
            width=self.board_px,
            height=self.board_px,
            bg=BG_BOARD_FRAME,
            highlightthickness=0,
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<Button-3>", self._on_right_click)
        self.canvas.bind("<Motion>", self._on_canvas_motion)
        self.canvas.bind("<Leave>", self._on_canvas_leave)

        # Status bar directly beneath board
        status_box = tk.Frame(
            left_col,
            bg=BG_CARD,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            padx=12,
            pady=8,
        )
        status_box.pack(fill="x", pady=(10, 0))
        self.status_label = tk.Label(
            status_box,
            textvariable=self.status_var,
            bg=BG_CARD,
            fg=STATUS_INFO,
            font=("Segoe UI", 10, "bold"),
            anchor="w",
            justify="left",
            wraplength=self.board_px - 24,
        )
        self.status_label.pack(fill="x")

        # Right column: Controls & Scoreboard sidebar
        self.sidebar = ttk.Frame(body, style="Root.TFrame", padding=(16, 0, 0, 0))
        self.sidebar.pack(side="left", fill="y", anchor="n")

        self._build_scoreboard_card(self.sidebar)
        self._build_setup_card(self.sidebar)
        self._build_action_card(self.sidebar)
        self._build_controls_card(self.sidebar)
        self._build_telemetry_card(self.sidebar)
        self._build_log_card(self.sidebar)

    def _make_card(self, parent: tk.Widget, title: str) -> tk.Frame:
        outer = tk.Frame(
            parent,
            bg=BG_CARD,
            highlightbackground=BORDER_SUBTLE,
            highlightthickness=1,
            padx=10,
            pady=7,
        )
        outer.pack(fill="x", pady=(0, 7))
        ttk.Label(outer, text=title.upper(), style="CardTitle.TLabel").pack(anchor="w", pady=(0, 4))
        return outer

    def _build_scoreboard_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent, "Players & Walls")

        self.p0_frame = tk.Frame(card, bg=BG_PANEL, padx=8, pady=6, highlightthickness=2)
        self.p0_frame.pack(fill="x", pady=(0, 6))
        self.p0_title = tk.Label(
            self.p0_frame,
            text="Player 1 (Blue)  ↓",
            bg=BG_PANEL,
            fg=PAWN_P0_LIGHT,
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        )
        self.p0_title.pack(fill="x")
        self.p0_info = tk.Label(
            self.p0_frame,
            text="Walls: 10   |   Shortest Path: 8",
            bg=BG_PANEL,
            fg=TEXT_PRIMARY,
            font=("Segoe UI", 9),
            anchor="w",
        )
        self.p0_info.pack(fill="x")

        self.p1_frame = tk.Frame(card, bg=BG_PANEL, padx=8, pady=6, highlightthickness=2)
        self.p1_frame.pack(fill="x")
        self.p1_title = tk.Label(
            self.p1_frame,
            text="Player 2 (Computer)  ↑",
            bg=BG_PANEL,
            fg=PAWN_P1_LIGHT,
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        )
        self.p1_title.pack(fill="x")
        self.p1_info = tk.Label(
            self.p1_frame,
            text="Walls: 10   |   Shortest Path: 8",
            bg=BG_PANEL,
            fg=TEXT_PRIMARY,
            font=("Segoe UI", 9),
            anchor="w",
        )
        self.p1_info.pack(fill="x")

    def _build_setup_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent, "Setup & Custom Board")

        row1 = tk.Frame(card, bg=BG_CARD)
        row1.pack(fill="x", pady=(0, 5))
        ttk.Label(row1, text="Mode:", style="CardBody.TLabel", width=10).pack(side="left")
        self.mode_box = ttk.Combobox(
            row1,
            textvariable=self.mode_var,
            values=("HvC", "HvH"),
            width=14,
            state="readonly",
        )
        self.mode_box.pack(side="right")
        self.mode_box.bind("<<ComboboxSelected>>", lambda _e: self._on_mode_or_level_change())

        row2 = tk.Frame(card, bg=BG_CARD)
        row2.pack(fill="x", pady=(0, 5))
        ttk.Label(row2, text="AI Level:", style="CardBody.TLabel", width=10).pack(side="left")
        self.level_box = ttk.Combobox(
            row2,
            textvariable=self.level_var,
            values=("easy", "medium", "hard"),
            width=14,
            state="readonly",
        )
        self.level_box.pack(side="right")
        self.level_box.bind("<<ComboboxSelected>>", lambda _e: self._on_mode_or_level_change())

        # Bonus: Custom Board Size & Initial Wall Count
        row3 = tk.Frame(card, bg=BG_CARD)
        row3.pack(fill="x", pady=(2, 0))
        ttk.Label(row3, text="Grid:", style="CardBody.TLabel").pack(side="left")
        self.size_box = ttk.Combobox(
            row3,
            textvariable=self.board_size_var,
            values=(5, 7, 9, 11),
            width=4,
            state="readonly",
        )
        self.size_box.pack(side="left", padx=(4, 8))

        ttk.Label(row3, text="Walls:", style="CardBody.TLabel").pack(side="left")
        self.walls_spin = ttk.Spinbox(
            row3,
            from_=0,
            to=20,
            textvariable=self.initial_walls_var,
            width=4,
        )
        self.walls_spin.pack(side="left", padx=(4, 6))

        self.apply_cfg_btn = ttk.Button(
            row3,
            text="Apply",
            style="Secondary.TButton",
            command=self._apply_custom_board,
        )
        self.apply_cfg_btn.pack(side="right")
        if not hasattr(self.engine, "configure"):
            self.size_box.configure(state="disabled")
            self.walls_spin.configure(state="disabled")
            self.apply_cfg_btn.configure(state="disabled")

    def _build_action_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent, "Turn Action")
        ttk.Radiobutton(
            card,
            text="Move Pawn  [P]",
            variable=self.action_var,
            value="pawn",
            style="Card.TRadiobutton",
            command=self._on_action_change,
        ).pack(anchor="w", pady=1)
        ttk.Radiobutton(
            card,
            text="Place Horizontal Wall  [H]",
            variable=self.action_var,
            value="wall_H",
            style="Card.TRadiobutton",
            command=self._on_action_change,
        ).pack(anchor="w", pady=1)
        ttk.Radiobutton(
            card,
            text="Place Vertical Wall  [V]",
            variable=self.action_var,
            value="wall_V",
            style="Card.TRadiobutton",
            command=self._on_action_change,
        ).pack(anchor="w", pady=1)
        ttk.Label(
            card,
            text="Tip: Right-click board to toggle H / V wall.",
            style="CardMuted.TLabel",
        ).pack(anchor="w", pady=(4, 0))

    def _build_controls_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent, "Controls & Bonus Actions")

        ttk.Button(
            card,
            text="Reset Game  [R]",
            style="Accent.TButton",
            command=self._reset_game,
        ).pack(fill="x", pady=(0, 6))

        # Bonus: Undo & Redo
        row_ur = tk.Frame(card, bg=BG_CARD)
        row_ur.pack(fill="x", pady=(0, 5))
        self.undo_btn = ttk.Button(
            row_ur,
            text="Undo  [Ctrl+Z]",
            style="Secondary.TButton",
            command=self._undo_move,
        )
        self.undo_btn.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.redo_btn = ttk.Button(
            row_ur,
            text="Redo  [Ctrl+Y]",
            style="Secondary.TButton",
            command=self._redo_move,
        )
        self.redo_btn.pack(side="left", fill="x", expand=True, padx=(4, 0))

        # Bonus: Save & Load JSON
        row_sl = tk.Frame(card, bg=BG_CARD)
        row_sl.pack(fill="x")
        self.save_btn = ttk.Button(
            row_sl,
            text="Save  [Ctrl+S]",
            style="Secondary.TButton",
            command=self._save_game,
        )
        self.save_btn.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.load_btn = ttk.Button(
            row_sl,
            text="Load  [Ctrl+O]",
            style="Secondary.TButton",
            command=self._load_game,
        )
        self.load_btn.pack(side="left", fill="x", expand=True, padx=(4, 0))

        if not hasattr(self.engine, "save_game"):
            self.save_btn.configure(state="disabled")
        if not hasattr(self.engine, "load_game"):
            self.load_btn.configure(state="disabled")

    def _build_telemetry_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent, "AI Search Telemetry")
        self.telemetry_label = tk.Label(
            card,
            textvariable=self.telemetry_var,
            bg=BG_PANEL,
            fg=TEXT_PRIMARY,
            font=("Consolas", 8),
            justify="left",
            anchor="w",
            padx=8,
            pady=6,
            width=30,
        )
        self.telemetry_label.pack(fill="x")

    def _build_log_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent, "Move Log")
        list_wrap = tk.Frame(card, bg=BG_PANEL)
        list_wrap.pack(fill="both", expand=True)

        self.move_listbox = tk.Listbox(
            list_wrap,
            height=4,
            width=28,
            bg=BG_PANEL,
            fg=TEXT_PRIMARY,
            selectbackground="#334155",
            highlightthickness=0,
            bd=0,
            font=("Consolas", 9),
        )
        scroll = ttk.Scrollbar(list_wrap, orient="vertical", command=self.move_listbox.yview)
        self.move_listbox.configure(yscrollcommand=scroll.set)
        self.move_listbox.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def _bind_shortcuts(self) -> None:
        def guard(fn: Callable[[], None]):
            def handler(event: tk.Event) -> None:
                if isinstance(event.widget, (tk.Entry, ttk.Entry, tk.Spinbox, ttk.Spinbox)):
                    return
                fn()
            return handler

        self.root.bind("<Key-p>", guard(lambda: self._set_action("pawn")))
        self.root.bind("<Key-P>", guard(lambda: self._set_action("pawn")))
        self.root.bind("<Key-h>", guard(lambda: self._set_action("wall_H")))
        self.root.bind("<Key-H>", guard(lambda: self._set_action("wall_H")))
        self.root.bind("<Key-v>", guard(lambda: self._set_action("wall_V")))
        self.root.bind("<Key-V>", guard(lambda: self._set_action("wall_V")))
        self.root.bind("<Key-r>", guard(self._reset_game))
        self.root.bind("<Key-R>", guard(self._reset_game))
        self.root.bind("<Control-z>", lambda _e: self._undo_move())
        self.root.bind("<Control-Z>", lambda _e: self._undo_move())
        self.root.bind("<Control-y>", lambda _e: self._redo_move())
        self.root.bind("<Control-Y>", lambda _e: self._redo_move())
        self.root.bind("<Control-s>", lambda _e: self._save_game())
        self.root.bind("<Control-S>", lambda _e: self._save_game())
        self.root.bind("<Control-o>", lambda _e: self._load_game())
        self.root.bind("<Control-O>", lambda _e: self._load_game())

    def _set_action(self, action: str) -> None:
        self.action_var.set(action)
        self._on_action_change()

    def _on_action_change(self) -> None:
        self._hover_wall = None
        self._hover_cell = None
        self._redraw()

    # ------------------------------------------------------------------
    # State & AI Lifecycle
    # ------------------------------------------------------------------
    def _init_ai_if_needed(self) -> None:
        if self.mode_var.get() == "HvC":
            self.level_box.configure(state="readonly")
            self.ai_agent = self.ai_factory(self.level_var.get())  # type: ignore[arg-type]
        else:
            self.level_box.configure(state="disabled")
            self.ai_agent = None

    def _on_mode_or_level_change(self) -> None:
        self._reset_game()

    def _set_status(self, message: str, color: str = STATUS_INFO) -> None:
        self.status_var.set(message)
        self.status_label.configure(fg=color)

    def _player_name(self, player: int) -> str:
        if player == 0:
            return "Player 1 (Blue)"
        if self.mode_var.get() == "HvC":
            return f"Computer ({self.level_var.get().title()})"
        return "Player 2 (Coral)"

    def _format_move(self, player: int, move: Move) -> str:
        who = "P1" if player == 0 else ("AI" if self.mode_var.get() == "HvC" else "P2")
        col_ch = chr(ord("A") + move.col)
        if move.kind == "pawn":
            return f"{who} -> {col_ch}{move.row + 1}"
        return f"{who} -> {move.orientation}-Wall ({col_ch}{move.row + 1})"

    def _append_move_log(self, player: int, move: Move) -> None:
        turn_num = self.engine.get_snapshot().turn_count
        entry = f"{turn_num:02d}. {self._format_move(player, move)}"
        self._move_log.append(entry)
        self.move_listbox.insert("end", entry)
        self.move_listbox.see("end")

    def _clear_move_log(self) -> None:
        self._move_log.clear()
        self.move_listbox.delete(0, "end")

    def _sync_move_log_from_engine(self) -> None:
        """Rebuild the visible move log from engine history after Undo, Redo, or Load."""
        self._clear_move_log()
        self._last_move = None
        history = getattr(self.engine, "_history", None)
        if not history:
            return
        for idx, item in enumerate(history):
            move = item[0]
            mover = idx % 2
            entry = f"{idx + 1:02d}. {self._format_move(mover, move)}"
            self._move_log.append(entry)
            self.move_listbox.insert("end", entry)
            self._last_move = move
        self.move_listbox.see("end")

    def _update_bonus_buttons(self) -> None:
        can_undo = (
            not self.ai_thinking
            and hasattr(self.engine, "can_undo")
            and bool(self.engine.can_undo())
        )
        can_redo = (
            not self.ai_thinking
            and hasattr(self.engine, "can_redo")
            and bool(self.engine.can_redo())
        )
        self.undo_btn.configure(state="normal" if can_undo else "disabled")
        self.redo_btn.configure(state="normal" if can_redo else "disabled")

    # ------------------------------------------------------------------
    # Bonus Actions: Custom Board, Undo/Redo, Save/Load
    # ------------------------------------------------------------------
    def _apply_custom_board(self) -> None:
        if not hasattr(self.engine, "configure"):
            return
        try:
            size = int(self.board_size_var.get())
            walls = int(self.initial_walls_var.get())
        except (ValueError, tk.TclError):
            self._set_status("Invalid board size or wall count.", STATUS_ERROR)
            return

        if size < 3 or size > 15 or walls < 0 or walls > 20:
            self._set_status("Grid must be 3..15 and walls must be 0..20.", STATUS_ERROR)
            return

        self._cancel_pending_ai()
        self.engine.configure(size, walls)
        self._hover_wall = None
        self._hover_cell = None
        self._last_move = None
        self._wall_validity_cache.clear()
        self._clear_move_log()
        self._init_ai_if_needed()
        self.telemetry_var.set(
            "AI ready." if self.mode_var.get() == "HvC" else "Human vs Human mode."
        )
        self._set_status(
            f"Configured {size}x{size} board with {walls} walls per player!",
            STATUS_INFO,
        )
        self._redraw()

    def _undo_move(self) -> None:
        if self.ai_thinking or not hasattr(self.engine, "undo"):
            return
        if not self.engine.undo():
            self._set_status("Nothing to undo.", STATUS_ERROR)
            return

        # In HvC mode, if we undid the AI's reply and it's now Player 1's turn,
        # undo one more step so the human gets their own turn back.
        if (
            self.mode_var.get() == "HvC"
            and self.engine.get_current_player() == 1
            and hasattr(self.engine, "can_undo")
            and self.engine.can_undo()
        ):
            self.engine.undo()

        self._hover_wall = None
        self._hover_cell = None
        self._wall_validity_cache.clear()
        self._sync_move_log_from_engine()
        p = self.engine.get_current_player()
        self._set_status(f"Undid move. {self._player_name(p)} to move.", STATUS_INFO)
        self._redraw()

    def _redo_move(self) -> None:
        if self.ai_thinking or not hasattr(self.engine, "redo"):
            return
        if not self.engine.redo():
            self._set_status("Nothing to redo.", STATUS_ERROR)
            return

        # In HvC mode, step past the AI's redone reply as well if available.
        if (
            self.mode_var.get() == "HvC"
            and not self.engine.is_game_over()
            and self.engine.get_current_player() == 1
            and hasattr(self.engine, "can_redo")
            and self.engine.can_redo()
        ):
            self.engine.redo()

        self._hover_wall = None
        self._hover_cell = None
        self._wall_validity_cache.clear()
        self._sync_move_log_from_engine()

        winner = self.engine.get_winner()
        if winner is not None:
            self._set_status(f"Redid move. Game Over! {self._player_name(winner)} wins!", STATUS_WIN)
        else:
            p = self.engine.get_current_player()
            self._set_status(f"Redid move. {self._player_name(p)} to move.", STATUS_INFO)
        self._redraw()

    def _save_game(self, filepath: Optional[str] = None) -> None:
        if self.ai_thinking or not hasattr(self.engine, "save_game"):
            return
        if filepath is None:
            filepath = filedialog.asksaveasfilename(
                title="Save Quoridor Game",
                defaultextension=".json",
                filetypes=[("Quoridor Save Files", "*.json"), ("All Files", "*.*")],
            )
        if not filepath:
            return
        try:
            self.engine.save_game(filepath)
            self._set_status(f"Game saved to {filepath}", STATUS_WIN)
        except OSError as exc:
            self._set_status(f"Failed to save game: {exc}", STATUS_ERROR)
            messagebox.showerror("Save Error", f"Could not save game:\n{exc}")

    def _load_game(self, filepath: Optional[str] = None) -> None:
        if not hasattr(self.engine, "load_game"):
            return
        if filepath is None:
            filepath = filedialog.askopenfilename(
                title="Load Quoridor Game",
                filetypes=[("Quoridor Save Files", "*.json"), ("All Files", "*.*")],
            )
        if not filepath:
            return
        try:
            self._cancel_pending_ai()
            self.engine.load_game(filepath)
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            self._set_status(f"Invalid save file: {exc}", STATUS_ERROR)
            messagebox.showerror("Load Error", f"Could not load save file:\n{exc}")
            return

        self.board_size_var.set(self._get_board_size())
        self.initial_walls_var.set(self._get_initial_walls())
        self._hover_wall = None
        self._hover_cell = None
        self._wall_validity_cache.clear()
        self._init_ai_if_needed()
        self._sync_move_log_from_engine()

        winner = self.engine.get_winner()
        if winner is not None:
            self._set_status(
                f"Loaded game ({self._get_board_size()}x{self._get_board_size()}). "
                f"Winner: {self._player_name(winner)}!",
                STATUS_WIN,
            )
        else:
            p = self.engine.get_current_player()
            self._set_status(
                f"Loaded game ({self._get_board_size()}x{self._get_board_size()}). "
                f"{self._player_name(p)} to move.",
                STATUS_INFO,
            )
        self._redraw()

        # If loading a HvC game where it's the Computer's turn, resume AI automatically
        if (
            self.mode_var.get() == "HvC"
            and not self.engine.is_game_over()
            and self.engine.get_current_player() == 1
        ):
            self._start_ai_turn()

    def _is_wall_valid_cached(self, r: int, c: int, orient: Orientation) -> bool:
        turn = self.engine.get_snapshot().turn_count
        key = (r, c, orient, turn)
        if key not in self._wall_validity_cache:
            if len(self._wall_validity_cache) > 256:
                self._wall_validity_cache.clear()
            self._wall_validity_cache[key] = self.engine.is_valid_move(Move.wall(r, c, orient))
        return self._wall_validity_cache[key]

    def _cancel_pending_ai(self) -> None:
        """Invalidate any in-flight background AI computation."""
        self._ai_request_id += 1
        self.ai_thinking = False

    def _reset_game(self) -> None:
        self._cancel_pending_ai()
        self.engine.reset()
        self._hover_wall = None
        self._hover_cell = None
        self._last_move = None
        self._wall_validity_cache.clear()
        self._clear_move_log()
        self._init_ai_if_needed()
        self.telemetry_var.set(
            "AI ready." if self.mode_var.get() == "HvC" else "Human vs Human mode."
        )
        self._set_status("New game started! Player 1 (Blue) to move.", STATUS_INFO)
        self._redraw()

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------
    def _redraw(self) -> None:
        self._recompute_geometry()
        self.canvas.configure(width=self.board_px, height=self.board_px)
        self.canvas.delete("all")

        snap = self.engine.get_snapshot()
        n = self._get_board_size()

        self._update_scoreboard(snap)
        self._update_bonus_buttons()

        # Draw column (A..I) and row (1..N) labels
        for i in range(n):
            x1, y1, x2, y2 = self._cell_bounds(0, i)
            col_label = chr(ord("A") + i)
            self.canvas.create_text(
                (x1 + x2) / 2,
                self.MARGIN / 2,
                text=col_label,
                fill=TEXT_MUTED,
                font=("Segoe UI", 9, "bold"),
            )
            rx1, ry1, rx2, ry2 = self._cell_bounds(i, 0)
            self.canvas.create_text(
                self.MARGIN / 2,
                (ry1 + ry2) / 2,
                text=str(i + 1),
                fill=TEXT_MUTED,
                font=("Segoe UI", 9, "bold"),
            )

        # Determine legal pawn moves for highlighting
        legal_pawn_targets: set[tuple[int, int]] = set()
        is_human_turn = not (self.mode_var.get() == "HvC" and snap.current_player == 1)
        if not self.engine.is_game_over() and not self.ai_thinking and is_human_turn:
            if self.action_var.get() == "pawn":
                legal_pawn_targets = {(m.row, m.col) for m in self.engine.get_legal_pawn_moves()}

        # Draw board cells
        for r in range(n):
            for c in range(n):
                x1, y1, x2, y2 = self._cell_bounds(r, c)
                if (r, c) in legal_pawn_targets:
                    fill = CELL_HOVER if self._hover_cell == (r, c) else CELL_LEGAL
                elif r == 0:
                    fill = CELL_GOAL_P1
                elif r == n - 1:
                    fill = CELL_GOAL_P0
                else:
                    fill = CELL_DEFAULT if (r + c) % 2 == 0 else CELL_ALT

                self.canvas.create_rectangle(
                    x1, y1, x2, y2, fill=fill, outline=CELL_OUTLINE, width=1
                )

                if (r, c) in legal_pawn_targets:
                    cx = (x1 + x2) / 2
                    cy = (y1 + y2) / 2
                    rad = max(5, self.cell_size // 6)
                    self.canvas.create_oval(
                        cx - rad, cy - rad, cx + rad, cy + rad,
                        fill="#059669", outline="#FFFFFF", width=1,
                    )

        # Draw placed walls (highlight the most recently placed wall)
        last_wall_tuple = (
            (self._last_move.row, self._last_move.col, self._last_move.orientation)
            if self._last_move is not None and self._last_move.kind == "wall"
            else None
        )
        for wr, wc, orient in snap.placed_walls:
            if (wr, wc, orient) == last_wall_tuple:
                self._draw_wall(wr, wc, orient, fill=WALL_LAST, outline=WALL_BORDER)
            else:
                self._draw_wall(wr, wc, orient, fill=WALL_PLACED, outline=WALL_BORDER)

        # Draw live wall hover preview (green if legal, red if illegal)
        if (
            self._hover_wall is not None
            and not self.engine.is_game_over()
            and not self.ai_thinking
            and is_human_turn
            and self.action_var.get() in ("wall_H", "wall_V")
        ):
            hr, hc, horient = self._hover_wall
            ok = self._is_wall_valid_cached(hr, hc, horient)
            self._draw_wall(
                hr,
                hc,
                horient,
                fill=WALL_PREVIEW_OK if ok else WALL_PREVIEW_BAD,
                outline="#FFFFFF" if ok else "#7F1D1D",
                stipple="gray50",
            )

        # Highlight last pawn move destination
        if self._last_move is not None and self._last_move.kind == "pawn":
            lx1, ly1, lx2, ly2 = self._cell_bounds(self._last_move.row, self._last_move.col)
            self.canvas.create_rectangle(
                lx1 + 2, ly1 + 2, lx2 - 2, ly2 - 2,
                outline=LAST_PAWN_RING, width=2,
            )

        # Draw pawns
        pawn_specs = (
            (PAWN_P0, PAWN_P0_LIGHT, "1"),
            (PAWN_P1, PAWN_P1_LIGHT, "AI" if self.mode_var.get() == "HvC" else "2"),
        )
        for idx, (pr, pc) in enumerate(snap.pawns):
            x1, y1, x2, y2 = self._cell_bounds(pr, pc)
            pad = max(6, self.cell_size // 6)
            base_color, ring_color, badge = pawn_specs[idx]

            # Active turn highlight ring
            if snap.winner is None and snap.current_player == idx:
                self.canvas.create_oval(
                    x1 + pad - 3, y1 + pad - 3, x2 - pad + 3, y2 - pad + 3,
                    outline=ring_color, width=3,
                )

            # Drop shadow + pawn circle + label
            self.canvas.create_oval(
                x1 + pad + 2, y1 + pad + 2, x2 - pad + 2, y2 - pad + 2,
                fill="#0F172A", outline="",
            )
            self.canvas.create_oval(
                x1 + pad, y1 + pad, x2 - pad, y2 - pad,
                fill=base_color, outline="#FFFFFF", width=2,
            )
            self.canvas.create_text(
                (x1 + x2) / 2,
                (y1 + y2) / 2,
                text=badge,
                fill="#FFFFFF",
                font=("Segoe UI", max(8, self.cell_size // 5), "bold"),
            )

    def _update_scoreboard(self, snap) -> None:
        p0_dist = self.engine.get_shortest_path_length(0)
        p1_dist = self.engine.get_shortest_path_length(1)

        self.p0_title.configure(text="Player 1 (Blue)  ↓  Goal: Bottom")
        p1_label = (
            f"Computer ({self.level_var.get().title()})  ↑  Goal: Top"
            if self.mode_var.get() == "HvC"
            else "Player 2 (Coral)  ↑  Goal: Top"
        )
        self.p1_title.configure(text=p1_label)

        self.p0_info.configure(
            text=f"Walls left: {snap.walls_left[0]}   |   Shortest path: {p0_dist}"
        )
        self.p1_info.configure(
            text=f"Walls left: {snap.walls_left[1]}   |   Shortest path: {p1_dist}"
        )

        p0_active = snap.winner is None and snap.current_player == 0
        p1_active = snap.winner is None and snap.current_player == 1
        self.p0_frame.configure(
            highlightbackground=PAWN_P0_LIGHT if p0_active else BORDER_SUBTLE
        )
        self.p1_frame.configure(
            highlightbackground=PAWN_P1_LIGHT if p1_active else BORDER_SUBTLE
        )

    def _draw_wall(
        self,
        r: int,
        c: int,
        orient: Orientation,
        fill: str,
        outline: str = "",
        stipple: str = "",
    ) -> None:
        x1, y1, x2, y2 = self._cell_bounds(r, c)
        if orient == "H":
            wx1 = x1 + 1
            wy1 = y2 + 1
            wx2 = x2 + self.gap_size + self.cell_size - 1
            wy2 = y2 + self.gap_size - 1
        else:
            wx1 = x2 + 1
            wy1 = y1 + 1
            wx2 = x2 + self.gap_size - 1
            wy2 = y2 + self.gap_size + self.cell_size - 1
        self.canvas.create_rectangle(
            wx1, wy1, wx2, wy2, fill=fill, outline=outline, width=1 if outline else 0, stipple=stipple
        )

    # ------------------------------------------------------------------
    # Input Handling
    # ------------------------------------------------------------------
    def _pixel_to_cell(self, x: int, y: int) -> Optional[tuple[int, int]]:
        n = self._get_board_size()
        step = self.cell_size + self.gap_size
        rx = x - self.MARGIN
        ry = y - self.MARGIN
        if rx < 0 or ry < 0:
            return None
        col = rx // step
        row = ry // step
        if 0 <= row < n and 0 <= col < n:
            return int(row), int(col)
        return None

    def _pixel_to_wall_slot(self, x: int, y: int, orient: Orientation) -> Optional[tuple[int, int]]:
        wg = self._get_wall_grid_size()
        if wg <= 0:
            return None
        step = self.cell_size + self.gap_size
        # Offset by half a cell so clicking near a gap snaps to the closest anchor
        if orient == "H":
            row = int(round((y - self.MARGIN - self.cell_size) / step))
            col = int((x - self.MARGIN) // step)
        else:
            row = int((y - self.MARGIN) // step)
            col = int(round((x - self.MARGIN - self.cell_size) / step))
        row = max(0, min(row, wg - 1))
        col = max(0, min(col, wg - 1))
        return row, col

    def _on_right_click(self, event: tk.Event) -> None:
        """Toggle between horizontal and vertical wall placement on right-click."""
        if self.action_var.get() == "wall_H":
            self.action_var.set("wall_V")
        elif self.action_var.get() == "wall_V":
            self.action_var.set("wall_H")
        else:
            self.action_var.set("wall_H")
        self._on_canvas_motion(event)

    def _on_canvas_motion(self, event: tk.Event) -> None:
        if self.engine.is_game_over() or self.ai_thinking:
            return
        if self.mode_var.get() == "HvC" and self.engine.get_current_player() == 1:
            return

        action = self.action_var.get()
        if action in ("wall_H", "wall_V"):
            orient: Orientation = "H" if action == "wall_H" else "V"
            slot = self._pixel_to_wall_slot(event.x, event.y, orient)
            new_hover = (slot[0], slot[1], orient) if slot is not None else None
            if new_hover != self._hover_wall or self._hover_cell is not None:
                self._hover_wall = new_hover
                self._hover_cell = None
                self._redraw()
        else:
            cell = self._pixel_to_cell(event.x, event.y)
            if cell != self._hover_cell or self._hover_wall is not None:
                self._hover_cell = cell
                self._hover_wall = None
                self._redraw()

    def _on_canvas_leave(self, _event: tk.Event) -> None:
        if self._hover_wall is not None or self._hover_cell is not None:
            self._hover_wall = None
            self._hover_cell = None
            self._redraw()

    def _on_canvas_click(self, event: tk.Event) -> None:
        if self.engine.is_game_over() or self.ai_thinking:
            return
        if self.mode_var.get() == "HvC" and self.engine.get_current_player() == 1:
            return

        action = self.action_var.get()
        move: Optional[Move] = None

        if action == "pawn":
            cell = self._pixel_to_cell(event.x, event.y)
            if cell is not None:
                move = Move.pawn(cell[0], cell[1])
        elif action in ("wall_H", "wall_V"):
            orient: Orientation = "H" if action == "wall_H" else "V"
            slot = self._pixel_to_wall_slot(event.x, event.y, orient)
            if slot is not None:
                move = Move.wall(slot[0], slot[1], orient)

        mover = self.engine.get_current_player()
        if move is None or not self.engine.apply_move(move):
            self._report_invalid_move(action)
            return

        self._last_move = move
        self._hover_wall = None
        self._hover_cell = None
        self._wall_validity_cache.clear()
        self._append_move_log(mover, move)
        self._after_move_update()

    def _report_invalid_move(self, action: str) -> None:
        p = self.engine.get_current_player()
        if action in ("wall_H", "wall_V"):
            if self.engine.get_walls_left(p) <= 0:
                self._set_status("Invalid move: you have 0 walls remaining!", STATUS_ERROR)
            else:
                self._set_status(
                    "Invalid wall: overlaps/crosses another wall or blocks a player's path!",
                    STATUS_ERROR,
                )
        else:
            self._set_status(
                "Invalid pawn move: select one of the highlighted green squares.",
                STATUS_ERROR,
            )

    def _after_move_update(self) -> None:
        self._redraw()
        winner = self.engine.get_winner()
        if winner is not None:
            self._set_status(f"Game Over! {self._player_name(winner)} wins!", STATUS_WIN)
            return

        if self.mode_var.get() == "HvC" and self.engine.get_current_player() == 1:
            self._start_ai_turn()
        else:
            p = self.engine.get_current_player()
            self._set_status(f"{self._player_name(p)} to move.", STATUS_INFO)

    def _start_ai_turn(self) -> None:
        if self.ai_agent is None:
            self.ai_agent = self.ai_factory(self.level_var.get())  # type: ignore[arg-type]

        self._ai_request_id += 1
        req_id = self._ai_request_id
        self.ai_thinking = True
        self._set_status(
            f"Computer ({self.level_var.get().title()}) is thinking...", STATUS_INFO
        )
        self.telemetry_var.set(f"Searching ({self.level_var.get().title()})...")
        self._redraw()

        # Run AI on a cloned board inside a daemon worker thread so UI stays responsive.
        # Results are passed back via a thread-safe Queue polled on the Tk main thread.
        board_copy = self.engine.clone()
        agent = self.ai_agent

        def worker() -> None:
            try:
                move, stats = agent.choose_move(board_copy)
                hits = int(getattr(agent, "last_hits", 0))
                cutoffs = int(getattr(agent, "last_cutoffs", 0))
                self._ai_queue.put((req_id, move, stats, hits, cutoffs, None))
            except Exception as exc:
                self._ai_queue.put((req_id, None, None, 0, 0, exc))

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(25, self._poll_ai_queue)

    def _poll_ai_queue(self) -> None:
        try:
            while True:
                item = self._ai_queue.get_nowait()
                self._finish_ai_turn(*item)
        except queue.Empty:
            pass

        if self.ai_thinking:
            self.root.after(25, self._poll_ai_queue)

    def _finish_ai_turn(
        self,
        req_id: int,
        move: Optional[Move],
        stats: Optional[SearchStats],
        hits: int,
        cutoffs: int,
        error: Optional[Exception],
    ) -> None:
        # Discard stale result if user reset/undid/loaded while AI was searching
        if req_id != self._ai_request_id:
            return

        self.ai_thinking = False
        if error is not None or move is None or stats is None:
            self._set_status(f"AI error: {error}", STATUS_ERROR)
            self._redraw()
            return

        mover = self.engine.get_current_player()
        if not self.engine.apply_move(move):
            self._set_status(f"AI returned illegal move: {move}", STATUS_ERROR)
            self._redraw()
            return

        self._last_move = move
        self._wall_validity_cache.clear()
        self._append_move_log(mover, move)

        extra = f"\nTT hits: {hits}  |  Cutoffs: {cutoffs}" if (hits or cutoffs) else ""
        self.telemetry_var.set(
            f"Algo: {stats.algorithm}\n"
            f"Depth: {stats.depth_reached}  |  Nodes: {stats.nodes_explored:,}\n"
            f"Time: {stats.elapsed_sec:.3f}s / {HARD_AI_TIME_LIMIT_SEC:.1f}s{extra}"
        )

        self._redraw()
        winner = self.engine.get_winner()
        if winner is not None:
            self._set_status(
                f"Game Over! {self._player_name(winner)} wins! "
                f"(last move: {stats.elapsed_sec:.2f}s)",
                STATUS_WIN,
            )
        else:
            desc = self._format_move(mover, move)
            self._set_status(
                f"Computer played {desc} in {stats.elapsed_sec:.2f}s. Your turn!",
                STATUS_INFO,
            )

    def run(self) -> None:
        self.root.mainloop()
