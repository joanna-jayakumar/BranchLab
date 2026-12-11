"""Conceptual toy speculative execution model demonstrating Spectre v1-style cache side channels.

All data is synthetic and fictional. Clearly separates architectural state
(rolled back on misprediction) from microarchitectural cache state (persists
unless mitigated).
"""

from __future__ import annotations

from typing import Any, Dict, List

from security.cache_model import SyntheticCacheModel
from security.mitigations import MITIGATION_PROFILES


class ToySpeculationModel:
    """Educational model of bounds-check bypass speculation and architectural rollback."""

    def __init__(self, array_bounds: int = 8, num_cache_lines: int = 16) -> None:
        self.array_bounds = array_bounds
        self.num_cache_lines = num_cache_lines
        # Synthetic public array (indices 0..7) + fictional out-of-bounds synthetic memory (indices 8..15)
        self.synthetic_memory: List[Dict[str, Any]] = [
            {"index": i, "region": "public_array" if i < array_bounds else "synthetic_restricted", "value": (i * 3 + 2) % num_cache_lines}
            for i in range(num_cache_lines)
        ]

    def run_experiment(
        self,
        access_index: int = 10,
        mitigation: str = "none",
        synthetic_secret_value: int = 11,
    ) -> Dict[str, Any]:
        """Run a step-by-step conceptual speculative execution experiment."""
        if mitigation not in MITIGATION_PROFILES:
            mitigation = "none"
        profile = MITIGATION_PROFILES[mitigation]

        idx = max(0, min(self.num_cache_lines - 1, int(access_index)))
        secret_val = max(0, min(self.num_cache_lines - 1, int(synthetic_secret_value)))
        # Place the user-chosen fictional synthetic value at out-of-bounds slot if idx >= bounds
        mem = [dict(entry) for entry in self.synthetic_memory]
        if idx >= self.array_bounds:
            mem[idx]["value"] = secret_val

        cache = SyntheticCacheModel(num_lines=self.num_cache_lines)
        arch_state_before = {
            "R_temp": 0,
            "R_probe": 0,
            "bounds_limit": self.array_bounds,
            "access_index": idx,
            "in_bounds": idx < self.array_bounds,
        }
        cache_before = cache.snapshot()

        timeline: List[Dict[str, Any]] = []
        arch_temp = 0
        arch_probe = 0
        spec_temp = 0
        total_cycles = 0

        # Step 1: Predictor trained as Taken (in-bounds) from prior valid accesses
        total_cycles += 1
        timeline.append(
            {
                "step": 1,
                "cycle": total_cycles,
                "phase": "Branch Prediction",
                "detail": (
                    f"Bounds check `if (index < {self.array_bounds})` predicted TAKEN "
                    f"(history trained on valid in-bounds accesses)."
                ),
                "speculative": False,
            }
        )

        # Step 2: Check mitigation before speculative body
        out_of_bounds = idx >= self.array_bounds
        if mitigation == "speculation_barrier":
            total_cycles += profile["extra_latency_cycles"]
            timeline.append(
                {
                    "step": 2,
                    "cycle": total_cycles,
                    "phase": "Speculation Barrier (LFENCE-style)",
                    "detail": (
                        "Execution serialized at speculation barrier until bounds check resolves. "
                        "No speculative memory load is issued."
                    ),
                    "speculative": False,
                }
            )
            if not out_of_bounds:
                val = mem[idx]["value"]
                arch_temp = val
                cache.access(val, f"ProbeArray[{val}]", "architectural", total_cycles)
                arch_probe = val
            else:
                timeline.append(
                    {
                        "step": 3,
                        "cycle": total_cycles + 1,
                        "phase": "Branch Resolved (Out-of-Bounds)",
                        "detail": "Bounds check failed safely; restricted synthetic slot was never read.",
                        "speculative": False,
                    }
                )
        elif mitigation == "index_masking":
            total_cycles += profile["extra_latency_cycles"]
            masked_idx = idx & (self.array_bounds - 1)
            val = mem[masked_idx]["value"]
            spec_temp = val
            timeline.append(
                {
                    "step": 2,
                    "cycle": total_cycles,
                    "phase": "Branchless Index Masking",
                    "detail": (
                        f"Index {idx} masked with (bounds - 1) -> safe index {masked_idx}. "
                        f"Speculative load reads public_array[{masked_idx}] = {val} instead of restricted slot."
                    ),
                    "speculative": True,
                }
            )
            cache.access(val, f"ProbeArray[{val}] (masked)", "speculative", total_cycles)
            if out_of_bounds:
                total_cycles += 2
                timeline.append(
                    {
                        "step": 3,
                        "cycle": total_cycles,
                        "phase": "Architectural Rollback",
                        "detail": (
                            "Bounds check resolves Not-Taken. Architectural registers rolled back to 0. "
                            "Cache only touched public masked index, not restricted synthetic value."
                        ),
                        "speculative": False,
                    }
                )
            else:
                arch_temp = val
                arch_probe = val
        else:
            # No mitigation OR cache_flush_on_mispredict
            total_cycles += 1
            val = mem[idx]["value"]
            spec_temp = val
            timeline.append(
                {
                    "step": 2,
                    "cycle": total_cycles,
                    "phase": "Speculative Execution (Transient Window)",
                    "detail": (
                        f"CPU speculatively reads synthetic_memory[{idx}] ({mem[idx]['region']}) = {val}, "
                        f"then speculatively accesses ProbeArray[{val}], bringing cache line {val} into the simulated cache."
                    ),
                    "speculative": True,
                }
            )
            cache.access(val, f"ProbeArray[{val}]", "speculative", total_cycles)

            if out_of_bounds:
                total_cycles += 2
                timeline.append(
                    {
                        "step": 3,
                        "cycle": total_cycles,
                        "phase": "Misprediction Recovery & Architectural Rollback",
                        "detail": (
                            "Bounds check resolves FALSE (misprediction). Transient registers "
                            f"(spec_temp={spec_temp}) are discarded and architectural registers remain 0."
                        ),
                        "speculative": False,
                    }
                )
                if mitigation == "cache_flush_on_mispredict":
                    total_cycles += profile["extra_latency_cycles"]
                    cache.flush()
                    timeline.append(
                        {
                            "step": 4,
                            "cycle": total_cycles,
                            "phase": "Mitigation: Speculative Cache Undo / Flush",
                            "detail": (
                                "Simulated cache lines filled during the squashed transient window are invalidated "
                                "(eliminates side channel at high latency cost)."
                            ),
                            "speculative": False,
                        }
                    )
                else:
                    timeline.append(
                        {
                            "step": 4,
                            "cycle": total_cycles + 1,
                            "phase": "Persistent Microarchitectural Footprint",
                            "detail": (
                                f"Even though architectural state was completely rolled back, simulated cache line {val} "
                                f"remains cached (synthetic hit = {cache.SYNTHETIC_HIT_CYCLES} cyc vs miss = {cache.SYNTHETIC_MISS_CYCLES} cyc)."
                            ),
                            "speculative": False,
                        }
                    )
            else:
                arch_temp = val
                arch_probe = val
                timeline.append(
                    {
                        "step": 3,
                        "cycle": total_cycles + 1,
                        "phase": "In-Bounds Commit",
                        "detail": f"Bounds check confirmed TRUE; architectural state commits R_temp = {val}.",
                        "speculative": False,
                    }
                )

        probe_results = cache.probe_all(total_cycles + 2)
        inferred_slots = [p["slot"] for p in probe_results if p["cached"]]
        side_channel_observable = (
            out_of_bounds
            and (secret_val in inferred_slots)
            and mitigation == "none"
        )

        arch_state_after = {
            "R_temp": arch_temp,
            "R_probe": arch_probe,
            "bounds_limit": self.array_bounds,
            "access_index": idx,
            "in_bounds": not out_of_bounds,
            "architectural_rolled_back": out_of_bounds,
        }

        return {
            "disclaimer": (
                "Conceptual educational simulation using fictional synthetic data only. "
                "Does not access host memory or reproduce real hardware exploits. "
                f"Synthetic latencies: cache hit = {cache.SYNTHETIC_HIT_CYCLES} cycles, "
                f"cache miss = {cache.SYNTHETIC_MISS_CYCLES} cycles."
            ),
            "mitigation": profile,
            "access_index": idx,
            "array_bounds": self.array_bounds,
            "synthetic_secret_value": secret_val,
            "out_of_bounds": out_of_bounds,
            "architectural_before": arch_state_before,
            "architectural_after": arch_state_after,
            "cache_before": cache_before,
            "cache_after": cache.snapshot(),
            "timing_probe": probe_results,
            "side_channel_observable": side_channel_observable,
            "inferred_slots": inferred_slots,
            "synthetic_total_cycles": total_cycles,
            "timeline": timeline,
            "mitigation_comparison": self.compare_mitigations(idx, secret_val),
        }

    def compare_mitigations(self, access_index: int, synthetic_secret_value: int) -> List[Dict[str, Any]]:
        """Compare performance vs security trade-offs across all conceptual mitigations."""
        rows: List[Dict[str, Any]] = []
        for mid, prof in MITIGATION_PROFILES.items():
            rows.append(
                {
                    "id": mid,
                    "name": prof["name"],
                    "blocks_side_channel": prof["blocks_side_channel"],
                    "extra_latency_cycles": prof["extra_latency_cycles"],
                    "relative_throughput_pct": prof["relative_throughput_pct"],
                    "summary": prof["summary"],
                }
            )
        return rows
