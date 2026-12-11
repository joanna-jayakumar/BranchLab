"""Gshare two-level adaptive branch predictor (GHR XOR PC -> PHT).

History updates occur non-speculatively upon branch resolution.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.instruction import Instruction
from predictors.base import BasePredictor, PredictionResult, UpdateResult
from predictors.bht import BranchHistoryTable


class GsharePredictor(BasePredictor):
    strategy_id = "gshare"
    display_name = "Gshare Predictor"
    is_dynamic = True

    def __init__(
        self,
        ghr_width: int = 4,
        pht_size: Optional[int] = None,
        initial_state: int = 1,
    ) -> None:
        if not (1 <= ghr_width <= 12):
            raise ValueError("GHR width must be in [1, 12].")
        self.ghr_width = ghr_width
        self.ghr_mask = (1 << ghr_width) - 1
        table_size = pht_size if pht_size is not None else (1 << ghr_width)
        self.pht = BranchHistoryTable(size=table_size, bits=2, initial_state=initial_state)
        self.ghr: int = 0
        self.ghr_history: List[str] = []

    def _compute_index(self, pc: int, ghr_val: int) -> int:
        pc_bits = (pc >> 2) & self.ghr_mask
        return (pc_bits ^ (ghr_val & self.ghr_mask)) % self.pht.size

    def predict(self, pc: int, instruction: Optional[Instruction] = None) -> PredictionResult:
        ghr_snap = self.ghr
        idx = self._compute_index(pc, ghr_snap)
        entry = self.pht.peek(idx)
        return PredictionResult(
            taken=entry.predicts_taken,
            index=idx,
            state_before=entry.state_label,
            counter_before=entry.counter,
            counter_bits=2,
            meta={
                "ghr_before": ghr_snap,
                "ghr_before_bin": format(ghr_snap, f"0{self.ghr_width}b"),
                "pc_index_bits": (pc >> 2) & self.ghr_mask,
                "xor_index": idx,
            },
        )

    def update(
        self,
        pc: int,
        actual_taken: bool,
        prediction: PredictionResult,
        instruction: Optional[Instruction] = None,
    ) -> UpdateResult:
        idx = prediction.index if prediction.index is not None else self._compute_index(pc, self.ghr)
        before, after, aliased = self.pht.update_entry(idx, pc, actual_taken, prediction.taken)

        ghr_before = self.ghr
        self.ghr = ((self.ghr << 1) | (1 if actual_taken else 0)) & self.ghr_mask
        ghr_after_bin = format(self.ghr, f"0{self.ghr_width}b")
        self.ghr_history.append(ghr_after_bin)
        if len(self.ghr_history) > 64:
            self.ghr_history = self.ghr_history[-64:]

        return UpdateResult(
            index=idx,
            state_before=before,
            state_after=after,
            correct=(prediction.taken == actual_taken),
            aliased=aliased,
            meta={
                "ghr_before_bin": format(ghr_before, f"0{self.ghr_width}b"),
                "ghr_after_bin": ghr_after_bin,
            },
        )

    def inspect_state(self) -> Dict[str, Any]:
        return {
            "strategy": self.strategy_id,
            "display_name": self.display_name,
            "type": "dynamic",
            "ghr_width": self.ghr_width,
            "ghr": self.ghr,
            "ghr_binary": format(self.ghr, f"0{self.ghr_width}b"),
            "ghr_history": list(self.ghr_history[-32:]),
            "memory_bits": self.memory_bits(),
            "bht": self.pht.to_dict(),
        }

    def memory_bits(self) -> int:
        return self.ghr_width + self.pht.memory_bits()

    def reset(self) -> None:
        self.pht.reset()
        self.ghr = 0
        self.ghr_history = []
