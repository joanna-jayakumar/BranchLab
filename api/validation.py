"""Strict request validation helpers for the BranchLab REST API."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from config import HARD_MAX_CYCLES, HARD_MAX_RETIRED
from core.state import CPUConfig
from predictors import VALID_STRATEGIES


class ValidationError(Exception):
    """Raised when an incoming API request fails validation."""


def require_json_object(payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a JSON object.")
    return payload


def parse_cpu_config(raw: Any) -> CPUConfig:
    if raw is None:
        return CPUConfig()
    if not isinstance(raw, dict):
        raise ValidationError("'config' must be a JSON object.")

    strat = str(raw.get("branch_strategy", "two_bit"))
    if strat not in VALID_STRATEGIES:
        raise ValidationError(f"Unsupported branch_strategy '{strat}'.")

    try:
        cfg = CPUConfig.from_dict(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Invalid CPU configuration: {exc}") from exc

    if cfg.max_cycles > HARD_MAX_CYCLES:
        raise ValidationError(f"max_cycles cannot exceed {HARD_MAX_CYCLES}.")
    if cfg.max_retired > HARD_MAX_RETIRED:
        raise ValidationError(f"max_retired cannot exceed {HARD_MAX_RETIRED}.")
    if not (1 <= cfg.bht_size <= 1024):
        raise ValidationError("bht_size must be between 1 and 1024.")
    if not (1 <= cfg.btb_size <= 256):
        raise ValidationError("btb_size must be between 1 and 256.")
    if not (1 <= cfg.ghr_width <= 12):
        raise ValidationError("ghr_width must be between 1 and 12.")
    if not (1 <= cfg.lht_size <= 1024):
        raise ValidationError("lht_size must be between 1 and 1024.")
    if not (1 <= cfg.local_history_width <= 10):
        raise ValidationError("local_history_width must be between 1 and 10.")

    return cfg


def parse_sequence(raw_seq: Any) -> List[bool]:
    """Parse synthetic branch outcome sequence such as 'TTTTN' or 'T N T N'."""
    if not isinstance(raw_seq, str):
        raise ValidationError("'sequence' must be a string of T and N characters.")
    cleaned = "".join(ch for ch in raw_seq.upper() if not ch.isspace() and ch not in (",", "-", "_"))
    if not cleaned:
        raise ValidationError("Branch outcome sequence cannot be empty.")
    if len(cleaned) > 256:
        raise ValidationError("Branch outcome sequence length cannot exceed 256.")
    outcomes: List[bool] = []
    for ch in cleaned:
        if ch == "T":
            outcomes.append(True)
        elif ch == "N":
            outcomes.append(False)
        else:
            raise ValidationError(f"Invalid character '{ch}' in branch sequence (only T and N allowed).")
    return outcomes


def parse_source_code(payload: Dict[str, Any]) -> str:
    src = payload.get("source")
    if not isinstance(src, str) or not src.strip():
        raise ValidationError("'source' must be a non-empty assembly string.")
    if len(src) > 100_000:
        raise ValidationError("Assembly source exceeds maximum allowed size (100 KB).")
    return src


def parse_breakpoints(raw: Any) -> List[int]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValidationError("'breakpoints' must be a list of line numbers.")
    out: List[int] = []
    for item in raw:
        try:
            line = int(item)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"Invalid breakpoint line: {item}") from exc
        if line > 0:
            out.append(line)
    return out


def validate_experiment_name(raw: Any) -> Tuple[str, str]:
    name = str(raw or "").strip()
    if not name:
        raise ValidationError("'experiment_name' is required.")
    if len(name) > 120:
        raise ValidationError("'experiment_name' must be <= 120 characters.")
    safe_filename = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in name).strip("_") or "branchlab_report"
    return name, safe_filename
