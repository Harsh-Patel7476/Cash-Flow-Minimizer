# Cash Flow Minimizer — Intelligent Debt Settlement & DSA Platform

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0%2B-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![SQLAlchemy](https://img.shields.io/badge/SQLite-SQLAlchemy_ORM-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Tests](https://img.shields.io/badge/Tests-33%20Passed-10B981)](tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Cash Flow Minimizer** is a full-stack shared expense management and algorithmic debt settlement platform inspired by Splitwise. It combines multi-user group accounting, cent-exact bill splitting, three distinct **Data Structures & Algorithms (DSA)** debt optimization solvers, interactive HTML5 Canvas graph & heap visualizers, and a context-aware **AI Financial Copilot**.

---

## Table of Contents
1. [Key Capabilities](#key-capabilities)
2. [Project Structure](#project-structure)
3. [System Architecture](#system-architecture)
4. [Relational Database Schema](#relational-database-schema)
5. [Core DSA Engine (3 Algorithms)](#core-dsa-engine-3-algorithms)
6. [Interactive Graph & Algorithm Studio](#interactive-graph--algorithm-studio)
7. [AI Financial Copilot](#ai-financial-copilot)
8. [REST API Reference](#rest-api-reference)
9. [Automated Test Suite (33 Tests)](#automated-test-suite-33-tests)
10. [Local Setup & Execution](#local-setup--execution)

---

## Key Capabilities

- **Multi-User & Fresh Custom Workspaces:** Create isolated groups for trips, flatmates, or teams with custom participant lists, invite codes (`CFM-XXXXXX`), role-based member management, and PBKDF2 password authentication.
- **Multi-Currency Support:** Per-group currency formatting (`USD`, `INR`, `EUR`, `GBP`, `CAD`, `AUD`, `JPY`) alongside integer-cent arithmetic (`100 cents = 1.00`) to eliminate floating-point drift.
- **4-Way Flexible Splitting & Multi-Payer Bills:** Supports Equal, Percentage, Exact Amount, and Shares/Weighted splits with deterministic remainder distribution and multiple payers per expense.
- **Three Debt Optimization Algorithms:** Compares **Greedy Max-Heap**, **Ordered Multiset (Symmetric Pair Matching)**, and **Exact Bitmask DP** side-by-side with live microsecond timings.
- **Strict Conservation Invariant:** Every expense, split, and settlement enforces $\sum \text{Net Balances} = 0.00$.
- **Explicit Settlement Ledger:** Suggested settlements never auto-mark as paid; balances update only upon explicit confirmation (`Mark Paid`).
- **Dual-Mode Execution:** Runs against the Flask + SQLite backend (`http://127.0.0.1:5000`) and automatically falls back to an in-browser `localStorage` DSA engine (`static/js/local_fallback.js`) if opened statically (e.g., VS Code Live Server).

---

## Project Structure

```text
Cash Flow Minimizer/
├── app.py                        # Flask application entry point & REST API endpoints
├── index.html                    # Smart redirect launcher for static/Live Server preview
├── requirements.txt              # Python package dependencies
├── run.bat                       # Windows one-click server launcher (.venv aware)
├── .env.example                  # Sample environment configuration
├── .github/workflows/ci.yml      # GitHub Actions CI test pipeline
├── core/                         # Modular DSA optimization & benchmarking engine
│   ├── graph.py                  # Directed weighted TransactionGraph (adjacency maps)
│   ├── heap.py                   # Custom binary MaxHeap with sifting & array inspection
│   ├── multiset.py               # BalanceMultiset with multiplicity & opposite-pair lookup
│   ├── minimizer_greedy.py       # Greedy Max-Heap solver + step-by-step state snapshots
│   ├── minimizer_multiset.py     # Ordered Multiset solver with symmetric-pair phase
│   ├── minimizer_optimal.py      # Exact Bitmask DP solver (global minimum transfers)
│   ├── benchmark.py              # Microsecond benchmark suite across all 3 solvers
│   └── models.py                 # Shared solver result & step trace data structures
├── database/
│   ├── models.py                 # SQLAlchemy ORM models, schema migrations, cent helpers
│   └── seed.py                   # First-run sample groups & realistic ledger seeder
├── services/
│   ├── splitting_engine.py       # Multi-payer & 4-way integer-cent expense splitter
│   ├── balance_service.py        # Group ledger aggregation & net balance verification
│   └── copilot_service.py        # Live-ledger AI Financial Copilot (+ optional Gemini hook)
├── static/
│   ├── css/style.css             # Dark & light fintech theme, responsive layout, Copilot drawer
│   └── js/
│       ├── app.js                # SPA state controller, API integration, Copilot UI
│       ├── graph_visualizer.js   # Interactive HTML5 Canvas directed graph renderer
│       ├── heap_visualizer.js    # Live binary heap slot visualizer & step player
│       └── local_fallback.js     # Full offline in-browser parity engine for static preview
├── templates/
│   └── index.html                # Single-page fintech application shell
└── tests/                        # 33 automated unit & end-to-end integration tests
    ├── test_graph.py
    ├── test_heap.py
    ├── test_multiset.py
    ├── test_minimizer.py
    ├── test_presets.py
    └── test_backend_api.py
```

---

## System Architecture

```text
+-------------------------------------------------------------------------+
|                        FRONTEND CLIENT (SPA)                            |
|  Overview & Analytics | Expenses Ledger | Debt Graph | Algorithm Studio |
|  Benchmarks           | Settlements     | AI Financial Copilot Drawer   |
+------------------------------------+------------------------------------+
                                     | REST API (JSON / Fetch)
+------------------------------------v------------------------------------+
|                      FLASK APPLICATION SERVER (app.py)                  |
|  Auth & Sessions      | Splitting Engine (Cents) | AI Copilot Service   |
|  Group & Invite Codes | Balance & Audit Service  | CSV/Report Exporters |
+------------------------------------+------------------------------------+
                                     |
+------------------------------------v------------------------------------+
|                     DSA OPTIMIZATION ENGINE (core/)                     |
|  1. Greedy Max-Heap (O(E + V log V))                                    |
|  2. Ordered Multiset (O(E + V log V))                                   |
|  3. Exact Bitmask DP (O(V * 2^V)) -> Provable Global Minimum            |
+------------------------------------+------------------------------------+
                                     | SQLAlchemy ORM
+------------------------------------v------------------------------------+
|                    SQLITE DATABASE (instance/cash_flow.db)              |
|  users | groups | group_members | expenses | expense_payers             |
|  expense_splits | settlements | activity_logs                           |
+-------------------------------------------------------------------------+
```

---

## Relational Database Schema

| Table | Primary Key | Key Columns | Purpose |
| :--- | :--- | :--- | :--- |
| `users` | `id` | `name`, `email` (unique), `password_hash`, `currency_code` | User profiles with PBKDF2 password hashes. |
| `groups` | `id` | `name`, `description`, `category`, `currency_code`, `invite_code` | Shared expense groups with independent ledgers & invite codes. |
| `group_members` | `id` | `group_id` (FK), `user_id` (FK), `role`, `joined_at` | Group membership & admin/member permissions. |
| `expenses` | `id` | `group_id` (FK), `title`, `amount_cents`, `category`, `split_type`, `is_recurring` | Expense master records stored in integer cents. |
| `expense_payers` | `id` | `expense_id` (FK), `user_id` (FK), `amount_paid_cents` | Supports one or multiple payers per bill. |
| `expense_splits` | `id` | `expense_id` (FK), `user_id` (FK), `owed_amount_cents`, `percentage`, `shares` | Tracks exact participant liability per expense. |
| `settlements` | `id` | `group_id` (FK), `payer_id` (FK), `receiver_id` (FK), `amount_cents`, `status` | Audit trail of explicitly confirmed settlement payments. |
| `activity_logs` | `id` | `group_id` (FK), `user_id` (FK), `action`, `details`, `created_at` | Chronological group activity feed. |

---

## Core DSA Engine (3 Algorithms)

### 1. Greedy Max-Heap (`core/minimizer_greedy.py`, `core/heap.py`)
- Uses two custom binary Max-Heaps (`CreditorsHeap` and `DebtorsHeap`).
- Repeatedly extracts the maximum creditor $C$ and maximum debtor $D$, settles $\min(C, D)$, and re-inserts any non-zero remainder.
- **Complexity:** $O(E + V \log V)$ time, $O(V)$ space. Guarantees at most $V - 1$ transfers.

### 2. Ordered Multiset Settlement (`core/minimizer_multiset.py`, `core/multiset.py`)
- Tracks net balances with multiplicity counts using `BalanceMultiset`.
- **Phase 1:** Eliminates exact opposite pairs ($+X$ and $-X$) in one transfer each without fragmenting matching amounts.
- **Phase 2:** Sifts remaining balances in sorted order via logarithmic insertion (`bisect.insort`).
- **Complexity:** $O(E + V \log V)$ time, $O(V)$ space.

### 3. Exact Bitmask DP (`core/minimizer_optimal.py`)
- Partitions the $M$ non-zero participants into the maximum number $K$ of disjoint zero-sum subsets, yielding the globally minimum number of transfers $M - K$.
- Guards runtime with a practical participant limit (`MAX_EXACT_PARTICIPANTS`) and cleanly falls back to heuristics on larger graphs.
- **Complexity:** $O(M \cdot 2^M)$ time, $O(2^M)$ space.

| Algorithm | Category | Data Structure | Time Complexity | Space Complexity | Optimality |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **Greedy Max-Heap** | Heuristic | Dual Binary Max-Heaps | $O(E + V \log V)$ | $O(V)$ | Efficient ($\le V - 1$ txs) |
| **Ordered Multiset** | Heuristic + Pair Match | Sorted Multiset + Hash Map | $O(E + V \log V)$ | $O(V)$ | Exact-opposite accelerated |
| **Exact Bitmask DP** | Exact Combinatorial | Bitmask Subset DP Table | $O(V \cdot 2^V)$ | $O(2^V)$ | Provably Minimum ($V - K$) |

#### Why Greedy Does Not Always Equal Global Minimum
For net balances $[+2, +3, +4, -4, -5]$:
- **Greedy Max-Heap** matches $+4$ with $-5$ (leaving $-1$), producing **4 transactions**.
- **Exact Bitmask DP** finds subsets $\{+4, -4\}$ and $\{+2, +3, -5\}$, settling all balances in **3 transactions**.

---

## Interactive Graph & Algorithm Studio

- **Original vs. Optimized Debt Graph:** Interactive HTML5 Canvas graph (`static/js/graph_visualizer.js`) with draggable nodes, curved directed edges, amount pills, and click-to-inspect node/edge breakdowns.
- **Step-by-Step Heap Player:** Auto-play, pause, step forward/backward, reset, and speed multiplier controls displaying live array representations (`[0, 1, 2, ...]`) of both Max-Heaps at each settlement step.
- **Algorithm Benchmark Tab:** Side-by-side table comparing transaction counts, reduction percentage, microsecond runtime, and optimality status across all three solvers.

---

## AI Financial Copilot

Accessible from the **AI Copilot** button in the top navigation bar (`services/copilot_service.py` + `#copilotDrawer`):
- **Live Context Banner:** Automatically summarizes what the active user should do next (who to pay, who to collect from, or settled status).
- **Zero-Key Deterministic Engine:** Answers natural-language queries (*"What am I supposed to do?"*, *"Explain the settlement plan"*, *"Compare Greedy vs Exact DP"*, *"Where are we spending the most?"*, *"How do I create a fresh group?"*) directly from live balances, category totals, and benchmark results.
- **Actionable Deep Links:** Replies include one-click buttons (`Open Settlements`, `View Debt Graph`, `Open Algorithm Studio`, `Add Expense`) that navigate directly to the relevant tab or modal.
- **Optional Gemini Integration:** Set `GEMINI_API_KEY` in your environment to enable Gemini 2.0 Flash synthesis on top of the live ledger context.

---

## REST API Reference

| Domain | Method & Route | Description |
| :--- | :--- | :--- |
| **Auth** | `GET /api/auth/me` | Get active authenticated session user |
| | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout` | Register, sign in, or sign out |
| | `PUT /api/auth/profile` | Update user display name and default currency |
| | `POST /api/auth/switch-demo-user` | Switch active persona inside workspace |
| **Groups** | `GET /api/groups`, `POST /api/groups`, `DELETE /api/groups/<id>` | List, create (including fresh workspaces), or delete groups |
| | `GET /api/groups/<id>`, `POST /api/groups/join` | Fetch group details or join via invite code |
| | `POST /api/groups/<id>/members`, `DELETE /api/groups/<id>/members/<uid>` | Add or remove participants |
| **Expenses** | `GET /api/groups/<id>/expenses`, `POST /api/groups/<id>/expenses` | Filter/search expenses or log multi-payer split bills |
| | `PUT /api/expenses/<id>`, `DELETE /api/expenses/<id>` | Edit or delete an expense and recalculate balances |
| **DSA & Copilot** | `GET /api/groups/<id>/balances` | Live member balances and original debt graph |
| | `POST /api/groups/<id>/optimize` | Run `greedy_heap`, `ordered_multiset`, or `exact_dp` |
| | `GET /api/groups/<id>/benchmark` | Benchmark all 3 algorithms in microseconds |
| | `POST /api/groups/<id>/copilot` | Query the AI Financial Copilot on live group state |
| | `GET /api/presets`, `GET /api/presets/<id>`, `POST /api/optimize` | Curated presets and standalone optimization endpoint |
| **Settlements & Exports** | `GET /api/groups/<id>/settlements`, `POST /api/groups/<id>/settlements/record` | View settlement history and confirm payments |
| | `GET /api/groups/<id>/analytics`, `GET /api/groups/<id>/activity` | Category/monthly analytics and group activity logs |
| | `GET /api/groups/<id>/export-csv`, `GET /api/groups/<id>/export-report` | Export expense CSV or Markdown settlement report |

---

## Automated Test Suite (33 Tests)

Run all unit and end-to-end API tests with strict deprecation checks:

```bash
python -W error::DeprecationWarning -m unittest discover -s tests -p "test_*.py" -v
```

- `tests/test_graph.py` (8 tests): Directed debt graph edges, cycles, validation, and vertex removal.
- `tests/test_heap.py` (5 tests): Binary Max-Heap invariants, duplicate keys, and serialization.
- `tests/test_multiset.py` (4 tests): Multiplicity tracking and symmetric opposite-pair lookup.
- `tests/test_minimizer.py` (7 tests): Convergence, circular debts, integer-cent precision, and Greedy vs. Exact DP divergence.
- `tests/test_backend_api.py` (8 tests): Group creation, fresh workspaces, invite codes, multi-payer splits, settlement recording, 3-algorithm benchmarks, CSV/Markdown export, and AI Copilot responses.
- `tests/test_presets.py` (1 test): Preset balance conservation and transaction optimization invariants.

---

## Local Setup & Execution

### 1. Create a Virtual Environment & Install Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Optional Environment Configuration
Copy `.env.example` to `.env` if you want to customize `SECRET_KEY`, `PORT`, or set `GEMINI_API_KEY`.

### 3. Start the Application
```powershell
python app.py
```
*(Or double-click `run.bat` on Windows.)*

Open **`http://127.0.0.1:5000`** in your browser. On first launch, the database initializes automatically with sample groups — or click **+ New Group** with **Start a completely fresh workspace** checked to enter your own participants immediately.
