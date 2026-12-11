# BranchLab — Implementation Plan

## Project Overview
**BranchLab — Control Hazard and Branch Prediction Simulator** is an offline, postgraduate-grade educational CPU architecture simulator built with Python 3.13, Flask, SQLite, ReportLab, and vanilla HTML5/CSS3/JS (MicroArch workstation aesthetic).

## Phased Delivery Schedule

### Phase A: Environment, Architecture & ISA Specification
- Create Python 3.13 virtual environment (`.venv`) and install `Flask`, `reportlab`, `pytest`.
- Define `requirements.txt`, `config.py`, `setup.bat`, `run.bat`.
- Establish `IMPLEMENTATION_PLAN.md`, `REQUIREMENTS_MATRIX.md`, `PROGRESS.md`, `ARCHITECTURE_DECISIONS.md`.
- Specify 32-bit RISC-style ISA (22 instructions), 32-bit wrapping arithmetic, little-endian data memory, and pipeline semantics.

### Phase B: Parser, Reference Interpreter & Core CPU Pipeline Engine
- Implement `core/isa.py`, `core/instruction.py`, `core/registers.py`, `core/memory.py`, `core/alu.py`.
- Implement strict assembly parser (`core/parser.py`) with line-numbered errors, label resolution, signed/hex immediates, memory operands, and alignment/range checks.
- Implement non-pipelined sequential `core/reference_interpreter.py` for architectural oracle verification.
- Implement cycle-by-cycle `core/state.py`, `core/pipeline.py`, and `core/cpu.py` with snapshot recording for step-backward inspection and infinite-loop safeguards.

### Phase C: Hazards, Forwarding & Branch Prediction
- Implement `core/hazards.py` (control, data RAW, load-use, structural unified memory) with explicit hazard priority rules.
- Implement `core/forwarding.py` (EX/MEM and MEM/WB forwarding to ALU, store data, and branch comparators).
- Implement all 10 branch strategies in `predictors/`: `base.py`, `static.py`, `one_bit.py`, `two_bit.py`, `bht.py`, `btb.py`, `gshare.py`, `local_history.py`, `tournament.py`.
- Support configurable branch resolution stages (`ID`, `EX`, `MEM`), finite BHT/BTB, GHR/LHT, aliasing tracking, and ideal-target comparison mode.

### Phase D: Analytics, Workloads, Persistence, Reports & Flask API
- Implement `analytics/metrics.py` (all 30+ required metrics, zero-denominator N/A handling, non-overlapping unique stall counting).
- Implement `analytics/benchmark.py` (multi-strategy comparison, reference oracle equivalence check, speedup calculation).
- Create all 22 deterministic workloads in `workloads/`.
- Implement `persistence/database.py` and `persistence/repository.py` (SQLite schema, transactions, experiment reproducibility).
- Implement `analytics/reports.py` (ReportLab PDF reports with vector charts, CSV/JSON trace and summary exports).
- Implement `api/validation.py`, `api/routes.py`, and `app.py` bound to `127.0.0.1`.

### Phase E: MicroArch Engineering UI & Interactive Visualizations
- Build dark/light MicroArch theme (`static/css/theme.css`, `static/css/layout.css`).
- Build all 9 integrated workspaces in `templates/index.html` and modular `static/js/` files.
- Interactive SVG Live CPU Datapath with active signal/forwarding/flush highlighting and component inspector.
- Interactive Pipeline Timing Diagram (scrollable, zoomable, filterable, dynamic instruction instances).
- Assembly editor with line numbers, syntax highlighting, breakpoint toggles, error markers, import/export.
- CPU State Inspector (32 registers in Dec/Signed/Hex/Bin, pipeline registers, memory hex view, changed-value highlighting).
- Structured Execution Trace with filtering and CSV/JSON export.

### Phase F: Branch Prediction Laboratory & Benchmarking Workspace
- Interactive Branch Prediction Lab supporting synthetic outcome sequences (`TTTTN`, `TNTNTN`, etc.) using the real backend predictor classes.
- Interactive BHT, BTB, GHR, LHT, and Tournament state machine visualizations.
- Benchmarking Workspace with Canvas/SVG bar & line charts, sortable comparison tables, table-size sweeps, and architectural verification badges.

### Phase G: Educational CPU Security Laboratory
- Implement `security/cache_model.py`, `security/speculation_model.py`, `security/mitigations.py`.
- Strictly synthetic toy speculative execution & cache timing side-channel model (Spectre v1 conceptual demonstration, speculation barrier / LFENCE-like mitigation, performance vs security trade-off comparison).

### Phase H: Academic & Technical Documentation + Sample Reports
- Produce comprehensive documentation in `docs/` (architecture, algorithms, Mermaid diagrams, ISA reference, API docs, database schema, test plan, source walkthrough, user manual).
- Generate real sample PDF/CSV/JSON reports into `exports/` from actual simulator runs.

### Phase I: Comprehensive Automated & Manual Browser QA
- Write full `pytest` suite in `tests/` including parser, CPU, pipeline, hazards, predictors, security lab, API, persistence, reports, and seeded randomized differential tests against the reference interpreter.
- Launch Flask app and verify all 9 workspaces, charts, controls, breakpoints, step-back, exports, and console cleanliness in a real browser.
