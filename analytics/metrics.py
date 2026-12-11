"""Genuine cycle-accurate performance counters and derived metric calculations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class PerformanceCounters:
    total_cycles: int = 0
    fetched_instructions: int = 0
    decoded_instructions: int = 0
    executed_instructions: int = 0
    retired_instructions: int = 0
    squashed_instructions: int = 0
    flushed_instructions: int = 0

    conditional_branches: int = 0
    unconditional_branches: int = 0
    taken_branches: int = 0
    not_taken_branches: int = 0

    correct_direction_predictions: int = 0
    incorrect_direction_predictions: int = 0
    correct_next_pc_predictions: int = 0
    incorrect_next_pc_predictions: int = 0

    control_stall_cycles: int = 0
    data_stall_cycles: int = 0
    structural_stall_cycles: int = 0
    total_unique_stalled_cycles: int = 0
    branch_recovery_cycles: int = 0
    branch_recovery_events: int = 0

    forwarding_events: int = 0
    active_stage_slots: int = 0  # Sum of valid non-bubble stages across all cycles

    btb_hits: int = 0
    btb_misses: int = 0
    bht_aliasing_events: int = 0

    def to_metrics_dict(
        self,
        baseline_cycles: Optional[int] = None,
        predictor_memory_bits: int = 0,
        btb_memory_bits: int = 0,
        python_runtime_ms: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Compute all derived metrics with strict zero-denominator N/A handling."""
        dir_total = self.correct_direction_predictions + self.incorrect_direction_predictions
        npc_total = self.correct_next_pc_predictions + self.incorrect_next_pc_predictions
        btb_total = self.btb_hits + self.btb_misses

        direction_acc = (
            round(self.correct_direction_predictions / dir_total * 100.0, 2)
            if dir_total > 0
            else None
        )
        mispred_rate = (
            round(self.incorrect_direction_predictions / dir_total * 100.0, 2)
            if dir_total > 0
            else None
        )
        next_pc_acc = (
            round(self.correct_next_pc_predictions / npc_total * 100.0, 2)
            if npc_total > 0
            else None
        )
        btb_hit_rate = (
            round(self.btb_hits / btb_total * 100.0, 2)
            if btb_total > 0
            else None
        )

        cpi = (
            round(self.total_cycles / self.retired_instructions, 4)
            if self.retired_instructions > 0
            else None
        )
        ipc = (
            round(self.retired_instructions / self.total_cycles, 4)
            if self.total_cycles > 0
            else None
        )
        utilization = (
            round(self.active_stage_slots / (5.0 * self.total_cycles) * 100.0, 2)
            if self.total_cycles > 0
            else None
        )
        avg_recovery = (
            round(self.branch_recovery_cycles / self.branch_recovery_events, 2)
            if self.branch_recovery_events > 0
            else None
        )

        speedup = (
            round(baseline_cycles / self.total_cycles, 4)
            if baseline_cycles is not None and baseline_cycles > 0 and self.total_cycles > 0
            else None
        )
        cycle_reduction_pct = (
            round((baseline_cycles - self.total_cycles) / baseline_cycles * 100.0, 2)
            if baseline_cycles is not None and baseline_cycles > 0
            else None
        )

        return {
            "total_cycles": self.total_cycles,
            "fetched_instructions": self.fetched_instructions,
            "decoded_instructions": self.decoded_instructions,
            "executed_instructions": self.executed_instructions,
            "retired_instructions": self.retired_instructions,
            "squashed_instructions": self.squashed_instructions,
            "flushed_instructions": self.flushed_instructions,
            "conditional_branches": self.conditional_branches,
            "unconditional_branches": self.unconditional_branches,
            "taken_branches": self.taken_branches,
            "not_taken_branches": self.not_taken_branches,
            "correct_direction_predictions": self.correct_direction_predictions,
            "incorrect_direction_predictions": self.incorrect_direction_predictions,
            "correct_next_pc_predictions": self.correct_next_pc_predictions,
            "incorrect_next_pc_predictions": self.incorrect_next_pc_predictions,
            "direction_accuracy_pct": direction_acc,
            "next_pc_accuracy_pct": next_pc_acc,
            "misprediction_rate_pct": mispred_rate,
            "control_stall_cycles": self.control_stall_cycles,
            "data_stall_cycles": self.data_stall_cycles,
            "structural_stall_cycles": self.structural_stall_cycles,
            "total_unique_stalled_cycles": self.total_unique_stalled_cycles,
            "branch_recovery_cycles": self.branch_recovery_cycles,
            "avg_branch_recovery_penalty": avg_recovery,
            "forwarding_events": self.forwarding_events,
            "btb_hits": self.btb_hits,
            "btb_misses": self.btb_misses,
            "btb_hit_rate_pct": btb_hit_rate,
            "bht_aliasing_events": self.bht_aliasing_events,
            "cpi": cpi,
            "ipc": ipc,
            "pipeline_utilization_pct": utilization,
            "speedup": speedup,
            "cycle_reduction_pct": cycle_reduction_pct,
            "predictor_memory_bits": predictor_memory_bits,
            "btb_memory_bits": btb_memory_bits,
            "total_predictor_bits": predictor_memory_bits + btb_memory_bits,
            "python_runtime_ms": round(python_runtime_ms, 3) if python_runtime_ms is not None else None,
        }
