"""
engine.py - MEMBER 1: GAME ENGINE, RULES & PATH-FINDING
=======================================================
Simple, clean implementation of the 2-player Quoridor ruleset
for CSE472s (Fall 2026), following contracts.py.
"""

from __future__ import annotations

from collections import deque
from typing import Optional

from contracts import (
    BOARD_SIZE,
    INITIAL_WALLS,
    WALL_GRID_SIZE,
    BoardSnapshot,
    Move,
    Orientation,
    QuoridorEngineInterface,
)

# The 4 orthogonal movement directions: up, down, left, right
DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))


class QuoridorEngine(QuoridorEngineInterface):
    """Complete 2-player Quoridor rules engine with BFS path-rule validation."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Reset board to starting positions and 10 walls per player."""
        self._pawns: list[tuple[int, int]] = [(0, 4), (8, 4)]
        self._walls_left: list[int] = [INITIAL_WALLS, INITIAL_WALLS]
        self._placed_walls: set[tuple[int, int, Orientation]] = set()
        # Stores both (a, b) and (b, a) for every wall-blocked step between adjacent cells
        self._blocked_edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()
        self._current_player: int = 0
        self._winner: Optional[int] = None
        self._turn_count: int = 0

    def clone(self) -> "QuoridorEngine":
        """Return a fast, independent copy of the current game state."""
        copy = QuoridorEngine.__new__(QuoridorEngine)
        copy._pawns = list(self._pawns)
        copy._walls_left = list(self._walls_left)
        copy._placed_walls = set(self._placed_walls)
        copy._blocked_edges = set(self._blocked_edges)
        copy._current_player = self._current_player
        copy._winner = self._winner
        copy._turn_count = self._turn_count
        return copy

    # ------------------------------------------------------------------
    # Basic Getters
    # ------------------------------------------------------------------
    def get_current_player(self) -> int:
        return self._current_player

    def get_pawn_position(self, player: int) -> tuple[int, int]:
        return self._pawns[player]

    def get_goal_row(self, player: int) -> int:
        return BOARD_SIZE - 1 if player == 0 else 0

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
        """Check if (r, c) is a valid square on the 9x9 board."""
        return 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE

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
        if not (0 <= r < WALL_GRID_SIZE and 0 <= c < WALL_GRID_SIZE):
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
        for r in range(WALL_GRID_SIZE):
            for c in range(WALL_GRID_SIZE):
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

    def apply_move(self, move: Move) -> bool:
        """Validate and apply a move, check for a winner, and switch turns."""
        if not self.is_valid_move(move):
            return False

        p = self._current_player
        if move.kind == "pawn":
            self._pawns[p] = (move.row, move.col)
            if move.row == self.get_goal_row(p):
                self._winner = p
        else:
            assert move.orientation is not None
            self._placed_walls.add((move.row, move.col, move.orientation))
            self._add_wall_edges(move.row, move.col, move.orientation)
            self._walls_left[p] -= 1

        self._turn_count += 1
        self._current_player = 1 - p
        return True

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
