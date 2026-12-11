"""Global configuration constants for BranchLab."""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "BranchLab — Control Hazard and Branch Prediction Simulator"
APP_VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
EXPORTS_DIR = BASE_DIR / "exports"
DOCS_DIR = BASE_DIR / "docs"
DB_PATH = Path(os.environ.get("BRANCHLAB_DB_PATH", str(DATA_DIR / "branchlab.db")))

HOST = "127.0.0.1"
PORT = int(os.environ.get("BRANCHLAB_PORT", "5050"))

# Default CPU simulation safeguards
DEFAULT_MEMORY_SIZE = 4096  # bytes (1024 x 32-bit words)
DEFAULT_MAX_CYCLES = 5000
DEFAULT_MAX_RETIRED = 2000
HARD_MAX_CYCLES = 100_000
HARD_MAX_RETIRED = 50_000

# Default predictor parameters
DEFAULT_BHT_SIZE = 16
DEFAULT_BTB_SIZE = 8
DEFAULT_GHR_WIDTH = 4
DEFAULT_LHT_SIZE = 16
DEFAULT_LOCAL_HISTORY_WIDTH = 4
