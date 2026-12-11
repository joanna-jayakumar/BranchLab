"""Flask API routes for BranchLab."""

from __future__ import annotations

import io
from typing import Any, Dict, List

from flask import Blueprint, Response, current_app, jsonify, request, send_file

from analytics.benchmark import run_benchmark
from analytics.reports import (
    export_benchmark_csv,
    export_json_payload,
    export_trace_csv,
    generate_pdf_report,
)
from api.validation import (
    ValidationError,
    parse_breakpoints,
    parse_cpu_config,
    parse_sequence,
    parse_source_code,
    require_json_object,
    validate_experiment_name,
)
from config import APP_NAME, APP_VERSION
from core.cpu import CPUSimulator
from core.isa import get_isa_reference
from core.parser import AssemblyParser
from core.state import CPUConfig
from persistence.repository import ExperimentRepository
from predictors import STRATEGY_CATALOG, VALID_STRATEGIES, create_predictor
from security.speculation_model import ToySpeculationModel
from workloads import list_workloads

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _sim() -> CPUSimulator:
    return current_app.config["SIMULATOR"]


def _repo() -> ExperimentRepository:
    return current_app.config["REPOSITORY"]


@api_bp.errorhandler(ValidationError)
def handle_validation_error(exc: ValidationError):
    return jsonify({"ok": False, "error": str(exc)}), 400


@api_bp.errorhandler(RuntimeError)
def handle_runtime_error(exc: RuntimeError):
    return jsonify({"ok": False, "error": str(exc)}), 400


@api_bp.get("/meta")
def get_meta():
    return jsonify(
        {
            "ok": True,
            "app_name": APP_NAME,
            "version": APP_VERSION,
            "isa": get_isa_reference(),
            "strategies": STRATEGY_CATALOG,
            "default_config": CPUConfig().to_dict(),
        }
    )


@api_bp.get("/workloads")
def get_workloads():
    return jsonify({"ok": True, "workloads": list_workloads()})


# =============================================================================
# Simulator Controls
# =============================================================================
@api_bp.post("/sim/validate")
def sim_validate():
    payload = require_json_object(request.get_json(silent=True))
    source = parse_source_code(payload)
    mem_size = int(payload.get("memory_size", 4096))
    parsed = AssemblyParser().parse(source, memory_size=mem_size)
    return jsonify(parsed.to_dict())


@api_bp.post("/sim/load")
def sim_load():
    payload = require_json_object(request.get_json(silent=True))
    source = parse_source_code(payload)
    cfg = parse_cpu_config(payload.get("config"))
    breakpoints = parse_breakpoints(payload.get("breakpoints"))

    parsed = _sim().load(source, config=cfg, breakpoints=breakpoints)
    if not parsed.ok:
        return jsonify({"ok": False, "parse": parsed.to_dict()}), 400
    return jsonify({"ok": True, "parse": parsed.to_dict(), "state": _sim().get_state()})


@api_bp.get("/sim/state")
def sim_state():
    cycle_arg = request.args.get("cycle")
    cycle = int(cycle_arg) if cycle_arg is not None else None
    return jsonify({"ok": True, "state": _sim().get_state(cycle=cycle)})


@api_bp.post("/sim/step")
def sim_step():
    state = _sim().step_forward()
    return jsonify({"ok": True, "state": state})


@api_bp.post("/sim/step-back")
def sim_step_back():
    state = _sim().step_backward()
    return jsonify({"ok": True, "state": state})


@api_bp.post("/sim/jump")
def sim_jump():
    payload = require_json_object(request.get_json(silent=True))
    cycle = int(payload.get("cycle", 0))
    state = _sim().jump_to_cycle(cycle)
    return jsonify({"ok": True, "state": state})


@api_bp.post("/sim/run")
def sim_run():
    payload = request.get_json(silent=True) or {}
    stop_bp = bool(payload.get("stop_at_breakpoint", True))
    state = _sim().run(stop_at_breakpoint=stop_bp)
    return jsonify({"ok": True, "state": state})


@api_bp.post("/sim/reset")
def sim_reset():
    _sim().reset()
    return jsonify({"ok": True, "state": _sim().get_state()})


