"""Two-bit saturating counter dynamic branch predictor backed by a finite BHT."""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.instruction import Instruction
from predictors.base import BasePredictor, PredictionResult, UpdateResult
from predictors.bht import BranchHistoryTable


class TwoBitPredictor(BasePredictor):
    strategy_id = "two_bit"
    display_name = "Two-Bit Saturating Counter Predictor"
    is_dynamic = True

    def __init__(self, bht_size: int = 16, initial_state: int = 1) -> None:
        self.bht = BranchHistoryTable(size=bht_size, bits=2, initial_state=initial_state)

    def predict(self, pc: int, instruction: Optional[Instruction] = None) -> PredictionResult:
        idx = self.bht.index_for_pc(pc)
        entry = self.bht.peek(idx)
        return PredictionResult(
            taken=entry.predicts_taken,
            index=idx,
            state_before=entry.state_label,
            counter_before=entry.counter,
            counter_bits=2,
        )

    def update(
        self,
        pc: int,
        actual_taken: bool,
        prediction: PredictionResult,
        instruction: Optional[Instruction] = None,
    ) -> UpdateResult:
        idx = prediction.index if prediction.index is not None else self.bht.index_for_pc(pc)
        before, after, aliased = self.bht.update_entry(idx, pc, actual_taken, prediction.taken)
        return UpdateResult(
            index=idx,
            state_before=before,
            state_after=after,
            correct=(prediction.taken == actual_taken),
            aliased=aliased,
        )

    def inspect_state(self) -> Dict[str, Any]:
        return {
            "strategy": self.strategy_id,
            "display_name": self.display_name,
            "type": "dynamic",
            "memory_bits": self.memory_bits(),
            "bht": self.bht.to_dict(),
        }

    def memory_bits(self) -> int:
        return self.bht.memory_bits()

    def reset(self) -> None:
        self.bht.reset()
