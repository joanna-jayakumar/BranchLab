"""Tournament branch predictor combining Local-History and Gshare global predictors."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.instruction import Instruction
from predictors.base import BasePredictor, PredictionResult, UpdateResult
from predictors.gshare import GsharePredictor
from predictors.local_history import LocalHistoryPredictor

CHOICE_LABELS = {
    0: "00 (Strong Local)",
    1: "01 (Weak Local)",
    2: "10 (Weak Global)",
    3: "11 (Strong Global)",
}


class TournamentPredictor(BasePredictor):
    strategy_id = "tournament"
    display_name = "Tournament Predictor (Local + Global)"
    is_dynamic = True

    def __init__(
        self,
        bht_size: int = 16,
        ghr_width: int = 4,
        lht_size: int = 16,
        local_history_width: int = 4,
        initial_state: int = 1,
    ) -> None:
        self.local_pred = LocalHistoryPredictor(
            lht_size=lht_size,
            history_width=local_history_width,
            initial_state=initial_state,
        )
        self.global_pred = GsharePredictor(
            ghr_width=ghr_width,
            pht_size=bht_size,
            initial_state=initial_state,
        )
        self.choice_size = bht_size
        self.choice_table: List[int] = [1] * self.choice_size  # Start Weak Local
        self.choice_accesses: List[int] = [0] * self.choice_size
        self.local_selected_count = 0
        self.global_selected_count = 0

    def _choice_index(self, pc: int) -> int:
        return ((pc >> 2) ^ self.global_pred.ghr) % self.choice_size

    def predict(self, pc: int, instruction: Optional[Instruction] = None) -> PredictionResult:
        l_res = self.local_pred.predict(pc, instruction)
        g_res = self.global_pred.predict(pc, instruction)
        c_idx = self._choice_index(pc)
        c_val = self.choice_table[c_idx]
        use_global = c_val >= 2
        chosen = g_res.taken if use_global else l_res.taken

        return PredictionResult(
            taken=chosen,
            index=c_idx,
            state_before=CHOICE_LABELS[c_val],
            counter_before=c_val,
            counter_bits=2,
            meta={
                "choice_index": c_idx,
                "choice_before": c_val,
                "selected": "global" if use_global else "local",
                "local_pred": l_res,
                "global_pred": g_res,
                "local_taken": l_res.taken,
                "global_taken": g_res.taken,
            },
        )

    def update(
        self,
        pc: int,
        actual_taken: bool,
        prediction: PredictionResult,
        instruction: Optional[Instruction] = None,
    ) -> UpdateResult:
        l_pred: PredictionResult = prediction.meta["local_pred"]
        g_pred: PredictionResult = prediction.meta["global_pred"]
        c_idx: int = prediction.meta["choice_index"]
        selected: str = prediction.meta["selected"]

        if selected == "global":
            self.global_selected_count += 1
        else:
            self.local_selected_count += 1

        l_upd = self.local_pred.update(pc, actual_taken, l_pred, instruction)
        g_upd = self.global_pred.update(pc, actual_taken, g_pred, instruction)

        before_c = self.choice_table[c_idx]
        self.choice_accesses[c_idx] += 1

        local_ok = l_pred.taken == actual_taken
        global_ok = g_pred.taken == actual_taken
        # Update choice counter only when one sub-predictor is right and the other is wrong
        if global_ok and not local_ok:
            self.choice_table[c_idx] = min(3, before_c + 1)
        elif local_ok and not global_ok:
            self.choice_table[c_idx] = max(0, before_c - 1)

        after_c = self.choice_table[c_idx]
        return UpdateResult(
            index=c_idx,
            state_before=CHOICE_LABELS[before_c],
            state_after=CHOICE_LABELS[after_c],
            correct=(prediction.taken == actual_taken),
            aliased=(l_upd.aliased or g_upd.aliased),
            meta={
                "selected": selected,
                "local_correct": local_ok,
                "global_correct": global_ok,
                "choice_before": before_c,
                "choice_after": after_c,
            },
        )

    def inspect_state(self) -> Dict[str, Any]:
        return {
            "strategy": self.strategy_id,
            "display_name": self.display_name,
            "type": "dynamic",
            "memory_bits": self.memory_bits(),
            "local_selected_count": self.local_selected_count,
            "global_selected_count": self.global_selected_count,
            "ghr": self.global_pred.ghr,
            "ghr_binary": format(self.global_pred.ghr, f"0{self.global_pred.ghr_width}b"),
            "ghr_width": self.global_pred.ghr_width,
            "choice_table": [
                {
                    "index": i,
                    "counter": c,
                    "binary": f"{c:02b}",
                    "state_label": CHOICE_LABELS[c],
                    "accesses": self.choice_accesses[i],
                }
                for i, c in enumerate(self.choice_table)
            ],
            "local": self.local_pred.inspect_state(),
            "global": self.global_pred.inspect_state(),
            "bht": self.global_pred.pht.to_dict(),
        }

    def memory_bits(self) -> int:
        return (self.choice_size * 2) + self.local_pred.memory_bits() + self.global_pred.memory_bits()

    def reset(self) -> None:
        self.local_pred.reset()
        self.global_pred.reset()
        self.choice_table = [1] * self.choice_size
        self.choice_accesses = [0] * self.choice_size
        self.local_selected_count = 0
        self.global_selected_count = 0
