"""Configurable finite Branch History Table (BHT) with 1-bit or 2-bit entries."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set


TWO_BIT_LABELS = {
    0: "00 (SNT)",
    1: "01 (WNT)",
    2: "10 (WT)",
    3: "11 (ST)",
}

ONE_BIT_LABELS = {
    0: "0 (NT)",
    1: "1 (T)",
}


@dataclass
class BHTEntry:
    index: int
    counter: int
    bits: int
    last_pc: Optional[int] = None
    seen_pcs: Set[int] = field(default_factory=set)
    accesses: int = 0
    correct_count: int = 0
    mispredict_count: int = 0
    aliasing_events: int = 0
    last_prediction: Optional[bool] = None
    prev_prediction: Optional[bool] = None
    last_actual: Optional[bool] = None
    last_correct: Optional[bool] = None

    @property
    def predicts_taken(self) -> bool:
        if self.bits == 1:
            return self.counter == 1
        return self.counter >= 2

    @property
    def binary_state(self) -> str:
        return format(self.counter, f"0{self.bits}b")

    @property
    def state_label(self) -> str:
        return ONE_BIT_LABELS[self.counter] if self.bits == 1 else TWO_BIT_LABELS[self.counter]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "counter": self.counter,
            "binary": self.binary_state,
            "state_label": self.state_label,
            "current_prediction": "Taken" if self.predicts_taken else "Not Taken",
            "previous_prediction": (
                "Taken" if self.prev_prediction else "Not Taken"
            ) if self.prev_prediction is not None else "—",
            "last_actual": (
                "Taken" if self.last_actual else "Not Taken"
            ) if self.last_actual is not None else "—",
            "last_correct": self.last_correct,
            "last_pc": f"0x{self.last_pc:08X}" if self.last_pc is not None else "—",
            "seen_pcs": [f"0x{p:08X}" for p in sorted(self.seen_pcs)],
            "aliased": len(self.seen_pcs) > 1,
            "aliasing_events": self.aliasing_events,
            "accesses": self.accesses,
            "correct_count": self.correct_count,
            "mispredict_count": self.mispredict_count,
        }


class BranchHistoryTable:
    """Finite address-indexed BHT supporting 1-bit and 2-bit saturating counters."""

    def __init__(
        self,
        size: int = 16,
        bits: int = 2,
        initial_state: Optional[int] = None,
    ) -> None:
        if size < 1:
            raise ValueError("BHT size must be >= 1.")
        if bits not in (1, 2):
            raise ValueError("BHT counter bits must be 1 or 2.")
        self.size = size
        self.bits = bits
        self.max_val = (1 << bits) - 1
        if initial_state is None:
            self.initial_state = 1 if bits == 2 else 0  # Weakly Not Taken / Not Taken
        else:
            if not (0 <= initial_state <= self.max_val):
                raise ValueError(f"Initial BHT state must be in [0, {self.max_val}].")
            self.initial_state = initial_state

        self.entries: List[BHTEntry] = []
        self.total_aliasing_events = 0
        self.reset()

    def reset(self) -> None:
        self.entries = [
            BHTEntry(index=i, counter=self.initial_state, bits=self.bits)
            for i in range(self.size)
        ]
        self.total_aliasing_events = 0

    def index_for_pc(self, pc: int) -> int:
        return (pc >> 2) % self.size

    def peek(self, index: int) -> BHTEntry:
        return self.entries[index % self.size]

    def update_entry(
        self,
        index: int,
        pc: int,
        actual_taken: bool,
        predicted_taken: bool,
    ) -> tuple[str, str, bool]:
        entry = self.entries[index % self.size]
        before_label = entry.state_label

        aliased = entry.last_pc is not None and entry.last_pc != pc
        if aliased:
            entry.aliasing_events += 1
            self.total_aliasing_events += 1

        entry.seen_pcs.add(pc)
        entry.last_pc = pc
        entry.accesses += 1
        entry.prev_prediction = entry.last_prediction
        entry.last_prediction = predicted_taken
        entry.last_actual = actual_taken
        correct = predicted_taken == actual_taken
        entry.last_correct = correct
        if correct:
            entry.correct_count += 1
        else:
            entry.mispredict_count += 1

        if self.bits == 1:
            entry.counter = 1 if actual_taken else 0
        else:
            if actual_taken:
                entry.counter = min(self.max_val, entry.counter + 1)
            else:
                entry.counter = max(0, entry.counter - 1)

        return before_label, entry.state_label, aliased

    def memory_bits(self) -> int:
        return self.size * self.bits

    def to_dict(self) -> Dict[str, Any]:
        return {
            "size": self.size,
            "bits": self.bits,
            "initial_state": self.initial_state,
            "total_aliasing_events": self.total_aliasing_events,
            "entries": [e.to_dict() for e in self.entries],
        }
