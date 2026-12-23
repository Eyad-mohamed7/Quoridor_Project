# CSE472s Quoridor — Classical Search AI

A complete two-player implementation of the strategy board game **Quoridor** built in Python for **CSE472s: Artificial Intelligence (Fall 2026)**, featuring a full rules engine with BFS path-rule enforcement, a three-level classical search AI (Greedy, Depth-3 Minimax, and Timed Iterative-Deepening Alpha-Beta with Transposition Table & Move Ordering), and an interactive Tkinter GUI.

## Demo Video

> **Demo Video Link:** `https://drive.google.com/drive/folders/1C-S0iWEv1KSUe_m3pz5My1VFn9uPwEfb?usp=sharing` *( UI overview, Human vs Human, Human vs Computer across Easy/Medium/Hard, and Bonus features)*

---

## Screenshots

### Human vs Computer (Hard AI — Standard 9×9 Board)
![Human vs Computer Gameplay](assets/screenshot_gameplay_hvc.png)

### Interactive Wall Placement Hover Preview
![Wall Hover Preview](assets/screenshot_wall_preview.png)

### Bonus: Custom Board Size & Wall Counts (7×7 Board, 5 Walls Each)
![Custom 7x7 Board](assets/screenshot_custom_board.png)

---

## Features

### Core Requirements
* **Full Two-Player Quoridor Ruleset (`engine.py`):**
  * 9×9 grid with 10 walls per player (each wall spans 2 squares).
  * Orthogonal pawn movement blocked by walls.
  * Straight jumping over an adjacent opponent pawn, plus diagonal jumping when a wall or board edge blocks the straight jump.
  * Wall validation preventing out-of-bounds placement, exact duplicates, crossing (`H` vs `V`), half-overlapping, and wall exhaustion.
  * **BFS Path-Rule Enforcement:** Guarantees a valid path to the goal row always exists for both players before accepting any wall placement.
* **Three Classical AI Levels (`ai.py`):**
  * **Easy:** Greedy shortest-path pawn selection (with randomized tie-breaking); `Random` baseline also supported for benchmarking.
  * **Medium:** Fixed-depth **Minimax (depth 3)** using a hand-designed heuristic evaluation function (`10 * path_diff + 3 * wall_diff + mobility_diff`).
  * **Hard:** **Minimax with Alpha-Beta Pruning + Iterative Deepening** strictly bounded under the **2.0-second** time limit (internal 1.85s deadline with guaranteed legal fallback).
* **Interactive GUI (`gui.py`):**
  * Clear board display with coordinates (`A–I`, `1–9`), shaded goal zones, active-turn indicators, shortest-path counters, and remaining wall counters.
  * Legal pawn destination highlighting and live green/red wall hover preview.
  * Non-blocking background worker thread for AI moves with real-time **AI Search Telemetry** (algorithm, depth reached, nodes explored, elapsed time, transposition-table hits, and cutoffs).
  * Scrollable move log, status messages (turn, illegal move reason, winner announcement), mode selector (`HvH` / `HvC`), AI level selector (`Easy` / `Medium` / `Hard`), and instant game reset.

### Bonus Features Implemented
1. **Undo and Redo:** Full move-history stack (including winning moves) with smart 2-ply Undo/Redo in `HvC` mode so the human player smoothly reclaims their turn.
2. **Game State Saving and Loading (JSON):** Save and restore complete game state (dimensions, pawns, walls, turn, winner, undo/redo history) with strict validation that rejects corrupted or rule-violating files.
3. **Custom Board Sizes & Wall Counts:** Dynamically configure grid sizes (`5×5`, `7×7`, `9×9`, `11×11`, or any size ≥ 3) and initial wall counts (`0–20`) directly from the GUI.
4. **AI Innovation (Transposition Table + Improved Move Ordering):** Depth-specific alpha-beta bound caching (`exact`/`lower`/`upper`), principal variation & killer move ordering, and tactical winning/defensive wall prioritization — benchmarked against plain alpha-beta in `experiments.py`.

---

## Installation & Running

