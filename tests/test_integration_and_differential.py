"""Integration tests: all 22 workloads, randomized differential testing, API, DB, reports, security lab."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from analytics.benchmark import run_benchmark
from analytics.reports import export_benchmark_csv, export_trace_csv, generate_pdf_report
from app import create_app
from core.cpu import CPUSimulator
from core.state import CPUConfig
from persistence.repository import ExperimentRepository
from predictors import VALID_STRATEGIES
from security.speculation_model import ToySpeculationModel
from workloads import WORKLOADS


@pytest.mark.parametrize("workload", WORKLOADS, ids=lambda w: w.id)
def test_all_22_workloads_match_expected_and_oracle(workload) -> None:
    sim = CPUSimulator()
    cfg = CPUConfig(
        branch_strategy="two_bit",
        initial_registers=workload.initial_registers,
        initial_memory=workload.initial_memory,
    )
    parsed = sim.load(workload.source, cfg)
    assert parsed.ok, f"Workload {workload.id} parse failed: {parsed.errors}"
    st = sim.run(False)
    assert st["termination_reason"] in ("halt", "completed")

    reg_map = {r["index"]: r["unsigned"] for r in st["registers"]}
    for reg_idx, expected_val in workload.expected_registers.items():
        assert reg_map[reg_idx] == (expected_val & 0xFFFFFFFF), (
            f"{workload.id}: R{reg_idx} expected {expected_val}, got {reg_map[reg_idx]}"
        )

    mem_map = {m["address"]: m["unsigned"] for m in st["memory"]}
    for addr, expected_val in workload.expected_memory.items():
        assert mem_map.get(addr, 0) == (expected_val & 0xFFFFFFFF), (
            f"{workload.id}: MEM[0x{addr:X}] expected {expected_val}, got {mem_map.get(addr, 0)}"
        )

    verify = sim.verify_against_reference()
    assert verify["equivalent"], f"{workload.id} diverged from reference interpreter: {verify}"


def test_seeded_randomized_differential_against_reference() -> None:
    """Generate deterministic random branch+memory+ALU programs and verify across random CPU configs."""
    rng = random.Random(202604)
    strategies = sorted(VALID_STRATEGIES)

    for trial in range(15):
        # Construct a guaranteed-terminating program with loops, branches, loads, stores, and ALU chains
        iters = rng.randint(3, 8)
        step_val = rng.randint(1, 5)
        lines = [
            f"ADDI R1, R0, {iters}",
            f"ADDI R2, R0, {step_val}",
            "ADDI R3, R0, 0",
            "ADDI R4, R0, 0",
            "loop:",
            "ADD R3, R3, R1",
            "STORE R3, 0(R0)",
            "LOAD R5, 0(R0)",
            "XOR R6, R5, R2",
            "AND R7, R6, R2",
            "BEQ R7, R0, skip_add",
            "ADD R4, R4, R5",
            "skip_add:",
            "SUBI R1, R1, 1",
            "BGT R1, R0, loop",
            "STORE R4, 4(R0)",
            "HALT",
        ]
        src = "\n".join(lines)
        cfg = CPUConfig(
            branch_strategy=rng.choice(strategies),
            branch_resolution_stage=rng.choice(["ID", "EX", "MEM"]),
            forwarding_enabled=rng.choice([True, False]),
            memory_architecture=rng.choice(["harvard", "unified"]),
            bht_size=rng.choice([2, 4, 8, 16]),
            btb_size=rng.choice([2, 4, 8]),
            ideal_btb=rng.choice([True, False]),
            ghr_width=rng.choice([2, 4]),
        )
        sim = CPUSimulator()
        assert sim.load(src, cfg).ok
        sim.run(False)
        ver = sim.verify_against_reference()
        assert ver["equivalent"], f"Trial {trial} ({cfg.to_dict()}) mismatch: {ver}"


def test_benchmark_reproducibility_and_oracle_verification() -> None:
    wl = WORKLOADS[8]  # w09_repeated_loop_with_exit
    b1 = run_benchmark(wl.source, ["stall_until_resolution", "one_bit", "two_bit", "gshare"], CPUConfig())
    b2 = run_benchmark(wl.source, ["stall_until_resolution", "one_bit", "two_bit", "gshare"], CPUConfig())
    assert b1["ok"] and b1["all_verified"]
    cycles1 = [r["metrics"]["total_cycles"] for r in b1["results"]]
    cycles2 = [r["metrics"]["total_cycles"] for r in b2["results"]]
    assert cycles1 == cycles2


def test_persistence_and_reports(tmp_path: Path) -> None:
    db_file = tmp_path / "test_branchlab.db"
    repo = ExperimentRepository(db_file)
    pid = repo.save_program("Test Prog", "ADDI R1, R0, 5\nHALT")
    assert len(repo.list_programs()) == 1

    sim = CPUSimulator()
    sim.load(WORKLOADS[7].source, CPUConfig())
    st = sim.run(False)

    sid = repo.save_simulation("Loop Test", WORKLOADS[7].source, st["config"], st["metrics"], {"pc_hex": st["pc_hex"]})
    assert repo.get_simulation(sid)["experiment_name"] == "Loop Test"

    bench = run_benchmark(WORKLOADS[7].source, ["stall_until_resolution", "two_bit"], CPUConfig())
    bid = repo.save_benchmark("Bench Test", WORKLOADS[7].source, bench["config"], bench, "stall_until_resolution", True)
    assert repo.get_benchmark(bid)["all_verified"] is True

    # Exports
    csv_trace = export_trace_csv(st["trace"])
    assert "cycle,dynamic_id" in csv_trace
    csv_bench = export_benchmark_csv(bench)
    assert "strategy,strategy_name" in csv_bench
    pdf_bytes = generate_pdf_report(
        "Test Report",
        WORKLOADS[7].source,
        st["config"],
        metrics=st["metrics"],
        registers=st["registers"],
        benchmark_data=bench,
        trace_events=st["trace"],
    )
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1500

    assert repo.delete_program(pid)
    assert repo.delete_simulation(sid)
    assert repo.delete_benchmark(bid)


def test_security_lab_model() -> None:
    model = ToySpeculationModel()
    unmitigated = model.run_experiment(access_index=10, mitigation="none", synthetic_secret_value=13)
    assert unmitigated["out_of_bounds"] is True
    assert unmitigated["architectural_after"]["R_temp"] == 0
    assert unmitigated["side_channel_observable"] is True
    assert 13 in unmitigated["inferred_slots"]

    barrier = model.run_experiment(access_index=10, mitigation="speculation_barrier", synthetic_secret_value=13)
    assert barrier["side_channel_observable"] is False
    assert barrier["inferred_slots"] == []


def test_flask_api_endpoints_and_validation(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "api_test.db")
    client = app.test_client()

    assert client.get("/").status_code == 200
    assert client.get("/api/meta").get_json()["ok"] is True
    assert len(client.get("/api/workloads").get_json()["workloads"]) == 22

    # Validation error on empty source
    r_bad = client.post("/api/sim/load", json={"source": ""})
    assert r_bad.status_code == 400

    # Load, step, run, verify
    r_load = client.post("/api/sim/load", json={"source": WORKLOADS[7].source, "config": {"branch_strategy": "two_bit"}})
    assert r_load.status_code == 200
    assert client.post("/api/sim/step").get_json()["state"]["cycle"] == 1
    assert client.post("/api/sim/step-back").get_json()["state"]["cycle"] == 0
    r_run = client.post("/api/sim/run", json={"stop_at_breakpoint": False})
    assert r_run.get_json()["state"]["halted"] is True
    assert client.post("/api/sim/verify").get_json()["verification"]["equivalent"] is True

    # Predictor lab endpoint
    r_lab = client.post("/api/predictor-lab/run", json={"sequence": "TTTTNTTTTN"})
    assert r_lab.status_code == 200
    assert r_lab.get_json()["ok"] is True

    # Invalid sequence rejected
    assert client.post("/api/predictor-lab/run", json={"sequence": "TXTN"}).status_code == 400

    # PDF report download
    r_pdf = client.post("/api/reports/pdf", json={"experiment_name": "API_Test_Report"})
    assert r_pdf.status_code == 200
    assert r_pdf.data.startswith(b"%PDF")
