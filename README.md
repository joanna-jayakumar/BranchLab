# BranchLab — Control Hazard and Branch Prediction Simulator

**BranchLab** is an offline, cycle-accurate educational Computer Architecture workstation built for MSc Digital Forensics & Information Security study. It simulates a simplified single-issue, in-order, five-stage (`IF / ID / EX / MEM / WB`) 32-bit RISC-style CPU with genuine hazard detection, data forwarding, 10 branch prediction strategies, finite BHT/BTB structures, architectural oracle verification, performance benchmarking, SQLite reproducibility, ReportLab PDF reporting, and a conceptual microarchitectural security laboratory.

## Key Engineering Highlights
- **Dual-Mode Educational Experience**:
  - **Explore Mode**: 6 guided, beginner-friendly interactive lessons (*Inside a Processor*, *Working in Parallel*, *The Decision Problem*, *Wait, Guess or Restart?*, *Can a Processor Learn?*, and *When Guessing Becomes Risky*) backed by the real CPU simulation engine, real predictor classes, real benchmarking, and real conceptual security model—with `Inspect in Engineering Mode` reproducible replays.
  - **Engineering Mode**: Complete 5-workspace technical workstation (`Simulator`, `Predictors`, `Benchmark`, `Security`, `Reference`) with progressive disclosure and persistent state preservation across mode switches.
- **Genuine Cycle-by-Cycle Simulation Engine (`core/`)**: Strict two-phase commit (`current_state` -> `next_state`), split-cycle register file (`R0` hardwired to `0`), 32-bit wrapping two's-complement arithmetic, little-endian word-aligned data memory, configurable branch resolution (`ID`, `EX`, `MEM`), and safe non-speculative `HALT` retirement.
- **Sequential Reference Interpreter Oracle (`core/reference_interpreter.py`)**: Independently verifies that every pipelined configuration and branch predictor produces exact architectural equivalence (all 32 registers and data memory).
- **10 Branch Handling Strategies (`predictors/`)**: Stall Until Resolution, Sequential Fetch with Flush Recovery, Always Taken, Always Not Taken, BTFNT, 1-Bit BHT, 2-Bit Saturating Counter BHT, Gshare (GHR XOR PC), Local-History Two-Level Adaptive (LHT -> PHT), and Tournament (Local + Global + Choice Meta-Predictor), plus a configurable finite BTB (LRU/FIFO + optional Ideal BTB educational mode).
- **22 Built-In Deterministic Workloads (`workloads/library.py`)**: Spanning ideal pipelining, RAW chains, load-use stalls, store forwarding, loop exits, alternating/correlated branches, BHT aliasing, BTB thrashing, unified memory structural conflicts, seeded PRNG branches, and wrong-path register/memory/HALT protection.
- **Conceptual CPU Security Laboratory (`security/`)**: Clearly separated toy speculative execution and direct-mapped cache timing model using synthetic fictional data only (Spectre v1 conceptual demonstration, LFENCE-style speculation barrier, branchless index masking, transient cache invalidation).
- **Offline Operation after setup**: Zero external CDNs, zero external APIs, zero telemetry. Binds to `127.0.0.1:5050` by default.

## Quick Installation & Launch (Windows 11, Python 3.13)
1. Double-click or run `setup.bat` in the repository folder (creates `.venv` and installs `Flask`, `reportlab`, `pytest`).
2. Run `run.bat` to start the local server at `http://127.0.0.1:5050`.
3. Open `http://127.0.0.1:5050` in any modern browser.

## Running Automated Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Documentation
- [Academic & Technical Report](docs/ACADEMIC_REPORT.md)
- [REST API & SQLite Database Specification](docs/API_AND_DATABASE.md)
- [Requirements Traceability Matrix](REQUIREMENTS_MATRIX.md)
- [Architecture Decision Records](ARCHITECTURE_DECISIONS.md)

## Project report and diagrams
- [Final project report](docs/Final_Project_Report.pdf)
- [System architecture](docs/diagrams/system_architecture.svg)
- [Pipeline datapath](docs/diagrams/pipeline_datapath.svg)
- [Cycle algorithm](docs/diagrams/cycle_algorithm.svg)
- [Two-bit predictor](docs/diagrams/two_bit_counter.svg)
- [Test report](docs/TEST_REPORT.md)

Initial setup may require internet access to install dependencies. Runtime is local. To use a different port, set `BRANCHLAB_PORT` before launching. The batch banner displays the default port; the Flask server output gives the actual port.

## Experimental finding
For the supplied W09 repeated-loop benchmark, stalling requires 102 cycles and Always Taken/BTFNT require 79 (1.29x speedup). All ten strategies report reference-interpreter verification. The supplied W12 correlated-branch experiment favors Gshare (83 vs 119 cycles). These are simulated results, not physical CPU measurements.

## Demonstration Video

[Watch the BranchLab Demonstration](docs/demonstration/BranchLab_Demo.mp4)
