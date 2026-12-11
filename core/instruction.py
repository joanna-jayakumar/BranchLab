"""Static and dynamic instruction representations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from core.isa import ISA_SPECS, InstructionCategory, OpcodeSpec


@dataclass(frozen=True)
class Instruction:
    """A parsed static instruction located at a 4-byte aligned address."""

    opcode: str
    address: int
    source_line: int
    raw_text: str
    rd: Optional[int] = None
    rs1: Optional[int] = None
    rs2: Optional[int] = None
    imm: Optional[int] = None
    label_target: Optional[str] = None
    target_address: Optional[int] = None

    @property
    def spec(self) -> OpcodeSpec:
        return ISA_SPECS[self.opcode]

    @property
    def category(self) -> InstructionCategory:
        return self.spec.category

    @property
    def writes_rd(self) -> bool:
        return self.spec.writes_rd and self.rd is not None and self.rd != 0

    @property
    def reads_rs1(self) -> bool:
        return self.rs1 is not None

    @property
    def reads_rs2(self) -> bool:
        return self.rs2 is not None

    @property
    def is_load(self) -> bool:
        return self.opcode == "LOAD"

    @property
    def is_store(self) -> bool:
        return self.opcode == "STORE"

    @property
    def is_branch(self) -> bool:
        return self.spec.is_branch

    @property
    def is_jump(self) -> bool:
        return self.spec.is_jump

    @property
    def is_control(self) -> bool:
        return self.is_branch or self.is_jump

    @property
    def is_halt(self) -> bool:
        return self.spec.is_halt

    @property
    def is_nop(self) -> bool:
        return self.spec.is_nop

    @property
    def is_backward_branch(self) -> bool:
        return (
            self.is_branch
            and self.target_address is not None
            and self.target_address < self.address
        )

    def format_asm(self) -> str:
        """Canonical formatted assembly string."""
        op = self.opcode
        if op in ("NOP", "HALT"):
            return op
        if op == "JUMP":
            return f"JUMP {self.label_target}"
        if op in ("BEQ", "BNE", "BLT", "BGE", "BGT", "BLE"):
            return f"{op} R{self.rs1}, R{self.rs2}, {self.label_target}"
        if op == "LOAD":
            return f"LOAD R{self.rd}, {self.imm}(R{self.rs1})"
        if op == "STORE":
            return f"STORE R{self.rs2}, {self.imm}(R{self.rs1})"
        if op == "NOT":
            return f"NOT R{self.rd}, R{self.rs1}"
        if op in ("ADDI", "SUBI"):
            return f"{op} R{self.rd}, R{self.rs1}, {self.imm}"
        if op in ("SLL", "SRL"):
            if self.rs2 is not None:
                return f"{op} R{self.rd}, R{self.rs1}, R{self.rs2}"
            return f"{op} R{self.rd}, R{self.rs1}, {self.imm}"
        return f"{op} R{self.rd}, R{self.rs1}, R{self.rs2}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "opcode": self.opcode,
            "address": self.address,
            "address_hex": f"0x{self.address:08X}",
            "source_line": self.source_line,
            "raw_text": self.raw_text,
            "asm": self.format_asm(),
            "rd": self.rd,
            "rs1": self.rs1,
            "rs2": self.rs2,
            "imm": self.imm,
            "label_target": self.label_target,
            "target_address": self.target_address,
            "target_hex": f"0x{self.target_address:08X}" if self.target_address is not None else None,
            "category": self.category.value,
        }


@dataclass
class DynamicInstruction:
    """A single dynamically fetched instance of a static Instruction.

    Repeated executions of a loop body receive distinct dynamic IDs so timing
    diagrams, traces, and predictor records remain unambiguous.
    """

    dynamic_id: int
    instruction: Instruction
    fetch_cycle: int
    speculative: bool = False
    flushed: bool = False
    retired: bool = False

    # Branch/jump prediction metadata captured strictly at prediction time
    predicted_taken: Optional[bool] = None
    predicted_target: Optional[int] = None
    predicted_next_pc: Optional[int] = None
    btb_hit: Optional[bool] = None
    btb_target: Optional[int] = None
    predictor_meta: Dict[str, Any] = field(default_factory=dict)

    # Actual resolution metadata
    actual_taken: Optional[bool] = None
    actual_target: Optional[int] = None
    actual_next_pc: Optional[int] = None
    direction_correct: Optional[bool] = None
    next_pc_correct: Optional[bool] = None
    resolved_cycle: Optional[int] = None

    def to_summary(self) -> Dict[str, Any]:
        return {
            "dynamic_id": self.dynamic_id,
            "address": self.instruction.address,
            "address_hex": f"0x{self.instruction.address:08X}",
            "source_line": self.instruction.source_line,
            "opcode": self.instruction.opcode,
            "asm": self.instruction.format_asm(),
            "fetch_cycle": self.fetch_cycle,
            "speculative": self.speculative,
            "flushed": self.flushed,
            "retired": self.retired,
            "predicted_taken": self.predicted_taken,
            "actual_taken": self.actual_taken,
            "direction_correct": self.direction_correct,
            "next_pc_correct": self.next_pc_correct,
            "btb_hit": self.btb_hit,
        }
