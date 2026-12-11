"""Multi-strategy benchmarking engine with architectural oracle verification."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from core.cpu import CPUSimulator
from core.parser import AssemblyParser
from core.reference_interpreter import ReferenceInterpreter
from core.state import CPUConfig
from predictors import STRATEGY_CATALOG, VALID_STRATEGIES


def run_benchmark(
    source: str,
    strategies: List[str],
    base_config: CPUConfig,
    baseline_strategy: str = "stall_until_resolution",
    table_sizes: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """Run an identical workload across multiple branch strategies and verify equivalence."""
    parser = AssemblyParser()
    parsed = parser.parse(source, memory_size=base_config.memory_size)
    if not parsed.ok:
        return {
            "ok": False,
            "errors": [e.to_dict() for e in parsed.errors],
        }

    # Run reference interpreter once as the ground-truth architectural oracle
    ref = ReferenceInterpreter().run(
        instructions=parsed.instructions,
        initial_registers=base_config.initial_registers,
        initial_memory=base_config.initial_memory,
        memory_size=base_config.memory_size,
        max_instructions=max(base_config.max_retired * 2, 20_000),
    )

    selected = [s for s in strategies if s in VALID_STRATEGIES]
    if not selected:
        selected = [s["id"] for s in STRATEGY_CATALOG]

    strategy_names = {s["id"]: s["name"] for s in STRATEGY_CATALOG}

    # Ensure baseline runs so speedup & cycle reduction are always computed honestly
    run_order = list(selected)
    if baseline_strategy in VALID_STRATEGIES and baseline_strategy not in run_order:
        run_order.append(baseline_strategy)

    raw_results: Dict[str, Dict[str, Any]] = {}
    for strat in run_order:
        cfg_dict = base_config.to_dict()
        cfg_dict["branch_strategy"] = strat
        cfg = CPUConfig.from_dict(cfg_dict)

        sim = CPUSimulator()
        sim.load(source, cfg)
        t0 = time.perf_counter()
        state = sim.run(stop_at_breakpoint=False)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        assert sim.engine is not None
        pipe_regs = sim.engine.regs.snapshot()
        pipe_mem = sim.engine.dmem.snapshot_nonzero_words()
        arch_ok = (pipe_regs == ref.registers) and (pipe_mem == ref.memory_words)
        completed_cleanly = sim.engine.termination_reason in ("halt", "completed")

        raw_results[strat] = {
            "strategy": strat,
            "strategy_name": strategy_names.get(strat, strat),
            "metrics": state["metrics"],
            "python_runtime_ms": round(elapsed_ms, 3),
            "termination_reason": sim.engine.termination_reason,
            "runtime_error": sim.engine.runtime_error,
            "architectural_match": arch_ok,
            "completed_cleanly": completed_cleanly,
            "verified": arch_ok and completed_cleanly,
            "predictor_memory_bits": sim.engine.predictor.memory_bits(),
            "btb_memory_bits": sim.engine.btb.memory_bits(),
            "total_memory_bits": sim.engine.predictor.memory_bits() + sim.engine.btb.memory_bits(),
        }

    baseline_cycles = (
        raw_results[baseline_strategy]["metrics"]["total_cycles"]
        if baseline_strategy in raw_results
        else None
    )

    rows: List[Dict[str, Any]] = []
    all_verified = True
    for strat in selected:
        item = raw_results[strat]
        m = dict(item["metrics"])
        m["python_runtime_ms"] = item["python_runtime_ms"]
        cycles = m["total_cycles"]
        if baseline_cycles and cycles > 0:
            m["speedup"] = round(baseline_cycles / cycles, 4)
            m["cycle_reduction_pct"] = round((baseline_cycles - cycles) / baseline_cycles * 100.0, 2)
        else:
            m["speedup"] = None
            m["cycle_reduction_pct"] = None
        item["metrics"] = m
        if not item["verified"]:
            all_verified = False
        rows.append(item)

    # Optional BHT/PHT table size sensitivity sweep
    size_sweep: List[Dict[str, Any]] = []
    if table_sizes:
        sweep_strats = [s for s in ("one_bit", "two_bit", "gshare", "local_history", "tournament") if s in selected]
        for sz in table_sizes:
            if sz < 1 or sz > 256:
                continue
            for strat in sweep_strats:
                cfg_dict = base_config.to_dict()
                cfg_dict["branch_strategy"] = strat
                cfg_dict["bht_size"] = sz
                cfg_dict["lht_size"] = sz
                cfg = CPUConfig.from_dict(cfg_dict)
                sim = CPUSimulator()
                sim.load(source, cfg)
                st = sim.run(stop_at_breakpoint=False)
                assert sim.engine is not None
                size_sweep.append(
                    {
                        "strategy": strat,
                        "strategy_name": strategy_names.get(strat, strat),
                        "table_size": sz,
                        "total_cycles": st["metrics"]["total_cycles"],
                        "direction_accuracy_pct": st["metrics"]["direction_accuracy_pct"],
                        "bht_aliasing_events": st["metrics"]["bht_aliasing_events"],
                        "predictor_memory_bits": sim.engine.predictor.memory_bits(),
                    }
                )

    return {
        "ok": True,
        "baseline_strategy": baseline_strategy,
        "baseline_cycles": baseline_cycles,
        "all_verified": all_verified,
        "reference": {
            "executed_instructions": ref.executed_instructions,
            "termination_reason": ref.termination_reason,
            "final_pc": f"0x{ref.final_pc:08X}",
        },
        "config": base_config.to_dict(),
        "results": rows,
        "size_sweep": size_sweep,
    }
