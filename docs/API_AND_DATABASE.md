# BranchLab — REST API & SQLite Database Specification

## 1. REST API Endpoints (`127.0.0.1:5050`)
All endpoints accept and return JSON (except file download endpoints returning `application/pdf`, `text/csv`, or `application/json` attachments). Invalid requests return HTTP `400` with `{"ok": false, "error": "..."}`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Renders the MicroArch single-page workstation UI (`templates/index.html`). |
| `GET` | `/api/meta` | Returns app version, 22-instruction ISA reference, 10 branch strategies, and default `CPUConfig`. |
| `GET` | `/api/workloads` | Returns all 22 built-in workloads with source code, expected results, and suggested experiments. |
| `POST` | `/api/sim/validate` | Parses assembly `source` and returns `{ok, instruction_count, labels, instructions, errors}`. |
| `POST` | `/api/sim/load` | Parses and initializes the active `CPUSimulator` with `source`, `config`, and `breakpoints`. |
| `GET` | `/api/sim/state` | Returns full state snapshot for current (or `?cycle=N`) clock cycle. |
| `POST` | `/api/sim/step` | Advances simulation by 1 clock cycle (or replays next recorded snapshot). |
| `POST` | `/api/sim/step-back` | Moves inspection cursor back 1 recorded snapshot. |
| `POST` | `/api/sim/jump` | Jumps inspection cursor to recorded `cycle`. |
| `POST` | `/api/sim/run` | Runs simulation until HALT, completion, breakpoint, or cycle/retire safeguard limit. |
| `POST` | `/api/sim/reset` | Resets active simulator to Cycle 0 with current program & config. |
| `POST` | `/api/sim/breakpoints` | Updates active breakpoint source line numbers. |
| `POST` | `/api/sim/verify` | Runs `ReferenceInterpreter` and compares all 32 registers & data memory for equivalence. |
| `POST` | `/api/predictor-lab/run` | Runs synthetic `T`/`N` branch outcome sequence across real predictor implementations. |
| `POST` | `/api/benchmark/run` | Benchmarks multiple strategies on identical code + optional BHT table-size sweep + oracle check. |
| `POST` | `/api/security-lab/run` | Runs conceptual toy speculative execution + cache timing side-channel experiment. |
| `GET` | `/api/experiments` | Lists saved programs, simulation runs, and benchmark runs from SQLite. |
| `POST` | `/api/experiments/save-program` | Persists an assembly program to `saved_programs`. |
| `POST` | `/api/experiments/save-simulation` | Persists the active simulation summary & config to `simulation_runs`. |
| `POST` | `/api/experiments/save-benchmark` | Persists the latest benchmark comparison to `benchmark_runs`. |
| `DELETE` | `/api/experiments/<kind>/<id>` | Deletes a saved `program`, `simulation`, or `benchmark` by ID. |
| `POST` | `/api/reports/pdf` | Generates and downloads a ReportLab PDF technical report from genuine results. |
| `POST` | `/api/reports/csv` | Downloads execution trace CSV (`kind="trace"`) or benchmark table CSV (`kind="benchmark"`). |
| `POST` | `/api/reports/json` | Downloads complete simulation or benchmark JSON payload. |

## 2. SQLite Database Schema (`data/branchlab.db`)
```mermaid
erDiagram
    SAVED_PROGRAMS {
        INTEGER id PK
        TEXT name
        TEXT description
        TEXT source_code
        TEXT workload_id
        TEXT created_at
    }
    SIMULATION_RUNS {
        INTEGER id PK
        TEXT experiment_name
        TEXT workload_id
        TEXT source_code
        TEXT config_json
        TEXT metrics_json
        TEXT architectural_json
        INTEGER seed
        TEXT simulator_version
        TEXT created_at
    }
    BENCHMARK_RUNS {
        INTEGER id PK
        TEXT experiment_name
        TEXT workload_id
        TEXT source_code
        TEXT config_json
        TEXT results_json
        TEXT baseline_strategy
        INTEGER all_verified
        INTEGER seed
        TEXT simulator_version
        TEXT created_at
    }
```
All database writes execute inside explicit transactions (`commit` on success, `rollback` on exception) with parameterized SQL queries to prevent SQL injection.
