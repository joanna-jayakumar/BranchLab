"""Strict two-pass assembly parser for the BranchLab 32-bit RISC ISA."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from core.instruction import Instruction
from core.isa import INSTRUCTION_SIZE, INT32_MAX, INT32_MIN, ISA_SPECS, NUM_REGISTERS, UINT32_MAX

_LABEL_DEF_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:(.*)$")
_LABEL_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_REG_RE = re.compile(r"^[Rr](\d+)$")
_MEM_OPERAND_RE = re.compile(r"^([+-]?(?:0[xX][0-9a-fA-F]+|\d+))?\s*\(\s*([Rr]\d+)\s*\)$")


@dataclass(frozen=True)
class ParseError:
    line: int
    message: str
    source_text: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {
            "line": self.line,
            "message": self.message,
            "source_text": self.source_text,
        }


@dataclass
class ParseResult:
    instructions: List[Instruction] = field(default_factory=list)
    labels: Dict[str, int] = field(default_factory=dict)
    errors: List[ParseError] = field(default_factory=list)
    source_lines: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0

    def to_dict(self) -> Dict[str, object]:
        return {
            "ok": self.ok,
            "instruction_count": len(self.instructions),
            "labels": {k: f"0x{v:08X}" for k, v in self.labels.items()},
            "instructions": [i.to_dict() for i in self.instructions],
            "errors": [e.to_dict() for e in self.errors],
        }


class AssemblyParseException(Exception):
    """Raised when parsing fails and caller requests strict parsing."""

    def __init__(self, errors: List[ParseError]) -> None:
        self.errors = errors
        summary = "; ".join(f"Line {e.line}: {e.message}" for e in errors[:5])
        super().__init__(summary)


def _strip_comment(line: str) -> str:
    """Remove inline comments starting with #, ;, or //."""
    earliest = len(line)
    for marker in ("#", ";", "//"):
        idx = line.find(marker)
        if idx != -1 and idx < earliest:
            earliest = idx
    return line[:earliest].strip()


def _parse_register(token: str) -> Optional[int]:
    m = _REG_RE.match(token.strip())
    if not m:
        return None
    idx = int(m.group(1))
    if 0 <= idx < NUM_REGISTERS:
        return idx
    return None


def _parse_immediate(token: str) -> Tuple[Optional[int], Optional[str]]:
    t = token.strip()
    if not t:
        return None, "Empty immediate value."
    try:
        val = int(t, 0)
    except ValueError:
        return None, f"Invalid immediate constant '{t}'."
    if val < INT32_MIN or val > UINT32_MAX:
        return None, f"Immediate '{t}' ({val}) is out of 32-bit range [{INT32_MIN}, {UINT32_MAX}]."
    return val, None


def _split_operands(operand_str: str) -> List[str]:
    if not operand_str.strip():
        return []
    return [part.strip() for part in operand_str.split(",")]


