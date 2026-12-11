"""Data Forwarding Unit for EX-stage and ID-stage (branch-in-ID) operand bypass."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from core.state import EXMEMRegister, IDEXRegister, IFIDRegister, MEMWBRegister


@dataclass(frozen=True)
class ForwardingDecision:
    target_stage: str  # "EX" or "ID"
    operand: str  # "rs1" or "rs2"
    register: int
    source_stage: str  # "EX/MEM" or "MEM/WB"
    producer_dynamic_id: int
    consumer_dynamic_id: int
    value: int

    def to_dict(self) -> Dict[str, object]:
        return {
            "target_stage": self.target_stage,
            "operand": self.operand,
            "register": f"R{self.register}",
            "source_stage": self.source_stage,
            "producer_dynamic_id": self.producer_dynamic_id,
            "consumer_dynamic_id": self.consumer_dynamic_id,
            "value": self.value,
            "value_hex": f"0x{self.value:08X}",
        }


class ForwardingUnit:
    """Resolves EX/MEM and MEM/WB data forwarding paths with EX/MEM priority."""

    @staticmethod
    def resolve_ex_operands(
        id_ex: IDEXRegister,
        ex_mem: EXMEMRegister,
        mem_wb: MEMWBRegister,
        forwarding_enabled: bool,
    ) -> Tuple[int, int, List[ForwardingDecision]]:
        """Return (rs1_val, rs2_val, forwarding_decisions) for the instruction in EX."""
        if not id_ex.valid or id_ex.dyn is None:
            return 0, 0, []

        rs1_val = id_ex.rs1_val
        rs2_val = id_ex.rs2_val
        decisions: List[ForwardingDecision] = []

        if not forwarding_enabled:
            return rs1_val, rs2_val, decisions

        instr = id_ex.dyn.instruction

        # Forward rs1
        if instr.rs1 is not None and instr.rs1 != 0:
            val, dec = ForwardingUnit._find_forward(
                reg=instr.rs1,
                operand="rs1",
                target_stage="EX",
                consumer_id=id_ex.dyn.dynamic_id,
                ex_mem=ex_mem,
                mem_wb=mem_wb,
            )
            if dec is not None and val is not None:
                rs1_val = val
                decisions.append(dec)

        # Forward rs2 (used by R-type ALU, conditional branches in EX, and STORE data)
        if instr.rs2 is not None and instr.rs2 != 0:
            val, dec = ForwardingUnit._find_forward(
                reg=instr.rs2,
                operand="rs2",
                target_stage="EX",
                consumer_id=id_ex.dyn.dynamic_id,
                ex_mem=ex_mem,
                mem_wb=mem_wb,
            )
            if dec is not None and val is not None:
                rs2_val = val
                decisions.append(dec)

        return rs1_val, rs2_val, decisions

    @staticmethod
    def resolve_id_branch_operands(
        if_id: IFIDRegister,
        rs1_val: int,
        rs2_val: int,
        ex_mem: EXMEMRegister,
        forwarding_enabled: bool,
    ) -> Tuple[int, int, List[ForwardingDecision]]:
        """Forward EX/MEM non-load results into ID for branch-in-ID comparison."""
        if not forwarding_enabled or not if_id.valid or if_id.dyn is None:
            return rs1_val, rs2_val, []

        instr = if_id.dyn.instruction
        if not instr.is_branch:
            return rs1_val, rs2_val, []

        decisions: List[ForwardingDecision] = []
        if ex_mem.valid and ex_mem.dyn is not None:
            prod = ex_mem.dyn.instruction
            if prod.writes_rd and not prod.is_load and prod.rd is not None:
                if instr.rs1 is not None and instr.rs1 == prod.rd:
                    rs1_val = ex_mem.alu_result
                    decisions.append(
                        ForwardingDecision(
                            target_stage="ID",
                            operand="rs1",
                            register=prod.rd,
                            source_stage="EX/MEM",
                            producer_dynamic_id=ex_mem.dyn.dynamic_id,
                            consumer_dynamic_id=if_id.dyn.dynamic_id,
                            value=rs1_val,
                        )
                    )
                if instr.rs2 is not None and instr.rs2 == prod.rd:
                    rs2_val = ex_mem.alu_result
                    decisions.append(
                        ForwardingDecision(
                            target_stage="ID",
                            operand="rs2",
                            register=prod.rd,
                            source_stage="EX/MEM",
                            producer_dynamic_id=ex_mem.dyn.dynamic_id,
                            consumer_dynamic_id=if_id.dyn.dynamic_id,
                            value=rs2_val,
                        )
                    )
        return rs1_val, rs2_val, decisions

    @staticmethod
    def _find_forward(
        reg: int,
        operand: str,
        target_stage: str,
        consumer_id: int,
        ex_mem: EXMEMRegister,
        mem_wb: MEMWBRegister,
    ) -> Tuple[Optional[int], Optional[ForwardingDecision]]:
        # Priority 1: EX/MEM (most recent non-load producer)
        if ex_mem.valid and ex_mem.dyn is not None:
            prod = ex_mem.dyn.instruction
            if prod.writes_rd and not prod.is_load and prod.rd == reg:
                return (
                    ex_mem.alu_result,
                    ForwardingDecision(
                        target_stage=target_stage,
                        operand=operand,
                        register=reg,
                        source_stage="EX/MEM",
                        producer_dynamic_id=ex_mem.dyn.dynamic_id,
                        consumer_dynamic_id=consumer_id,
                        value=ex_mem.alu_result,
                    ),
                )

        # Priority 2: MEM/WB (covers both ALU results and LOAD data)
        if mem_wb.valid and mem_wb.dyn is not None:
            prod = mem_wb.dyn.instruction
            if prod.writes_rd and prod.rd == reg:
                return (
                    mem_wb.write_val,
                    ForwardingDecision(
                        target_stage=target_stage,
                        operand=operand,
                        register=reg,
                        source_stage="MEM/WB",
                        producer_dynamic_id=mem_wb.dyn.dynamic_id,
                        consumer_dynamic_id=consumer_id,
                        value=mem_wb.write_val,
                    ),
                )

        return None, None
