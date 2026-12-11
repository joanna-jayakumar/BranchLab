"""Local-history two-level adaptive branch predictor (LHT -> Local PHT)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.instruction import Instruction
from predictors.base import BasePredictor, PredictionResult, UpdateResult
from predictors.bht import BranchHistoryTable


class LocalHistoryPredictor(BasePredictor):
    strategy_id = "local_history"
    display_name = "Local-History Two-Level Adaptive Predictor"
    is_dynamic = True

    def __init__(
        self,
        lht_size: int = 16,
        history_width: int = 4,
        initial_state: int = 1,
    ) -> None:
        if lht_size < 1:
            raise ValueError("LHT size must be >= 1.")
        if not (1 <= history_width <= 10):
            raise ValueError("Local history width must be in [1, 10].")
        self.lht_size = lht_size
        self.history_width = history_width
        self.history_mask = (1 << history_width) - 1
        self.lht: List[int] = [0] * lht_size
        self.lht_last_pc: List[Optional[int]] = [None] * lht_size
        self.pht = BranchHistoryTable(size=(1 << history_width), bits=2, initial_state=initial_state)

    def _lht_index(self, pc: int) -> int:
        return (pc >> 2) % self.lht_size

    def predict(self, pc: int, instruction: Optional[Instruction] = None) -> PredictionResult:
        lht_idx = self._lht_index(pc)
        local_hist = self.lht[lht_idx]
        pht_idx = local_hist % self.pht.size
        entry = self.pht.peek(pht_idx)
        return PredictionResult(
            taken=entry.predicts_taken,
            index=pht_idx,
            state_before=entry.state_label,
            counter_before=entry.counter,
            counter_bits=2,
            meta={
                "lht_index": lht_idx,
                "local_history_before": local_hist,
                "local_history_bin": format(local_hist, f"0{self.history_width}b"),
                "pht_index": pht_idx,
            },
        )

    def update(
        self,
        pc: int,
        actual_taken: bool,
        prediction: PredictionResult,
        instruction: Optional[Instruction] = None,
    ) -> UpdateResult:
        lht_idx = prediction.meta.get("lht_index", self._lht_index(pc))
        pht_idx = prediction.index if prediction.index is not None else (self.lht[lht_idx] % self.pht.size)

        before, after, aliased = self.pht.update_entry(pht_idx, pc, actual_taken, prediction.taken)

        hist_before = self.lht[lht_idx]
        self.lht[lht_idx] = ((hist_before << 1) | (1 if actual_taken else 0)) & self.history_mask
        self.lht_last_pc[lht_idx] = pc

        return UpdateResult(
            index=pht_idx,
            state_before=before,
            state_after=after,
            correct=(prediction.taken == actual_taken),
            aliased=aliased,
            meta={
                "lht_index": lht_idx,
                "local_history_before_bin": format(hist_before, f"0{self.history_width}b"),
                "local_history_after_bin": format(self.lht[lht_idx], f"0{self.history_width}b"),
            },
        )

    def inspect_state(self) -> Dict[str, Any]:
        return {
            "strategy": self.strategy_id,
            "display_name": self.display_name,
            "type": "dynamic",
            "lht_size": self.lht_size,
            "history_width": self.history_width,
            "memory_bits": self.memory_bits(),
            "lht": [
                {
                    "index": i,
                    "history": h,
                    "history_binary": format(h, f"0{self.history_width}b"),
                    "last_pc": f"0x{self.lht_last_pc[i]:08X}" if self.lht_last_pc[i] is not None else "—",
                }
                for i, h in enumerate(self.lht)
            ],
            "bht": self.pht.to_dict(),
        }

    def memory_bits(self) -> int:
        return (self.lht_size * self.history_width) + self.pht.memory_bits()

    def reset(self) -> None:
        self.lht = [0] * self.lht_size
        self.lht_last_pc = [None] * self.lht_size
        self.pht.reset()
