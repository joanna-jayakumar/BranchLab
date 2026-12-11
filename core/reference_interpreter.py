"""Sequential non-pipelined reference interpreter (architectural oracle).

Executes instructions one-by-one to completion with no pipelining, speculation,
or hazards. Used to verify that every pipelined CPU configuration and branch
prediction strategy produces identical final architectural state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from core.alu import ALU
from core.instruction import Instruction
from core.isa import INSTRUCTION_SIZE, to_unsigned32
from core.memory import DataMemory, InstructionMemory, MemoryAccessError
from core.registers import RegisterFile


@dataclass
class ReferenceResult:
    registers: List[int]
    memory_words: Dict[int, int]
    final_pc: int
    executed_instructions: int
    halted: bool
    termination_reason: str
    error: Optional[str] = None
    branch_outcomes: List[bool] = field(default_factory=list)


class ReferenceInterpreter:
    """Non-pipelined architectural reference interpreter."""

    def run(
        self,
        instructions: List[Instruction],
        initial_registers: Optional[Dict[int, int]] = None,
        initial_memory: Optional[Dict[int, int]] = None,
        memory_size: int = 4096,
        max_instructions: int = 50_000,
    ) -> ReferenceResult:
        imem = InstructionMemory(instructions)
        dmem = DataMemory(size_bytes=memory_size, initial_words=initial_memory)
        regs = RegisterFile(initial_values=initial_registers)

        pc = 0
        executed = 0
        halted = False
        reason = "completed"
        error: Optional[str] = None
        branch_outcomes: List[bool] = []

        while executed < max_instructions:
            instr = imem.fetch(pc)
            if instr is None:
                reason = "end_of_program"
                break

            executed += 1
            op = instr.opcode

            if op == "NOP":
                pc += INSTRUCTION_SIZE
                continue

            if op == "HALT":
                halted = True
                reason = "halt"
                pc += INSTRUCTION_SIZE
                break

            if op == "JUMP":
                assert instr.target_address is not None
                pc = instr.target_address
                continue

            if instr.is_branch:
                assert instr.rs1 is not None and instr.rs2 is not None and instr.target_address is not None
                v1 = regs.read(instr.rs1)
                v2 = regs.read(instr.rs2)
                taken = ALU.evaluate_branch(op, v1, v2)
                branch_outcomes.append(taken)
                pc = instr.target_address if taken else pc + INSTRUCTION_SIZE
                continue

            if op == "LOAD":
                assert instr.rd is not None and instr.rs1 is not None and instr.imm is not None
                addr = to_unsigned32(regs.read(instr.rs1) + instr.imm)
                try:
                    val = dmem.read_word(addr)
                except MemoryAccessError as exc:
                    error = str(exc)
                    reason = "memory_error"
                    break
                regs.write(instr.rd, val)
                pc += INSTRUCTION_SIZE
                continue

            if op == "STORE":
                assert instr.rs1 is not None and instr.rs2 is not None and instr.imm is not None
                addr = to_unsigned32(regs.read(instr.rs1) + instr.imm)
                try:
                    dmem.write_word(addr, regs.read(instr.rs2))
                except MemoryAccessError as exc:
                    error = str(exc)
                    reason = "memory_error"
                    break
                pc += INSTRUCTION_SIZE
                continue

            # ALU instructions
            assert instr.rd is not None and instr.rs1 is not None
            op_a = regs.read(instr.rs1)
            if op == "NOT":
                op_b = 0
            elif instr.rs2 is not None:
                op_b = regs.read(instr.rs2)
            else:
                assert instr.imm is not None
                op_b = instr.imm

            alu_res = ALU.execute(op, op_a, op_b)
            regs.write(instr.rd, alu_res.value)
            pc += INSTRUCTION_SIZE
        else:
            reason = "max_instructions_limit"

        return ReferenceResult(
            registers=regs.snapshot(),
            memory_words=dmem.snapshot_nonzero_words(),
            final_pc=pc,
            executed_instructions=executed,
            halted=halted,
            termination_reason=reason,
            error=error,
            branch_outcomes=branch_outcomes,
        )
