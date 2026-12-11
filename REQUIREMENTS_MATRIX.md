# BranchLab — Requirements Traceability Matrix

| Req ID | Specification Section | Requirement Summary | Status | Implementation Location | Verification |
|---|---|---|---|---|---|
| R-01 | §1 Dev Environment | Python 3.13, Flask, SQLite, ReportLab, Pytest, offline, `.venv` | Done | `requirements.txt`, `setup.bat`, `run.bat` | Verified |
| R-02 | §2 Engineering Principles | Genuine cycle-by-cycle engine, decoupled from frontend, no fake data | Done | `core/` | Verified (pytest + oracle) |
| R-03 | §3 CPU Architecture | 5-stage 32-bit RISC CPU, R0-R31 (R0=0), 4-byte PC, little-endian DMEM, ID/EX/MEM branch resolution | Done | `core/cpu.py`, `core/pipeline.py`, `core/registers.py`, `core/memory.py` | Verified (pytest) |
| R-04 | §4 Custom ISA | 22 instructions, labels, hex/signed imms, alignment/validation, safe HALT | Done | `core/isa.py`, `core/parser.py` | Verified (pytest) |
| R-05 | §5 Pipeline Engine | Current/next state separation, draining, speculative tracking, sequential reference oracle | Done | `core/pipeline.py`, `core/reference_interpreter.py` | Verified (differential tests) |
| R-06 | §6 Hazard Detection | Control, Data RAW/load-use/forwarding, Structural unified memory, explicit priorities | Done | `core/hazards.py`, `core/forwarding.py` | Verified (pytest + browser) |
| R-07 | §7 Branch Strategies | All 10 strategies, no wrong-path training, unconditional JUMP separation | Done | `predictors/` | Verified (pytest + benchmark) |
| R-08 | §8 BHT | Finite configurable BHT, 1-bit/2-bit, aliasing, access counters, state inspection | Done | `predictors/bht.py` | Verified (pytest + browser) |
| R-09 | §9 BTB | Finite configurable BTB, tag/valid/target, LRU/FIFO, hit/miss, ideal-target toggle | Done | `predictors/btb.py` | Verified (pytest + browser) |
| R-10 | §10 Global/Local History | GHR, Gshare XOR, LHT/LPHT, Tournament meta-predictor | Done | `predictors/gshare.py`, `predictors/local_history.py`, `predictors/tournament.py` | Verified (pytest + browser) |
| R-11 | §11 Simulation Controls | Load, Validate, Run, Pause, Step Fwd/Back, Reset, Breakpoints, Cycle/Retire limits | Done | `core/cpu.py`, `api/routes.py`, `static/js/app.js` | Verified (pytest + browser) |
| R-12 | §12 Pipeline Visualizations | Live SVG CPU Datapath + Scrollable/Zoomable Timing Diagram | Done | `static/js/datapath.js`, `static/js/timing.js` | Verified (browser) |
| R-13 | §13 Assembly Editor | Line numbers, breakpoints, error markers, import/export, ISA ref | Done | `templates/index.html`, `static/js/app.js` | Verified (browser) |
| R-14 | §14 CPU State Inspector | 32 regs (Dec/Signed/Hex/Bin), pipeline regs, DMEM/IMEM, ALU, change highlight | Done | `static/js/app.js` | Verified (browser) |
| R-15 | §15 Execution Trace | Structured event log, filters, CSV/JSON export | Done | `core/state.py`, `static/js/app.js` | Verified (pytest + browser) |
| R-16 | §16 Branch Prediction Lab | Synthetic sequences, predictor state machines, BHT/BTB/GHR inspection | Done | `api/routes.py`, `static/js/app.js`, `static/js/charts.js` | Verified (pytest + browser) |
| R-17 | §17 Performance Analytics | All 30+ metrics, retired-based CPI/IPC, N/A zero-denom, unique stalls, speedup | Done | `analytics/metrics.py` | Verified (pytest + browser) |
| R-18 | §18 Benchmarking Workspace | Multi-strategy runs, oracle verification, charts, sorting/filtering, table size sweeps | Done | `analytics/benchmark.py`, `static/js/app.js` | Verified (pytest + browser) |
| R-19 | §19 Built-in Workloads | All 22 documented deterministic assembly workloads | Done | `workloads/library.py` | Verified (22/22 pytest) |
| R-20 | §20 CPU Security Lab | Separate toy speculative execution + cache timing side-channel + mitigation model | Done | `security/`, `static/js/app.js` | Verified (pytest + browser) |
| R-21 | §21 Persistence | SQLite saved programs, configs, runs, benchmarks, reopen/delete/export | Done | `persistence/database.py`, `persistence/repository.py` | Verified (pytest + browser) |
| R-22 | §22 Report Generation | ReportLab PDF with graphs/tables, CSV/JSON exports, trace report | Done | `analytics/reports.py`, `exports/` | Verified (pytest + sample PDF) |
| R-23 | §23 MicroArch UI (v2 Refined) | Minimal 5-workspace horizontal nav, progressive disclosure, live pipeline strip, drawers, dark/light themes | Done | `templates/index.html`, `static/css/`, `static/js/app.js`, `docs/UI_REDESIGN_MAP.md` | Verified at 1366×768 & 1920×1080 (0 console errors) |
| R-24 | §26 Automated Testing | Parser, CPU, Pipeline, Predictors, Integration, Differential randomized tests | Done | `tests/` | Verified (50/50 passed) |
| R-25 | §27 Manual Browser QA | Live browser verification of all 9 workspaces & workflows | Done | `docs/TEST_REPORT.md` | Verified (0 console errors) |
| R-26 | §28 Academic Docs | Complete docs in `docs/` including Mermaid diagrams, manual | Done | `docs/` | Verified |
| R-27 | Dual-Mode Experience | Mode selection screen, Explore Mode (6 real-engine lessons), persistent mode switch, Inspect in Engineering Mode replay, §9 refinements | Done | `api/routes.py`, `templates/index.html`, `static/css/explore.css`, `static/js/explore.js`, `static/js/charts.js`, `tests/test_explore_api.py` | Verified (54/54 pytest + live browser QA) |
