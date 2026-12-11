"""32-bit Arithmetic Logic Unit (ALU) and branch comparator."""

from __future__ import annotations

from dataclasses import dataclass

from core.isa import to_signed32, to_unsigned32


@dataclass(frozen=True)
class ALUResult:
    value: int
    zero: bool
    negative: bool
    overflow: bool
    branch_taken: bool = False


class ALU:
    """Pure combinational 32-bit ALU with explicit wrapping and signed comparison."""

    @staticmethod
    def execute(opcode: str, op_a: int, op_b: int) -> ALUResult:
        a_u = to_unsigned32(op_a)
        b_u = to_unsigned32(op_b)
        a_s = to_signed32(a_u)
        b_s = to_signed32(b_u)
        overflow = False
        branch_taken = False

        if opcode in ("ADD", "ADDI", "LOAD", "STORE"):
            raw = a_s + b_s
            res = to_unsigned32(raw)
            overflow = (a_s > 0 and b_s > 0 and to_signed32(res) < 0) or (
                a_s < 0 and b_s < 0 and to_signed32(res) >= 0
            )
        elif opcode in ("SUB", "SUBI"):
            raw = a_s - b_s
            res = to_unsigned32(raw)
            overflow = (a_s >= 0 and b_s < 0 and to_signed32(res) < 0) or (
                a_s < 0 and b_s > 0 and to_signed32(res) >= 0
            )
        elif opcode == "MUL":
            raw = a_s * b_s
            res = to_unsigned32(raw)
            overflow = raw != to_signed32(res)
        elif opcode == "AND":
            res = to_unsigned32(a_u & b_u)
        elif opcode == "OR":
            res = to_unsigned32(a_u | b_u)
        elif opcode == "XOR":
            res = to_unsigned32(a_u ^ b_u)
        elif opcode == "NOT":
            res = to_unsigned32(~a_u)
        elif opcode == "SLL":
            shamt = b_u & 0x1F
            res = to_unsigned32(a_u << shamt)
        elif opcode == "SRL":
            shamt = b_u & 0x1F
            res = to_unsigned32(a_u >> shamt)
        elif opcode in ("BEQ", "BNE", "BLT", "BGE", "BGT", "BLE"):
            branch_taken = ALU.evaluate_branch(opcode, a_u, b_u)
            res = 1 if branch_taken else 0
        elif opcode in ("JUMP", "NOP", "HALT"):
            res = 0
        else:
            raise ValueError(f"Unsupported ALU opcode: {opcode}")

        return ALUResult(
            value=res,
            zero=(res == 0),
            negative=(to_signed32(res) < 0),
            overflow=overflow,
            branch_taken=branch_taken,
        )

    @staticmethod
    def evaluate_branch(opcode: str, op_a: int, op_b: int) -> bool:
        """Evaluate signed 32-bit branch condition."""
        a_s = to_signed32(op_a)
        b_s = to_signed32(op_b)
        if opcode == "BEQ":
            return a_s == b_s
        if opcode == "BNE":
            return a_s != b_s
        if opcode == "BLT":
            return a_s < b_s
        if opcode == "BGE":
            return a_s >= b_s
        if opcode == "BGT":
            return a_s > b_s
        if opcode == "BLE":
            return a_s <= b_s
        raise ValueError(f"Not a conditional branch opcode: {opcode}")
