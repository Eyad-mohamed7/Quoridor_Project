"""
contracts.py - FROZEN SHARED INTERFACE CONTRACT
================================================
Owner: ALL 3 TEAM MEMBERS (Do NOT edit without team agreement!)

This file defines the exact data structures and method signatures shared across:
  - Member 1: engine.py      (Game Rules & Path-Finding)
  - Member 2: ai.py          (AI Levels, Evaluation & Experiments)
  - Member 3: gui.py         (Graphical User Interface)

COORDINATE CONVENTION (Standardized for everyone):
--------------------------------------------------
1. Board Grid: 9x9 squares, indexed by (row, col) where row in 0..8, col in 0..8.
   - Player 0 starts at (0, 4) [top center]    -> Goal: reach any square on row == 8.
   - Player 1 starts at (8, 4) [bottom center] -> Goal: reach any square on row == 0.

2. Walls: 10 walls per player. Each wall is 2 squares long and lies between squares.
   Represented by (row, col, orientation) where row in 0..7, col in 0..7,
   and orientation is "H" (horizontal) or "V" (vertical):
   - Horizontal wall ("H", r, c):
       Lies between row r and row r+1, spanning columns c and c+1.
       Blocks movement between: (r, c) <-> (r+1, c)  AND  (r, c+1) <-> (r+1, c+1).
   - Vertical wall ("V", r, c):
       Lies between col c and col c+1, spanning rows r and r+1.
       Blocks movement between: (r, c) <-> (r, c+1)  AND  (r+1, c) <-> (r+1, c+1).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal, Optional

BOARD_SIZE: int = 9
WALL_GRID_SIZE: int = BOARD_SIZE - 1  # 8x8 possible wall anchor positions (0..7)
INITIAL_WALLS: int = 10
HARD_AI_TIME_LIMIT_SEC: float = 2.0

MoveKind = Literal["pawn", "wall"]
Orientation = Literal["H", "V"]
Difficulty = Literal["random", "greedy", "easy", "medium", "hard"]


@dataclass(frozen=True)
class Move:
    """Immutable move object passed between Engine, AI, and GUI."""

    kind: MoveKind
    row: int
    col: int
    orientation: Optional[Orientation] = None  # Required when kind == "wall"

    def __post_init__(self) -> None:
        if self.kind == "pawn" and self.orientation is not None:
            raise ValueError("Pawn moves must have orientation=None.")
        if self.kind == "wall" and self.orientation not in ("H", "V"):
            raise ValueError("Wall moves must have orientation 'H' or 'V'.")

    @staticmethod
    def pawn(row: int, col: int) -> "Move":
        return Move(kind="pawn", row=row, col=col)

    @staticmethod
    def wall(row: int, col: int, orientation: Orientation) -> "Move":
        return Move(kind="wall", row=row, col=col, orientation=orientation)


@dataclass(frozen=True)
class BoardSnapshot:
    """Read-only state bundle for easy rendering by Member 3 (GUI)."""

    pawns: tuple[tuple[int, int], tuple[int, int]]  # (p0_pos, p1_pos)
    walls_left: tuple[int, int]                     # (p0_walls, p1_walls)
    placed_walls: tuple[tuple[int, int, Orientation], ...]
    current_player: int                             # 0 or 1
    winner: Optional[int]                           # None, 0, or 1
    turn_count: int


@dataclass
class SearchStats:
    """Telemetry returned by Member 2 (AI) for logging, GUI display, and report experiments."""

    nodes_explored: int = 0
    depth_reached: int = 0
    elapsed_sec: float = 0.0
    score: float = 0.0
    algorithm: str = ""


class QuoridorEngineInterface(ABC):
    """Abstract contract implemented by StubQuoridorEngine (stubs.py) and QuoridorEngine (engine.py)."""

    @abstractmethod
    def reset(self) -> None:
        """Reset the game to the standard starting state."""

    @abstractmethod
    def clone(self) -> "QuoridorEngineInterface":
        """Return an independent copy of the engine state (used heavily by AI search)."""

    @abstractmethod
    def get_current_player(self) -> int:
        """Return 0 or 1."""

    @abstractmethod
    def get_pawn_position(self, player: int) -> tuple[int, int]:
        """Return (row, col) for the given player (0 or 1)."""

    @abstractmethod
    def get_goal_row(self, player: int) -> int:
        """Return goal row: 8 for player 0, 0 for player 1."""

    @abstractmethod
    def get_walls_left(self, player: int) -> int:
        """Return remaining walls (0..10) for the given player."""

    @abstractmethod
    def get_placed_walls(self) -> list[tuple[int, int, Orientation]]:
        """Return list of placed walls as (row, col, orientation)."""

    @abstractmethod
    def get_legal_pawn_moves(self, player: Optional[int] = None) -> list[Move]:
        """Return all legal pawn moves (including orthogonal & diagonal jumps) for player."""

    @abstractmethod
    def get_legal_wall_moves(self, player: Optional[int] = None) -> list[Move]:
        """Return all legal wall placements (no overlap/crossing, path rule preserved)."""

    @abstractmethod
    def get_legal_moves(self, player: Optional[int] = None) -> list[Move]:
        """Return all legal moves (pawn moves + wall moves) for player."""

    @abstractmethod
    def is_valid_move(self, move: Move) -> bool:
        """Return True if `move` is legal for the current player."""

    @abstractmethod
    def apply_move(self, move: Move) -> bool:
        """
        Validate and apply `move` for the current player.
        Returns True if applied successfully, False if illegal or game already over.
        """

    @abstractmethod
    def is_game_over(self) -> bool:
        """Return True if either player has reached their goal row."""

    @abstractmethod
    def get_winner(self) -> Optional[int]:
        """Return 0, 1, or None if the game is still in progress."""

    @abstractmethod
    def get_shortest_path_length(self, player: int) -> Optional[int]:
        """
        Return the minimum number of steps for `player` to reach their goal row
        using BFS or A*, or None if no path exists.
        """

    @abstractmethod
    def get_snapshot(self) -> BoardSnapshot:
        """Return an immutable BoardSnapshot for GUI rendering."""


class QuoridorAIInterface(ABC):
    """Abstract contract implemented by StubQuoridorAI (stubs.py) and all AI levels (ai.py)."""

    @abstractmethod
    def choose_move(self, engine: QuoridorEngineInterface) -> tuple[Move, SearchStats]:
        """
        Choose a legal move for engine.get_current_player() without mutating `engine`.
        Returns (chosen_move, SearchStats).
        """
