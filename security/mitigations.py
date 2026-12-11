"""Conceptual mitigation profiles for the CPU Security Laboratory."""

from __future__ import annotations

from typing import Any, Dict

MITIGATION_PROFILES: Dict[str, Dict[str, Any]] = {
    "none": {
        "id": "none",
        "name": "Unmitigated Speculation (Baseline)",
        "blocks_side_channel": False,
        "extra_latency_cycles": 0,
        "relative_throughput_pct": 100.0,
        "summary": "Full speculative execution with architectural rollback only; transient cache fills persist.",
    },
    "speculation_barrier": {
        "id": "speculation_barrier",
        "name": "Speculation Barrier (LFENCE-style)",
        "blocks_side_channel": True,
        "extra_latency_cycles": 18,
        "relative_throughput_pct": 68.0,
        "summary": "Halts younger loads past the bounds check until branch resolution; strong isolation with notable throughput penalty.",
    },
    "index_masking": {
        "id": "index_masking",
        "name": "Branchless Index Masking (Array Clamp)",
        "blocks_side_channel": True,
        "extra_latency_cycles": 2,
        "relative_throughput_pct": 94.0,
        "summary": "Clamps array index via bitwise mask in dataflow so speculative loads cannot index past array bounds.",
    },
    "cache_flush_on_mispredict": {
        "id": "cache_flush_on_mispredict",
        "name": "Transient Cache Invalidation on Squash",
        "blocks_side_channel": True,
        "extra_latency_cycles": 28,
        "relative_throughput_pct": 55.0,
        "summary": "Conceptual hardware undo buffer/flush removing speculative cache fills on misprediction at high recovery cost.",
    },
}