@api_bp.post("/sim/breakpoints")
def sim_breakpoints():
    payload = require_json_object(request.get_json(silent=True))
    lines = parse_breakpoints(payload.get("breakpoints"))
    _sim().set_breakpoints(lines)
    return jsonify({"ok": True, "breakpoints": sorted(_sim().breakpoints)})


@api_bp.post("/sim/verify")
def sim_verify():
    result = _sim().verify_against_reference()
    return jsonify({"ok": True, "verification": result})


# =============================================================================
# Branch Prediction Laboratory (uses real predictor classes)
# =============================================================================
@api_bp.post("/predictor-lab/run")
def predictor_lab_run():
    payload = require_json_object(request.get_json(silent=True))
    outcomes = parse_sequence(payload.get("sequence", "TTTTNTTTTN"))
    strategies = payload.get("strategies") or [
        "always_taken",
        "always_not_taken",
        "one_bit",
        "two_bit",
        "gshare",
        "local_history",
        "tournament",
    ]
    if not isinstance(strategies, list):
        raise ValidationError("'strategies' must be a list.")

    bht_size = int(payload.get("bht_size", 16))
    ghr_width = int(payload.get("ghr_width", 4))
    lht_size = int(payload.get("lht_size", 16))
    local_history_width = int(payload.get("local_history_width", 4))
    initial_state = payload.get("initial_state")
    init_int = int(initial_state) if initial_state is not None and initial_state != "" else None
    synthetic_pc = int(payload.get("branch_pc", 0x00000010))

    comparisons: List[Dict[str, Any]] = []
    for strat in strategies:
        if strat not in VALID_STRATEGIES or strat == "stall_until_resolution":
            continue
        pred = create_predictor(
            strategy=strat,
            bht_size=bht_size,
            ghr_width=ghr_width,
            lht_size=lht_size,
            local_history_width=local_history_width,
            initial_state=init_int,
        )
        steps: List[Dict[str, Any]] = []
        correct_count = 0
        for step_idx, actual in enumerate(outcomes, start=1):
            p_res = pred.predict(synthetic_pc, None)
            u_res = pred.update(synthetic_pc, actual, p_res, None)
            if u_res.correct:
                correct_count += 1
            steps.append(
                {
                    "step": step_idx,
                    "state_before": u_res.state_before,
                    "predicted": "T" if p_res.taken else "N",
                    "actual": "T" if actual else "N",
                    "correct": u_res.correct,
                    "state_after": u_res.state_after,
                    "index": u_res.index,
                    "meta": u_res.meta,
                }
            )
        acc = round(correct_count / len(outcomes) * 100.0, 2)
        comparisons.append(
            {
                "strategy": strat,
                "display_name": pred.display_name,
                "total": len(outcomes),
                "correct": correct_count,
                "mispredictions": len(outcomes) - correct_count,
                "accuracy_pct": acc,
                "memory_bits": pred.memory_bits(),
                "steps": steps,
                "final_state": pred.inspect_state(),
            }
        )

    return jsonify(
        {
            "ok": True,
            "sequence": "".join("T" if o else "N" for o in outcomes),
            "branch_pc_hex": f"0x{synthetic_pc:08X}",
            "comparisons": comparisons,
        }
    )


# =============================================================================
# Benchmarking Workspace
# =============================================================================
@api_bp.post("/benchmark/run")
def benchmark_run():
    payload = require_json_object(request.get_json(silent=True))
    source = parse_source_code(payload)
    cfg = parse_cpu_config(payload.get("config"))
    strategies = payload.get("strategies") or [s["id"] for s in STRATEGY_CATALOG]
    baseline = str(payload.get("baseline_strategy", "stall_until_resolution"))
    table_sizes = payload.get("table_sizes")
    if table_sizes is not None:
        if not isinstance(table_sizes, list):
            raise ValidationError("'table_sizes' must be a list of integers.")
        table_sizes = [int(x) for x in table_sizes]

    res = run_benchmark(
        source=source,
        strategies=strategies,
        base_config=cfg,
        baseline_strategy=baseline,
        table_sizes=table_sizes,
    )
    if not res.get("ok"):
        return jsonify(res), 400
    current_app.config["LAST_BENCHMARK"] = res
    return jsonify(res)


