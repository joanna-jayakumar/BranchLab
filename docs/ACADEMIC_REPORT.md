# BranchLab — Academic & Technical Report

## 1. Abstract
Modern pipelined processors rely on speculative instruction fetching and dynamic branch prediction to sustain high instruction throughput despite frequent control-flow changes. However, control hazards, data dependencies, structural resource conflicts, and microarchitectural side effects of speculation create intricate trade-offs between performance and security. **BranchLab** is an offline, cycle-accurate educational simulator modelling a five-stage (`IF`, `ID`, `EX`, `MEM`, `WB`) 32-bit RISC-style CPU, ten branch handling strategies, finite Branch History Tables (BHT) and Branch Target Buffers (BTB), an architectural reference interpreter oracle, and a conceptual microarchitectural timing side-channel laboratory.

## 2. Problem Statement & Objectives
### Problem Statement
Students studying Computer Architecture and Information Security often encounter pipelining, branch prediction, and speculative execution vulnerabilities (such as Spectre) solely through static textbook diagrams. Without an interactive, cycle-accurate environment backed by genuine hardware state machines, it is difficult to observe how predictor aliasing, BTB capacity misses, forwarding paths, resolution-stage choices, and transient cache state interact.

### Objectives
1. Implement a genuine cycle-by-cycle 5-stage 32-bit RISC pipeline engine decoupled from the user interface.
2. Model control, data (RAW / load-use), and structural (unified memory) hazards with explicit priority rules and verify correctness against a non-pipelined sequential oracle.
3. Implement and benchmark 10 static, dynamic, two-level adaptive, and hybrid branch predictors alongside a finite BTB.
4. Provide a restrained engineering workstation UI (MicroArch) with live SVG datapath, scrollable pipeline timing diagram, state inspector, predictor lab, benchmarking charts, SQLite persistence, and ReportLab PDF export.
5. Demonstrate speculative execution vs architectural rollback and conceptual cache timing side channels safely using a strictly separated synthetic model.

### Scope & Honest Limitations
- BranchLab models a **simplified single-issue, in-order 5-stage 32-bit RISC-style CPU**. It is **not** a commercial processor emulator or a full RISC-V RV32I implementation.
- WAR and WAW hazards cannot occur in this strict in-order pipeline and are therefore explained conceptually rather than artificially injected.
- The CPU Security Laboratory uses a separate synthetic toy model operating solely on fictional data; an ordinary 5-stage in-order pipeline without caches or out-of-order execution does not reproduce real Spectre exploits.

## 3. System & CPU Architecture

### 3.1 System Architecture Diagram
```mermaid
flowchart LR
    UI["MicroArch Frontend (HTML5/CSS3/Vanilla JS + SVG/Canvas)"] -->|Offline REST JSON| API["Flask API Layer (127.0.0.1:5050)"]
    API --> SIM["CPUSimulator & PipelineEngine"]
    API --> LAB["Branch Prediction Lab"]
    API --> BENCH["Benchmarking Engine"]
    API --> SEC["Conceptual Security Lab"]
    API --> DB["SQLite Repository (data/branchlab.db)"]
    API --> REP["ReportLab PDF / CSV / JSON"]
    SIM --> PRED["Predictors (10 Strategies + BHT + BTB)"]
    SIM --> ORACLE["Sequential Reference Interpreter"]
    BENCH --> SIM
    BENCH --> ORACLE
```

### 3.2 Five-Stage Pipeline Datapath Diagram
```mermaid
flowchart LR
    PC["Program Counter"] --> IF["IF: Instruction Fetch + Predictor/BTB"]
    IF --> IFID["IF/ID"]
    IFID --> ID["ID: Decode + RegFile Read + Hazard Unit"]
    ID --> IDEX["ID/EX"]
    IDEX --> EX["EX: 32-bit ALU + Branch Eval + Forwarding"]
    EX --> EXMEM["EX/MEM"]
    EXMEM --> MEM["MEM: Little-Endian DMEM Read/Write"]
    MEM --> MEMWB["MEM/WB"]
    MEMWB --> WB["WB: RegFile Write-Back + Retire / HALT"]
    EXMEM -.->|"EX/MEM Forward"| EX
    MEMWB -.->|"MEM/WB Forward"| EX
    EX -.->|"Flush & PC Redirect"| PC
```

