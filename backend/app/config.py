from __future__ import annotations
import os
from pathlib import Path

PROJECT_NAME = "环录匣"
DB_PATH = Path(os.environ.get("REELRING_DB", str(Path(__file__).resolve().parents[2] / "data" / "reelring.db")))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
