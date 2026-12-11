"""High-level CPU Simulator controller with breakpoints, step-back snapshots, and oracle checks."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Set

from core.memory import DataMemory
from core.parser import AssemblyParser, ParseResult
from core.pipeline import PipelineEngine
from core.reference_interpreter import ReferenceInterpreter, ReferenceResult
from core.state import CPUConfig, CycleSnapshot


class CPUSimulator:
    """Manages loading, stepping, running, breakpoints, snapshots, and verification."""

    def __init__(self) -> None:
        self.parser = AssemblyParser()
        self.reference = ReferenceInterpreter()
        self.source: str = ""
        self.parse_result: Optional[ParseResult] = None
        self.config: CPUConfig = CPUConfig()
        self.engine: Optional[PipelineEngine] = None
        self.breakpoints: Set[int] = set()  # Source line numbers
        self.view_cycle: int = 0
        self.last_runtime_ms: float = 0.0

    def load(
        self,
        source: str,
        config: Optional[CPUConfig] = None,
        breakpoints: Optional[List[int]] = None,
    ) -> ParseResult:
        cfg = config if config is not None else self.config
        cfg.validate()
        parsed = self.parser.parse(source, memory_size=cfg.memory_size)
        self.source = source
        self.parse_result = parsed
        self.config = cfg
        if breakpoints is not None:
            self.breakpoints = {int(b) for b in breakpoints}

        if parsed.ok:
            self.engine = PipelineEngine(parsed.instructions, cfg)
            self.view_cycle = 0
            self.last_runtime_ms = 0.0
        else:
            self.engine = None
            self.view_cycle = 0
        return parsed

    def reset(self) -> None:
        if self.parse_result is None or not self.parse_result.ok:
            return
        self.engine = PipelineEngine(self.parse_result.instructions, self.config)
        self.view_cycle = 0
        self.last_runtime_ms = 0.0

    def set_breakpoints(self, lines: List[int]) -> None:
        self.breakpoints = {int(x) for x in lines if int(x) > 0}

    def step_forward(self) -> Dict[str, Any]:
        if self.engine is None:
            raise RuntimeError("No valid program loaded.")
        # If inspecting an earlier cycle, move forward through recorded snapshots first
        if self.view_cycle < len(self.engine.snapshots):
            self.view_cycle += 1
            return self.get_state(cycle=self.view_cycle)
        t0 = time.perf_counter()
        self.engine.step_cycle()
        self.last_runtime_ms += (time.perf_counter() - t0) * 1000.0
        self.view_cycle = self.engine.cycle
        return self.get_state(cycle=self.view_cycle)

    def step_backward(self) -> Dict[str, Any]:
        if self.engine is None:
            raise RuntimeError("No valid program loaded.")
        if self.view_cycle > 0:
            self.view_cycle -= 1
        return self.get_state(cycle=self.view_cycle)

    def jump_to_cycle(self, cycle: int) -> Dict[str, Any]:
        if self.engine is None:
            raise RuntimeError("No valid program loaded.")
        max_c = len(self.engine.snapshots)
        clamped = max(0, min(int(cycle), max_c))
        self.view_cycle = clamped
        return self.get_state(cycle=clamped)

    def run(self, stop_at_breakpoint: bool = True) -> Dict[str, Any]:
        if self.engine is None:
            raise RuntimeError("No valid program loaded.")
        t0 = time.perf_counter()
        hit_breakpoint: Optional[int] = None
        while not self.engine.halted:
            snap = self.engine.step_cycle()
            if stop_at_breakpoint and self.breakpoints:
                if_stage = snap.pipeline_stages.get("IF") or {}
                instr_info = if_stage.get("instruction")
                if instr_info and instr_info.get("source_line") in self.breakpoints:
                    hit_breakpoint = int(instr_info["source_line"])
                    break
        self.last_runtime_ms += (time.perf_counter() - t0) * 1000.0
        self.view_cycle = self.engine.cycle
        state = self.get_state(cycle=self.view_cycle)
        state["hit_breakpoint"] = hit_breakpoint
        return state

    def verify_against_reference(self) -> Dict[str, Any]:
        """Compare final architectural state against the sequential reference interpreter."""
        if self.engine is None or self.parse_result is None or not self.parse_result.ok:
            raise RuntimeError("No valid program loaded.")
        if not self.engine.halted:
            self.run(stop_at_breakpoint=False)

        ref: ReferenceResult = self.reference.run(
            instructions=self.parse_result.instructions,
            initial_registers=self.config.initial_registers,
            initial_memory=self.config.initial_memory,
            memory_size=self.config.memory_size,
            max_instructions=max(self.config.max_retired * 2, 10_000),
        )
        pipe_regs = self.engine.regs.snapshot()
        pipe_mem = self.engine.dmem.snapshot_nonzero_words()

        reg_mismatches = []
        for idx in range(32):
            if pipe_regs[idx] != ref.registers[idx]:
                reg_mismatches.append(
                    {
                        "register": f"R{idx}",
                        "pipeline": pipe_regs[idx],
                        "reference": ref.registers[idx],
                    }
                )

        mem_mismatches = []
        all_addrs = sorted(set(pipe_mem.keys()) | set(ref.memory_words.keys()))
        for addr in all_addrs:
            if pipe_mem.get(addr, 0) != ref.memory_words.get(addr, 0):
                mem_mismatches.append(
                    {
                        "address": f"0x{addr:08X}",
                        "pipeline": pipe_mem.get(addr, 0),
                        "reference": ref.memory_words.get(addr, 0),
                    }
                )

        equivalent = (len(reg_mismatches) == 0 and len(mem_mismatches) == 0)
        return {
            "equivalent": equivalent,
            "pipeline_termination": self.engine.termination_reason,
            "reference_termination": ref.termination_reason,
            "reference_executed_instructions": ref.executed_instructions,
            "register_mismatches": reg_mismatches,
            "memory_mismatches": mem_mismatches,
        }

    def get_state(self, cycle: Optional[int] = None) -> Dict[str, Any]:
        if self.engine is None or self.parse_result is None:
            return {"loaded": False}

        target_c = self.view_cycle if cycle is None else max(0, min(cycle, len(self.engine.snapshots)))

        if target_c == 0 or not self.engine.snapshots:
            init_dmem = DataMemory(self.config.memory_size, self.config.initial_memory)
            init_regs = self.engine.regs.__class__(self.config.initial_registers)
            return {
                "loaded": True,
                "cycle": 0,
                "max_recorded_cycle": len(self.engine.snapshots),
                "is_historical": len(self.engine.snapshots) > 0,
                "pc": 0,
                "pc_hex": "0x00000000",
                "halted": False,
                "termination_reason": None,
                "runtime_error": None,
                "config": self.config.to_dict(),
                "breakpoints": sorted(self.breakpoints),
                "instructions": [i.to_dict() for i in self.parse_result.instructions],
                "registers": init_regs.to_detailed_list(),
                "memory": init_dmem.to_word_view(),
                "pipeline_stages": {s: {"state": "idle"} for s in ("IF", "ID", "EX", "MEM", "WB")},
                "pipeline_registers": {
                    "IF/ID": {"valid": False},
                    "ID/EX": {"valid": False},
                    "EX/MEM": {"valid": False},
                    "MEM/WB": {"valid": False},
                },
                "alu_info": {"active": False},
                "control_signals": {},
                "forwarding_events": [],
                "hazards_this_cycle": [],
                "predictor_state": self.engine.predictor.inspect_state(),
                "btb_state": self.engine.btb.to_dict(),
                "metrics": self.engine.counters.to_metrics_dict(
                    predictor_memory_bits=self.engine.predictor.memory_bits(),
                    btb_memory_bits=self.engine.btb.memory_bits(),
                    python_runtime_ms=self.last_runtime_ms,
                ),
                "timing": self._build_timing_payload(up_to_cycle=0),
                "trace": [],
            }

        snap: CycleSnapshot = self.engine.snapshots[target_c - 1]
        reg_file_view = self.engine.regs.__class__()
        reg_file_view.restore(snap.registers)

        mem_view_obj = DataMemory(self.config.memory_size, snap.memory_words)

        metrics = dict(snap.metrics)
        metrics["python_runtime_ms"] = round(self.last_runtime_ms, 3)

        trace_slice = [e.to_dict() for e in self.engine.trace if e.cycle <= target_c]

        return {
            "loaded": True,
            "cycle": snap.cycle,
            "max_recorded_cycle": len(self.engine.snapshots),
            "is_historical": target_c < len(self.engine.snapshots),
            "pc": snap.pc,
            "pc_hex": f"0x{snap.pc:08X}",
            "halted": snap.halted,
            "termination_reason": snap.termination_reason,
            "runtime_error": self.engine.runtime_error,
            "config": self.config.to_dict(),
            "breakpoints": sorted(self.breakpoints),
            "instructions": [i.to_dict() for i in self.parse_result.instructions],
            "registers": reg_file_view.to_detailed_list(prev_values=snap.prev_registers),
            "memory": mem_view_obj.to_word_view(prev_words=snap.prev_memory_words),
            "pipeline_stages": snap.pipeline_stages,
            "pipeline_registers": snap.pipeline_registers,
            "alu_info": snap.alu_info,
            "control_signals": snap.control_signals,
            "forwarding_events": snap.forwarding_events,
            "hazards_this_cycle": snap.hazards_this_cycle,
            "predictor_state": snap.predictor_state,
            "btb_state": snap.btb_state,
            "metrics": metrics,
            "timing": self._build_timing_payload(up_to_cycle=target_c),
            "trace": trace_slice,
        }

    def _build_timing_payload(self, up_to_cycle: int) -> Dict[str, Any]:
        if self.engine is None:
            return {"max_cycle": 0, "rows": []}
        rows = []
        for dyn in self.engine.dynamic_instructions:
            if dyn.fetch_cycle > up_to_cycle:
                continue
            cells = [
                cell
                for cell in self.engine.timing_cells.get(dyn.dynamic_id, [])
                if cell["cycle"] <= up_to_cycle
            ]
            rows.append(
                {
                    "dynamic_id": dyn.dynamic_id,
                    "address_hex": f"0x{dyn.instruction.address:08X}",
                    "source_line": dyn.instruction.source_line,
                    "asm": dyn.instruction.format_asm(),
                    "opcode": dyn.instruction.opcode,
                    "speculative": dyn.speculative,
                    "flushed": dyn.flushed,
                    "retired": dyn.retired,
                    "cells": cells,
                }
            )
        return {"max_cycle": up_to_cycle, "rows": rows}
