"""Pipeline register structures, CPU configuration, trace events, and cycle snapshots."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.instruction import DynamicInstruction
from predictors.base import PredictionResult


@dataclass
class CPUConfig:
    """Complete architectural configuration for a BranchLab simulation run."""

    branch_strategy: str = "two_bit"
    branch_resolution_stage: str = "EX"  # "ID", "EX", or "MEM"
    forwarding_enabled: bool = True
    memory_architecture: str = "harvard"  # "harvard" or "unified"
    memory_size: int = 4096

    # Predictor parameters
    bht_size: int = 16
    bht_initial_state: Optional[int] = None
    btb_size: int = 8
    btb_replacement: str = "lru"  # "lru" or "fifo"
    ideal_btb: bool = False
    ghr_width: int = 4
    lht_size: int = 16
    local_history_width: int = 4

    # Execution safeguards & initial state
    max_cycles: int = 5000
    max_retired: int = 2000
    initial_registers: Dict[int, int] = field(default_factory=dict)
    initial_memory: Dict[int, int] = field(default_factory=dict)

    def validate(self) -> None:
        if self.branch_resolution_stage not in ("ID", "EX", "MEM"):
            raise ValueError("branch_resolution_stage must be 'ID', 'EX', or 'MEM'.")
        if self.memory_architecture not in ("harvard", "unified"):
            raise ValueError("memory_architecture must be 'harvard' or 'unified'.")
        if self.btb_replacement not in ("lru", "fifo"):
            raise ValueError("btb_replacement must be 'lru' or 'fifo'.")
        if self.memory_size <= 0 or self.memory_size % 4 != 0:
            raise ValueError("memory_size must be a positive multiple of 4.")
        if self.max_cycles < 1 or self.max_retired < 1:
            raise ValueError("max_cycles and max_retired must be >= 1.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "branch_strategy": self.branch_strategy,
            "branch_resolution_stage": self.branch_resolution_stage,
            "forwarding_enabled": self.forwarding_enabled,
            "memory_architecture": self.memory_architecture,
            "memory_size": self.memory_size,
            "bht_size": self.bht_size,
            "bht_initial_state": self.bht_initial_state,
            "btb_size": self.btb_size,
            "btb_replacement": self.btb_replacement,
            "ideal_btb": self.ideal_btb,
            "ghr_width": self.ghr_width,
            "lht_size": self.lht_size,
            "local_history_width": self.local_history_width,
            "max_cycles": self.max_cycles,
            "max_retired": self.max_retired,
            "initial_registers": {str(k): v for k, v in self.initial_registers.items()},
            "initial_memory": {str(k): v for k, v in self.initial_memory.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CPUConfig":
        init_regs = {int(k): int(v) for k, v in (data.get("initial_registers") or {}).items()}
        init_mem = {int(k): int(v) for k, v in (data.get("initial_memory") or {}).items()}
        cfg = cls(
            branch_strategy=str(data.get("branch_strategy", "two_bit")),
            branch_resolution_stage=str(data.get("branch_resolution_stage", "EX")).upper(),
            forwarding_enabled=bool(data.get("forwarding_enabled", True)),
            memory_architecture=str(data.get("memory_architecture", "harvard")).lower(),
            memory_size=int(data.get("memory_size", 4096)),
            bht_size=int(data.get("bht_size", 16)),
            bht_initial_state=(
                int(data["bht_initial_state"])
                if data.get("bht_initial_state") is not None and data.get("bht_initial_state") != ""
                else None
            ),
            btb_size=int(data.get("btb_size", 8)),
            btb_replacement=str(data.get("btb_replacement", "lru")).lower(),
            ideal_btb=bool(data.get("ideal_btb", False)),
            ghr_width=int(data.get("ghr_width", 4)),
            lht_size=int(data.get("lht_size", 16)),
            local_history_width=int(data.get("local_history_width", 4)),
            max_cycles=int(data.get("max_cycles", 5000)),
            max_retired=int(data.get("max_retired", 2000)),
            initial_registers=init_regs,
            initial_memory=init_mem,
        )
        cfg.validate()
        return cfg


@dataclass
class IFIDRegister:
    valid: bool = False
    dyn: Optional[DynamicInstruction] = None
    bubble_reason: Optional[str] = None
    prediction: Optional[PredictionResult] = None
    fetched_next_pc: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "bubble_reason": self.bubble_reason,
            "instruction": self.dyn.to_summary() if self.valid and self.dyn else None,
            "fetched_next_pc": f"0x{self.fetched_next_pc:08X}" if self.fetched_next_pc is not None else None,
        }


@dataclass
class IDEXRegister:
    valid: bool = False
    dyn: Optional[DynamicInstruction] = None
    bubble_reason: Optional[str] = None
    rs1_val: int = 0
    rs2_val: int = 0
    imm: int = 0
    prediction: Optional[PredictionResult] = None
    fetched_next_pc: Optional[int] = None
    branch_resolved: bool = False
    branch_taken: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "bubble_reason": self.bubble_reason,
            "instruction": self.dyn.to_summary() if self.valid and self.dyn else None,
            "rs1_val": self.rs1_val,
            "rs1_hex": f"0x{self.rs1_val:08X}",
            "rs2_val": self.rs2_val,
            "rs2_hex": f"0x{self.rs2_val:08X}",
            "imm": self.imm,
            "branch_resolved": self.branch_resolved,
        }


@dataclass
class EXMEMRegister:
    valid: bool = False
    dyn: Optional[DynamicInstruction] = None
    bubble_reason: Optional[str] = None
    alu_result: int = 0
    alu_zero: bool = False
    alu_overflow: bool = False
    store_val: int = 0
    prediction: Optional[PredictionResult] = None
    fetched_next_pc: Optional[int] = None
    branch_resolved: bool = False
    branch_taken: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "bubble_reason": self.bubble_reason,
            "instruction": self.dyn.to_summary() if self.valid and self.dyn else None,
            "alu_result": self.alu_result,
            "alu_hex": f"0x{self.alu_result:08X}",
            "alu_zero": self.alu_zero,
            "alu_overflow": self.alu_overflow,
            "store_val": self.store_val,
            "branch_resolved": self.branch_resolved,
            "branch_taken": self.branch_taken,
        }


@dataclass
class MEMWBRegister:
    valid: bool = False
    dyn: Optional[DynamicInstruction] = None
    bubble_reason: Optional[str] = None
    alu_result: int = 0
    mem_data: Optional[int] = None
    write_val: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "bubble_reason": self.bubble_reason,
            "instruction": self.dyn.to_summary() if self.valid and self.dyn else None,
            "alu_result": self.alu_result,
            "mem_data": self.mem_data,
            "write_val": self.write_val,
            "write_hex": f"0x{self.write_val:08X}",
        }


@dataclass
class TraceEvent:
    cycle: int
    dynamic_id: Optional[int]
    address: Optional[int]
    instruction_text: str
    stage: str
    event_type: str
    description: str
    predicted_outcome: Optional[str] = None
    actual_outcome: Optional[str] = None
    predicted_target: Optional[str] = None
    actual_target: Optional[str] = None
    register_change: Optional[str] = None
    memory_change: Optional[str] = None
    hazard_category: Optional[str] = None
    recovery_action: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cycle": self.cycle,
            "dynamic_id": self.dynamic_id,
            "address": self.address,
            "address_hex": f"0x{self.address:08X}" if self.address is not None else "—",
            "instruction_text": self.instruction_text,
            "stage": self.stage,
            "event_type": self.event_type,
            "description": self.description,
            "predicted_outcome": self.predicted_outcome,
            "actual_outcome": self.actual_outcome,
            "predicted_target": self.predicted_target,
            "actual_target": self.actual_target,
            "register_change": self.register_change,
            "memory_change": self.memory_change,
            "hazard_category": self.hazard_category,
            "recovery_action": self.recovery_action,
        }


@dataclass
class CycleSnapshot:
    """Immutable recorded snapshot of CPU state after a completed clock cycle.

    Enables genuine step-backward inspection and jumping to any recorded cycle.
    """

    cycle: int
    pc: int
    registers: List[int]
    prev_registers: List[int]
    memory_words: Dict[int, int]
    prev_memory_words: Dict[int, int]
    pipeline_stages: Dict[str, Any]
    pipeline_registers: Dict[str, Any]
    alu_info: Dict[str, Any]
    control_signals: Dict[str, Any]
    forwarding_events: List[Dict[str, Any]]
    hazards_this_cycle: List[Dict[str, Any]]
    predictor_state: Dict[str, Any]
    btb_state: Dict[str, Any]
    halted: bool
    termination_reason: Optional[str]
    metrics: Dict[str, Any]