### 3.3 Two-Bit Saturating Counter State Diagram
```mermaid
stateDiagram-v2
    [*] --> WNT: Default Init (01)
    SNT --> SNT: Not Taken (N)
    SNT --> WNT: Taken (T)
    WNT --> SNT: Not Taken (N)
    WNT --> WT: Taken (T)
    WT --> WNT: Not Taken (N)
    WT --> ST: Taken (T)
    ST --> WT: Not Taken (N)
    ST --> ST: Taken (T)
```

## 4. Simulation Algorithm & Hazard Priority Pseudocode
Each clock cycle computes the next pipeline state strictly from the current pipeline state before committing:
```text
FUNCTION step_cycle():
  1. WB Stage (first half of cycle — split-cycle register file):
     IF MEM/WB.valid:
       IF instr.writes_rd AND instr.rd != 0: RegFile[rd] = MEM/WB.write_val
       retired_instructions += 1
       IF instr.is_halt: halt_program("halt")

  2. MEM Stage:
     IF EX/MEM.valid:
       Execute LOAD or STORE on DataMemory (word-aligned, little-endian)
       IF branch_resolution_stage == "MEM" AND instr.is_branch:
         resolve_branch() -> may set flush_from_stage = "MEM", redirect_pc

  3. EX Stage:
     IF ID/EX.valid AND flush_from_stage != "MEM":
       Apply EX/MEM -> EX and MEM/WB -> EX forwarding (if enabled)
       Execute 32-bit wrapping ALU operation
       IF branch_resolution_stage == "EX" AND instr.is_branch:
         resolve_branch() -> may set flush_from_stage = "EX", redirect_pc

  4. ID Stage:
     IF IF/ID.valid AND flush_from_stage NOT IN ("MEM", "EX"):
       IF HazardUnit.detect_data_hazard(IF/ID, ID/EX, EX/MEM, config):
         data_stall = TRUE; next_ID/EX = BUBBLE
       ELSE:
         Read RegFile[rs1], RegFile[rs2]
         Resolve JUMP target or ID-stage branch (if configured)

  5. IF Stage (Strict Priority Order):
     Priority 1: IF flush_from_stage != NONE: PC = redirect_pc; fetch_halted = FALSE; next_IF/ID = BUBBLE
     Priority 2: ELSE IF data_stall: hold PC and IF/ID
     Priority 3: ELSE IF stall_until_resolution active: hold PC; next_IF/ID = BUBBLE
     Priority 4: ELSE IF unified_memory_structural_hazard: hold PC; next_IF/ID = BUBBLE
     Priority 5: ELSE fetch IMEM[PC], run predictor & BTB lookup, compute next_PC

  6. Commit (PC, IF/ID, ID/EX, EX/MEM, MEM/WB) and record CycleSnapshot
```

## 5. Verified Experimental Performance Analysis
All results below were generated directly by `BranchLab` (`EX` branch resolution, forwarding enabled, Harvard memory, BHT=16, BTB=8 LRU, baseline = `stall_until_resolution`) and verified 100% architecturally equivalent to the sequential `ReferenceInterpreter`.

### 5.1 Workload 09 — Repeated Loop with Exit (`w09_repeated_loop_with_exit`)
Inner loop pattern `T,T,T,N` repeated 4 times inside an outer loop (`63` retired instructions, `20` dynamic conditional branches):

| Strategy | Cycles | CPI | Dir Acc (%) | Next-PC Acc (%) | Flushes | Speedup | Oracle |
|---|---:|---:|---:|---:|---:|---:|---|
| Stall Until Resolution | 102 | 1.6190 | N/A | N/A | 0 | 1.0000x | PASS |
| Sequential Fetch w/ Flush | 97 | 1.5397 | 25.00% | 25.00% | 15 | 1.0515x | PASS |
| Always Not Taken | 97 | 1.5397 | 25.00% | 25.00% | 15 | 1.0515x | PASS |
| One-Bit Dynamic | 87 | 1.3810 | 50.00% | 50.00% | 10 | 1.1724x | PASS |
| Gshare | 85 | 1.3492 | 55.00% | 55.00% | 9 | 1.2000x | PASS |
| Two-Bit Saturating | 81 | 1.2857 | 65.00% | 65.00% | 7 | 1.2593x | PASS |
| Local-History Two-Level | 80 | 1.2698 | 70.00% | 65.00% | 6 | 1.2750x | PASS |
| Tournament (Local+Global) | 80 | 1.2698 | 70.00% | 65.00% | 6 | 1.2750x | PASS |
| Always Taken | 79 | 1.2540 | 75.00% | 65.00% | 5 | 1.2911x | PASS |
| BTFNT | 79 | 1.2540 | 75.00% | 65.00% | 5 | 1.2911x | PASS |

