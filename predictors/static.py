"""Static branch handling strategies: Stall, Sequential Flush, Always Taken, Always Not Taken, BTFNT."""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.instruction import Instruction
from predictors.base import BasePredictor, PredictionResult, UpdateResult


class _StaticBase(BasePredictor):
    is_dynamic = False

    def __init__(self) -> None:
        self.predictions = 0
        self.correct = 0

    def reset(self) -> None:
        self.predictions = 0
        self.correct = 0

    def memory_bits(self) -> int:
        return 0

    def update(
        self,
        pc: int,
        actual_taken: bool,
        prediction: PredictionResult,
        instruction: Optional[Instruction] = None,
    ) -> UpdateResult:
        self.predictions += 1
        ok = prediction.taken == actual_taken
        if ok:
            self.correct += 1
        return UpdateResult(
            index=None,
            state_before=prediction.state_before,
            state_after=prediction.state_before,
            correct=ok,
        )

    def inspect_state(self) -> Dict[str, Any]:
        return {
            "strategy": self.strategy_id,
            "display_name": self.display_name,
            "type": "static",
            "predictions": self.predictions,
            "correct": self.correct,
            "memory_bits": 0,
        }


class StallUntilResolutionPredictor(_StaticBase):
    strategy_id = "stall_until_resolution"
    display_name = "Stall Until Branch Resolution"
    is_stall_strategy = True

    def predict(self, pc: int, instruction: Optional[Instruction] = None) -> PredictionResult:
        return PredictionResult(taken=False, state_before="STALL (no speculation)")


class SequentialFlushPredictor(_StaticBase):
    """Fetches sequentially (PC+4) and flushes if branch is taken.

    Logically equivalent to Always Not Taken under identical pipeline assumptions.
    """

    strategy_id = "sequential_flush"
    display_name = "Sequential Fetch with Flush Recovery"

    def predict(self, pc: int, instruction: Optional[Instruction] = None) -> PredictionResult:
        return PredictionResult(taken=False, state_before="Static NT (Sequential PC+4)")


class AlwaysTakenPredictor(_StaticBase):
    strategy_id = "always_taken"
    display_name = "Always Taken"

    def predict(self, pc: int, instruction: Optional[Instruction] = None) -> PredictionResult:
        return PredictionResult(taken=True, state_before="Static T")


class AlwaysNotTakenPredictor(_StaticBase):
    strategy_id = "always_not_taken"
    display_name = "Always Not Taken"

    def predict(self, pc: int, instruction: Optional[Instruction] = None) -> PredictionResult:
        return PredictionResult(taken=False, state_before="Static NT")


class BTFNTPredictor(_StaticBase):
    """Backward Taken, Forward Not Taken static predictor."""

    strategy_id = "btfnt"
    display_name = "Backward Taken, Forward Not Taken (BTFNT)"

    def predict(self, pc: int, instruction: Optional[Instruction] = None) -> PredictionResult:
        if instruction is not None and instruction.target_address is not None:
            backward = instruction.target_address < pc
            return PredictionResult(
                taken=backward,
                state_before="Backward -> T" if backward else "Forward -> NT",
                meta={"direction": "backward" if backward else "forward"},
            )
        # In synthetic sequence mode without instruction targets, default to NT
        return PredictionResult(taken=False, state_before="Forward/Unknown -> NT")
