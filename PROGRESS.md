# BranchLab — Development Progress Log

## Phase A: Environment, Architecture & ISA Specification — DONE
- [x] Inspected Windows 11 workspace (`D:\BranchLab`) and configured Python 3.13.16 virtual environment (`.venv`).
- [x] Installed `Flask 3.1.3`, `reportlab 5.1.3`, `pytest 9.2.0`.
- [x] Created `requirements.txt`, `config.py`, `setup.bat`, `run.bat`, `pytest.ini`, `README.md`.
- [x] Created `IMPLEMENTATION_PLAN.md`, `REQUIREMENTS_MATRIX.md`, `PROGRESS.md`, `ARCHITECTURE_DECISIONS.md`.

## Phase B: Parser, Reference Interpreter & Core CPU Pipeline Engine — DONE
- [x] Implemented `core/isa.py`, `core/instruction.py`, `core/registers.py`, `core/memory.py`, `core/alu.py`.
- [x] Implemented two-pass `core/parser.py` and non-pipelined `core/reference_interpreter.py`.
- [x] Implemented two-phase cycle engine (`core/state.py`, `core/pipeline.py`, `core/cpu.py`) with snapshot step-back and breakpoints.

## Phase C: Hazards, Forwarding & Branch Prediction — DONE
- [x] Implemented `core/hazards.py` and `core/forwarding.py` with explicit hazard priority order.
- [x] Implemented all 10 branch strategies, finite BHT, and finite BTB in `predictors/`.

## Phase D: Analytics, Workloads, Persistence, Reports & Flask API — DONE
- [x] Implemented `analytics/metrics.py`, `analytics/benchmark.py`, `analytics/reports.py`.
- [x] Implemented all 22 deterministic workloads in `workloads/library.py`.
- [x] Implemented SQLite `persistence/database.py` and `persistence/repository.py`.
- [x] Implemented validated Flask REST API in `api/validation.py`, `api/routes.py`, `app.py`.

## Phase E & F: MicroArch Frontend, Visualizations, Predictor Lab & Benchmarking — DONE
- [x] Implemented Dark/Light MicroArch themes (`static/css/theme.css`, `static/css/layout.css`) and 9 workspaces (`templates/index.html`).
- [x] Implemented SVG Datapath (`datapath.js`), Timing Diagram (`timing.js`), offline Canvas charts & 2-bit FSM (`charts.js`), and full controller (`app.js`).

## Phase G: Conceptual CPU Security Laboratory — DONE
- [x] Implemented separated synthetic model (`security/cache_model.py`, `security/speculation_model.py`, `security/mitigations.py`).

## Phase H: Academic Documentation & Sample Reports — DONE
- [x] Generated real sample PDF, CSV, and JSON reports in `exports/`.
- [x] Authored `docs/ACADEMIC_REPORT.md`, `docs/API_AND_DATABASE.md`, `docs/TEST_REPORT.md`.

## Phase I: Comprehensive Automated & Manual Browser QA — DONE
- [x] 50/50 automated `pytest` tests passing (including all 22 workloads and 15 randomized differential trials).
- [x] Live browser QA verified all 9 workspaces, controls, charts, oracle check, persistence, and theme toggle with 0 console errors.
## Phase J: UI/UX Refinement & Simplification (MicroArch v2) — DONE
- [x] Backed up original v1 frontend to `backups/frontend_v1/` and documented full feature mapping in `docs/UI_REDESIGN_MAP.md`.
- [x] Consolidated 9 workspaces into 5 horizontal nav destinations (`Simulator`, `Predictors`, `Benchmark`, `Security`, `Reference`) opening directly into `Simulator`.
- [x] Implemented live 5-stage `IF → ID → EX → MEM → WB` pipeline strip, 6 contextual tabs with optional `Split View`, slide-over `Controls & Config` drawer, and expandable `Performance Details` bottom drawer.
- [x] Implemented predictor-aware progressive disclosure in `Predictors`, single switchable chart + expandable advanced metrics in `Benchmark`, guided 5-step interactive flow in `Security`, and searchable indexed `Reference` (including SQLite Saved Experiments & PDF/CSV/JSON Report Generation).
- [x] Verified 50/50 automated `pytest` tests and live browser QA at `1366×768` and `1920×1080` with 0 console errors and full state preservation across navigation, drawers, and Dark/Light themes.

## Phase K: Dual-Mode Educational Experience (Explore Mode + Engineering Mode) — DONE
- [x] Created backup checkpoint in `backups/frontend_v2/`.
- [x] Added isolated stateless Explore Mode endpoints (`/api/explore/run-program`, `/api/explore/compare-strategies`, `/api/explore/predictor-interactive`) in `api/routes.py` without modifying the core CPU engine.
- [x] Implemented restrained Mode Selection screen (`#mode-landing`), persistent mode switcher with `localStorage` memory, and non-destructive mode switching that preserves Engineering Mode simulation state.
- [x] Implemented all 6 Explore Mode interactive lessons in `static/js/explore.js` and `static/css/explore.css`, each backed by genuine engine/predictor/benchmark/security results and offering `Inspect in Engineering Mode` reproducible replay.
- [x] Applied Engineering Mode §9 refinements: horizontal Benchmark bar charts with full readable strategy names, enlarged 1-bit & 2-bit SVG FSMs with saturation self-loops, `COMPLETED`/`ACTIVE` pipeline badges, clarified storage accounting, and `PENDING BRANCH RECOVERY` on Security Steps 1–2.
- [x] Added `tests/test_explore_api.py` (54/54 automated tests passing) and verified both modes live in browser at `1366×768` and `1920×1080` with 0 console errors.


