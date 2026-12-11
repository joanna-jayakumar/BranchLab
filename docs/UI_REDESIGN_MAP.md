# BranchLab — UI/UX Redesign Feature Mapping (v1 -> v2)

This document maps every feature from the original 9-workspace interface to the simplified 5-workspace progressive-disclosure interface so that **zero technical functionality is lost**.

| Original Location (v1 — 9 Workspaces) | Relocated Destination (v2 — 5 Workspaces) | Access Pattern |
|---|---|---|
| 1. Overview & Architecture Reference | **Reference** -> `CPU Architecture`, `Instruction Set`, and **Simulator** Workload selector | Indexed reference reader + direct simulator start |
| 2. CPU Pipeline Simulator (5 simultaneous panels) | **Simulator** (primary workspace): Live 5-stage `IF → ID → EX → MEM → WB` strip + contextual tabs (`Program`, `Timing Diagram`, `Registers & Memory`, `Datapath`, `Execution Trace`, `Hazards`) + optional `Split View` | Progressive disclosure (1 tab active by default, optional split) |
| 3. Assembly Editor & Debugger | **Simulator** -> `Program` tab (line numbers, breakpoints, validation, import/export `.asm`, workload reset, workload doc popover) | Directly inside Simulator without context-switching |
| 4. Branch Prediction Laboratory | **Predictors** workspace (contextual controls shown only for selected predictor + Step/Run/Reset + contextual tabs: `State Transitions`, `BHT`, `BTB`, `Global History`, `Local History`, `Tournament Selection`, `Prediction Trace`) | Clean, predictor-aware disclosure |
| 5. Hazard & Forwarding Inspector | **Simulator** -> `Hazards` tab + **Reference** -> `Pipeline Hazards` | Contextual tab in Simulator |
| 6. Performance Benchmarking | **Benchmark** workspace (single switchable Canvas chart + concise table + expandable `Advanced Metrics & Table-Size Sweep` + `Export` menu) | Focused comparison view |
| 7. CPU Security Laboratory | **Security** workspace (5-step guided interactive experiment: `Initial State` -> `Speculative Execution` -> `Branch Recovery` -> `Arch vs Microarch Effects` -> `Mitigation Comparison`) | Guided step-by-step disclosure |
| 8. Saved Experiments & Reports | **Reference** -> `Saved Experiments` and `Report Generation` (+ quick Save/Export in Benchmark & Simulator controls) | Indexed reference sections + contextual actions |
| 9. Technical Documentation & Help | **Reference** -> searchable indexed sections (`User Manual`, `Performance Formulas`, `Assumptions & Limitations`, `Security Concepts`, etc.) | Single readable section at a time |
| Permanent Left Sidebar (Predictor Config) | **Simulator** -> `Controls & Config` drawer (also includes `Step Back`, `Jump to Cycle`, `Run All`, `Verify Oracle`, `Speed`, `Max Cycles`, `Max Retired`, `Initial Regs/Mem`) | On-demand settings drawer |
| Mini-Metrics & Full Metrics | **Simulator** bottom status bar (`Cycles`, `Retired`, `CPI`, `Branch Accuracy`) + expandable `Performance Details` drawer (all 30+ metrics) | Essential metrics always visible; full details on demand |
