"""Automated tests for the BranchLab assembly parser."""

from __future__ import annotations

import pytest

from core.parser import AssemblyParser


@pytest.fixture
def parser() -> AssemblyParser:
    return AssemblyParser()


def test_parse_all_valid_instructions(parser: AssemblyParser) -> None:
    src = """
    # Full ISA smoke test
    start:
        addi r1, R0, 10        ; inline semicolon comment
        subi R2, R1, -5        // inline slash comment
        ADD R3, R1, R2
        SUB R4, R3, R1
        MUL R5, R2, R1
        AND R6, R1, R2
        OR  R7, R1, R2
        XOR R8, R1, R2
        NOT R9, R1
        SLL R10, R1, 2
        SRL R11, R10, R2
        STORE R3, 0x10(R0)
        LOAD R12, 16(R0)
        BEQ R1, R2, target
        BNE R1, R2, target
        BLT R1, R2, target
        BGE R1, R2, target
        BGT R1, R2, target
        BLE R1, R2, target
        JUMP target
    target:
        NOP
        HALT
    """
    res = parser.parse(src)
    assert res.ok, res.errors
    assert len(res.instructions) == 22
    assert res.labels["start"] == 0
    assert res.labels["target"] == 20 * 4
    assert res.instructions[1].imm == -5
    assert res.instructions[11].imm == 16


def test_invalid_instruction_reports_line(parser: AssemblyParser) -> None:
    res = parser.parse("ADDI R1, R0, 1\nFOOBAR R1, R2, R3\nHALT\n")
    assert not res.ok
    assert any(e.line == 2 and "Unknown instruction" in e.message for e in res.errors)


def test_invalid_register_rejected(parser: AssemblyParser) -> None:
    res = parser.parse("ADDI R32, R0, 5\nADD R1, X2, R3\n")
    assert not res.ok
    assert len(res.errors) == 2
    assert res.errors[0].line == 1
    assert res.errors[1].line == 2


def test_missing_and_extra_operands(parser: AssemblyParser) -> None:
    res = parser.parse("ADD R1, R2\nNOP R1\nJUMP a, b\n")
    assert not res.ok
    assert len(res.errors) == 3


def test_duplicate_and_undefined_labels(parser: AssemblyParser) -> None:
    res = parser.parse("loop:\nNOP\nloop:\nJUMP missing_lbl\n")
    assert not res.ok
    msgs = [e.message for e in res.errors]
    assert any("Duplicate label" in m for m in msgs)
    assert any("Undefined label" in m for m in msgs)


def test_signed_hex_and_memory_operand_validation(parser: AssemblyParser) -> None:
    res = parser.parse("ADDI R1, R0, -0x10\nLOAD R2, 4(R1)\nSTORE R2, -4(R1)\n")
    assert res.ok
    assert res.instructions[0].imm == -16
    assert res.instructions[1].imm == 4
    assert res.instructions[2].imm == -4

    # Static misalignment & out-of-bounds when base is R0
    bad = parser.parse("LOAD R1, 2(R0)\nLOAD R2, 8192(R0)\nSTORE R1, badmem\n")
    assert not bad.ok
    assert len(bad.errors) == 3
