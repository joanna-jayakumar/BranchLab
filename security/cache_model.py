"""Synthetic direct-mapped data cache model for the conceptual CPU Security Laboratory."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class CacheLine:
    index: int
    valid: bool = False
    tag: Optional[int] = None
    data_label: str = ""
    loaded_by: str = ""  # "architectural" or "speculative"
    last_access_cycle: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "valid": self.valid,
            "tag": self.tag,
            "data_label": self.data_label,
            "loaded_by": self.loaded_by,
            "last_access_cycle": self.last_access_cycle,
        }


class SyntheticCacheModel:
    """Toy direct-mapped cache with explicit synthetic hit/miss latency assumptions."""

    SYNTHETIC_HIT_CYCLES = 4
    SYNTHETIC_MISS_CYCLES = 120

    def __init__(self, num_lines: int = 16) -> None:
        self.num_lines = num_lines
        self.lines: List[CacheLine] = [CacheLine(index=i) for i in range(num_lines)]
        self.hits = 0
        self.misses = 0

    def flush(self) -> None:
        self.lines = [CacheLine(index=i) for i in range(self.num_lines)]
        self.hits = 0
        self.misses = 0

    def access(self, line_index: int, label: str, source: str, cycle: int) -> Dict[str, Any]:
        idx = line_index % self.num_lines
        line = self.lines[idx]
        is_hit = line.valid and line.tag == line_index
        if is_hit:
            self.hits += 1
            latency = self.SYNTHETIC_HIT_CYCLES
        else:
            self.misses += 1
            latency = self.SYNTHETIC_MISS_CYCLES
            line.valid = True
            line.tag = line_index
            line.data_label = label
            line.loaded_by = source
        line.last_access_cycle = cycle
        return {
            "line_index": idx,
            "hit": is_hit,
            "synthetic_latency_cycles": latency,
            "source": source,
            "label": label,
        }

    def probe_all(self, cycle: int) -> List[Dict[str, Any]]:
        """Non-destructively report synthetic timing latencies for each probe slot."""
        results = []
        for line in self.lines:
            is_hit = line.valid
            results.append(
                {
                    "slot": line.index,
                    "cached": is_hit,
                    "loaded_by": line.loaded_by if is_hit else "none",
                    "data_label": line.data_label if is_hit else "—",
                    "synthetic_latency_cycles": (
                        self.SYNTHETIC_HIT_CYCLES if is_hit else self.SYNTHETIC_MISS_CYCLES
                    ),
                }
            )
        return results

    def snapshot(self) -> List[Dict[str, Any]]:
        return [line.to_dict() for line in self.lines]
