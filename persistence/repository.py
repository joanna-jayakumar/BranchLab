"""Repository CRUD operations for saved programs, simulation runs, and benchmarks."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import APP_VERSION, DB_PATH
from persistence.database import get_connection, init_db


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class ExperimentRepository:
    """Transactional SQLite repository for BranchLab reproducibility records."""

    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = Path(db_path)
        init_db(self.db_path)

    # --- Saved Programs ---
    def save_program(
        self,
        name: str,
        source_code: str,
        description: str = "",
        workload_id: Optional[str] = None,
    ) -> int:
        with get_connection(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO saved_programs (name, description, source_code, workload_id, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (name.strip(), description.strip(), source_code, workload_id, _now_iso()),
            )
            return int(cur.lastrowid)

    def list_programs(self) -> List[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT id, name, description, source_code, workload_id, created_at FROM saved_programs ORDER BY id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_program(self, program_id: int) -> bool:
        with get_connection(self.db_path) as conn:
            cur = conn.execute("DELETE FROM saved_programs WHERE id = ?", (program_id,))
            return cur.rowcount > 0

    # --- Simulation Runs ---
    def save_simulation(
        self,
        experiment_name: str,
        source_code: str,
        config: Dict[str, Any],
        metrics: Dict[str, Any],
        architectural: Dict[str, Any],
        workload_id: Optional[str] = None,
        seed: Optional[int] = None,
    ) -> int:
        with get_connection(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO simulation_runs (
                    experiment_name, workload_id, source_code, config_json,
                    metrics_json, architectural_json, seed, simulator_version, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    experiment_name.strip(),
                    workload_id,
                    source_code,
                    json.dumps(config),
                    json.dumps(metrics),
                    json.dumps(architectural),
                    seed,
                    APP_VERSION,
                    _now_iso(),
                ),
            )
            return int(cur.lastrowid)

    def list_simulations(self, limit: int = 100) -> List[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT id, experiment_name, workload_id, source_code, config_json,
                       metrics_json, architectural_json, seed, simulator_version, created_at
                FROM simulation_runs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["config"] = json.loads(d.pop("config_json"))
                d["metrics"] = json.loads(d.pop("metrics_json"))
                d["architectural"] = json.loads(d.pop("architectural_json"))
                out.append(d)
            return out

    def get_simulation(self, run_id: int) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            r = conn.execute(
                """
                SELECT id, experiment_name, workload_id, source_code, config_json,
                       metrics_json, architectural_json, seed, simulator_version, created_at
                FROM simulation_runs WHERE id = ?
                """,
                (run_id,),
            ).fetchone()
            if r is None:
                return None
            d = dict(r)
            d["config"] = json.loads(d.pop("config_json"))
            d["metrics"] = json.loads(d.pop("metrics_json"))
            d["architectural"] = json.loads(d.pop("architectural_json"))
            return d

    def delete_simulation(self, run_id: int) -> bool:
        with get_connection(self.db_path) as conn:
            cur = conn.execute("DELETE FROM simulation_runs WHERE id = ?", (run_id,))
            return cur.rowcount > 0

    # --- Benchmark Runs ---
    def save_benchmark(
        self,
        experiment_name: str,
        source_code: str,
        config: Dict[str, Any],
        results: Dict[str, Any],
        baseline_strategy: str,
        all_verified: bool,
        workload_id: Optional[str] = None,
        seed: Optional[int] = None,
    ) -> int:
        with get_connection(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO benchmark_runs (
                    experiment_name, workload_id, source_code, config_json,
                    results_json, baseline_strategy, all_verified, seed,
                    simulator_version, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    experiment_name.strip(),
                    workload_id,
                    source_code,
                    json.dumps(config),
                    json.dumps(results),
                    baseline_strategy,
                    1 if all_verified else 0,
                    seed,
                    APP_VERSION,
                    _now_iso(),
                ),
            )
            return int(cur.lastrowid)

    def list_benchmarks(self, limit: int = 100) -> List[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT id, experiment_name, workload_id, source_code, config_json,
                       results_json, baseline_strategy, all_verified, seed,
                       simulator_version, created_at
                FROM benchmark_runs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["config"] = json.loads(d.pop("config_json"))
                d["results"] = json.loads(d.pop("results_json"))
                d["all_verified"] = bool(d["all_verified"])
                out.append(d)
            return out

    def get_benchmark(self, bench_id: int) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            r = conn.execute(
                """
                SELECT id, experiment_name, workload_id, source_code, config_json,
                       results_json, baseline_strategy, all_verified, seed,
                       simulator_version, created_at
                FROM benchmark_runs WHERE id = ?
                """,
                (bench_id,),
            ).fetchone()
            if r is None:
                return None
            d = dict(r)
            d["config"] = json.loads(d.pop("config_json"))
            d["results"] = json.loads(d.pop("results_json"))
            d["all_verified"] = bool(d["all_verified"])
            return d

    def delete_benchmark(self, bench_id: int) -> bool:
        with get_connection(self.db_path) as conn:
            cur = conn.execute("DELETE FROM benchmark_runs WHERE id = ?", (bench_id,))
            return cur.rowcount > 0
