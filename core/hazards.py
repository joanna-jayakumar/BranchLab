"""Hazard Detection Unit covering Data (RAW / Load-Use), Control, and Structural hazards.

Explicit Hazard Priority Order (ADR-004):
1. Control Hazard Recovery (Flush) at the configured resolution stage.
2. Data Hazard Stall (RAW / Load-Use) in ID.
3. Structural Hazard Stall (Unified single-port memory conflict) in IF.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from core.state import CPUConfig, EXMEMRegister, IDEXRegister, IFIDRegister


@dataclass(frozen=True)
class DataHazardResult:
    stall: bool
    is_load_use: bool = False
    reason: str = ""
    register: Optional[int] = None
    producer_stage: Optional[str] = None
    producer_dynamic_id: Optional[int] = None


class HazardDetectionUnit:
    """Pure combinational hazard detector for a 5-stage in-order pipeline."""

    @staticmethod
    def detect_data_hazard(
        if_id: IFIDRegister,
        id_ex: IDEXRegister,
        ex_mem: EXMEMRegister,
        config: CPUConfig,
    ) -> DataHazardResult:
        """Detect whether the instruction in ID must stall due to a RAW dependency."""
        if not if_id.valid or if_id.dyn is None:
            return DataHazardResult(stall=False)

        consumer = if_id.dyn.instruction
        needed_regs = [r for r in (consumer.rs1, consumer.rs2) if r is not None and r != 0]
        if not needed_regs:
            return DataHazardResult(stall=False)

        # Case 1: Forwarding is DISABLED -> any producer in ID/EX or EX/MEM writing a needed reg stalls
        # (MEM/WB writes in the first half of the cycle via split-cycle regfile, so ID can read it.)
        if not config.forwarding_enabled:
            if id_ex.valid and id_ex.dyn is not None:
                prod = id_ex.dyn.instruction
                if prod.writes_rd and prod.rd in needed_regs:
                    return DataHazardResult(
                        stall=True,
                        is_load_use=prod.is_load,
                        reason=f"RAW hazard on R{prod.rd} from EX ({prod.opcode}, forwarding disabled)",
                        register=prod.rd,
                        producer_stage="EX",
                        producer_dynamic_id=id_ex.dyn.dynamic_id,
                    )
            if ex_mem.valid and ex_mem.dyn is not None:
                prod = ex_mem.dyn.instruction
                if prod.writes_rd and prod.rd in needed_regs:
                    return DataHazardResult(
                        stall=True,
                        is_load_use=prod.is_load,
                        reason=f"RAW hazard on R{prod.rd} from MEM ({prod.opcode}, forwarding disabled)",
                        register=prod.rd,
                        producer_stage="MEM",
                        producer_dynamic_id=ex_mem.dyn.dynamic_id,
                    )
            return DataHazardResult(stall=False)

        # Case 2: Forwarding is ENABLED
        # 2a. Branch resolved in ID needs operands ready in ID:
        #     - Cannot forward from ID/EX (result not computed yet) -> stall
        #     - Cannot forward LOAD from EX/MEM (data not loaded yet) -> stall
        if consumer.is_branch and config.branch_resolution_stage == "ID":
            if id_ex.valid and id_ex.dyn is not None:
                prod = id_ex.dyn.instruction
                if prod.writes_rd and prod.rd in needed_regs:
                    return DataHazardResult(
                        stall=True,
                        is_load_use=prod.is_load,
                        reason=f"Branch-in-ID RAW hazard on R{prod.rd} from EX ({prod.opcode})",
                        register=prod.rd,
                        producer_stage="EX",
                        producer_dynamic_id=id_ex.dyn.dynamic_id,
                    )
            if ex_mem.valid and ex_mem.dyn is not None:
                prod = ex_mem.dyn.instruction
                if prod.is_load and prod.writes_rd and prod.rd in needed_regs:
                    return DataHazardResult(
                        stall=True,
                        is_load_use=True,
                        reason=f"Branch-in-ID load-use hazard on R{prod.rd} from MEM (LOAD)",
                        register=prod.rd,
                        producer_stage="MEM",
                        producer_dynamic_id=ex_mem.dyn.dynamic_id,
                    )
            return DataHazardResult(stall=False)

        # 2b. Standard load-use hazard: LOAD in ID/EX cannot forward to EX until after MEM
        if id_ex.valid and id_ex.dyn is not None:
            prod = id_ex.dyn.instruction
            if prod.is_load and prod.writes_rd and prod.rd in needed_regs:
                return DataHazardResult(
                    stall=True,
                    is_load_use=True,
                    reason=f"Load-use hazard on R{prod.rd} from EX (LOAD)",
                    register=prod.rd,
                    producer_stage="EX",
                    producer_dynamic_id=id_ex.dyn.dynamic_id,
                )

        return DataHazardResult(stall=False)

    @staticmethod
    def detect_structural_hazard(ex_mem: EXMEMRegister, config: CPUConfig) -> bool:
        """Return True if unified single-port memory has a MEM vs IF port conflict."""
        if config.memory_architecture != "unified":
            return False
        if not ex_mem.valid or ex_mem.dyn is None:
            return False
        instr = ex_mem.dyn.instruction
        return instr.is_load or instr.is_store

    @staticmethod
    def has_unresolved_branch_in_flight(
        if_id: IFIDRegister,
        id_ex: IDEXRegister,
        ex_mem: EXMEMRegister,
    ) -> bool:
        """Return True if any unresolved conditional branch is currently ahead of IF."""
        if if_id.valid and if_id.dyn is not None and if_id.dyn.instruction.is_branch:
            return True
        if id_ex.valid and id_ex.dyn is not None and id_ex.dyn.instruction.is_branch and not id_ex.branch_resolved:
            return True
        if ex_mem.valid and ex_mem.dyn is not None and ex_mem.dyn.instruction.is_branch and not ex_mem.branch_resolved:
            return True
        return False