**Key Observation**: Two-bit hysteresis cuts mispredictions compared to 1-bit (81 vs 87 cycles, 65% vs 50% accuracy) because a single loop-exit Not-Taken does not flip a Strongly-Taken counter. Notice also the 10% gap between Direction Accuracy (75%) and Next-PC Accuracy (65%) on `BTFNT`/`Always Taken` caused by cold BTB misses on first branch execution.

### 5.2 Workload 12 — Correlated Branches (`w12_correlated_branches`)
Two alternating branches whose outcomes are directly correlated (`66` retired instructions, `30` dynamic conditional branches):

| Strategy | Cycles | CPI | Dir Acc (%) | Next-PC Acc (%) | Flushes | Speedup | Oracle |
|---|---:|---:|---:|---:|---:|---:|---|
| Stall Until Resolution | 119 | 1.8030 | N/A | N/A | 0 | 1.0000x | PASS |
| One-Bit Dynamic | 110 | 1.6667 | 33.33% | 33.33% | 20 | 1.0818x | PASS |
| Sequential / Always NT | 108 | 1.6364 | 36.67% | 36.67% | 19 | 1.1019x | PASS |
| Always Taken | 95 | 1.4394 | 63.33% | 60.00% | 9 | 1.2526x | PASS |
| Two-Bit Saturating | 94 | 1.4242 | 60.00% | 60.00% | 12 | 1.2660x | PASS |
| BTFNT | 93 | 1.4091 | 63.33% | 60.00% | 11 | 1.2796x | PASS |
| Local-History Two-Level | 91 | 1.3788 | 66.67% | 63.33% | 10 | 1.3077x | PASS |
| Tournament (Local+Global) | 89 | 1.3485 | 70.00% | 66.67% | 9 | 1.3371x | PASS |
| **Gshare** | **83** | **1.2576** | **80.00%** | **76.67%** | **6** | **1.4337x** | **PASS** |

**Key Observation**: No single predictor is universally superior. On correlated branches, `Gshare` exploits the Global History Register (GHR) to achieve 80% accuracy and 1.43x speedup, outperforming both static heuristics and single-level BHT predictors.

## 6. Conceptual CPU Security Laboratory
Speculative execution improves IPC by predicting branches ahead of resolution. When a bounds-check branch (`if (index < bounds)`) is mispredicted, the CPU rolls back all **architectural** state (registers and committed memory). However, in processors with caches, transient loads issued during the speculative window can leave **microarchitectural** footprints (cached probe lines). Measuring synthetic cache hit latency (4 cycles) versus miss latency (120 cycles) reveals which synthetic slot was transiently accessed. BranchLab compares unmitigated speculation against `Speculation Barrier (LFENCE-style)`, `Branchless Index Masking`, and `Transient Cache Invalidation on Squash`, illustrating the classic security-vs-throughput trade-off.

## 7. Dual-Mode Educational Architecture (Explore Mode & Engineering Mode)
To serve both first-time learners without Computer Architecture backgrounds and MSc students performing microarchitectural experiments, BranchLab implements a dual-mode interface over the **same shared simulation engine**:
- **Explore Mode**: Six progressive lessons (*Inside a Processor*, *Working in Parallel*, *The Decision Problem*, *Wait, Guess or Restart?*, *Can a Processor Learn?*, and *When Guessing Becomes Risky*) introduce concepts via plain-English explanations and everyday analogies while executing real programs, predictors, benchmarks, and conceptual cache models on isolated stateless endpoints (`/api/explore/*`).
- **Engineering Mode**: Retains the full five-workspace workstation (`Simulator`, `Predictors`, `Benchmark`, `Security`, `Reference`). Switching modes preserves active Engineering simulations intact, and **Inspect in Engineering Mode** buttons launch explicitly labelled reproducible replays of Explore Mode experiments using identical assembly code and CPU parameters.

## 8. Future Enhancements
- Superscalar dual-issue and out-of-order Tomasulo / Reorder Buffer extension.
- Direct-mapped / set-associative L1 instruction and data cache integration into the main pipeline.
- Speculative GHR checkpoint/restore comparison mode.
