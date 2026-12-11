"""Automated tests for Explore Mode educational APIs and Engineering state isolation."""

from __future__ import annotations

from pathlib import Path

from app import create_app
from workloads import get_workload


def test_explore_run_program_and_sequential_model(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "explore_test.db")
    client = app.test_client()

    src = "ADDI R1, R0, 10\nADDI R2, R0, 20\nADDI R3, R0, 30\nADDI R4, R0, 40\nADDI R5, R0, 50"
    resp = client.post("/api/explore/run-program", json={"source": src})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["ok"] is True
    assert data["oracle_equivalent"] is True
    assert data["sequential_model"]["retired_instructions"] == 5
    assert data["sequential_model"]["sequential_cycles"] == 25
    assert data["sequential_model"]["pipelined_cycles"] == 9
    assert data["sequential_model"]["speedup"] == round(25 / 9, 2)
    assert len(data["cycles"]) == 9


def test_explore_compare_strategies_matches_oracle(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "explore_cmp.db")
    client = app.test_client()

    wl = get_workload("w08_simple_counting_loop")
    resp = client.post(
        "/api/explore/compare-strategies",
        json={
            "source": wl.source,
            "strategies": ["stall_until_resolution", "sequential_flush", "two_bit"],
            "baseline_strategy": "stall_until_resolution",
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["ok"] is True
    assert data["all_verified"] is True
    assert len(data["results"]) == 3


def test_explore_predictor_interactive_pre_reveal_and_transitions(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "explore_pred.db")
    client = app.test_client()

    # Initial empty sequence: 2-bit starts at 01 (WNT) -> predicts Not Taken before reveal
    r0 = client.post("/api/explore/predictor-interactive", json={"strategy": "two_bit", "outcomes": [], "initial_state": 1})
    assert r0.status_code == 200
    d0 = r0.get_json()
    assert d0["next_prediction"]["taken"] is False
    assert d0["next_prediction"]["counter"] == 1
    assert d0["accuracy_pct"] is None

    # After T, T -> counter saturates at 11 (ST), predicts Taken; single N drops to 10 (WT), still predicts Taken
    r1 = client.post(
        "/api/explore/predictor-interactive",
        json={"strategy": "two_bit", "outcomes": ["T", "T", "N"], "initial_state": 1},
    )
    assert r1.status_code == 200
    d1 = r1.get_json()
    assert d1["total"] == 3
    assert d1["next_prediction"]["taken"] is True
    assert d1["next_prediction"]["counter"] == 2  # 10 (WT)


def test_explore_endpoints_do_not_mutate_engineering_simulator(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "explore_iso.db")
    client = app.test_client()

    # Set up active Engineering Mode simulation at Cycle 3
    wl = get_workload("w08_simple_counting_loop")
    assert client.post("/api/sim/load", json={"source": wl.source}).status_code == 200
    for _ in range(3):
        assert client.post("/api/sim/step").status_code == 200
    before = client.get("/api/sim/state").get_json()["state"]
    assert before["cycle"] == 3

    # Run all Explore Mode endpoints with different programs & strategies
    assert client.post("/api/explore/run-program", json={"source": "ADDI R9, R0, 99\nHALT"}).status_code == 200
    assert client.post("/api/explore/compare-strategies", json={"source": wl.source}).status_code == 200
    assert client.post("/api/explore/predictor-interactive", json={"strategy": "one_bit", "outcomes": ["T", "N"]}).status_code == 200

    # Verify Engineering Mode simulation is completely untouched
    after = client.get("/api/sim/state").get_json()["state"]
    assert after["cycle"] == before["cycle"]
    assert after["pc"] == before["pc"]
    assert after["registers"] == before["registers"]
