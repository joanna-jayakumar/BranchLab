"""BranchLab 32-bit RISC-style Instruction Set Architecture (ISA) specification.

All arithmetic follows explicit 32-bit two's-complement wrapping semantics.
Instruction addresses are 4-byte aligned (0x00000000, 0x00000004, ...).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List

WORD_BITS = 32
WORD_MASK = 0xFFFFFFFF
SIGN_BIT = 0x80000000
INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1
UINT32_MAX = 0xFFFFFFFF
NUM_REGISTERS = 32
INSTRUCTION_SIZE = 4


def to_unsigned32(value: int) -> int:
    """Wrap any Python integer into unsigned 32-bit range [0, 2^32 - 1]."""
    return value & WORD_MASK


def to_signed32(value: int) -> int:
    """Interpret the lower 32 bits of an integer as signed two's complement."""
    u = value & WORD_MASK
    return u - (1 << WORD_BITS) if (u & SIGN_BIT) else u


class InstructionCategory(str, Enum):
    ARITHMETIC = "arithmetic"
    LOGICAL = "logical"
    MEMORY = "memory"
    CONDITIONAL_BRANCH = "conditional_branch"
    UNCONDITIONAL_JUMP = "unconditional_jump"
    UTILITY = "utility"


@dataclass(frozen=True)
class OpcodeSpec:
    mnemonic: str
    category: InstructionCategory
    syntax: str
    description: str
    writes_rd: bool
    reads_rs1: bool
    reads_rs2: bool
    reads_mem: bool = False
    writes_mem: bool = False
    is_branch: bool = False
    is_jump: bool = False
    is_halt: bool = False
    is_nop: bool = False
    has_immediate: bool = False


ISA_SPECS: Dict[str, OpcodeSpec] = {
    # Arithmetic
    "ADD": OpcodeSpec("ADD", InstructionCategory.ARITHMETIC, "ADD rd, rs1, rs2", "rd = (rs1 + rs2) mod 2^32", True, True, True),
    "ADDI": OpcodeSpec("ADDI", InstructionCategory.ARITHMETIC, "ADDI rd, rs1, imm", "rd = (rs1 + imm) mod 2^32", True, True, False, has_immediate=True),
    "SUB": OpcodeSpec("SUB", InstructionCategory.ARITHMETIC, "SUB rd, rs1, rs2", "rd = (rs1 - rs2) mod 2^32", True, True, True),
    "SUBI": OpcodeSpec("SUBI", InstructionCategory.ARITHMETIC, "SUBI rd, rs1, imm", "rd = (rs1 - imm) mod 2^32", True, True, False, has_immediate=True),
    "MUL": OpcodeSpec("MUL", InstructionCategory.ARITHMETIC, "MUL rd, rs1, rs2", "rd = (rs1 * rs2) mod 2^32", True, True, True),
    # Logical
    "AND": OpcodeSpec("AND", InstructionCategory.LOGICAL, "AND rd, rs1, rs2", "rd = rs1 & rs2", True, True, True),
    "OR": OpcodeSpec("OR", InstructionCategory.LOGICAL, "OR rd, rs1, rs2", "rd = rs1 | rs2", True, True, True),
    "XOR": OpcodeSpec("XOR", InstructionCategory.LOGICAL, "XOR rd, rs1, rs2", "rd = rs1 ^ rs2", True, True, True),
    "NOT": OpcodeSpec("NOT", InstructionCategory.LOGICAL, "NOT rd, rs1", "rd = (~rs1) & 0xFFFFFFFF", True, True, False),
    "SLL": OpcodeSpec("SLL", InstructionCategory.LOGICAL, "SLL rd, rs1, rs2|imm", "rd = (rs1 << (shamt & 31)) & 0xFFFFFFFF", True, True, False, has_immediate=True),
    "SRL": OpcodeSpec("SRL", InstructionCategory.LOGICAL, "SRL rd, rs1, rs2|imm", "rd = (rs1 >>> (shamt & 31)) (logical right shift)", True, True, False, has_immediate=True),
    # Memory
    "LOAD": OpcodeSpec("LOAD", InstructionCategory.MEMORY, "LOAD rd, offset(rs1)", "rd = MEM32[rs1 + offset] (little-endian, 4-byte aligned)", True, True, False, reads_mem=True, has_immediate=True),
    "STORE": OpcodeSpec("STORE", InstructionCategory.MEMORY, "STORE rs2, offset(rs1)", "MEM32[rs1 + offset] = rs2 (little-endian, 4-byte aligned)", False, True, True, writes_mem=True, has_immediate=True),
    # Conditional branches (signed 32-bit comparisons)
    "BEQ": OpcodeSpec("BEQ", InstructionCategory.CONDITIONAL_BRANCH, "BEQ rs1, rs2, label", "if rs1 == rs2: PC = target", False, True, True, is_branch=True),
    "BNE": OpcodeSpec("BNE", InstructionCategory.CONDITIONAL_BRANCH, "BNE rs1, rs2, label", "if rs1 != rs2: PC = target", False, True, True, is_branch=True),
    "BLT": OpcodeSpec("BLT", InstructionCategory.CONDITIONAL_BRANCH, "BLT rs1, rs2, label", "if signed(rs1) < signed(rs2): PC = target", False, True, True, is_branch=True),
    "BGE": OpcodeSpec("BGE", InstructionCategory.CONDITIONAL_BRANCH, "BGE rs1, rs2, label", "if signed(rs1) >= signed(rs2): PC = target", False, True, True, is_branch=True),
    "BGT": OpcodeSpec("BGT", InstructionCategory.CONDITIONAL_BRANCH, "BGT rs1, rs2, label", "if signed(rs1) > signed(rs2): PC = target", False, True, True, is_branch=True),
    "BLE": OpcodeSpec("BLE", InstructionCategory.CONDITIONAL_BRANCH, "BLE rs1, rs2, label", "if signed(rs1) <= signed(rs2): PC = target", False, True, True, is_branch=True),
    # Unconditional control flow
    "JUMP": OpcodeSpec("JUMP", InstructionCategory.UNCONDITIONAL_JUMP, "JUMP label", "PC = target (unconditional)", False, False, False, is_jump=True),
    # Utility
    "NOP": OpcodeSpec("NOP", InstructionCategory.UTILITY, "NOP", "No operation (consumes pipeline slot, no architectural effect)", False, False, False, is_nop=True),
    "HALT": OpcodeSpec("HALT", InstructionCategory.UTILITY, "HALT", "Terminate execution cleanly upon retirement in WB", False, False, False, is_halt=True),
}


def get_isa_reference() -> List[Dict[str, object]]:
    """Return structured ISA documentation for the UI and API."""
    return [
        {
            "mnemonic": spec.mnemonic,
            "category": spec.category.value,
            "syntax": spec.syntax,
            "description": spec.description,
            "writes_rd": spec.writes_rd,
            "reads_mem": spec.reads_mem,
            "writes_mem": spec.writes_mem,
            "is_branch": spec.is_branch,
            "is_jump": spec.is_jump,
        }
        for spec in ISA_SPECS.values()
    ]
