"""Search agents for the team's two-player, zero-based engine API."""
from random import Random
from time import perf_counter

from contracts import Move

WIN = 100000


class QuoridorAI:
    """One instance per player. Easy is the greedy pawn policy."""

    def __init__(self, difficulty="easy", seed=None, wall_weight=3, max_depth=5):
        self.difficulty = difficulty.lower()
        self.rng = Random(seed)
        self.wall_weight = wall_weight
        self.max_depth = max_depth
        self._history = {}
        self._avoid = []
        self.nodes = self.depth = 0
        self.hits = self.cutoffs = 0
        self.elapsed = 0
        self._deadline = float("inf")

    def _check(self):
        if perf_counter() >= self._deadline:
            raise TimeoutError

    def evaluate(self, board, player):
        """Positive favors player. Static paths ignore pawns, mobility includes jumps."""
        if board.is_game_over():
            return WIN if board.get_winner() == player else -WIN
        other = 1 - player
        paths = board.get_shortest_path_length(other) - board.get_shortest_path_length(player)
        reserve = board.get_walls_left(player) - board.get_walls_left(other)
        mobility = len(board.get_legal_pawn_moves(player)) - len(board.get_legal_pawn_moves(other))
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

    def _children(self, board, preferred, depth):
        p = board.get_current_player()
        moves = list(board.get_legal_pawn_moves())
        r, c = board.get_pawn_position(1 - p)
        row = r - int(board.get_goal_row(1 - p) < r)
        if not moves:
            moves = list(board.get_legal_wall_moves())
        elif board.get_walls_left(p):
            # Cover the opponent's forward step. If already blocked, try
            # cutting off the two lateral detours instead.
            blocked = any(o == "H" and x == row and y in (c-1, c)
                          for x, y, o in board.get_placed_walls())
            for col in (c - 1, c):
                if 0 <= col < 8 and 0 <= row < 8:
                    moves.append(Move.wall(row, col, "V" if blocked else "H"))

        if self._ordered:
            goal = board.get_goal_row(p)
            danger = abs(board.get_goal_row(1-p) - r) == 1
            killer = self._killers.get(depth)

            def priority(m):
                pawn = m.kind == "pawn"
                return (not (pawn and m.row == goal), m != preferred,
                        not (danger and not pawn), m != killer,
                        not pawn, abs(goal - m.row))
            moves.sort(key=priority)

        for move in moves:
            self._check()
            child = board.clone()
            if child.apply_move(move):
                yield move, child

    def _search(self, board, depth, player, alpha, beta, prune, preferred=None, root=False):
        self._check()
        self.nodes += 1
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
        flag = "upper" if value <= alpha else "lower" if value >= beta else "exact"
        if depth == 0 or board.is_game_over() or not prune:
            flag = "exact"
        self._table[key] = (value, move, flag)
        return value, move

    def _expand(self, board, depth, player, alpha, beta, prune, preferred, root):
        if board.is_game_over():
            score = self.evaluate(board, player)
            return (score + depth if score > 0 else score - depth), None
        if depth == 0:
            return self.evaluate(board, player), None
        maximizing = board.get_current_player() == player
        best = float("-inf") if maximizing else float("inf")
        choice = None
        for move, child in self._children(board, preferred, depth):
            if root and move in self._avoid and not child.is_game_over():
                continue
            value, _ = self._search(child, depth - 1, player, alpha, beta, prune)
            if (value > best if maximizing else value < best):
                best, choice = value, move
            if maximizing:
                alpha = max(alpha, best)
            else:
                beta = min(beta, best)
            if prune and alpha >= beta:
                self.cutoffs += 1
                if self._ordered:
                    self._killers[depth] = move
                break
        if choice is None:
            return self.evaluate(board, player), None
        return best, choice

    def fixed_search(self, board, depth=3, prune=False, table=False, ordered=False):
        self._reset_search(table, ordered)
        self._deadline = float("inf")
        result = self._search(board, depth, board.get_current_player(),
                              -float("inf"), float("inf"), prune)
        self.depth = depth
        return result

    def choose_move(self, engine, difficulty=None):
        start = perf_counter()
        level = (difficulty or self.difficulty).lower()
        self.nodes = self.depth = 0
        if engine.is_game_over():
            return None
        pawns = engine.get_legal_pawn_moves()
        fallback = pawns[0] if pawns else next(iter(engine.get_legal_wall_moves()), None)
        p = engine.get_current_player()
        try:
            if level == "random":
                return self.rng.choice(engine.get_legal_moves())
            if level in ("easy", "greedy"):
                def distance(move):
                    child = engine.clone()
                    child.apply_move(move)
                    return child.get_shortest_path_length(p)
                self.rng.shuffle(pawns)
                return min(pawns, key=distance, default=fallback)
            if level == "medium":
                return self.fixed_search(engine)[1] or fallback
            if level != "hard":
                raise ValueError(f"Unknown difficulty: {level}")
            # Leave headroom for the last engine operation and scheduling.
            self._deadline = start + 1.85
            # Avoid playing the same action forever in a repeated position.
            state = engine.get_snapshot()
            if state.turn_count < 2:
                self._history.clear()
            self._reset_search(True, True)
            key = self._key(engine)
            self._avoid = self._history.setdefault(key, [])
            best = fallback
            try:
                for depth in range(1, self.max_depth + 1):
                    score, move = self._search(engine, depth, p, -float("inf"),
                                               float("inf"), True, best, root=True)
                    self._check()
                    if move is None:
                        self._avoid.clear()
                        break
                    best = move
                    self.depth = depth
                    if abs(score) >= WIN:
                        break
            except TimeoutError:
                pass
            self._avoid.append(best)
            return best
        finally:
            self.elapsed = perf_counter() - start
            self._deadline = float("inf")

    get_move = choose_move


def choose_move(engine, difficulty="easy"):
    return QuoridorAI(difficulty).choose_move(engine)
