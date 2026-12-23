"""
stubs.py - WORKING MOCKS FOR INDEPENDENT PARALLEL DEVELOPMENT
=============================================================
Owner: Shared (Read-Only helper; do not build final logic here)

Why this file exists:
- Member 2 (AI) uses StubQuoridorEngine to build and test Minimax, Alpha-Beta,
  Iterative Deepening, the 2-second timer, and the 50-game benchmark runner
  BEFORE Member 1 finishes the full ruleset.
- Member 3 (GUI) uses StubQuoridorEngine + StubQuoridorAI to build and test
  the entire interface (board, highlights, wall placement, Human vs Human,
  Human vs Computer) BEFORE Members 1 & 2 finish.
"""

from __future__ import annotations

import random
import time
from typing import Optional

from contracts import (
    BOARD_SIZE,
    INITIAL_WALLS,
    WALL_GRID_SIZE,
    BoardSnapshot,
    Move,
    Orientation,
    QuoridorAIInterface,
    QuoridorEngineInterface,
    SearchStats,
)


class StubQuoridorEngine(QuoridorEngineInterface):
    """
    Lightweight, working mock engine for Day-1 parallel testing.
    Simplifications compared to the real engine (Member 1's job):
      - Basic 4-directional pawn moves (no jumping/diagonal jumping yet).
      - Walls are stored and decremented, and exact duplicates are prevented,
        but walls do NOT block paths or run BFS/A* path checks yet.
      - get_shortest_path_length() returns vertical distance to the goal row.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._pawns: list[tuple[int, int]] = [(0, 4), (8, 4)]
        self._walls_left: list[int] = [INITIAL_WALLS, INITIAL_WALLS]
        self._placed_walls: list[tuple[int, int, Orientation]] = []
        self._current_player: int = 0
        self._winner: Optional[int] = None
        self._turn_count: int = 0

    def clone(self) -> "StubQuoridorEngine":
        copy = StubQuoridorEngine.__new__(StubQuoridorEngine)
        copy._pawns = list(self._pawns)
        copy._walls_left = list(self._walls_left)
        copy._placed_walls = list(self._placed_walls)
        copy._current_player = self._current_player
        copy._winner = self._winner
        copy._turn_count = self._turn_count
        return copy

    def get_current_player(self) -> int:
        return self._current_player

    def get_pawn_position(self, player: int) -> tuple[int, int]:
        return self._pawns[player]

    def get_goal_row(self, player: int) -> int:
        return BOARD_SIZE - 1 if player == 0 else 0

    def get_walls_left(self, player: int) -> int:
        return self._walls_left[player]

    def get_placed_walls(self) -> list[tuple[int, int, Orientation]]:
        return list(self._placed_walls)

    def get_legal_pawn_moves(self, player: Optional[int] = None) -> list[Move]:
        if self._winner is not None:
            return []
        p = self._current_player if player is None else player
        r, c = self._pawns[p]
        opp_pos = self._pawns[1 - p]
        moves: list[Move] = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < BOARD_SIZE and 0 <= nc < BOARD_SIZE and (nr, nc) != opp_pos:
                moves.append(Move.pawn(nr, nc))
        return moves

    def get_legal_wall_moves(self, player: Optional[int] = None) -> list[Move]:
        if self._winner is not None:
            return []
        p = self._current_player if player is None else player
        if self._walls_left[p] <= 0:
            return []
        occupied = set(self._placed_walls)
        moves: list[Move] = []
        for r in range(WALL_GRID_SIZE):
            for c in range(WALL_GRID_SIZE):
                for orient in ("H", "V"):
                    if (r, c, orient) not in occupied:
                        moves.append(Move.wall(r, c, orient))
        return moves

    def get_legal_moves(self, player: Optional[int] = None) -> list[Move]:
        return self.get_legal_pawn_moves(player) + self.get_legal_wall_moves(player)

    def is_valid_move(self, move: Move) -> bool:
        if self._winner is not None:
            return False
        if move.kind == "pawn":
            return move in self.get_legal_pawn_moves()
        if move.kind == "wall":
            return (
                self._walls_left[self._current_player] > 0
                and 0 <= move.row < WALL_GRID_SIZE
                and 0 <= move.col < WALL_GRID_SIZE
                and (move.row, move.col, move.orientation) not in self._placed_walls
            )
        return False

    def apply_move(self, move: Move) -> bool:
        if not self.is_valid_move(move):
            return False

        p = self._current_player
        if move.kind == "pawn":
            self._pawns[p] = (move.row, move.col)
            if move.row == self.get_goal_row(p):
                self._winner = p
        else:
            assert move.orientation is not None
            self._placed_walls.append((move.row, move.col, move.orientation))
            self._walls_left[p] -= 1

        self._turn_count += 1
        self._current_player = 1 - p
        return True

    def is_game_over(self) -> bool:
        return self._winner is not None

    def get_winner(self) -> Optional[int]:
        return self._winner

    def get_shortest_path_length(self, player: int) -> Optional[int]:
        r, _ = self._pawns[player]
        return abs(self.get_goal_row(player) - r)

    def get_snapshot(self) -> BoardSnapshot:
        return BoardSnapshot(
            pawns=(self._pawns[0], self._pawns[1]),
            walls_left=(self._walls_left[0], self._walls_left[1]),
            placed_walls=tuple(self._placed_walls),
            current_player=self._current_player,
            winner=self._winner,
            turn_count=self._turn_count,
        )


class StubQuoridorAI(QuoridorAIInterface):
    """
    Fast mock AI for Member 3 (GUI) to test Human vs Computer mode immediately.
    Slightly prefers pawn moves so stub games finish quickly during UI testing.
    """

    def __init__(self, level: str = "easy", seed: Optional[int] = None) -> None:
        self.level = level
        self._rng = random.Random(seed)

    def choose_move(self, engine: QuoridorEngineInterface) -> tuple[Move, SearchStats]:
        t0 = time.perf_counter()
        pawn_moves = engine.get_legal_pawn_moves()
        wall_moves = engine.get_legal_wall_moves()
        if pawn_moves and (not wall_moves or self._rng.random() < 0.8):
            move = self._rng.choice(pawn_moves)
        else:
            move = self._rng.choice(pawn_moves + wall_moves)
        elapsed = time.perf_counter() - t0
        return move, SearchStats(
            nodes_explored=1,
            depth_reached=1,
            elapsed_sec=elapsed,
            score=0.0,
            algorithm=f"stub-{self.level}",
        )
