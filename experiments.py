"""Play headless matches and compare search methods on the same boards.

Maintained by AbdullaMahfouz7.
"""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
from statistics import mean
from time import perf_counter

from ai import QuoridorAI

PAIRS = [
    ("easy", "medium"),
    ("easy", "hard"),
    ("medium", "hard"),
    ("hard", "random"),
    ("hard", "greedy"),
]

# Name, transposition table, move ordering
VARIANTS = [
    ("Plain alpha-beta", False, False),
    ("Table", True, False),
    ("Ordering", False, True),
    ("Both", True, True),
]
MAX_PLIES = 150
TRIALS = 3
BONUS_DEPTH = 5


def opening(stub, seed):
    if stub:
        from stubs import StubQuoridorEngine as Engine
    else:
        from engine import QuoridorEngine as Engine
    board = Engine()
    rng = Random(seed)
    # Use a standard start for the first pair, then two seeded wall placements.
    if seed:
        for _ in range(2):
            play_move(board, rng.choice(board.get_legal_wall_moves()))
    return board


def play_move(board, move):
    if move is None or not board.apply_move(move):
        raise RuntimeError(f"Invalid AI action {move}")


def play(job):
    pair, game, stub = job
    # Replay each opening with the other agent going first.
    seed = game // 2
    board = opening(stub, seed)
    names = pair[::-1] if game % 2 else pair
    agents = [QuoridorAI(name, game * 2 + i) for i, name in enumerate(names)]
    depths, seconds = [], []
    # A repeated position can keep a game going forever. Count the cap as a draw.
    for ply in range(1, MAX_PLIES + 1):
        agent = agents[board.get_current_player()]
        move = agent.choose_move(board)
        if agent.difficulty == "hard":
            depths.append(agent.depth)
            seconds.append(agent.elapsed)
        play_move(board, move)
        if board.is_game_over():
            break
    winner = names[board.get_winner()] if board.is_game_over() else "draw"
    return dict(match="-".join(pair), game=game, opening=seed, first=names[0],
                winner=winner, plies=ply, hard_moves=len(depths), depth_sum=sum(depths),
                seconds=sum(seconds), slowest=max(seconds, default=0),
                late=sum(s >= 2 for s in seconds))


def save(folder, name, rows):
    with (folder / (name + ".csv")).open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def compare(args, out):
    """Rotate run order and start with empty caches on every trial."""
    trials = []
    for seed in range(args.positions):
        board = opening(args.stub_engine, seed)
        greedy = QuoridorAI("greedy", seed)
        # Advance some games so the comparison includes jumps and goal threats.
        for _ in range(seed % 12):
            play_move(board, greedy.choose_move(board))
        expected = None
        for repeat in range(TRIALS):
            # Rotate the first run so one variant never gets all the cold starts.
            offset = (seed + repeat) % len(VARIANTS)
            for name, table, ordered in VARIANTS[offset:] + VARIANTS[:offset]:
                agent = QuoridorAI()
                start = perf_counter()
                score, move = agent.fixed_search(
                    board, depth=BONUS_DEPTH, prune=True, table=table, ordered=ordered
                )
                ms = (perf_counter() - start) * 1000
                # Move ordering can break a tie differently. The score must still match.
                if expected is None:
                    expected = score
                if score != expected or not board.is_valid_move(move):
                    raise RuntimeError(f"Invalid result for {name} on seed {seed}")
                trials.append(dict(seed=seed, repeat=repeat, variant=name, depth=agent.depth,
                                   score=score, move=str(move), nodes=agent.nodes,
                                   hits=agent.hits, cutoffs=agent.cutoffs, ms=ms))
    save(out, "bonus_trials", trials)
    averages = []
    for name, _, _ in VARIANTS:
        group = [t for t in trials if t["variant"] == name]
        row = {"variant": name}
        for metric in ("depth", "nodes", "hits", "cutoffs", "ms"):
            row[metric] = mean(trial[metric] for trial in group)
        averages.append(row)
    save(out, "bonus", averages)
    charts(out, args.stub_engine, bonus=averages)
    print(averages)


def match_results(games):
    results = []
    for a, b in PAIRS:
        group = [g for g in games if g["match"] == f"{a}-{b}"]
        wins = [g["winner"] for g in group]
        results.append(dict(match=f"{a}-{b}", wins=wins.count(a), losses=wins.count(b),
                            draws=wins.count("draw"), win_pct=100 * wins.count(a) / len(group)))
    return results


