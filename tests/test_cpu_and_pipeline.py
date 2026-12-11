"""Automated tests for CPU ALU, registers, memory, pipeline stages, hazards, and snapshots."""

from __future__ import annotations

import pytest

from core.alu import ALU
from core.cpu import CPUSimulator
from core.isa import to_signed32, to_unsigned32
from core.memory import DataMemory, MemoryAccessError
from core.registers import RegisterFile
from core.state import CPUConfig


def test_alu_32bit_wrapping_and_signed_comparisons() -> None:
    # 0x7FFFFFFF + 1 wraps to 0x80000000 (-2147483648) with signed overflow
    res = ALU.execute("ADD", 0x7FFFFFFF, 1)
    assert res.value == 0x80000000
    assert to_signed32(res.value) == -(1 << 31)
    assert res.overflow is True

    # Signed comparison: -1 (0xFFFFFFFF) < 1
    assert ALU.evaluate_branch("BLT", 0xFFFFFFFF, 1) is True
    assert ALU.evaluate_branch("BGT", 0xFFFFFFFF, 1) is False
    assert ALU.evaluate_branch("BGE", 5, 5) is True
    assert ALU.evaluate_branch("BLE", 5, 5) is True

    # Logical right shift inserts zeros at MSB
    srl = ALU.execute("SRL", 0x80000000, 1)
    assert srl.value == 0x40000000


def test_register_file_r0_protection() -> None:
    rf = RegisterFile()
    rf.write(0, 12345)
    assert rf.read(0) == 0
    rf.write(5, -1)
    assert rf.read(5) == 0xFFFFFFFF


def test_data_memory_little_endian_and_alignment() -> None:
    dm = DataMemory(size_bytes=256)
    dm.write_word(8, 0x11223344)
    assert dm.read_word(8) == 0x11223344
    # Little-endian byte order: 44 33 22 11
    view = {row["address"]: row for row in dm.to_word_view()}
    assert view[8]["bytes_le"] == "44 33 22 11"

    with pytest.raises(MemoryAccessError):
        dm.read_word(2)  # misaligned
    with pytest.raises(MemoryAccessError):
        dm.write_word(256, 1)  # out of bounds


def test_ideal_pipeline_cycle_count() -> None:
    src = """
    ADDI R1, R0, 1
    ADDI R2, R0, 2
    ADDI R3, R0, 3
    ADDI R4, R0, 4
    HALT
    """
    sim = CPUSimulator()
    assert sim.load(src, CPUConfig()).ok
    st = sim.run(False)
    # 5 instructions in an ideal 5-stage pipeline = 5 + 5 - 1 = 9 cycles
    assert st["metrics"]["retired_instructions"] == 5
    assert st["metrics"]["total_cycles"] == 9
    assert st["metrics"]["total_unique_stalled_cycles"] == 0
    assert sim.verify_against_reference()["equivalent"]


def test_load_use_stall_and_forwarding_toggle() -> None:
    src = """
    ADDI R1, R0, 7
    STORE R1, 0(R0)
    LOAD R2, 0(R0)
    ADD R3, R2, R1
    HALT
    """
    sim_fwd = CPUSimulator()
    sim_fwd.load(src, CPUConfig(forwarding_enabled=True))
    st_fwd = sim_fwd.run(False)
    assert st_fwd["metrics"]["data_stall_cycles"] == 1
    assert st_fwd["metrics"]["forwarding_events"] >= 1
    assert sim_fwd.verify_against_reference()["equivalent"]

    sim_nofwd = CPUSimulator()
    sim_nofwd.load(src, CPUConfig(forwarding_enabled=False))
    st_nofwd = sim_nofwd.run(False)
    assert st_nofwd["metrics"]["forwarding_events"] == 0
    assert st_nofwd["metrics"]["data_stall_cycles"] > st_fwd["metrics"]["data_stall_cycles"]
    assert st_nofwd["metrics"]["total_cycles"] > st_fwd["metrics"]["total_cycles"]
    assert sim_nofwd.verify_against_reference()["equivalent"]


def test_unified_memory_structural_stalls() -> None:
    src = """
    ADDI R1, R0, 10
    STORE R1, 0(R0)
    STORE R1, 4(R0)
    LOAD R2, 0(R0)
    LOAD R3, 4(R0)
    ADD R4, R2, R3
    HALT
    """
    sim_h = CPUSimulator()
    sim_h.load(src, CPUConfig(memory_architecture="harvard"))
    st_h = sim_h.run(False)
    assert st_h["metrics"]["structural_stall_cycles"] == 0

    sim_u = CPUSimulator()
    sim_u.load(src, CPUConfig(memory_architecture="unified"))
    st_u = sim_u.run(False)
    assert st_u["metrics"]["structural_stall_cycles"] > 0
    assert st_u["metrics"]["total_cycles"] > st_h["metrics"]["total_cycles"]
    assert sim_u.verify_against_reference()["equivalent"]


@pytest.mark.parametrize("stage", ["ID", "EX", "MEM"])
def test_wrong_path_register_memory_and_halt_protection(stage: str) -> None:
    src = """
    ADDI R1, R0, 5
    STORE R1, 0(R0)
    ADDI R2, R0, 999
    BEQ R1, R1, safe
    STORE R2, 0(R0)
    ADDI R1, R0, 888
    HALT
    safe:
    ADDI R3, R1, 10
    HALT
    """
    sim = CPUSimulator()
    cfg = CPUConfig(branch_strategy="always_not_taken", branch_resolution_stage=stage)
    assert sim.load(src, cfg).ok
    st = sim.run(False)
    assert st["termination_reason"] == "halt"
    regs = {r["index"]: r["unsigned"] for r in st["registers"]}
    mem = {m["address"]: m["unsigned"] for m in st["memory"]}
    assert regs[1] == 5
    assert regs[3] == 15
    assert mem[0] == 5
    assert sim.verify_against_reference()["equivalent"]


def test_step_backward_and_breakpoint_and_infinite_loop_guard() -> None:
    src = """
    ADDI R1, R0, 1
    ADDI R2, R0, 2
    ADD R3, R1, R2
    HALT
    """
    sim = CPUSimulator()
    sim.load(src, CPUConfig(), breakpoints=[3])
    s1 = sim.run(stop_at_breakpoint=True)
    assert s1["hit_breakpoint"] == 3
    cyc_bp = s1["cycle"]

    # Step forward and then back to verify genuine snapshot restoration
    s2 = sim.step_forward()
    assert s2["cycle"] == cyc_bp + 1
    s_back = sim.step_backward()
    assert s_back["cycle"] == cyc_bp
    assert s_back["pc"] == s1["pc"]

    # Infinite loop safeguard
    inf_src = "loop:\nADDI R1, R1, 1\nJUMP loop\n"
    sim.load(inf_src, CPUConfig(max_cycles=50))
    st_inf = sim.run(False)
    assert st_inf["halted"] is True
    assert st_inf["termination_reason"] == "max_cycles_limit"
    assert st_inf["metrics"]["total_cycles"] == 50
