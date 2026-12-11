"""Base interfaces and data structures for BranchLab branch predictors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from core.instruction import Instruction


@dataclass
class PredictionResult:
    """Captured at prediction time and attached to a DynamicInstruction."""

    taken: bool
    index: Optional[int] = None
    state_before: str = ""
    counter_before: Optional[int] = None
    counter_bits: int = 0
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "taken": self.taken,
            "index": self.index,
            "state_before": self.state_before,
            "counter_before": self.counter_before,
            "counter_bits": self.counter_bits,
            "meta": dict(self.meta),
        }


@dataclass
class UpdateResult:
    """Returned when a predictor updates upon non-speculative branch resolution."""

    index: Optional[int]
    state_before: str
    state_after: str
    correct: bool
    aliased: bool = False
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "state_before": self.state_before,
            "state_after": self.state_after,
            "correct": self.correct,
            "aliased": self.aliased,
            "meta": dict(self.meta),
        }


class BasePredictor(ABC):
    """Abstract base class shared by the CPU simulator and Branch Prediction Lab."""

    strategy_id: str = "base"
    display_name: str = "Base Predictor"
    is_stall_strategy: bool = False
    is_dynamic: bool = False

    @abstractmethod
    def predict(
        self,
        pc: int,
        instruction: Optional[Instruction] = None,
    ) -> PredictionResult:
        """Predict branch direction without mutating predictor state."""

    @abstractmethod
    def update(
        self,
        pc: int,
        actual_taken: bool,
        prediction: PredictionResult,
        instruction: Optional[Instruction] = None,
    ) -> UpdateResult:
        """Update predictor state non-speculatively when the branch resolves."""

    @abstractmethod
    def inspect_state(self) -> Dict[str, Any]:
        """Return a serializable snapshot of internal predictor tables and registers."""

    @abstractmethod
    def memory_bits(self) -> int:
        """Return estimated hardware storage overhead in bits."""

    @abstractmethod
    def reset(self) -> None:
        """Reset all predictor tables and history registers to initial state."""
