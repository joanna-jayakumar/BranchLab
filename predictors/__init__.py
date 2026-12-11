"""Branch predictor factory and strategy catalog."""

from __future__ import annotations

from typing import Any, Dict, List

from predictors.base import BasePredictor
from predictors.gshare import GsharePredictor
from predictors.local_history import LocalHistoryPredictor
from predictors.one_bit import OneBitPredictor
from predictors.static import (
    AlwaysNotTakenPredictor,
    AlwaysTakenPredictor,
    BTFNTPredictor,
    SequentialFlushPredictor,
    StallUntilResolutionPredictor,
)
from predictors.tournament import TournamentPredictor
from predictors.two_bit import TwoBitPredictor

STRATEGY_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "stall_until_resolution",
        "name": "Stall Until Branch Resolution",
        "category": "Static / Non-Speculative",
        "description": "Freezes instruction fetch once a conditional branch is detected until its outcome is resolved.",
    },
    {
        "id": "sequential_flush",
        "name": "Sequential Fetch with Flush Recovery",
        "category": "Static / Speculative",
        "description": "Fetches PC+4 sequentially and flushes wrong-path instructions if taken. Logically equivalent to Always Not Taken under identical pipeline assumptions.",
    },
    {
        "id": "always_taken",
        "name": "Always Taken",
        "category": "Static / Speculative",
        "description": "Predicts every conditional branch as Taken (requires BTB hit or ideal BTB for zero-cycle target availability).",
    },
    {
        "id": "always_not_taken",
        "name": "Always Not Taken",
        "category": "Static / Speculative",
        "description": "Predicts every conditional branch as Not Taken (fetches PC+4). Logically equivalent to Sequential Fetch with Flush Recovery.",
    },
    {
        "id": "btfnt",
        "name": "Backward Taken, Forward Not Taken (BTFNT)",
        "category": "Static / Heuristic",
        "description": "Predicts backward branches (loops) as Taken and forward branches (if/else skips) as Not Taken.",
    },
    {
        "id": "one_bit",
        "name": "One-Bit Dynamic Predictor",
        "category": "Dynamic / BHT",
        "description": "Address-indexed finite BHT storing a 1-bit last-outcome predictor per entry.",
    },
    {
        "id": "two_bit",
        "name": "Two-Bit Saturating Counter",
        "category": "Dynamic / BHT",
        "description": "Address-indexed finite BHT with 2-bit saturating counters (SNT, WNT, WT, ST) requiring two mispredictions to flip.",
    },
    {
        "id": "gshare",
        "name": "Gshare Predictor",
        "category": "Dynamic / Global Two-Level",
        "description": "XORs the Global History Register (GHR) with lower PC bits to index a 2-bit Pattern History Table.",
    },
    {
        "id": "local_history",
        "name": "Local-History Two-Level Adaptive",
        "category": "Dynamic / Local Two-Level",
        "description": "Indexes a per-branch Local History Table (LHT) whose history pattern indexes a 2-bit Pattern History Table.",
    },
    {
        "id": "tournament",
        "name": "Tournament Predictor",
        "category": "Dynamic / Hybrid",
        "description": "Combines Local-History and Gshare predictors using a 2-bit saturating choice meta-predictor.",
    },
]

VALID_STRATEGIES = {s["id"] for s in STRATEGY_CATALOG}


def create_predictor(
    strategy: str,
    bht_size: int = 16,
    ghr_width: int = 4,
    lht_size: int = 16,
    local_history_width: int = 4,
    initial_state: int | None = None,
) -> BasePredictor:
    if strategy == "stall_until_resolution":
        return StallUntilResolutionPredictor()
    if strategy == "sequential_flush":
        return SequentialFlushPredictor()
    if strategy == "always_taken":
        return AlwaysTakenPredictor()
    if strategy == "always_not_taken":
        return AlwaysNotTakenPredictor()
    if strategy == "btfnt":
        return BTFNTPredictor()
    if strategy == "one_bit":
        init = 0 if initial_state is None else (1 if initial_state >= 1 else 0)
        return OneBitPredictor(bht_size=bht_size, initial_state=init)
    if strategy == "two_bit":
        init = 1 if initial_state is None else max(0, min(3, initial_state))
        return TwoBitPredictor(bht_size=bht_size, initial_state=init)
    if strategy == "gshare":
        init = 1 if initial_state is None else max(0, min(3, initial_state))
        return GsharePredictor(ghr_width=ghr_width, pht_size=bht_size, initial_state=init)
    if strategy == "local_history":
        init = 1 if initial_state is None else max(0, min(3, initial_state))
        return LocalHistoryPredictor(
            lht_size=lht_size,
            history_width=local_history_width,
            initial_state=init,
        )
    if strategy == "tournament":
        init = 1 if initial_state is None else max(0, min(3, initial_state))
        return TournamentPredictor(
            bht_size=bht_size,
            ghr_width=ghr_width,
            lht_size=lht_size,
            local_history_width=local_history_width,
            initial_state=init,
        )
    raise ValueError(f"Unknown branch strategy: '{strategy}'")