class AssemblyParser:
    """Two-pass parser: Pass 1 collects labels/addresses; Pass 2 resolves operands."""

    def parse(self, source: str, memory_size: int = 4096) -> ParseResult:
        lines = source.splitlines()
        result = ParseResult(source_lines=lines)
        pending: List[Tuple[int, int, str, str, str]] = []  # (line_no, addr, raw, opcode, rest)
        pc = 0

        # Pass 1: strip comments, collect labels, assign 4-byte addresses
        for line_no, raw_line in enumerate(lines, start=1):
            cleaned = _strip_comment(raw_line)
            if not cleaned:
                continue

            # Support multiple labels on same line or label + instruction
            while True:
                m = _LABEL_DEF_RE.match(cleaned)
                if not m:
                    break
                label_name = m.group(1)
                rest = m.group(2).strip()
                if label_name.upper() in ISA_SPECS:
                    result.errors.append(
                        ParseError(line_no, f"Label '{label_name}' conflicts with instruction mnemonic.", raw_line)
                    )
                elif label_name in result.labels:
                    result.errors.append(
                        ParseError(line_no, f"Duplicate label '{label_name}'.", raw_line)
                    )
                else:
                    result.labels[label_name] = pc
                cleaned = rest
                if not cleaned:
                    break

            if not cleaned:
                continue

            parts = cleaned.split(None, 1)
            mnemonic = parts[0].upper()
            operand_str = parts[1].strip() if len(parts) > 1 else ""

            if mnemonic not in ISA_SPECS:
                result.errors.append(
                    ParseError(line_no, f"Unknown instruction '{parts[0]}'.", raw_line)
                )
                continue

            pending.append((line_no, pc, raw_line.strip(), mnemonic, operand_str))
            pc += INSTRUCTION_SIZE

        # Pass 2: validate and resolve operands
        for line_no, addr, raw_text, op, operand_str in pending:
            ops = _split_operands(operand_str)
            instr, err = self._build_instruction(line_no, addr, raw_text, op, ops, result.labels, memory_size)
            if err:
                result.errors.append(ParseError(line_no, err, raw_text))
            elif instr is not None:
                result.instructions.append(instr)

        return result

    def parse_strict(self, source: str, memory_size: int = 4096) -> ParseResult:
        res = self.parse(source, memory_size=memory_size)
        if not res.ok:
            raise AssemblyParseException(res.errors)
        return res

    def _build_instruction(
        self,
        line_no: int,
        addr: int,
        raw_text: str,
        op: str,
        ops: List[str],
        labels: Dict[str, int],
        memory_size: int,
    ) -> Tuple[Optional[Instruction], Optional[str]]:
        if op in ("NOP", "HALT"):
            if ops:
                return None, f"{op} takes 0 operands, got {len(ops)}."
            return Instruction(opcode=op, address=addr, source_line=line_no, raw_text=raw_text), None

        if op == "JUMP":
            if len(ops) != 1:
                return None, f"JUMP requires 1 label operand, got {len(ops)}."
            lbl = ops[0]
            if not _LABEL_NAME_RE.match(lbl):
                return None, f"Invalid label name '{lbl}'."
            if lbl not in labels:
                return None, f"Undefined label '{lbl}'."
            return (
                Instruction(
                    opcode=op,
                    address=addr,
                    source_line=line_no,
                    raw_text=raw_text,
                    label_target=lbl,
                    target_address=labels[lbl],
                ),
                None,
            )

        if op in ("BEQ", "BNE", "BLT", "BGE", "BGT", "BLE"):
            if len(ops) != 3:
                return None, f"{op} requires 3 operands (rs1, rs2, label), got {len(ops)}."
            rs1 = _parse_register(ops[0])
            rs2 = _parse_register(ops[1])
            if rs1 is None:
                return None, f"Invalid register '{ops[0]}' for rs1 (expected R0..R31)."
            if rs2 is None:
                return None, f"Invalid register '{ops[1]}' for rs2 (expected R0..R31)."
            lbl = ops[2]
            if not _LABEL_NAME_RE.match(lbl):
                return None, f"Invalid label name '{lbl}'."
            if lbl not in labels:
                return None, f"Undefined label '{lbl}'."
            return (
                Instruction(
                    opcode=op,
                    address=addr,
                    source_line=line_no,
                    raw_text=raw_text,
                    rs1=rs1,
                    rs2=rs2,
                    label_target=lbl,
                    target_address=labels[lbl],
                ),
                None,
            )

        if op in ("LOAD", "STORE"):
            if len(ops) != 2:
                expected = "rd, offset(rs1)" if op == "LOAD" else "rs2, offset(rs1)"
                return None, f"{op} requires 2 operands ({expected}), got {len(ops)}."
            reg = _parse_register(ops[0])
            if reg is None:
                return None, f"Invalid register '{ops[0]}' (expected R0..R31)."
            m = _MEM_OPERAND_RE.match(ops[1])
            if not m:
                return None, f"Invalid memory operand '{ops[1]}' (expected offset(Rbase), e.g. 0(R1) or 4(R2))."
            offset_str = m.group(1) or "0"
            offset, err = _parse_immediate(offset_str)
            if err is not None or offset is None:
                return None, err or "Invalid memory offset."
            base_reg = _parse_register(m.group(2))
            if base_reg is None:
                return None, f"Invalid base register '{m.group(2)}' (expected R0..R31)."
            # Static validation when base is R0 (effective address is known statically)
            if base_reg == 0:
                if offset < 0 or offset + 4 > memory_size:
                    return None, (
                        f"Static memory address {offset} out of bounds [0, {memory_size - 4}] "
                        "when base register is R0."
                    )
                if offset % 4 != 0:
                    return None, (
                        f"Misaligned static memory address {offset} (must be a multiple of 4) "
                        "when base register is R0."
                    )
            if op == "LOAD":
                return (
                    Instruction(
                        opcode=op,
                        address=addr,
                        source_line=line_no,
                        raw_text=raw_text,
                        rd=reg,
                        rs1=base_reg,
                        imm=offset,
                    ),
                    None,
                )
            return (
                Instruction(
                    opcode=op,
                    address=addr,
                    source_line=line_no,
                    raw_text=raw_text,
                    rs1=base_reg,
                    rs2=reg,
                    imm=offset,
                ),
                None,
            )

        if op == "NOT":
            if len(ops) != 2:
                return None, f"NOT requires 2 operands (rd, rs1), got {len(ops)}."
            rd = _parse_register(ops[0])
            rs1 = _parse_register(ops[1])
            if rd is None:
                return None, f"Invalid register '{ops[0]}' for rd (expected R0..R31)."
            if rs1 is None:
                return None, f"Invalid register '{ops[1]}' for rs1 (expected R0..R31)."
            return (
                Instruction(opcode=op, address=addr, source_line=line_no, raw_text=raw_text, rd=rd, rs1=rs1),
                None,
            )

        if op in ("ADDI", "SUBI"):
            if len(ops) != 3:
                return None, f"{op} requires 3 operands (rd, rs1, imm), got {len(ops)}."
            rd = _parse_register(ops[0])
            rs1 = _parse_register(ops[1])
            if rd is None:
                return None, f"Invalid register '{ops[0]}' for rd (expected R0..R31)."
            if rs1 is None:
                return None, f"Invalid register '{ops[1]}' for rs1 (expected R0..R31)."
            imm, err = _parse_immediate(ops[2])
            if err is not None:
                return None, err
            return (
                Instruction(opcode=op, address=addr, source_line=line_no, raw_text=raw_text, rd=rd, rs1=rs1, imm=imm),
                None,
            )

        if op in ("SLL", "SRL"):
            if len(ops) != 3:
                return None, f"{op} requires 3 operands (rd, rs1, rs2|imm), got {len(ops)}."
            rd = _parse_register(ops[0])
            rs1 = _parse_register(ops[1])
            if rd is None:
                return None, f"Invalid register '{ops[0]}' for rd (expected R0..R31)."
            if rs1 is None:
                return None, f"Invalid register '{ops[1]}' for rs1 (expected R0..R31)."
            rs2 = _parse_register(ops[2])
            if rs2 is not None:
                return (
                    Instruction(opcode=op, address=addr, source_line=line_no, raw_text=raw_text, rd=rd, rs1=rs1, rs2=rs2),
                    None,
                )
            imm, err = _parse_immediate(ops[2])
            if err is not None:
                return None, f"Third operand '{ops[2]}' must be a register (R0..R31) or integer shift amount."
            return (
                Instruction(opcode=op, address=addr, source_line=line_no, raw_text=raw_text, rd=rd, rs1=rs1, imm=imm),
                None,
            )

        # Three-register R-type: ADD, SUB, MUL, AND, OR, XOR
        if len(ops) != 3:
            return None, f"{op} requires 3 operands (rd, rs1, rs2), got {len(ops)}."
        rd = _parse_register(ops[0])
        rs1 = _parse_register(ops[1])
        rs2 = _parse_register(ops[2])
        if rd is None:
            return None, f"Invalid register '{ops[0]}' for rd (expected R0..R31)."
        if rs1 is None:
            return None, f"Invalid register '{ops[1]}' for rs1 (expected R0..R31)."
        if rs2 is None:
            return None, f"Invalid register '{ops[2]}' for rs2 (expected R0..R31)."
        return (
            Instruction(opcode=op, address=addr, source_line=line_no, raw_text=raw_text, rd=rd, rs1=rs1, rs2=rs2),
            None,
        )
