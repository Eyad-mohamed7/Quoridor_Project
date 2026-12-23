"""
engine.py - MEMBER 1: GAME ENGINE, RULES & PATH-FINDING
=======================================================
Simple, clean implementation of the 2-player Quoridor ruleset
for CSE472s (Fall 2026), following contracts.py.

Bonus features supported:
  - Custom board sizes and wall counts
  - Undo and redo move history
  - Game state saving and loading (JSON)
"""

from __future__ import annotations

import json
from collections import deque
from typing import Any, Optional

from contracts import (
    BOARD_SIZE,
    INITIAL_WALLS,
    BoardSnapshot,
    Move,
    Orientation,
    QuoridorEngineInterface,
)

# The 4 orthogonal movement directions: up, down, left, right
DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))

# History entry: (move, previous_pawn_pos_or_None, previous_winner)
HistoryEntry = tuple[Move, Optional[tuple[int, int]], Optional[int]]


class QuoridorEngine(QuoridorEngineInterface):
    """Complete 2-player Quoridor rules engine with BFS path-rule validation."""

    def __init__(
        self,
        board_size: int = BOARD_SIZE,
        initial_walls: int = INITIAL_WALLS,
    ) -> None:
        self._validate_config(board_size, initial_walls)
        self._board_size: int = board_size
        self._wall_grid_size: int = board_size - 1
        self._initial_walls: int = initial_walls
        self.reset()

    def _validate_config(self, board_size: int, initial_walls: int) -> None:
        if board_size < 3:
            raise ValueError("Board size must be at least 3.")
        if initial_walls < 0:
            raise ValueError("Initial wall count cannot be negative.")

    def configure(self, board_size: int, initial_walls: int) -> None:
        """Update board size and wall count, then reset the game."""
        self._validate_config(board_size, initial_walls)
        self._board_size = board_size
        self._wall_grid_size = board_size - 1
        self._initial_walls = initial_walls
        self.reset()

    def reset(self) -> None:
        """Reset board to starting positions and configured wall counts."""
        start_col = self._board_size // 2
        self._pawns: list[tuple[int, int]] = [
            (0, start_col),
            (self._board_size - 1, start_col),
        ]
        self._walls_left: list[int] = [self._initial_walls, self._initial_walls]
        self._placed_walls: set[tuple[int, int, Orientation]] = set()
        # Stores both (a, b) and (b, a) for every wall-blocked step between adjacent cells
        self._blocked_edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()
        self._current_player: int = 0
        self._winner: Optional[int] = None
        self._turn_count: int = 0
        self._history: list[HistoryEntry] = []
        self._redo_stack: list[Move] = []

    def clone(self) -> "QuoridorEngine":
        """Return a fast, independent copy of the current game state."""
        copy = QuoridorEngine.__new__(QuoridorEngine)
        copy._board_size = self._board_size
        copy._wall_grid_size = self._wall_grid_size
        copy._initial_walls = self._initial_walls
        copy._pawns = list(self._pawns)
        copy._walls_left = list(self._walls_left)
        copy._placed_walls = set(self._placed_walls)
        copy._blocked_edges = set(self._blocked_edges)
        copy._current_player = self._current_player
        copy._winner = self._winner
        copy._turn_count = self._turn_count
        copy._history = list(self._history)
        copy._redo_stack = list(self._redo_stack)
        return copy

    # ------------------------------------------------------------------
    # Basic Getters
    # ------------------------------------------------------------------
    def get_board_size(self) -> int:
        return self._board_size

    def get_initial_walls(self) -> int:
        return self._initial_walls

    def get_current_player(self) -> int:
        return self._current_player

    def get_pawn_position(self, player: int) -> tuple[int, int]:
        return self._pawns[player]

    def get_goal_row(self, player: int) -> int:
        return self._board_size - 1 if player == 0 else 0

    def get_walls_left(self, player: int) -> int:
        return self._walls_left[player]

    def get_placed_walls(self) -> list[tuple[int, int, Orientation]]:
        return sorted(self._placed_walls)

    def is_game_over(self) -> bool:
        return self._winner is not None

    def get_winner(self) -> Optional[int]:
        return self._winner

    def get_snapshot(self) -> BoardSnapshot:
        return BoardSnapshot(
            pawns=(self._pawns[0], self._pawns[1]),
            walls_left=(self._walls_left[0], self._walls_left[1]),
            placed_walls=tuple(self.get_placed_walls()),
            current_player=self._current_player,
            winner=self._winner,
            turn_count=self._turn_count,
        )

    # ------------------------------------------------------------------
    # Helper Methods (Board & Wall Geometry)
    # ------------------------------------------------------------------
    def _in_bounds(self, r: int, c: int) -> bool:
        """Check if (r, c) is a valid square on the board."""
        return 0 <= r < self._board_size and 0 <= c < self._board_size

    def _is_edge_blocked(self, a: tuple[int, int], b: tuple[int, int]) -> bool:
        """Check if a wall blocks moving directly between adjacent squares a and b."""
        return (a, b) in self._blocked_edges

    def _wall_to_edges(
        self, r: int, c: int, orientation: Orientation
    ) -> list[tuple[tuple[int, int], tuple[int, int]]]:
        """Return the 2 square-to-square edges blocked by a 2-square wall."""
        if orientation == "H":
            return [
                ((r, c), (r + 1, c)),
                ((r, c + 1), (r + 1, c + 1)),
            ]
        return [
            ((r, c), (r, c + 1)),
            ((r + 1, c), (r + 1, c + 1)),
        ]

    def _add_wall_edges(self, r: int, c: int, orientation: Orientation) -> None:
        """Mark both directions of the wall's 2 edges as blocked."""
        for a, b in self._wall_to_edges(r, c, orientation):
            self._blocked_edges.add((a, b))
            self._blocked_edges.add((b, a))

    def _remove_wall_edges(self, r: int, c: int, orientation: Orientation) -> None:
        """Remove a temporarily added wall's edges."""
        for a, b in self._wall_to_edges(r, c, orientation):
            self._blocked_edges.discard((a, b))
            self._blocked_edges.discard((b, a))

    # ------------------------------------------------------------------
    # Pawn Movement & Jumping Rules
    # ------------------------------------------------------------------
    def get_legal_pawn_moves(self, player: Optional[int] = None) -> list[Move]:
        """Return all legal pawn moves, including straight and diagonal jumps."""
        if self._winner is not None:
            return []

        p = self._current_player if player is None else player
        r, c = self._pawns[p]
        opp = self._pawns[1 - p]
        moves: list[Move] = []

        for dr, dc in DIRECTIONS:
            nr, nc = r + dr, c + dc

            # Cannot leave the board or cross a wall
            if not self._in_bounds(nr, nc) or self._is_edge_blocked((r, c), (nr, nc)):
                continue

            # Case 1: Empty adjacent square -> normal orthogonal move
            if (nr, nc) != opp:
                moves.append(Move.pawn(nr, nc))
                continue

            # Case 2: Adjacent square has the opponent -> try straight jump
            jr, jc = nr + dr, nc + dc
            if self._in_bounds(jr, jc) and not self._is_edge_blocked((nr, nc), (jr, jc)):
                moves.append(Move.pawn(jr, jc))
            else:
                # Case 3: Straight jump blocked by wall or board edge -> diagonal jumps
                side_dirs = ((0, -1), (0, 1)) if dr != 0 else ((-1, 0), (1, 0))
                for sdr, sdc in side_dirs:
                    sr, sc = nr + sdr, nc + sdc
                    if self._in_bounds(sr, sc) and not self._is_edge_blocked((nr, nc), (sr, sc)):
                        moves.append(Move.pawn(sr, sc))

        return moves

    # ------------------------------------------------------------------
    # Wall Placement & Path Rule (BFS)
    # ------------------------------------------------------------------
    def _wall_geometrically_valid(self, r: int, c: int, orientation: Orientation) -> bool:
        """Check wall is in bounds and does not duplicate, cross, or overlap another wall."""
        if not (0 <= r < self._wall_grid_size and 0 <= c < self._wall_grid_size):
            return False

        # 1. Exact duplicate or crossing at the same center point
        other: Orientation = "V" if orientation == "H" else "H"
        if (r, c, orientation) in self._placed_walls or (r, c, other) in self._placed_walls:
            return False

        # 2. Half-overlapping with a neighboring wall of the same orientation
        if orientation == "H":
            if (r, c - 1, "H") in self._placed_walls or (r, c + 1, "H") in self._placed_walls:
                return False
        else:
            if (r - 1, c, "V") in self._placed_walls or (r + 1, c, "V") in self._placed_walls:
                return False

        return True

    def _preserves_paths(self, r: int, c: int, orientation: Orientation) -> bool:
        """Temporarily place the wall and verify BOTH players still have a path to goal."""
        self._add_wall_edges(r, c, orientation)
        try:
            p0_has_path = self.get_shortest_path_length(0) is not None
            p1_has_path = self.get_shortest_path_length(1) is not None
            return p0_has_path and p1_has_path
        finally:
            self._remove_wall_edges(r, c, orientation)

    def get_legal_wall_moves(self, player: Optional[int] = None) -> list[Move]:
        """Return all legal wall placements for the player."""
        if self._winner is not None:
            return []

        p = self._current_player if player is None else player
        if self._walls_left[p] <= 0:
            return []

        moves: list[Move] = []
        for r in range(self._wall_grid_size):
            for c in range(self._wall_grid_size):
                for orient in ("H", "V"):
                    if self._wall_geometrically_valid(r, c, orient) and self._preserves_paths(r, c, orient):
                        moves.append(Move.wall(r, c, orient))
        return moves

    def get_legal_moves(self, player: Optional[int] = None) -> list[Move]:
        return self.get_legal_pawn_moves(player) + self.get_legal_wall_moves(player)

    def is_valid_move(self, move: Move) -> bool:
        """Return True if `move` is legal for the current player."""
        if self._winner is not None:
            return False

        if move.kind == "pawn":
            return move in self.get_legal_pawn_moves()

        if move.kind == "wall" and move.orientation is not None:
            return (
                self._walls_left[self._current_player] > 0
                and self._wall_geometrically_valid(move.row, move.col, move.orientation)
                and self._preserves_paths(move.row, move.col, move.orientation)
            )

        return False

    def _execute_move(self, move: Move, clear_redo: bool) -> None:
        """Apply an already-validated move and record it for undo/redo."""
        p = self._current_player
        prev_winner = self._winner
        prev_pawn_pos: Optional[tuple[int, int]] = None

        if move.kind == "pawn":
            prev_pawn_pos = self._pawns[p]
            self._pawns[p] = (move.row, move.col)
            if move.row == self.get_goal_row(p):
                self._winner = p
        else:
            assert move.orientation is not None
            self._placed_walls.add((move.row, move.col, move.orientation))
            self._add_wall_edges(move.row, move.col, move.orientation)
            self._walls_left[p] -= 1

        self._history.append((move, prev_pawn_pos, prev_winner))
        if clear_redo:
            self._redo_stack.clear()

        self._turn_count += 1
        self._current_player = 1 - p

    def apply_move(self, move: Move) -> bool:
        """Validate and apply a move, check for a winner, and switch turns."""
        if not self.is_valid_move(move):
            return False
        self._execute_move(move, clear_redo=True)
        return True

    # ------------------------------------------------------------------
    # Bonus: Undo & Redo
    # ------------------------------------------------------------------
    def can_undo(self) -> bool:
        """Return True if at least one move can be undone."""
        return len(self._history) > 0

    def can_redo(self) -> bool:
        """Return True if at least one undone move can be redone."""
        return len(self._redo_stack) > 0

    def undo(self) -> bool:
        """Undo the most recent move. Returns True if a move was undone."""
        if not self._history:
            return False

        move, prev_pawn_pos, prev_winner = self._history.pop()
        self._current_player = 1 - self._current_player
        p = self._current_player

        if move.kind == "pawn":
            assert prev_pawn_pos is not None
            self._pawns[p] = prev_pawn_pos
        else:
            assert move.orientation is not None
            self._placed_walls.remove((move.row, move.col, move.orientation))
            self._remove_wall_edges(move.row, move.col, move.orientation)
            self._walls_left[p] += 1

        self._winner = prev_winner
        self._turn_count -= 1
        self._redo_stack.append(move)
        return True

    def redo(self) -> bool:
        """Redo the most recently undone move. Returns True if a move was redone."""
        if not self._redo_stack:
            return False

        move = self._redo_stack.pop()
        self._execute_move(move, clear_redo=False)
        return True

    # ------------------------------------------------------------------
    # Bonus: Game State Save & Load (JSON)
    # ------------------------------------------------------------------
    @staticmethod
    def _move_to_dict(move: Move) -> dict[str, Any]:
        return {
            "kind": move.kind,
            "row": move.row,
            "col": move.col,
            "orientation": move.orientation,
        }

    @staticmethod
    def _move_from_dict(data: dict[str, Any]) -> Move:
        return Move(
            kind=data["kind"],
            row=int(data["row"]),
            col=int(data["col"]),
            orientation=data.get("orientation"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize the full game state (including undo/redo stacks) to a dictionary."""
        return {
            "board_size": self._board_size,
            "initial_walls": self._initial_walls,
            "pawns": [[r, c] for r, c in self._pawns],
            "walls_left": list(self._walls_left),
            "placed_walls": [[r, c, orient] for r, c, orient in self.get_placed_walls()],
            "current_player": self._current_player,
            "winner": self._winner,
            "turn_count": self._turn_count,
            "history": [
                {
                    "move": self._move_to_dict(mv),
                    "prev_pawn_pos": list(prev_pos) if prev_pos is not None else None,
                    "prev_winner": prev_win,
                }
                for mv, prev_pos, prev_win in self._history
            ],
            "redo_stack": [self._move_to_dict(mv) for mv in self._redo_stack],
        }

    def load_from_dict(self, data: dict[str, Any]) -> None:
        """Validate and restore full game state from a dictionary."""
        board_size = int(data["board_size"])
        initial_walls = int(data["initial_walls"])
        self._validate_config(board_size, initial_walls)

        pawns_raw = data["pawns"]
        walls_left_raw = data["walls_left"]
        if len(pawns_raw) != 2 or len(walls_left_raw) != 2:
            raise ValueError("Saved state must contain exactly 2 players.")

        pawns = [(int(p[0]), int(p[1])) for p in pawns_raw]
        if pawns[0] == pawns[1]:
            raise ValueError("Pawns cannot occupy the same square.")
        for r, c in pawns:
            if not (0 <= r < board_size and 0 <= c < board_size):
                raise ValueError(f"Pawn position {(r, c)} is out of bounds.")

        walls_left = [int(w) for w in walls_left_raw]
        if any(w < 0 for w in walls_left):
            raise ValueError("Remaining walls cannot be negative.")

        current_player = int(data["current_player"])
        if current_player not in (0, 1):
            raise ValueError("current_player must be 0 or 1.")

        winner = data.get("winner")
        if winner is not None and winner not in (0, 1):
            raise ValueError("winner must be None, 0, or 1.")

        # Build a temporary engine to validate all walls and path rules safely
        temp = QuoridorEngine(board_size=board_size, initial_walls=initial_walls)
        temp._pawns = pawns
        temp._walls_left = walls_left
        temp._current_player = current_player
        temp._winner = winner
        temp._turn_count = int(data.get("turn_count", 0))

        for entry in data.get("placed_walls", []):
            wr, wc, orient = int(entry[0]), int(entry[1]), entry[2]
            if orient not in ("H", "V") or not temp._wall_geometrically_valid(wr, wc, orient):
                raise ValueError(f"Invalid wall in saved state: {(wr, wc, orient)}")
            temp._placed_walls.add((wr, wc, orient))
            temp._add_wall_edges(wr, wc, orient)

        if temp.get_shortest_path_length(0) is None or temp.get_shortest_path_length(1) is None:
            raise ValueError("Saved board violates the path rule.")

        for item in data.get("history", []):
            mv = self._move_from_dict(item["move"])
            prev_pos_raw = item.get("prev_pawn_pos")
            prev_pos = (int(prev_pos_raw[0]), int(prev_pos_raw[1])) if prev_pos_raw is not None else None
            temp._history.append((mv, prev_pos, item.get("prev_winner")))

        for item in data.get("redo_stack", []):
            temp._redo_stack.append(self._move_from_dict(item))

        # Validation succeeded -> commit state to self
        self._board_size = temp._board_size
        self._wall_grid_size = temp._wall_grid_size
        self._initial_walls = temp._initial_walls
        self._pawns = temp._pawns
        self._walls_left = temp._walls_left
        self._placed_walls = temp._placed_walls
        self._blocked_edges = temp._blocked_edges
        self._current_player = temp._current_player
        self._winner = temp._winner
        self._turn_count = temp._turn_count
        self._history = temp._history
        self._redo_stack = temp._redo_stack

    def save_game(self, filepath: str) -> None:
        """Save the current game state to a JSON file."""
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

    def load_game(self, filepath: str) -> None:
        """Load a saved game state from a JSON file."""
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.load_from_dict(data)

    # ------------------------------------------------------------------
    # Shortest Path (BFS)
    # ------------------------------------------------------------------
    def get_shortest_path_length(self, player: int) -> Optional[int]:
        """BFS shortest path distance from player's pawn to their goal row (None if blocked)."""
        start = self._pawns[player]
        goal_row = self.get_goal_row(player)

        visited = {start}
        queue: deque[tuple[int, int, int]] = deque([(start[0], start[1], 0)])

        while queue:
            r, c, dist = queue.popleft()
            if r == goal_row:
                return dist

            for dr, dc in DIRECTIONS:
                nr, nc = r + dr, c + dc
                if (
                    self._in_bounds(nr, nc)
                    and (nr, nc) not in visited
                    and not self._is_edge_blocked((r, c), (nr, nc))
                ):
                    visited.add((nr, nc))
                    queue.append((nr, nc, dist + 1))

        return None
