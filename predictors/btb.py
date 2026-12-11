"""Configurable finite Branch Target Buffer (BTB) with LRU/FIFO replacement."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class BTBEntry:
    slot: int
    valid: bool = False
    tag: int = 0
    branch_pc: Optional[int] = None
    target_pc: Optional[int] = None
    last_used_cycle: int = 0
    inserted_cycle: int = 0
    hits: int = 0
    updates: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "slot": self.slot,
            "valid": self.valid,
            "tag": f"0x{self.tag:08X}" if self.valid else "—",
            "branch_pc": f"0x{self.branch_pc:08X}" if self.branch_pc is not None else "—",
            "target_pc": f"0x{self.target_pc:08X}" if self.target_pc is not None else "—",
            "last_used_cycle": self.last_used_cycle,
            "hits": self.hits,
            "updates": self.updates,
        }


class BranchTargetBuffer:
    """Fully-associative finite Branch Target Buffer with configurable replacement."""

    def __init__(
        self,
        capacity: int = 8,
        replacement: str = "lru",
        ideal_mode: bool = False,
    ) -> None:
        if capacity < 1:
            raise ValueError("BTB capacity must be >= 1.")
        if replacement not in ("lru", "fifo"):
            raise ValueError("BTB replacement policy must be 'lru' or 'fifo'.")
        self.capacity = capacity
        self.replacement = replacement
        self.ideal_mode = ideal_mode
        self.entries: List[BTBEntry] = []
        self.hits = 0
        self.misses = 0
        self.evictions = 0
        self.target_correct = 0
        self.target_incorrect = 0
        self.reset()

    def reset(self) -> None:
        self.entries = [BTBEntry(slot=i) for i in range(self.capacity)]
        self.hits = 0
        self.misses = 0
        self.evictions = 0
        self.target_correct = 0
        self.target_incorrect = 0

    def lookup(self, pc: int, cycle: int, record_stats: bool = True) -> Optional[int]:
        """Return cached target address on BTB hit, or None on miss."""
        for entry in self.entries:
            if entry.valid and entry.branch_pc == pc:
                entry.last_used_cycle = cycle
                if record_stats:
                    entry.hits += 1
                    self.hits += 1
                return entry.target_pc
        if record_stats:
            self.misses += 1
        return None

    def update(self, pc: int, target_pc: int, cycle: int) -> bool:
        """Insert or update a BTB entry. Returns True if an eviction occurred."""
        # Update existing slot
        for entry in self.entries:
            if entry.valid and entry.branch_pc == pc:
                entry.target_pc = target_pc
                entry.last_used_cycle = cycle
                entry.updates += 1
                return False

        # Use first invalid slot if available
        for entry in self.entries:
            if not entry.valid:
                entry.valid = True
                entry.tag = pc >> 2
                entry.branch_pc = pc
                entry.target_pc = target_pc
                entry.last_used_cycle = cycle
                entry.inserted_cycle = cycle
                entry.hits = 0
                entry.updates = 1
                return False

        # Evict according to replacement policy
        if self.replacement == "lru":
            victim = min(self.entries, key=lambda e: (e.last_used_cycle, e.slot))
        else:
            victim = min(self.entries, key=lambda e: (e.inserted_cycle, e.slot))

        victim.valid = True
        victim.tag = pc >> 2
        victim.branch_pc = pc
        victim.target_pc = target_pc
        victim.last_used_cycle = cycle
        victim.inserted_cycle = cycle
        victim.hits = 0
        victim.updates = 1
        self.evictions += 1
        return True

    def record_target_check(self, predicted_target: Optional[int], actual_target: int) -> None:
        if predicted_target == actual_target:
            self.target_correct += 1
        else:
            self.target_incorrect += 1

    def memory_bits(self) -> int:
        # Each slot: 1 valid bit + 30-bit tag (word-aligned PC) + 30-bit target
        return self.capacity * (1 + 30 + 30)

    def to_dict(self) -> Dict[str, Any]:
        total_lookups = self.hits + self.misses
        hit_rate = (self.hits / total_lookups * 100.0) if total_lookups > 0 else None
        total_target_checks = self.target_correct + self.target_incorrect
        target_acc = (
            (self.target_correct / total_target_checks * 100.0)
            if total_target_checks > 0
            else None
        )
        return {
            "capacity": self.capacity,
            "replacement": self.replacement,
            "ideal_mode": self.ideal_mode,
            "hits": self.hits,
            "misses": self.misses,
            "evictions": self.evictions,
            "hit_rate_pct": round(hit_rate, 2) if hit_rate is not None else None,
            "target_accuracy_pct": round(target_acc, 2) if target_acc is not None else None,
            "memory_bits": self.memory_bits(),
            "entries": [e.to_dict() for e in self.entries],
        }