# =============================================================================
# Conceptual CPU Security Laboratory
# =============================================================================
@api_bp.post("/security-lab/run")
def security_lab_run():
    payload = require_json_object(request.get_json(silent=True))
    access_index = int(payload.get("access_index", 10))
    mitigation = str(payload.get("mitigation", "none"))
    secret_val = int(payload.get("synthetic_secret_value", 11))
    model = ToySpeculationModel(array_bounds=8, num_cache_lines=16)
    res = model.run_experiment(
        access_index=access_index,
        mitigation=mitigation,
        synthetic_secret_value=secret_val,
    )
    return jsonify({"ok": True, "experiment": res})


# =============================================================================
# Saved Experiments & SQLite Persistence
# =============================================================================
@api_bp.get("/experiments")
def list_experiments():
    repo = _repo()
    return jsonify(
        {
            "ok": True,
            "programs": repo.list_programs(),
            "simulations": repo.list_simulations(),
            "benchmarks": repo.list_benchmarks(),
        }
    )


@api_bp.post("/experiments/save-program")
def save_program():
    payload = require_json_object(request.get_json(silent=True))
    name, _ = validate_experiment_name(payload.get("name"))
    source = parse_source_code(payload)
    desc = str(payload.get("description", ""))
    wid = payload.get("workload_id")
    pid = _repo().save_program(name=name, source_code=source, description=desc, workload_id=wid)
    return jsonify({"ok": True, "id": pid})


@api_bp.post("/experiments/save-simulation")
def save_simulation():
    payload = require_json_object(request.get_json(silent=True))
    name, _ = validate_experiment_name(payload.get("experiment_name"))
    sim = _sim()
    if sim.engine is None:
        raise ValidationError("No active simulation loaded to save.")
    state = sim.get_state()
    run_id = _repo().save_simulation(
        experiment_name=name,
        source_code=sim.source,
        config=state["config"],
        metrics=state["metrics"],
        architectural={
            "registers": state["registers"],
            "memory": state["memory"],
            "pc_hex": state["pc_hex"],
            "termination_reason": state["termination_reason"],
        },
        workload_id=payload.get("workload_id"),
        seed=payload.get("seed"),
    )
    return jsonify({"ok": True, "id": run_id})


@api_bp.post("/experiments/save-benchmark")
def save_benchmark():
    payload = require_json_object(request.get_json(silent=True))
    name, _ = validate_experiment_name(payload.get("experiment_name"))
    bench = payload.get("benchmark") or current_app.config.get("LAST_BENCHMARK")
    source = payload.get("source") or _sim().source
    if not bench or not source:
        raise ValidationError("No benchmark results available to save.")
    bid = _repo().save_benchmark(
        experiment_name=name,
        source_code=source,
        config=bench.get("config", {}),
        results=bench,
        baseline_strategy=bench.get("baseline_strategy", "stall_until_resolution"),
        all_verified=bool(bench.get("all_verified", False)),
        workload_id=payload.get("workload_id"),
        seed=payload.get("seed"),
    )
    return jsonify({"ok": True, "id": bid})


@api_bp.delete("/experiments/<kind>/<int:item_id>")
def delete_experiment(kind: str, item_id: int):
    repo = _repo()
    if kind == "program":
        deleted = repo.delete_program(item_id)
    elif kind == "simulation":
        deleted = repo.delete_simulation(item_id)
    elif kind == "benchmark":
        deleted = repo.delete_benchmark(item_id)
    else:
        raise ValidationError("Invalid experiment kind (must be program, simulation, or benchmark).")
    if not deleted:
        return jsonify({"ok": False, "error": "Record not found."}), 404
    return jsonify({"ok": True})


