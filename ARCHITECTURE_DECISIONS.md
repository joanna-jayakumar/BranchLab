# BranchLab — Architecture Decision Records (ADR)

## ADR-001: 32-Bit Wrapping Arithmetic & Data Representation
- **Decision**: All 32 general-purpose registers (`R0`–`R31`) store unsigned 32-bit integers (`0` to `0xFFFFFFFF`). `R0` is hardwired to `0` and silently ignores writes. Signed interpretations use explicit two's complement conversion (`to_signed32`). Arithmetic (`ADD`, `ADDI`, `SUB`, `SUBI`, `MUL`) wraps modulo $2^{32}$. Comparisons (`BLT`, `BGE`, `BGT`, `BLE`) use signed 32-bit comparison. Shift amounts (`SLL`, `SRL`) are masked to 5 bits (`& 0x1F`), with `SRL` performing logical right shift.
- **Rationale**: Eliminates Python arbitrary-precision integer drift and ensures exact 32-bit hardware semantics.

## ADR-002: Little-Endian Byte-Addressable Word-Aligned Data Memory
- **Decision**: Data memory is byte-addressable (default 4096 bytes) stored in little-endian byte order. `LOAD` and `STORE` transfer 32-bit (4-byte) words and require 4-byte aligned effective addresses (`addr % 4 == 0`) within bounds `[0, size - 4]`. Unaligned or out-of-bounds accesses raise explicit architectural exceptions.
- **Rationale**: Matches standard 32-bit RISC memory models and enables clear alignment validation testing.

## ADR-003: Two-Phase Cycle Commit & Split-Cycle Register File
- **Decision**: Each clock cycle computes the next pipeline registers (`IF/ID`, `ID/EX`, `EX/MEM`, `MEM/WB`) strictly from the current pipeline state before committing. The register file uses split-cycle timing: `WB` writes in the first half of the cycle and `ID` reads in the second half (equivalently, internal WB→ID bypass), so an instruction in `ID` sees the value written by an instruction in `WB` during the same cycle without needing a stall.
- **Rationale**: Standard textbook Hennessy & Patterson 5-stage RISC pipeline behavior; avoids off-by-one pipeline hazards while preserving exact 1-stage-per-cycle advancement.

## ADR-004: Explicit Hazard Priority Order
- **Decision**: When multiple hazards occur in the same clock cycle, resolution follows strict hardware priority:
  1. **Control Hazard Recovery (Flush)** at the configured branch resolution stage (`ID`, `EX`, or `MEM`) — cancels all younger in-flight instructions and redirects `PC`.
  2. **Data Hazard Stall (RAW / Load-Use)** in `ID` — freezes `PC` and `IF/ID`, inserts a bubble into `ID/EX`, while older stages (`EX`, `MEM`, `WB`) continue draining.
  3. **Structural Hazard Stall (Unified Memory)** in `IF` — when unified single-port memory is enabled and `MEM` performs a `LOAD` or `STORE`, `IF` is stalled (bubble inserted into `IF/ID`, `PC` frozen) while `ID`–`WB` proceed.
- **Rationale**: Ensures deterministic, race-free recovery when simultaneous hazards overlap, and enables accurate unique-stall-cycle accounting without double-counting.

## ADR-005: Non-Speculative Predictor & History Updates
- **Decision**: Branch predictors (BHT, PHT, GHR, LHT, Tournament choice table) and the BTB are updated only when a branch resolves (and never for flushed wrong-path branches). Each dynamic branch instruction records its prediction metadata (`predicted_taken`, `predicted_target`, `predictor_index`, `ghr_snapshot`, `lht_snapshot`, `btb_hit`) at fetch/prediction time so later updates never retroactively alter its recorded prediction.
- **Rationale**: Prevents wrong-path pollution of predictor tables and keeps predictor state transitions transparent and verifiable for MSc students.

## ADR-006: BTB Miss Semantics vs Ideal Target Mode
- **Decision**: In realistic finite-BTB mode, a branch predicted `Taken` in `IF` can only redirect `PC` immediately in `IF` if the BTB hits and supplies the target address. On a BTB miss, `IF` fetches sequentially (`PC + 4`) until the target is computed in `ID` (or resolution stage), incurring realistic target-unavailable penalty cycles. An optional `ideal_btb` toggle is provided for educational comparison between direction-prediction accuracy and next-PC prediction accuracy.
- **Rationale**: Accurately models why BTB misses degrade performance even when direction prediction is correct.

## ADR-007: Safe Speculative HALT Semantics
- **Decision**: `HALT` does not terminate execution when fetched or decoded. When `HALT` is fetched, `IF` enters a fetch-halted state (inserting NOP/empty bubbles behind it). If an older branch mispredicts and flushes the pipeline, the speculative `HALT` is squashed and fetch resumes from the corrected `PC`. Execution terminates cleanly only when a valid, non-flushed `HALT` retires in `WB` (or when `max_cycles` / `max_retired` limits are reached).
- **Rationale**: Guarantees wrong-path `HALT` instructions can never prematurely terminate a program.

## ADR-008: Separate Conceptual CPU Security Laboratory Model
- **Decision**: The CPU Security Laboratory uses an explicitly separated, self-contained toy speculative execution + set-associative cache timing model (`security/`). It operates purely on synthetic fictional data and never interacts with host memory or hardware.
- **Rationale**: An ordinary in-order 5-stage pipeline without caches or out-of-order execution does not reproduce Spectre-class vulnerabilities; separating the conceptual microarchitectural side-channel model preserves technical honesty.

## ADR-009: Offline-First Zero-CDN Frontend
- **Decision**: All frontend styles, scripts, SVG datapath rendering, and Canvas/SVG charting are written in vanilla HTML5/CSS3/JS with zero external CDN links or third-party web requests.
- **Rationale**: Ensures 100% offline operation on Windows 11 without network dependencies.

## ADR-010: Stateless Explore Mode APIs & Non-Destructive Mode Switching
- **Decision**: Explore Mode runs its six interactive lessons through isolated, stateless REST endpoints (`/api/explore/run-program`, `/api/explore/compare-strategies`, `/api/explore/predictor-interactive`) that instantiate fresh `CPUSimulator`, `run_benchmark`, and `create_predictor` instances rather than mutating Engineering Mode's active `CPUSimulator`. Cross-mode transitions via **Inspect in Engineering Mode** perform an explicitly labelled reproducible replay using the identical assembly source and CPU configuration.
- **Rationale**: Guarantees that switching between Explore Mode and Engineering Mode never destroys or unexpectedly resets an in-progress Engineering Mode simulation, while ensuring Explore Mode's results originate 100% from the real simulation engine.

