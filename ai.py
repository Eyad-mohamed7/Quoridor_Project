"""Move selection for the two-player game.

Maintained by AbdullaMahfouz7.
"""

from math import inf
from random import Random
from time import perf_counter

from contracts import Move, WALL_GRID_SIZE

WIN = 100_000
SEARCH_SECONDS = 1.85  # Leave 150 ms for the last engine call and returning the move.


class QuoridorAI:
    """Keep one agent per player so it can recognize repeated positions."""

    def __init__(self, difficulty="easy", seed=None, wall_weight=3, max_depth=5):
        self.difficulty = difficulty.lower()
        self.rng = Random(seed)
        self.wall_weight = wall_weight
        self.max_depth = max_depth
        self._history = {}
        self._avoid = []
        self._reset_search(table=False, ordered=False)
        self.depth = 0
        self.elapsed = 0
        self._deadline = inf

    def _check(self):
        if perf_counter() >= self._deadline:
            raise TimeoutError

    def evaluate(self, board, player):
        """Positive favors player. Static paths ignore pawns, mobility includes jumps."""
        if board.is_game_over():
            return WIN if board.get_winner() == player else -WIN
        other = 1 - player
        # A shorter route helps us, so subtract our distance from theirs.
        paths = board.get_shortest_path_length(other) - board.get_shortest_path_length(player)
        reserve = board.get_walls_left(player) - board.get_walls_left(other)
        mobility = len(board.get_legal_pawn_moves(player)) - len(board.get_legal_pawn_moves(other))
        # One step is worth a little more than three unused walls.
        return 10 * paths + self.wall_weight * reserve + mobility

    def _reset_search(self, table, ordered):
        self.nodes = self.hits = self.cutoffs = 0
        self._table = {} if table else None
        self._ordered = ordered
        self._killers = {}

    @staticmethod
    def _key(board):
        state = board.get_snapshot()
        return (state.current_player, tuple(state.pawns), tuple(state.walls_left),
                tuple(sorted(state.placed_walls)))

    def _candidate_moves(self, board, opponent):
        moves = list(board.get_legal_pawn_moves())
        if not moves:
            return list(board.get_legal_wall_moves())
        if not board.get_walls_left(board.get_current_player()):
            return moves

        # Trying all 128 walls at every turn makes even depth 3 expensive.
        # Start with the two walls that can block the opponent's next step.
        row, col = board.get_pawn_position(opponent)
        wall_row = row - 1 if board.get_goal_row(opponent) < row else row
        columns = (col - 1, col)
        blocked = any(
            direction == "H" and r == wall_row and c in columns
            for r, c, direction in board.get_placed_walls()
        )

        # If they already have to turn, try blocking the way around the wall.
        direction = "V" if blocked else "H"
        for wall_col in columns:
            if 0 <= wall_col < WALL_GRID_SIZE and 0 <= wall_row < WALL_GRID_SIZE:
                moves.append(Move.wall(wall_row, wall_col, direction))
        return moves

    def _children(self, board, preferred, depth):
        player = board.get_current_player()
        opponent = 1 - player
        moves = self._candidate_moves(board, opponent)

        if self._ordered:
            goal = board.get_goal_row(player)
            opponent_row, _ = board.get_pawn_position(opponent)
            danger = abs(board.get_goal_row(opponent) - opponent_row) == 1
            killer = self._killers.get(depth)

            def priority(move):
                pawn = move.kind == "pawn"
                wins = pawn and move.row == goal
                defensive_wall = danger and not pawn
                # False sorts first. Keep the previous best move near the front.
                return (
                    not wins,
                    move != preferred,
                    not defensive_wall,
                    move != killer,
                    not pawn,
                    abs(goal - move.row),
                )

            moves.sort(key=priority)

        # Let the engine reject illegal walls. Cloning here also means we
        # never build the rest of the children after an alpha-beta cutoff.
        for move in moves:
            self._check()
            child = board.clone()
            if child.apply_move(move):
                yield move, child

    def _search(self, board, depth, player, alpha, beta, prune, preferred=None, root=False):
        self._check()
        self.nodes += 1
        # At the root we may skip moves that led to a loop earlier in the game.
        if self._table is None or root:
            return self._expand(board, depth, player, alpha, beta, prune, preferred, root)

        # A score is reusable only at the same horizon. A cutoff gives a
        # one-sided bound, so never return it as an exact value inside a window.
        key = (self._key(board), depth)
        entry = self._table.get(key)
        if entry is not None:
            self.hits += 1
            value, move, flag = entry
            if flag == "exact":
                return value, move
            if flag == "lower":
                alpha = max(alpha, value)
            else:
                beta = min(beta, value)
            if alpha >= beta:
                return value, move
        value, move = self._expand(board, depth, player, alpha, beta, prune, preferred, root)
        flag = "exact"
        if prune and depth > 0 and not board.is_game_over():
            if value <= alpha:
                flag = "upper"
            elif value >= beta:
                flag = "lower"
        self._table[key] = (value, move, flag)
        return value, move

    def _expand(self, board, depth, player, alpha, beta, prune, preferred, root):
        if board.is_game_over():
            # More depth left means we reached this win or loss sooner.
            score = self.evaluate(board, player)
            return (score + depth if score > 0 else score - depth), None
        if depth == 0:
            return self.evaluate(board, player), None
        maximizing = board.get_current_player() == player
        best = -inf if maximizing else inf
        choice = None
        for move, child in self._children(board, preferred, depth):
            if root and move in self._avoid and not child.is_game_over():
                continue
            value, _ = self._search(child, depth - 1, player, alpha, beta, prune)
            if maximizing:
                if value > best:
                    best, choice = value, move
                alpha = max(alpha, best)
            else:
                if value < best:
                    best, choice = value, move
                beta = min(beta, best)

            if prune and alpha >= beta:
                self.cutoffs += 1
                if self._ordered:
                    # A move that caused a cutoff here might work in a sibling too.
                    self._killers[depth] = move
                break
        if choice is None:
            return self.evaluate(board, player), None
        return best, choice

    def fixed_search(self, board, depth=3, prune=False, table=False, ordered=False):
        self._reset_search(table, ordered)
        self._deadline = inf
        result = self._search(board, depth, board.get_current_player(), -inf, inf, prune)
        self.depth = depth
        return result

    def _greedy(self, board, pawns):
        player = board.get_current_player()

        def distance(move):
            child = board.clone()
            child.apply_move(move)
            return child.get_shortest_path_length(player)

        # Shuffle before min so equal paths don't always favor the same side.
        self.rng.shuffle(pawns)
        return min(pawns, key=distance)

    def _hard(self, board, fallback):
        if board.get_snapshot().turn_count < 2:
            self._history.clear()
        self._reset_search(table=True, ordered=True)

        # Two pawns can keep stepping left and right forever. On a repeat,
        # give a different move a chance unless we can win immediately.
        self._avoid = self._history.setdefault(self._key(board), [])
        player = board.get_current_player()
        best = fallback
        for depth in range(1, self.max_depth + 1):
            try:
                score, move = self._search(
                    board, depth, player, -inf, inf, prune=True, preferred=best, root=True
                )
                self._check()
            except TimeoutError:
                # Only use the last depth that finished on time.
                break

            if move is None:
                self._avoid.clear()
                break
            best = move
            self.depth = depth
            if abs(score) >= WIN:
                break

        self._avoid.append(best)
        return best

    def choose_move(self, engine, difficulty=None):
        start = perf_counter()
        level = (difficulty or self.difficulty).lower()
        self.nodes = self.depth = self.hits = self.cutoffs = 0
        try:
            if engine.is_game_over():
                return None
            if level == "random":
                return self.rng.choice(engine.get_legal_moves())

            # Keep a legal move ready even if depth 1 runs out of time.
            pawns = list(engine.get_legal_pawn_moves())
            fallback = pawns[0] if pawns else next(iter(engine.get_legal_wall_moves()), None)
            if level in ("easy", "greedy"):
                return self._greedy(engine, pawns) if pawns else fallback
            if level == "medium":
                _, move = self.fixed_search(engine, depth=3)
                return move or fallback
            if level == "hard":
                self._deadline = start + SEARCH_SECONDS
                return self._hard(engine, fallback)
            raise ValueError(f"Unknown difficulty: {level}")
        finally:
            self.elapsed = perf_counter() - start
            self._deadline = inf

    get_move = choose_move


def choose_move(engine, difficulty="easy"):
    return QuoridorAI(difficulty).choose_move(engine)
