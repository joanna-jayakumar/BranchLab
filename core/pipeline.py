"""Cycle-by-cycle 5-stage in-order RISC pipeline execution engine.

Strict two-phase cycle model:
- All stage outputs and next pipeline register states are computed from the
  current pipeline registers before committing.
- Split-cycle register file: WB writes in the first half of the cycle; ID reads
  in the second half.
- Wrong-path instructions can never modify architectural registers, data memory,
  or terminate the program via HALT.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from analytics.metrics import PerformanceCounters
from core.alu import ALU
from core.forwarding import ForwardingDecision, ForwardingUnit
from core.hazards import HazardDetectionUnit
from core.instruction import DynamicInstruction, Instruction
from core.isa import INSTRUCTION_SIZE, to_unsigned32
from core.memory import DataMemory, InstructionMemory, MemoryAccessError
from core.registers import RegisterFile
from core.state import (
    CPUConfig,
    CycleSnapshot,
    EXMEMRegister,
    IDEXRegister,
    IFIDRegister,
    MEMWBRegister,
    TraceEvent,
)
from predictors import create_predictor
from predictors.base import BasePredictor, PredictionResult
from predictors.btb import BranchTargetBuffer


class PipelineEngine:
    """Genuine cycle-accurate 5-stage pipeline state machine."""

    def __init__(self, instructions: List[Instruction], config: CPUConfig) -> None:
        config.validate()
        self.config = config
        self.imem = InstructionMemory(instructions)
        self.dmem = DataMemory(size_bytes=config.memory_size, initial_words=config.initial_memory)
        self.regs = RegisterFile(initial_values=config.initial_registers)
        self.predictor: BasePredictor = create_predictor(
            strategy=config.branch_strategy,
            bht_size=config.bht_size,
            ghr_width=config.ghr_width,
            lht_size=config.lht_size,
            local_history_width=config.local_history_width,
            initial_state=config.bht_initial_state,
        )
        self.btb = BranchTargetBuffer(
            capacity=config.btb_size,
            replacement=config.btb_replacement,
            ideal_mode=config.ideal_btb,
        )

        # Architectural & pipeline state
        self.cycle: int = 0
        self.pc: int = 0
        self.next_dynamic_id: int = 1
        self.fetch_halted: bool = False
        self.halted: bool = False
        self.termination_reason: Optional[str] = None
        self.runtime_error: Optional[str] = None

        self.if_id = IFIDRegister()
        self.id_ex = IDEXRegister()
        self.ex_mem = EXMEMRegister()
        self.mem_wb = MEMWBRegister()

        # Observability & history
        self.counters = PerformanceCounters()
        self.trace: List[TraceEvent] = []
        self.snapshots: List[CycleSnapshot] = []
        self.dynamic_instructions: List[DynamicInstruction] = []
        # Timing matrix: dynamic_id -> list of {cycle, state, speculative}
        self.timing_cells: Dict[int, List[Dict[str, Any]]] = {}

    def _record_timing(self, dyn: DynamicInstruction, cycle: int, state: str) -> None:
        self.timing_cells.setdefault(dyn.dynamic_id, []).append(
            {
                "cycle": cycle,
                "state": state,
                "speculative": dyn.speculative,
            }
        )

    def _add_trace(self, event: TraceEvent) -> None:
        self.trace.append(event)

    def step_cycle(self) -> CycleSnapshot:
        """Advance the pipeline by exactly one clock cycle and return its snapshot."""
        if self.halted:
            return self.snapshots[-1]

        self.cycle += 1
        c = self.cycle
        self.counters.total_cycles = c

        prev_regs = self.regs.snapshot()
        prev_mem = self.dmem.snapshot_nonzero_words()

        hazards_this_cycle: List[Dict[str, Any]] = []
        forwarding_this_cycle: List[ForwardingDecision] = []
        alu_info: Dict[str, Any] = {"active": False}
        control_signals: Dict[str, Any] = {
            "reg_write": False,
            "mem_read": False,
            "mem_write": False,
            "branch_taken": False,
            "pc_redirect": False,
            "flush": False,
            "data_stall": False,
            "control_stall": False,
            "structural_stall": False,
        }

        # Snapshot current stage occupants for visualization before mutating
        stage_view: Dict[str, Any] = {
            "IF": None,
            "ID": None,
            "EX": None,
            "MEM": None,
            "WB": None,
        }

        # Track flush/redirect requests (Priority 1: MEM > EX > ID)
        flush_from_stage: Optional[str] = None
        redirect_pc: Optional[int] = None
        flush_reason: str = ""

        # =====================================================================
        # STAGE 5: WB (Write Back — writes in first half of cycle)
        # =====================================================================
        if self.mem_wb.valid and self.mem_wb.dyn is not None:
            dyn_wb = self.mem_wb.dyn
            instr_wb = dyn_wb.instruction
            self._record_timing(dyn_wb, c, "WB")
            self.counters.active_stage_slots += 1
            stage_view["WB"] = {
                "state": "active",
                "instruction": dyn_wb.to_summary(),
            }

            reg_change_str: Optional[str] = None
            if instr_wb.writes_rd and instr_wb.rd is not None:
                old_val = self.regs.read(instr_wb.rd)
                self.regs.write(instr_wb.rd, self.mem_wb.write_val)
                new_val = self.regs.read(instr_wb.rd)
                control_signals["reg_write"] = True
                reg_change_str = f"R{instr_wb.rd}: 0x{old_val:08X} -> 0x{new_val:08X}"
                self._add_trace(
                    TraceEvent(
                        cycle=c,
                        dynamic_id=dyn_wb.dynamic_id,
                        address=instr_wb.address,
                        instruction_text=instr_wb.format_asm(),
                        stage="WB",
                        event_type="REG_WRITE",
                        description=f"Write back {reg_change_str}",
                        register_change=reg_change_str,
                    )
                )

            dyn_wb.retired = True
            self.counters.retired_instructions += 1

            if instr_wb.is_halt:
                self.halted = True
                self.termination_reason = "halt"
                self._add_trace(
                    TraceEvent(
                        cycle=c,
                        dynamic_id=dyn_wb.dynamic_id,
                        address=instr_wb.address,
                        instruction_text=instr_wb.format_asm(),
                        stage="WB",
                        event_type="HALT",
                        description="Non-speculative HALT retired in WB; program completed.",
                    )
                )
        else:
            stage_view["WB"] = {"state": "bubble" if self.mem_wb.bubble_reason else "idle", "reason": self.mem_wb.bubble_reason}

        # =====================================================================
        # STAGE 4: MEM (Memory Access & optional MEM-stage branch resolution)
        # =====================================================================
        next_mem_wb = MEMWBRegister()
        if self.ex_mem.valid and self.ex_mem.dyn is not None:
            dyn_mem = self.ex_mem.dyn
            instr_mem = dyn_mem.instruction
            self._record_timing(dyn_mem, c, "MEM")
            self.counters.active_stage_slots += 1
            stage_view["MEM"] = {
                "state": "active",
                "instruction": dyn_mem.to_summary(),
            }

            mem_data: Optional[int] = None
            write_val = self.ex_mem.alu_result

            if instr_mem.is_load:
                control_signals["mem_read"] = True
                try:
                    mem_data = self.dmem.read_word(self.ex_mem.alu_result)
                    write_val = mem_data
                    self._add_trace(
                        TraceEvent(
                            cycle=c,
                            dynamic_id=dyn_mem.dynamic_id,
                            address=instr_mem.address,
                            instruction_text=instr_mem.format_asm(),
                            stage="MEM",
                            event_type="MEM_READ",
                            description=f"Loaded 0x{mem_data:08X} from MEM[0x{self.ex_mem.alu_result:08X}]",
                        )
                    )
                except MemoryAccessError as exc:
                    self.halted = True
                    self.termination_reason = "memory_error"
                    self.runtime_error = str(exc)
                    self._add_trace(
                        TraceEvent(
                            cycle=c,
                            dynamic_id=dyn_mem.dynamic_id,
                            address=instr_mem.address,
                            instruction_text=instr_mem.format_asm(),
                            stage="MEM",
                            event_type="ERROR",
                            description=str(exc),
                        )
                    )

            elif instr_mem.is_store:
                control_signals["mem_write"] = True
                try:
                    old_word = self.dmem.write_word(self.ex_mem.alu_result, self.ex_mem.store_val)
                    mem_chg = f"MEM[0x{self.ex_mem.alu_result:08X}]: 0x{old_word:08X} -> 0x{self.ex_mem.store_val:08X}"
                    self._add_trace(
                        TraceEvent(
                            cycle=c,
                            dynamic_id=dyn_mem.dynamic_id,
                            address=instr_mem.address,
                            instruction_text=instr_mem.format_asm(),
                            stage="MEM",
                            event_type="MEM_WRITE",
                            description=f"Stored {mem_chg}",
                            memory_change=mem_chg,
                        )
                    )
                except MemoryAccessError as exc:
                    self.halted = True
                    self.termination_reason = "memory_error"
                    self.runtime_error = str(exc)
                    self._add_trace(
                        TraceEvent(
                            cycle=c,
                            dynamic_id=dyn_mem.dynamic_id,
                            address=instr_mem.address,
                            instruction_text=instr_mem.format_asm(),
                            stage="MEM",
                            event_type="ERROR",
                            description=str(exc),
                        )
                    )

            # Branch resolution in MEM if configured
            if (
                instr_mem.is_branch
                and not self.ex_mem.branch_resolved
                and self.config.branch_resolution_stage == "MEM"
            ):
                taken = self.ex_mem.branch_taken
                f_stage, r_pc, f_reason = self._resolve_branch(
                    dyn=dyn_mem,
                    taken=taken,
                    prediction=self.ex_mem.prediction,
                    fetched_next_pc=self.ex_mem.fetched_next_pc,
                    stage="MEM",
                    cycle=c,
                    control_signals=control_signals,
                    hazards_this_cycle=hazards_this_cycle,
                )
                if f_stage is not None:
                    flush_from_stage = f_stage
                    redirect_pc = r_pc
                    flush_reason = f_reason

            next_mem_wb = MEMWBRegister(
                valid=True,
                dyn=dyn_mem,
                alu_result=self.ex_mem.alu_result,
                mem_data=mem_data,
                write_val=write_val,
            )
        else:
            stage_view["MEM"] = {"state": "bubble" if self.ex_mem.bubble_reason else "idle", "reason": self.ex_mem.bubble_reason}

        # =====================================================================
        # STAGE 3: EX (Execute, ALU, Forwarding & default EX-stage branch resolution)
        # =====================================================================
        next_ex_mem = EXMEMRegister()
        if self.id_ex.valid and self.id_ex.dyn is not None:
            dyn_ex = self.id_ex.dyn
            instr_ex = dyn_ex.instruction

            if flush_from_stage == "MEM":
                # Flushed by older branch resolving in MEM
                self._squash_instruction(dyn_ex, c, "EX", flush_reason)
                stage_view["EX"] = {"state": "flushed", "instruction": dyn_ex.to_summary(), "reason": flush_reason}
                next_ex_mem = EXMEMRegister(valid=False, bubble_reason="branch_flush")
            else:
                self._record_timing(dyn_ex, c, "EX")
                self.counters.active_stage_slots += 1
                self.counters.executed_instructions += 1
                stage_view["EX"] = {
                    "state": "speculative" if dyn_ex.speculative else "active",
                    "instruction": dyn_ex.to_summary(),
                }

                # Forwarding into EX
                rs1_val, rs2_val, fwd_ex = ForwardingUnit.resolve_ex_operands(
                    id_ex=self.id_ex,
                    ex_mem=self.ex_mem,
                    mem_wb=self.mem_wb,
                    forwarding_enabled=self.config.forwarding_enabled,
                )
                for fdec in fwd_ex:
                    forwarding_this_cycle.append(fdec)
                    self.counters.forwarding_events += 1
                    self._add_trace(
                        TraceEvent(
                            cycle=c,
                            dynamic_id=dyn_ex.dynamic_id,
                            address=instr_ex.address,
                            instruction_text=instr_ex.format_asm(),
                            stage="EX",
                            event_type="FORWARD",
                            description=(
                                f"Forwarded R{fdec.register} = 0x{fdec.value:08X} "
                                f"from {fdec.source_stage} to EX.{fdec.operand}"
                            ),
                            hazard_category="data",
                        )
                    )

                # Determine ALU operand B
                if instr_ex.opcode in ("LOAD", "STORE", "ADDI", "SUBI"):
                    op_b = self.id_ex.imm
                elif instr_ex.opcode in ("SLL", "SRL") and instr_ex.rs2 is None:
                    op_b = self.id_ex.imm
                elif instr_ex.opcode == "NOT":
                    op_b = 0
                else:
                    op_b = rs2_val

                alu_res = ALU.execute(instr_ex.opcode, rs1_val, op_b)
                alu_info = {
                    "active": True,
                    "opcode": instr_ex.opcode,
                    "op_a": rs1_val,
                    "op_a_hex": f"0x{rs1_val:08X}",
                    "op_b": to_unsigned32(op_b),
                    "op_b_hex": f"0x{to_unsigned32(op_b):08X}",
                    "result": alu_res.value,
                    "result_hex": f"0x{alu_res.value:08X}",
                    "zero": alu_res.zero,
                    "overflow": alu_res.overflow,
                    "branch_taken": alu_res.branch_taken,
                }

                branch_resolved = self.id_ex.branch_resolved
                branch_taken = self.id_ex.branch_taken

                if instr_ex.is_branch and not branch_resolved:
                    branch_taken = alu_res.branch_taken
                    if self.config.branch_resolution_stage == "EX":
                        branch_resolved = True
                        f_stage, r_pc, f_reason = self._resolve_branch(
                            dyn=dyn_ex,
                            taken=branch_taken,
                            prediction=self.id_ex.prediction,
                            fetched_next_pc=self.id_ex.fetched_next_pc,
                            stage="EX",
                            cycle=c,
                            control_signals=control_signals,
                            hazards_this_cycle=hazards_this_cycle,
                        )
                        if f_stage is not None:
                            flush_from_stage = f_stage
                            redirect_pc = r_pc
                            flush_reason = f_reason

                next_ex_mem = EXMEMRegister(
                    valid=True,
                    dyn=dyn_ex,
                    alu_result=alu_res.value,
                    alu_zero=alu_res.zero,
                    alu_overflow=alu_res.overflow,
                    store_val=rs2_val,
                    prediction=self.id_ex.prediction,
                    fetched_next_pc=self.id_ex.fetched_next_pc,
                    branch_resolved=branch_resolved,
                    branch_taken=branch_taken,
                )
        else:
            stage_view["EX"] = {"state": "bubble" if self.id_ex.bubble_reason else "idle", "reason": self.id_ex.bubble_reason}

        # =====================================================================
        # STAGE 2: ID (Decode, Register Read, Data Hazard Check, JUMP & ID-branch)
        # =====================================================================
        next_id_ex = IDEXRegister()
        data_stall = False
        id_btb_miss_redirect = False

        if self.if_id.valid and self.if_id.dyn is not None:
            dyn_id = self.if_id.dyn
            instr_id = dyn_id.instruction

            if flush_from_stage in ("MEM", "EX"):
                # Priority 1: Flushed by older branch in EX or MEM
                self._squash_instruction(dyn_id, c, "ID", flush_reason)
                stage_view["ID"] = {"state": "flushed", "instruction": dyn_id.to_summary(), "reason": flush_reason}
                next_id_ex = IDEXRegister(valid=False, bubble_reason="branch_flush")
            else:
                # Priority 2: Data Hazard check
                dh = HazardDetectionUnit.detect_data_hazard(
                    if_id=self.if_id,
                    id_ex=self.id_ex,
                    ex_mem=self.ex_mem,
                    config=self.config,
                )
                if dh.stall:
                    data_stall = True
                    control_signals["data_stall"] = True
                    self.counters.data_stall_cycles += 1
                    self._record_timing(dyn_id, c, "STALL")
                    stage_view["ID"] = {
                        "state": "stalled",
                        "instruction": dyn_id.to_summary(),
                        "reason": dh.reason,
                    }
                    hazards_this_cycle.append(
                        {
                            "category": "data",
                            "stage": "ID",
                            "description": dh.reason,
                            "is_load_use": dh.is_load_use,
                        }
                    )
                    self._add_trace(
                        TraceEvent(
                            cycle=c,
                            dynamic_id=dyn_id.dynamic_id,
                            address=instr_id.address,
                            instruction_text=instr_id.format_asm(),
                            stage="ID",
                            event_type="DATA_STALL",
                            description=dh.reason,
                            hazard_category="data",
                            recovery_action="Stall IF/ID and insert bubble into ID/EX",
                        )
                    )
                    next_id_ex = IDEXRegister(valid=False, bubble_reason="data_hazard")
                else:
                    self._record_timing(dyn_id, c, "ID")
                    self.counters.active_stage_slots += 1
                    self.counters.decoded_instructions += 1
                    stage_view["ID"] = {
                        "state": "speculative" if dyn_id.speculative else "active",
                        "instruction": dyn_id.to_summary(),
                    }

                    rs1_val = self.regs.read(instr_id.rs1) if instr_id.rs1 is not None else 0
                    rs2_val = self.regs.read(instr_id.rs2) if instr_id.rs2 is not None else 0

                    branch_resolved = False
                    branch_taken = False
                    fetched_next_pc = self.if_id.fetched_next_pc

                    # Unconditional JUMP target resolution in ID
                    if instr_id.is_jump:
                        assert instr_id.target_address is not None
                        self.counters.unconditional_branches += 1
                        dyn_id.actual_taken = True
                        dyn_id.actual_target = instr_id.target_address
                        dyn_id.actual_next_pc = instr_id.target_address
                        dyn_id.resolved_cycle = c
                        self.btb.update(instr_id.address, instr_id.target_address, c)

                        if fetched_next_pc != instr_id.target_address:
                            dyn_id.next_pc_correct = False
                            self.counters.incorrect_next_pc_predictions += 1
                            flush_from_stage = "ID"
                            redirect_pc = instr_id.target_address
                            flush_reason = "Unconditional JUMP target redirect in ID (BTB miss)"
                            control_signals["pc_redirect"] = True
                            control_signals["flush"] = True
                            self.counters.branch_recovery_events += 1
                            self.counters.branch_recovery_cycles += 1
                            hazards_this_cycle.append(
                                {
                                    "category": "control",
                                    "stage": "ID",
                                    "description": flush_reason,
                                }
                            )
                            self._add_trace(
                                TraceEvent(
                                    cycle=c,
                                    dynamic_id=dyn_id.dynamic_id,
                                    address=instr_id.address,
                                    instruction_text=instr_id.format_asm(),
                                    stage="ID",
                                    event_type="JUMP_REDIRECT",
                                    description=f"JUMP redirected PC to 0x{instr_id.target_address:08X}",
                                    actual_target=f"0x{instr_id.target_address:08X}",
                                    hazard_category="control",
                                    recovery_action="Redirect PC and squash IF",
                                )
                            )
                        else:
                            dyn_id.next_pc_correct = True
                            self.counters.correct_next_pc_predictions += 1

                    # Conditional branch resolved in ID if configured
                    elif instr_id.is_branch and self.config.branch_resolution_stage == "ID":
                        rs1_val, rs2_val, fwd_id = ForwardingUnit.resolve_id_branch_operands(
                            if_id=self.if_id,
                            rs1_val=rs1_val,
                            rs2_val=rs2_val,
                            ex_mem=self.ex_mem,
                            forwarding_enabled=self.config.forwarding_enabled,
                        )
                        for fdec in fwd_id:
                            forwarding_this_cycle.append(fdec)
                            self.counters.forwarding_events += 1
                            self._add_trace(
                                TraceEvent(
                                    cycle=c,
                                    dynamic_id=dyn_id.dynamic_id,
                                    address=instr_id.address,
                                    instruction_text=instr_id.format_asm(),
                                    stage="ID",
                                    event_type="FORWARD",
                                    description=(
                                        f"Forwarded R{fdec.register} = 0x{fdec.value:08X} "
                                        f"from {fdec.source_stage} to ID.{fdec.operand}"
                                    ),
                                    hazard_category="data",
                                )
                            )

                        branch_taken = ALU.evaluate_branch(instr_id.opcode, rs1_val, rs2_val)
                        branch_resolved = True
                        f_stage, r_pc, f_reason = self._resolve_branch(
                            dyn=dyn_id,
                            taken=branch_taken,
                            prediction=self.if_id.prediction,
                            fetched_next_pc=fetched_next_pc,
                            stage="ID",
                            cycle=c,
                            control_signals=control_signals,
                            hazards_this_cycle=hazards_this_cycle,
                        )
                        if f_stage is not None:
                            flush_from_stage = f_stage
                            redirect_pc = r_pc
                            flush_reason = f_reason

                    # Conditional branch predicted Taken in IF, missed in BTB, resolving in EX/MEM:
                    # Target address becomes known upon decode in ID -> redirect PC early in ID.
                    elif (
                        instr_id.is_branch
                        and not self.predictor.is_stall_strategy
                        and dyn_id.predicted_taken is True
                        and dyn_id.btb_hit is False
                        and instr_id.target_address is not None
                    ):
                        id_btb_miss_redirect = True
                        flush_from_stage = "ID"
                        redirect_pc = instr_id.target_address
                        fetched_next_pc = instr_id.target_address
                        flush_reason = "BTB miss: predicted-Taken target decoded in ID"
                        control_signals["pc_redirect"] = True
                        control_signals["flush"] = True
                        self.counters.branch_recovery_cycles += 1
                        hazards_this_cycle.append(
                            {
                                "category": "control",
                                "stage": "ID",
                                "description": flush_reason,
                            }
                        )
                        self._add_trace(
                            TraceEvent(
                                cycle=c,
                                dynamic_id=dyn_id.dynamic_id,
                                address=instr_id.address,
                                instruction_text=instr_id.format_asm(),
                                stage="ID",
                                event_type="BTB_MISS_REDIRECT",
                                description=(
                                    f"Predicted Taken but missed BTB in IF; "
                                    f"redirecting PC to 0x{instr_id.target_address:08X} in ID"
                                ),
                                predicted_outcome="Taken",
                                actual_target=f"0x{instr_id.target_address:08X}",
                                hazard_category="control",
                                recovery_action="Redirect PC in ID (1-cycle BTB miss penalty)",
                            )
                        )

                    next_id_ex = IDEXRegister(
                        valid=True,
                        dyn=dyn_id,
                        rs1_val=rs1_val,
                        rs2_val=rs2_val,
                        imm=instr_id.imm if instr_id.imm is not None else 0,
                        prediction=self.if_id.prediction,
                        fetched_next_pc=fetched_next_pc,
                        branch_resolved=branch_resolved,
                        branch_taken=branch_taken,
                    )
        else:
            stage_view["ID"] = {"state": "bubble" if self.if_id.bubble_reason else "idle", "reason": self.if_id.bubble_reason}

        # =====================================================================
        # STAGE 1: IF (Instruction Fetch, Prediction & BTB Lookup)
        # =====================================================================
        next_if_id = IFIDRegister()
        next_pc = self.pc

        # Check whether stall_until_resolution must freeze IF
        control_stall_for_strategy = False
        if self.predictor.is_stall_strategy and flush_from_stage is None:
            # If an unresolved conditional branch is currently in ID (not resolved in ID),
            # EX (not resolved in EX), or MEM (not resolved in MEM), stall IF.
            if (
                (self.if_id.valid and self.if_id.dyn and self.if_id.dyn.instruction.is_branch and not (next_id_ex.valid and next_id_ex.branch_resolved))
                or (self.id_ex.valid and self.id_ex.dyn and self.id_ex.dyn.instruction.is_branch and not (next_ex_mem.valid and next_ex_mem.branch_resolved))
                or (self.ex_mem.valid and self.ex_mem.dyn and self.ex_mem.dyn.instruction.is_branch and not self.ex_mem.branch_resolved)
            ):
                control_stall_for_strategy = True

        structural_stall = HazardDetectionUnit.detect_structural_hazard(self.ex_mem, self.config)

        if flush_from_stage is not None:
            # Priority 1: Control hazard recovery redirect
            assert redirect_pc is not None
            next_pc = redirect_pc
            self.fetch_halted = False
            next_if_id = IFIDRegister(valid=False, bubble_reason="branch_flush")
            stage_view["IF"] = {"state": "flushed", "reason": flush_reason}
            if not id_btb_miss_redirect:
                # Account for the IF slot squashed by this flush
                self.counters.control_stall_cycles += 1
        elif data_stall:
            # Priority 2: Data hazard stalls ID -> freeze IF/ID and PC
            next_if_id = self.if_id
            next_pc = self.pc
            stage_view["IF"] = {"state": "stalled", "reason": "Frozen by ID data hazard"}
        elif control_stall_for_strategy:
            # Non-speculative stall-until-resolution strategy
            control_signals["control_stall"] = True
            self.counters.control_stall_cycles += 1
            next_if_id = IFIDRegister(valid=False, bubble_reason="control_stall")
            next_pc = self.pc
            stage_view["IF"] = {"state": "stalled", "reason": "Waiting for branch resolution"}
            hazards_this_cycle.append(
                {
                    "category": "control",
                    "stage": "IF",
                    "description": "Fetch stalled until branch resolution",
                }
            )
            self._add_trace(
                TraceEvent(
                    cycle=c,
                    dynamic_id=None,
                    address=self.pc,
                    instruction_text="—",
                    stage="IF",
                    event_type="CONTROL_STALL",
                    description="Fetch suspended until unresolved conditional branch resolves",
                    hazard_category="control",
                    recovery_action="Insert bubble into IF/ID",
                )
            )
        elif structural_stall:
            # Priority 3: Unified single-port memory structural hazard
            control_signals["structural_stall"] = True
            self.counters.structural_stall_cycles += 1
            next_if_id = IFIDRegister(valid=False, bubble_reason="structural_hazard")
            next_pc = self.pc
            stage_view["IF"] = {"state": "stalled", "reason": "Unified memory port conflict with MEM"}
            hazards_this_cycle.append(
                {
                    "category": "structural",
                    "stage": "IF",
                    "description": "Unified single-port memory busy with MEM stage LOAD/STORE",
                }
            )
            self._add_trace(
                TraceEvent(
                    cycle=c,
                    dynamic_id=None,
                    address=self.pc,
                    instruction_text="—",
                    stage="IF",
                    event_type="STRUCTURAL_STALL",
                    description="Unified memory port conflict between IF and MEM",
                    hazard_category="structural",
                    recovery_action="Stall IF and insert bubble into IF/ID",
                )
            )
        elif self.fetch_halted:
            next_if_id = IFIDRegister(valid=False)
            stage_view["IF"] = {"state": "idle", "reason": "Fetch halted (draining)"}
        else:
            instr_if = self.imem.fetch(self.pc)
            if instr_if is None:
                next_if_id = IFIDRegister(valid=False)
                stage_view["IF"] = {"state": "idle", "reason": "End of instruction memory"}
            else:
                speculative = HazardDetectionUnit.has_unresolved_branch_in_flight(
                    self.if_id, self.id_ex, self.ex_mem
                )
                dyn_if = DynamicInstruction(
                    dynamic_id=self.next_dynamic_id,
                    instruction=instr_if,
                    fetch_cycle=c,
                    speculative=speculative,
                )
                self.next_dynamic_id += 1
                self.dynamic_instructions.append(dyn_if)
                self.counters.fetched_instructions += 1
                self.counters.active_stage_slots += 1
                self._record_timing(dyn_if, c, "IF")

                pred_obj: Optional[PredictionResult] = None
                fetched_npc = self.pc + INSTRUCTION_SIZE

                if instr_if.is_halt:
                    self.fetch_halted = True
                    next_pc = self.pc + INSTRUCTION_SIZE
                elif instr_if.is_jump:
                    if self.btb.ideal_mode and instr_if.target_address is not None:
                        btb_target = instr_if.target_address
                        dyn_if.btb_hit = True
                        self.btb.hits += 1
                    else:
                        btb_target = self.btb.lookup(instr_if.address, c)
                        dyn_if.btb_hit = btb_target is not None
                    dyn_if.btb_target = btb_target
                    if btb_target is not None:
                        fetched_npc = btb_target
                        dyn_if.predicted_target = btb_target
                    else:
                        fetched_npc = self.pc + INSTRUCTION_SIZE
                    dyn_if.predicted_next_pc = fetched_npc
                    next_pc = fetched_npc
                elif instr_if.is_branch:
                    if self.predictor.is_stall_strategy:
                        pred_obj = self.predictor.predict(instr_if.address, instr_if)
                        dyn_if.predicted_taken = False
                        dyn_if.predicted_next_pc = self.pc + INSTRUCTION_SIZE
                        fetched_npc = self.pc + INSTRUCTION_SIZE
                        next_pc = fetched_npc
                    else:
                        pred_obj = self.predictor.predict(instr_if.address, instr_if)
                        dyn_if.predicted_taken = pred_obj.taken
                        dyn_if.predictor_meta = pred_obj.to_dict()

                        if self.btb.ideal_mode and instr_if.target_address is not None:
                            btb_target = instr_if.target_address
                            dyn_if.btb_hit = True
                            self.btb.hits += 1
                        else:
                            btb_target = self.btb.lookup(instr_if.address, c)
                            dyn_if.btb_hit = btb_target is not None
                        dyn_if.btb_target = btb_target

                        if pred_obj.taken:
                            if btb_target is not None:
                                dyn_if.predicted_target = btb_target
                                fetched_npc = btb_target
                            else:
                                # BTB miss: target unknown in IF, fall through until ID
                                dyn_if.predicted_target = None
                                fetched_npc = self.pc + INSTRUCTION_SIZE
                        else:
                            dyn_if.predicted_target = self.pc + INSTRUCTION_SIZE
                            fetched_npc = self.pc + INSTRUCTION_SIZE

                        dyn_if.predicted_next_pc = fetched_npc
                        next_pc = fetched_npc

                        self._add_trace(
                            TraceEvent(
                                cycle=c,
                                dynamic_id=dyn_if.dynamic_id,
                                address=instr_if.address,
                                instruction_text=instr_if.format_asm(),
                                stage="IF",
                                event_type="BRANCH_PREDICT",
                                description=(
                                    f"Predicted {'Taken' if pred_obj.taken else 'Not Taken'} "
                                    f"({pred_obj.state_before}), BTB {'HIT' if dyn_if.btb_hit else 'MISS'}"
                                ),
                                predicted_outcome="Taken" if pred_obj.taken else "Not Taken",
                                predicted_target=f"0x{fetched_npc:08X}",
                            )
                        )
                else:
                    next_pc = self.pc + INSTRUCTION_SIZE

                next_if_id = IFIDRegister(
                    valid=True,
                    dyn=dyn_if,
                    prediction=pred_obj,
                    fetched_next_pc=fetched_npc,
                )
                stage_view["IF"] = {
                    "state": "speculative" if speculative else "active",
                    "instruction": dyn_if.to_summary(),
                }

        # Unique stall cycle accounting (avoid double-counting simultaneous stalls)
        if (
            control_signals["data_stall"]
            or control_signals["control_stall"]
            or control_signals["structural_stall"]
            or control_signals["flush"]
        ):
            self.counters.total_unique_stalled_cycles += 1

        # Commit Phase 2: atomically update PC and pipeline registers
        self.pc = next_pc
        self.if_id = next_if_id
        self.id_ex = next_id_ex
        self.ex_mem = next_ex_mem
        self.mem_wb = next_mem_wb

        # Sync BTB/BHT counters
        self.counters.btb_hits = self.btb.hits
        self.counters.btb_misses = self.btb.misses
        pred_state = self.predictor.inspect_state()
        bht_info = pred_state.get("bht")
        if isinstance(bht_info, dict):
            self.counters.bht_aliasing_events = int(bht_info.get("total_aliasing_events", 0))

        # Check completion conditions (empty pipeline after end-of-program, or limits)
        if not self.halted:
            pipeline_empty = not (
                self.if_id.valid or self.id_ex.valid or self.ex_mem.valid or self.mem_wb.valid
            )
            if pipeline_empty and (self.fetch_halted or self.imem.fetch(self.pc) is None):
                self.halted = True
                self.termination_reason = "completed"
            elif self.cycle >= self.config.max_cycles:
                self.halted = True
                self.termination_reason = "max_cycles_limit"
            elif self.counters.retired_instructions >= self.config.max_retired:
                self.halted = True
                self.termination_reason = "max_retired_limit"

        metrics_now = self.counters.to_metrics_dict(
            predictor_memory_bits=self.predictor.memory_bits(),
            btb_memory_bits=self.btb.memory_bits(),
        )

        snapshot = CycleSnapshot(
            cycle=c,
            pc=self.pc,
            registers=self.regs.snapshot(),
            prev_registers=prev_regs,
            memory_words=self.dmem.snapshot_nonzero_words(),
            prev_memory_words=prev_mem,
            pipeline_stages=stage_view,
            pipeline_registers={
                "IF/ID": self.if_id.to_dict(),
                "ID/EX": self.id_ex.to_dict(),
                "EX/MEM": self.ex_mem.to_dict(),
                "MEM/WB": self.mem_wb.to_dict(),
            },
            alu_info=alu_info,
            control_signals=control_signals,
            forwarding_events=[f.to_dict() for f in forwarding_this_cycle],
            hazards_this_cycle=hazards_this_cycle,
            predictor_state=pred_state,
            btb_state=self.btb.to_dict(),
            halted=self.halted,
            termination_reason=self.termination_reason,
            metrics=metrics_now,
        )
        self.snapshots.append(snapshot)
        return snapshot

    def _squash_instruction(
        self,
        dyn: DynamicInstruction,
        cycle: int,
        stage: str,
        reason: str,
    ) -> None:
        dyn.flushed = True
        self.counters.flushed_instructions += 1
        self.counters.squashed_instructions += 1
        self._record_timing(dyn, cycle, "FLUSH")
        self._add_trace(
            TraceEvent(
                cycle=cycle,
                dynamic_id=dyn.dynamic_id,
                address=dyn.instruction.address,
                instruction_text=dyn.instruction.format_asm(),
                stage=stage,
                event_type="FLUSH",
                description=f"Squashed speculative instruction in {stage}: {reason}",
                hazard_category="control",
                recovery_action="Invalidate pipeline register",
            )
        )

    def _resolve_branch(
        self,
        dyn: DynamicInstruction,
        taken: bool,
        prediction: Optional[PredictionResult],
        fetched_next_pc: Optional[int],
        stage: str,
        cycle: int,
        control_signals: Dict[str, Any],
        hazards_this_cycle: List[Dict[str, Any]],
    ) -> Tuple[Optional[str], Optional[int], str]:
        """Resolve a conditional branch non-speculatively, update predictors/BTB, and detect flushes."""
        instr = dyn.instruction
        assert instr.target_address is not None
        actual_next_pc = instr.target_address if taken else (instr.address + INSTRUCTION_SIZE)

        dyn.actual_taken = taken
        dyn.actual_target = instr.target_address
        dyn.actual_next_pc = actual_next_pc
        dyn.resolved_cycle = cycle

        self.counters.conditional_branches += 1
        if taken:
            self.counters.taken_branches += 1
            control_signals["branch_taken"] = True
        else:
            self.counters.not_taken_branches += 1

        # Update BTB when taken (or always track target for known branch)
        if taken:
            self.btb.update(instr.address, instr.target_address, cycle)
            self.btb.record_target_check(dyn.predicted_target, instr.target_address)

        # Stall strategy does not speculate or flush; simply redirect PC if taken
        if self.predictor.is_stall_strategy:
            if taken:
                control_signals["pc_redirect"] = True
                return stage, actual_next_pc, f"Stall-strategy branch resolved Taken in {stage}"
            return None, None, ""

        # Evaluate direction prediction accuracy (based on original IF prediction)
        assert prediction is not None
        dir_ok = prediction.taken == taken
        dyn.direction_correct = dir_ok
        if dir_ok:
            self.counters.correct_direction_predictions += 1
        else:
            self.counters.incorrect_direction_predictions += 1

        # Evaluate next-PC prediction accuracy (based on original IF predicted_next_pc)
        npc_ok = dyn.predicted_next_pc == actual_next_pc
        dyn.next_pc_correct = npc_ok
        if npc_ok:
            self.counters.correct_next_pc_predictions += 1
        else:
            self.counters.incorrect_next_pc_predictions += 1

        # Non-speculative predictor update (never called for flushed wrong-path branches)
        upd = self.predictor.update(instr.address, taken, prediction, instr)

        # Check whether the currently fetched path matches actual_next_pc
        if fetched_next_pc != actual_next_pc:
            control_signals["pc_redirect"] = True
            control_signals["flush"] = True
            penalty = {"ID": 1, "EX": 2, "MEM": 3}[stage]
            self.counters.branch_recovery_events += 1
            self.counters.branch_recovery_cycles += penalty

            reason = (
                f"Branch misprediction in {stage}: predicted "
                f"{'Taken' if prediction.taken else 'Not Taken'}, "
                f"actual {'Taken' if taken else 'Not Taken'}"
            )
            hazards_this_cycle.append(
                {
                    "category": "control",
                    "stage": stage,
                    "description": reason,
                }
            )
            self._add_trace(
                TraceEvent(
                    cycle=cycle,
                    dynamic_id=dyn.dynamic_id,
                    address=instr.address,
                    instruction_text=instr.format_asm(),
                    stage=stage,
                    event_type="BRANCH_MISPREDICT",
                    description=f"{reason} (state {upd.state_before} -> {upd.state_after})",
                    predicted_outcome="Taken" if prediction.taken else "Not Taken",
                    actual_outcome="Taken" if taken else "Not Taken",
                    predicted_target=f"0x{dyn.predicted_next_pc:08X}" if dyn.predicted_next_pc is not None else None,
                    actual_target=f"0x{actual_next_pc:08X}",
                    hazard_category="control",
                    recovery_action=f"Flush younger stages and redirect PC to 0x{actual_next_pc:08X}",
                )
            )
            return stage, actual_next_pc, reason

        self._add_trace(
            TraceEvent(
                cycle=cycle,
                dynamic_id=dyn.dynamic_id,
                address=instr.address,
                instruction_text=instr.format_asm(),
                stage=stage,
                event_type="BRANCH_RESOLVED",
                description=(
                    f"Branch resolved correctly in {stage} "
                    f"({'Taken' if taken else 'Not Taken'}, state {upd.state_before} -> {upd.state_after})"
                ),
                predicted_outcome="Taken" if prediction.taken else "Not Taken",
                actual_outcome="Taken" if taken else "Not Taken",
                predicted_target=f"0x{dyn.predicted_next_pc:08X}" if dyn.predicted_next_pc is not None else None,
                actual_target=f"0x{actual_next_pc:08X}",
            )
        )
        return None, None, ""
