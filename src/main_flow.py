"""Compatibility wrapper pointing to the extracted app skeleton."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.main_flow import run_main_flow


if __name__ == "__main__":
    sys.exit(0 if run_main_flow() else 1)
