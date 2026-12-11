# BranchLab — Verified Test & Quality Assurance Report

## 1. Automated Test Suite (`pytest`)
- **Environment**: Windows 11, Python 3.13.16, `D:\BranchLab\.venv`, `pytest 9.2.0`
- **Command**: `D:\BranchLab\.venv\Scripts\pytest.exe -v`
- **Result**: **54 passed, 0 failed**

### Test Coverage Breakdown
- `tests/test_explore_api.py` (4 tests): `/api/explore/run-program` + 5-stage non-overlapping sequential model comparison, `/api/explore/compare-strategies` oracle verification, `/api/explore/predictor-interactive` pre-reveal predictions & 2-bit state transitions, and strict Engineering Mode simulator state isolation.
- `tests/test_parser.py` (6 tests): All 22 valid ISA instructions, inline comments (`#`, `;`, `//`), case-insensitivity, invalid instructions with line numbers, invalid registers (`R32`, `X2`), missing/extra operands, duplicate/undefined labels, signed/hex immediates, memory operand parsing, static misalignment/bounds validation.
- `tests/test_cpu_and_pipeline.py` (10 tests): 32-bit wrapping arithmetic & overflow, signed comparisons, logical right shift, `R0` hardwired-zero protection, little-endian data memory & alignment/bounds errors, ideal 5-stage pipeline cycle count (`5 + N - 1`), load-use stall & forwarding on/off equivalence, unified memory structural stalls, wrong-path register/memory/HALT protection across `ID`, `EX`, and `MEM` resolution stages, step-backward snapshot fidelity, breakpoints, and infinite-loop cycle limits.
- `tests/test_predictors.py` (7 tests): 2-bit saturating counter transitions & saturation, 1-bit immediate flips, BTFNT backward/forward logic, BHT aliasing detection, BTB LRU and FIFO replacement policies, Gshare/Local-History/Tournament alternating pattern learning, and `Sequential Fetch w/ Flush` == `Always Not Taken` equivalence.
- `tests/test_integration_and_differential.py` (27 tests):
  - All 22 built-in workloads execute cleanly and match both expected architectural registers/memory AND the sequential `ReferenceInterpreter`.
  - 15 seeded randomized differential trials (`seed=202604`) comparing `PipelineEngine` vs `ReferenceInterpreter` across randomized strategies, resolution stages (`ID`/`EX`/`MEM`), forwarding on/off, Harvard/Unified memory, BHT/BTB sizes, and ideal/finite BTB.
  - Multi-strategy benchmark reproducibility and oracle verification.
  - SQLite persistence CRUD (`saved_programs`, `simulation_runs`, `benchmark_runs`).
  - CSV trace/benchmark export and ReportLab PDF generation (`%PDF` header & structure check).
  - Conceptual CPU Security Laboratory unmitigated vs `speculation_barrier` verification.
  - Flask REST API endpoint integration and HTTP 400 validation checks.

## 2. Live Browser Manual Acceptance QA (`http://127.0.0.1:5050`)
Verified interactively in a live browser session against `http://127.0.0.1:5050` with **0 console errors**:
- [x] Pipeline Simulator initial load (Workload 08 loaded, SVG 5-stage datapath rendered).
- [x] `Step` x2 -> `Step Back` x1 (cycles `0 -> 1 -> 2 -> 1`), `Run All` (41 cycles, `R2 = 55`, 35 timing rows, 66 trace rows).
- [x] `Verify Oracle` returned `ORACLE: PASS (EXACT MATCH)`.
- [x] All 9 workspaces navigated and verified functional: Overview & Reference (22 workloads + 22 ISA instructions), Pipeline Simulator, Assembly Editor, Branch Predictor Lab (`TNTNTN` preset + FSM SVG), Hazard & Forwarding Inspector, Benchmarking (all 10 strategies `PASS` + Canvas charts), CPU Security Lab (disclaimer, unmitigated vs `Speculation Barrier` via direct click, non-overlapping timing chart), Experiments & Reports (`Save Active Simulation` persisted to SQLite), Technical Docs.
- [x] Dark <-> Light theme toggle verified cleanly.
- [x] Top toolbar wrapping verified at `1440x900` with zero horizontal overflow.

### Dual-Mode Browser Acceptance QA (`http://127.0.0.1:5050` — `1366×768` & `1920×1080`, 0 console errors)
- [x] Initial Mode Selection screen rendered cleanly with restrained two-panel Explore / Engineering selector and Theme toggle.
- [x] Explore Mode Lesson 1 (`R1=7, R2=5, R3=12`, Technical Details toggle), Lesson 2 (8 instructions, `40` vs `12` cycles, `3.33×` speedup), Lesson 3 (`BEQ` decision tree + real engine outcome), Lesson 4 (`56` / `55` / `41` cycles horizontal chart + plain-English interpretation), Lesson 5 (pre-reveal prediction + enlarged 2-bit FSM with saturation self-loops + running accuracy), Lesson 6 (16-line cache grid + `Speculation Barrier` closing leak).
- [x] Cross-mode `Open in Benchmark` reproducible replay banner + full horizontal strategy chart verified.
- [x] Engineering Mode Simulator state preserved across Explore ↔ Engineering mode switches (`Cycle 3` preserved).
- [x] Engineering Mode Security Step 1 verified `PENDING BRANCH RECOVERY` (no premature leak) and Step 4 verified timing chart.
- [x] Dark/Light theme switching verified in both modes with 0 console errors.