def compare_pruning(args):
    # Keep move order and depth fixed so only pruning affects the node count.
    positions = []
    ai = QuoridorAI()
    for seed in range(args.positions):
        board = opening(args.stub_engine, seed)
        score, move = ai.fixed_search(board)
        plain = ai.nodes
        if ai.fixed_search(board, prune=True) != (score, move):
            raise RuntimeError("Pruning changed the decision")
        positions.append(dict(seed=seed, plain=plain, pruned=ai.nodes))
    return positions


def run(args):
    out = Path(args.output)
    out.mkdir(exist_ok=True, parents=True)
    compare(args, out)
    if args.bonus_only:
        return
    jobs = [(pair, game, args.stub_engine) for pair in PAIRS for game in range(args.games)]
    with ProcessPoolExecutor(args.workers) as pool:
        games = list(pool.map(play, jobs))
    save(out, "games", games)
    results = match_results(games)
    save(out, "results", results)
    positions = compare_pruning(args)
    save(out, "positions", positions)
    # Weight each Hard decision equally, even when games have different lengths.
    count = sum(g["hard_moves"] for g in games)
    summary = dict(engine="stub" if args.stub_engine else "real",
                   plain=mean(p["plain"] for p in positions),
                   pruned=mean(p["pruned"] for p in positions),
                   hard_moves=count, depth=sum(g["depth_sum"] for g in games) / count,
                   seconds=sum(g["seconds"] for g in games) / count,
                   maximum=max(g["slowest"] for g in games), late=sum(g["late"] for g in games))
    save(out, "summary", [summary])
    charts(out, args.stub_engine, results, summary)
    print(results, summary)


def charts(folder, stub, results=None, stats=None, bonus=None):
    # Write SVG directly so the experiment runs without a plotting package.
    engine = "stub" if stub else "real"
    def plot(name, title, rows, scale):
        height = 90 + 44 * len(rows)
        svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="700" height="{height}" '
               f'viewBox="0 0 700 {height}" font-family="Arial" fill="#193049">',
               '<rect width="100%" height="100%" fill="#f6f9fc"/>',
               f'<text x="22" y="32" font-size="21" font-weight="bold">{title}</text>',
               f'<text x="22" y="55" font-size="14">Engine: {engine}</text>']
        for i, (label, value) in enumerate(rows):
            y = 92 + i * 44
            svg.extend([f'<text x="22" y="{y}">{label}</text>',
                        f'<rect x="225" y="{y-17}" width="370" height="22" fill="#dfe8ef"/>',
                        f'<rect x="225" y="{y-17}" width="{370*value/scale}" height="22" fill="#087b77"/>',
                        f'<text x="615" y="{y}">{value:.2f}</text>'])
        (folder / (name + ".svg")).write_text("\n".join(svg + ["</svg>"]), encoding="utf8")

    if bonus:
        for key, title in (("nodes", "Mean nodes per search"), ("ms", "Mean search time (ms)")):
            plot("bonus_" + key, f"{title} at depth {BONUS_DEPTH}",
                 [(r["variant"], r[key]) for r in bonus], max(r[key] for r in bonus))
        return
    rows = []
    for result in results:
        first, second = result["match"].split("-")
        # Show Hard first in every Hard matchup, as in the report.
        if first == "hard":
            rate = result["win_pct"]
        else:
            first, second = second, first
            total = result["wins"] + result["losses"] + result["draws"]
            rate = 100 * result["losses"] / total
        rows.append((f"{first.title()} vs {second.title()}", rate))
    plot("wins", "Win rate of the first named agent (%)", rows, 100)
    plot("nodes", "Mean nodes visited at depth 3",
         [("Minimax", stats["plain"]), ("Alpha-beta", stats["pruned"])], stats["plain"])
    plot("depth", "Mean completed depth per Hard move (plies)",
         [("Hard", stats["depth"])], 5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stub-engine", action="store_true")
    parser.add_argument("--games", type=int, default=50)
    parser.add_argument("--positions", type=int, default=20)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--output", default="results")
    parser.add_argument("--bonus-only", action="store_true")
    options = parser.parse_args()
    if min(options.games, options.positions, options.workers) < 1:
        parser.error("Counts must be positive")
    run(options)