# =============================================================================
# Report Generation & Exports (PDF, CSV, JSON)
# =============================================================================
@api_bp.post("/reports/pdf")
def download_pdf_report():
    payload = request.get_json(silent=True) or {}
    exp_name, safe_name = validate_experiment_name(payload.get("experiment_name", "BranchLab_Experiment"))
    sim = _sim()
    state = sim.get_state() if sim.engine is not None else {}
    bench = payload.get("benchmark") or current_app.config.get("LAST_BENCHMARK")

    source = payload.get("source") or sim.source or "; No program loaded"
    cfg = payload.get("config") or state.get("config") or CPUConfig().to_dict()

    pdf_bytes = generate_pdf_report(
        experiment_name=exp_name,
        source_code=source,
        config=cfg,
        metrics=state.get("metrics") if state.get("loaded") else None,
        registers=state.get("registers") if state.get("loaded") else None,
        benchmark_data=bench if payload.get("include_benchmark", True) else None,
        trace_events=state.get("trace") if state.get("loaded") else None,
    )
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{safe_name}.pdf",
    )


@api_bp.post("/reports/csv")
def download_csv():
    payload = request.get_json(silent=True) or {}
    kind = str(payload.get("kind", "trace"))
    if kind == "benchmark":
        bench = payload.get("benchmark") or current_app.config.get("LAST_BENCHMARK")
        if not bench:
            raise ValidationError("No benchmark data available to export.")
        csv_text = export_benchmark_csv(bench)
        fname = "branchlab_benchmark.csv"
    else:
        sim = _sim()
        if sim.engine is None:
            raise ValidationError("No active simulation trace available to export.")
        csv_text = export_trace_csv(sim.get_state().get("trace", []))
        fname = "branchlab_trace.csv"

    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@api_bp.post("/reports/json")