### Requirements
* **Python 3.10+** (uses Python's standard library and built-in `tkinter` — **no third-party packages required**).

### Run the Game
```bash
git clone https://github.com/Eyad-mohamed7/Quoridor_Project.git
cd Quoridor_Project
python main.py
```

Optional testing flags supported by `main.py`:
```bash
python main.py --stub-ai       # Real Engine + Stub AI
python main.py --stub-engine   # Stub Engine + Real AI
python main.py --all-stubs     # GUI with Stub Engine & Stub AI
```

---

## Controls & Keyboard Shortcuts

| Action | Mouse / UI Control | Keyboard Shortcut |
| :--- | :--- | :---: |
| Move Pawn | Select **Move Pawn**, click a green highlighted square | `P` |
| Place Horizontal Wall | Select **Place Horizontal Wall**, hover & left-click gap | `H` |
| Place Vertical Wall | Select **Place Vertical Wall**, hover & left-click gap | `V` |
| Flip Wall Orientation | Right-click anywhere on the board | `Right-Click` |
| Reset Game | Click **Reset Game** | `R` |
| Undo Move | Click **Undo** | `Ctrl + Z` |
| Redo Move | Click **Redo** | `Ctrl + Y` |
| Save Game (JSON) | Click **Save** | `Ctrl + S` |
| Load Game (JSON) | Click **Load** | `Ctrl + O` |
| Custom Board / Walls | Choose **Grid** & **Walls**, click **Apply** | — |

---

## Verification & Experiments

### Run Automated Test Suites
```bash
python test_engine_rules.py        # 13 unit tests: rules, jumping, BFS path rule, and engine bonuses
python test_contract.py --all-real # 5 contract tests: real engine + real AI compliance & <2s budget
python test_integration.py         # 5 end-to-end GUI, HvH, HvC, Undo/Redo, Save/Load & custom board tests
```

### Run Full AI Benchmarks (50 Games / Matchup, 20 Positions)
```bash
python experiments.py --games 50 --positions 20 --workers 4 --output results
```

### Summary of Real-Engine Benchmark Results (`results/`)

| Matchup (50 games, alternating sides) | Win Rate | Target |
| :--- | :---: | :---: |
| **Hard vs Random** | **100.0%** (50–0) | ≥ 90% |
| **Hard vs Greedy** | **96.0%** (48–2) | ≥ 70% |
| **Medium vs Easy** | **96.0%** (48–2) | — |
| **Hard vs Easy** | **92.0%** (46–4) | — |
| **Hard vs Medium** | **56.0%** (28–22) | — |

* **Alpha-Beta Pruning (Depth 3, 20 positions):** Reduced average nodes explored from **120.55** (Plain Minimax) to **47.60** (**60.5% savings**).
* **Iterative Deepening (3,831 Hard AI moves):** Average depth reached **4.75 plies**, mean move time **0.073 s**, max move time **0.294 s**, **0** moves exceeding 2.0 s.
* **Bonus Comparison (Depth 5, 20 positions × 3 trials):** Combining Transposition Table + Move Ordering reduced average nodes from **783.15** to **373.45** (**52.3% fewer nodes**) and mean time from **114.89 ms** to **44.38 ms** (**2.59× speedup**).

---

## Repository Structure

```text
Quoridor_Project/
├── contracts.py           # Frozen shared data structures & interfaces
├── engine.py              # Member 1: Core Quoridor rules, BFS path rule, Undo/Redo, Save/Load, Custom Board
├── ai.py                  # Member 2: Random, Greedy, Depth-3 Minimax, Timed Hard Alpha-Beta + TT/Ordering
├── experiments.py         # Member 2: Automated 50-game & 20-position benchmark & SVG chart generator
├── gui.py                 # Member 3: Interactive Tkinter GUI, hover previews, threaded AI & bonus UI
├── main.py                # Integration launcher & QuoridorAIAdapter
├── stubs.py               # Parallel development mock engine & mock AI
├── test_engine_rules.py   # Member 1: Engine rules & bonus unit tests
├── test_contract.py       # Shared interface contract verifier
├── test_integration.py    # Member 3: End-to-end GUI & integration tests
├── assets/                # GUI screenshots for README & report
├── results/               # Real-engine benchmark CSVs & SVG charts
└── docs/                  # Final 6–10 page project report PDF
```
