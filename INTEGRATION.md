# Integration & Folder Guide — CSE472s Quoridor (3-Member Team)

This guide keeps all three team members working in parallel with zero broken imports and zero merge conflicts.

## 1. Frozen Repository Folder Structure

Keep all `.py` files in the root directory so Python imports (`from contracts import ...`) work cleanly on every laptop without path errors. Do **not** rename or move files mid-sprint.

```text
quoridor_starter/
├── .gitignore
├── README.md                  # Member 3: overview, screenshots, controls, demo video link
├── INTEGRATION.md             # Shared merge & verification checklist (this file)
├── contracts.py               # FROZEN: shared Move, BoardSnapshot, SearchStats, interfaces
├── stubs.py                   # READ-ONLY: Day-1 mock engine & mock AI
├── main.py                    # Shared entry point (switches stubs vs. real modules)
├── test_contract.py           # Shared automated contract test suite
├── engine.py                  # Member 1 ONLY: rules, jumping, walls, BFS/A* path rule
├── ai.py                      # Member 2 ONLY: Easy/Medium/Hard AI & evaluation function
├── experiments.py             # Member 2 ONLY: 50-game & 20-position benchmark runner
├── gui.py                     # Member 3 ONLY: board UI, highlights, selectors, reset
├── assets/                    # Member 3: GUI icons/images & README screenshots
├── results/                   # Member 2: experiment_results.csv & report charts
└── docs/                      # All members: final 6-10 page report PDF
```

---

## 2. Day-1 Setup (Once on `main`)

1. Push the unzipped starter folder to `main` on GitHub.
2. Each member creates their own branch from `main`:
   - **Member 1 (Engine):** `git checkout -b feature/engine`
   - **Member 2 (AI & Experiments):** `git checkout -b feature/ai`
   - **Member 3 (GUI & Docs):** `git checkout -b feature/gui`

---

## 3. Pre-Push Verification (Run Before Every Push)

- **Member 1 (`engine.py`):**
  ```bash
  python test_contract.py --real-engine
  python main.py --stub-ai
  ```
- **Member 2 (`ai.py`, `experiments.py`):**
  ```bash
  python test_contract.py --real-ai
  python experiments.py --stub-engine --games 6 --hard-time 0.1 --csv results/smoke_test.csv
  ```
- **Member 3 (`gui.py`):**
  ```bash
  python main.py --all-stubs
  ```

---

## 4. Merge & Integration Checkpoints

### Sync Point 1 — Engine Drop (End of Day 1 / Mid-Day 2)
Once Member 1 passes all engine rule checks and contract tests:
```bash
git checkout main
git pull origin main
git merge feature/engine
git push origin main
```
Members 2 and 3 then update their branches with the real engine:
```bash
git pull origin main
```
Member 2 switches to running full benchmarks against the real engine:
```bash
python experiments.py --games 50 --positions 20 --csv results/experiment_results.csv
```

### Sync Point 2 — AI & GUI Integration (Day 3)
Once Members 2 and 3 pass their tests:
```bash
git checkout main
git pull origin main
git merge feature/ai
git merge feature/gui
git push origin main
```

### Final Verification (Zero Stubs)
Run on `main` before recording the demo video and finalizing the report:
```bash
python test_contract.py --all-real
python main.py
```
Confirm:
- Human vs. Human completes a full game with legal jumping and wall path-rule enforcement.
- Human vs. Computer works for Easy, Medium, and Hard levels.
- Hard AI always returns a legal move inside the 2.0-second time limit.

---

## 5. Three Rules to Prevent Broken Merges

1. **Edit only your assigned files** on your branch (`engine.py`, `ai.py`/`experiments.py`, or `gui.py`).
2. **Keep `contracts.py` frozen** — if a new method is truly needed, agree together and update `contracts.py` on `main` first.
3. **Never commit `__pycache__/`, `.venv/`, or temporary test files** — `.gitignore` handles Python artifacts automatically.