def download_json():
    payload = request.get_json(silent=True) or {}
    kind = str(payload.get("kind", "simulation"))
    if kind == "benchmark":
        data = payload.get("benchmark") or current_app.config.get("LAST_BENCHMARK")
        if not data:
            raise ValidationError("No benchmark data available to export.")
        fname = "branchlab_benchmark.json"
    else:
        sim = _sim()
        if sim.engine is None:
            raise ValidationError("No active simulation available to export.")
        data = sim.get_state()
        fname = "branchlab_simulation.json"

    return Response(
        export_json_payload(data),
        mimetype="application/json",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


# =============================================================================
# Explore Mode Educational Endpoints (Isolated — never mutates Engineering state)
# =============================================================================
@api_bp.post("/explore/run-program")
def explore_run_program():
    payload = require_json_object(request.get_json(silent=True))
    source = parse_source_code(payload)
    cfg = parse_cpu_config(payload.get("config"))

    sim = CPUSimulator()
    parsed = sim.load(source, config=cfg)
    if not parsed.ok:
        return jsonify({"ok": False, "parse": parsed.to_dict()}), 400

    final_state = sim.run(stop_at_breakpoint=False)
    verify = sim.verify_against_reference()
    assert sim.engine is not None

    cycles = []
    for snap in sim.engine.snapshots:
        nonzero_regs = [
            {"name": f"R{idx}", "unsigned": val, "hex": f"0x{val:08X}"}
            for idx, val in enumerate(snap.registers)
            if val != 0
        ]
        cycles.append(
            {
                "cycle": snap.cycle,
                "pc_hex": f"0x{snap.pc:08X}",
                "pipeline_stages": snap.pipeline_stages,
                "forwarding_events": snap.forwarding_events,
                "hazards_this_cycle": snap.hazards_this_cycle,
                "control_signals": snap.control_signals,
                "alu_info": snap.alu_info,
                "nonzero_registers": nonzero_regs,
                "halted": snap.halted,
                "metrics": snap.metrics,
            }
        )

    retired = final_state["metrics"]["retired_instructions"]
    pipelined_cycles = final_state["metrics"]["total_cycles"]
    # Documented 5-stage non-overlapping sequential timing model: 5 cycles per instruction
    sequential_cycles = retired * 5
    speedup_vs_seq = round(sequential_cycles / pipelined_cycles, 2) if pipelined_cycles > 0 else None

    return jsonify(
        {
            "ok": True,
            "instructions": [i.to_dict() for i in parsed.instructions],
            "config": cfg.to_dict(),
            "cycles": cycles,
            "final_metrics": final_state["metrics"],
            "timing": final_state["timing"],
            "trace": final_state["trace"],
            "oracle_equivalent": verify["equivalent"],
            "sequential_model": {
                "stages_per_instruction": 5,
                "retired_instructions": retired,
                "sequential_cycles": sequential_cycles,
                "pipelined_cycles": pipelined_cycles,
                "speedup": speedup_vs_seq,
                "assumption": "Ideal 5-stage non-overlapping sequential model (5 clock cycles per instruction) vs actual pipelined execution.",
            },
        }
    )


@api_bp.post("/explore/compare-strategies")
def explore_compare_strategies():
    payload = require_json_object(request.get_json(silent=True))
    source = parse_source_code(payload)
    cfg = parse_cpu_config(payload.get("config"))
    strategies = payload.get("strategies") or [
        "stall_until_resolution",
        "sequential_flush",
        "two_bit",
    ]
    baseline = str(payload.get("baseline_strategy", "stall_until_resolution"))
    res = run_benchmark(
        source=source,
        strategies=strategies,
        base_config=cfg,
        baseline_strategy=baseline,
    )
    if not res.get("ok"):
        return jsonify(res), 400
    return jsonify(res)


@api_bp.post("/explore/predictor-interactive")
def explore_predictor_interactive():
    payload = require_json_object(request.get_json(silent=True))
    strategy = str(payload.get("strategy", "two_bit"))
    if strategy not in VALID_STRATEGIES or strategy == "stall_until_resolution":
        raise ValidationError(f"Unsupported interactive predictor strategy '{strategy}'.")

    raw_outcomes = payload.get("outcomes") or []
    if not isinstance(raw_outcomes, list) or len(raw_outcomes) > 128:
        raise ValidationError("'outcomes' must be a list of up to 128 'T'/'N' entries.")

    bht_size = int(payload.get("bht_size", 16))
    ghr_width = int(payload.get("ghr_width", 4))
    lht_size = int(payload.get("lht_size", 16))
    local_history_width = int(payload.get("local_history_width", 4))
    init_raw = payload.get("initial_state")
    init_state = int(init_raw) if init_raw is not None and init_raw != "" else None
    synthetic_pc = int(payload.get("branch_pc", 0x00000010))

    pred = create_predictor(
        strategy=strategy,
        bht_size=bht_size,
        ghr_width=ghr_width,
        lht_size=lht_size,
        local_history_width=local_history_width,
        initial_state=init_state,
    )

    steps = []
    correct_count = 0
    for idx, ch in enumerate(raw_outcomes, start=1):
        s = str(ch).upper()
        if s not in ("T", "N"):
            raise ValidationError(f"Invalid outcome '{ch}'; expected 'T' or 'N'.")
        actual = s == "T"
        p_res = pred.predict(synthetic_pc, None)
        u_res = pred.update(synthetic_pc, actual, p_res, None)
        if u_res.correct:
            correct_count += 1
        steps.append(
            {
                "step": idx,
                "state_before": u_res.state_before,
                "predicted": "T" if p_res.taken else "N",
                "actual": s,
                "correct": u_res.correct,
                "state_after": u_res.state_after,
                "index": u_res.index,
            }
        )

    # Peek at the predictor's NEXT prediction before the user reveals the next outcome
    next_pred = pred.predict(synthetic_pc, None)
    total = len(steps)
    acc = round(correct_count / total * 100.0, 2) if total > 0 else None

    return jsonify(
        {
            "ok": True,
            "strategy": strategy,
            "display_name": pred.display_name,
            "total": total,
            "correct": correct_count,
            "mispredictions": total - correct_count,
            "accuracy_pct": acc,
            "memory_bits": pred.memory_bits(),
            "next_prediction": {
                "taken": next_pred.taken,
                "label": "Taken (T)" if next_pred.taken else "Not Taken (N)",
                "state": next_pred.state_before,
                "counter": next_pred.counter_before,
            },
            "steps": steps,
            "state": pred.inspect_state(),
        }
    )

