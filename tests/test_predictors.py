"""Automated tests for all 10 branch predictors, BHT aliasing, and BTB replacement."""

from __future__ import annotations

from core.cpu import CPUSimulator
from core.instruction import Instruction
from core.state import CPUConfig
from predictors import create_predictor
from predictors.btb import BranchTargetBuffer


def test_two_bit_saturating_counter_transitions() -> None:
    pred = create_predictor("two_bit", bht_size=8, initial_state=1)  # 01 (WNT)
    pc = 0x10

    # Taken: 01 -> 10 (WT)
    p = pred.predict(pc)
    assert p.taken is False
    u = pred.update(pc, True, p)
    assert u.state_before == "01 (WNT)" and u.state_after == "10 (WT)"

    # Taken: 10 -> 11 (ST)
    p = pred.predict(pc)
    assert p.taken is True
    u = pred.update(pc, True, p)
    assert u.state_after == "11 (ST)"

    # Taken again saturates at 11 (ST)
    p = pred.predict(pc)
    u = pred.update(pc, True, p)
    assert u.state_after == "11 (ST)"

    # Single Not Taken: 11 -> 10 (still predicts Taken!)
    p = pred.predict(pc)
    u = pred.update(pc, False, p)
    assert u.state_after == "10 (WT)"
    assert pred.predict(pc).taken is True


def test_one_bit_flips_immediately() -> None:
    pred = create_predictor("one_bit", bht_size=8, initial_state=0)
    pc = 0x08
    p1 = pred.predict(pc)
    assert p1.taken is False
    pred.update(pc, True, p1)
    assert pred.predict(pc).taken is True
    pred.update(pc, False, pred.predict(pc))
    assert pred.predict(pc).taken is False


def test_btfnt_direction_logic() -> None:
    pred = create_predictor("btfnt")
    backward = Instruction("BGT", address=0x20, source_line=5, raw_text="", rs1=1, rs2=0, label_target="loop", target_address=0x10)
    forward = Instruction("BEQ", address=0x20, source_line=5, raw_text="", rs1=1, rs2=0, label_target="skip", target_address=0x30)
    assert pred.predict(0x20, backward).taken is True
    assert pred.predict(0x20, forward).taken is False


def test_bht_aliasing_detected() -> None:
    pred = create_predictor("two_bit", bht_size=4, initial_state=1)
    # PC 0x04 -> index 1, PC 0x14 -> (20 >> 2) % 4 = 5 % 4 = 1 (alias!)
    p1 = pred.predict(0x04)
    u1 = pred.update(0x04, True, p1)
    assert u1.aliased is False
    p2 = pred.predict(0x14)
    u2 = pred.update(0x14, False, p2)
    assert u2.aliased is True
    assert pred.inspect_state()["bht"]["total_aliasing_events"] == 1


def test_btb_lru_and_fifo_replacement() -> None:
    btb_lru = BranchTargetBuffer(capacity=2, replacement="lru")
    btb_lru.update(0x04, 0x40, cycle=1)
    btb_lru.update(0x08, 0x80, cycle=2)
    # Touch 0x04 at cycle 3 so 0x08 becomes LRU
    assert btb_lru.lookup(0x04, cycle=3) == 0x40
    evicted = btb_lru.update(0x0C, 0xC0, cycle=4)
    assert evicted is True
    assert btb_lru.lookup(0x04, cycle=5, record_stats=False) == 0x40
    assert btb_lru.lookup(0x08, cycle=5, record_stats=False) is None

    btb_fifo = BranchTargetBuffer(capacity=2, replacement="fifo")
    btb_fifo.update(0x04, 0x40, cycle=1)
    btb_fifo.update(0x08, 0x80, cycle=2)
    btb_fifo.lookup(0x04, cycle=3)  # FIFO ignores recency of use
    btb_fifo.update(0x0C, 0xC0, cycle=4)
    assert btb_fifo.lookup(0x04, cycle=5, record_stats=False) is None
    assert btb_fifo.lookup(0x08, cycle=5, record_stats=False) == 0x80


def test_gshare_local_history_and_tournament_learning() -> None:
    # Alternating sequence TNTNTNTN should be learned by Gshare, Local-History, and Tournament
    seq = [True, False] * 8
    for strat in ("gshare", "local_history", "tournament"):
        pred = create_predictor(strat, bht_size=16, ghr_width=4, lht_size=16, local_history_width=4, initial_state=1)
        late_correct = 0
        for idx, outcome in enumerate(seq):
            p = pred.predict(0x10)
            u = pred.update(0x10, outcome, p)
            if idx >= 8 and u.correct:
                late_correct += 1
        assert late_correct >= 6, f"{strat} failed to learn alternating pattern (late_correct={late_correct})"


def test_sequential_flush_equals_always_not_taken() -> None:
    src = """
    ADDI R1, R0, 6
    loop:
    SUBI R1, R1, 1
    BGT R1, R0, loop
    HALT
    """
    s1 = CPUSimulator()
    s1.load(src, CPUConfig(branch_strategy="sequential_flush"))
    m1 = s1.run(False)["metrics"]

    s2 = CPUSimulator()
    s2.load(src, CPUConfig(branch_strategy="always_not_taken"))
    m2 = s2.run(False)["metrics"]

    assert m1["total_cycles"] == m2["total_cycles"]
    assert m1["flushed_instructions"] == m2["flushed_instructions"]
    assert m1["direction_accuracy_pct"] == m2["direction_accuracy_pct"]
