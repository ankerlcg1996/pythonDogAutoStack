"""Minimal automation-script skeleton entrypoint."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.context import FlowContext
from core.threading import TaskManager
from app.flows.example_flow import build_example_flow

logging.basicConfig(level=logging.INFO, format="%(message)s", encoding="utf-8")
logger = logging.getLogger("app.main_flow")

task_manager = TaskManager(PROJECT_ROOT)
flow = build_example_flow(PROJECT_ROOT, thread_registry=task_manager.registry)


def run_main_flow() -> bool:
    logger.info("=== automation script skeleton started ===")
    result = flow.run(FlowContext())

    if result.success:
        logger.info("=== automation script skeleton finished ===")
    else:
        logger.error("=== automation script skeleton failed: %s ===", result.reason)
    return result.success


if __name__ == "__main__":
    sys.exit(0 if run_main_flow() else 1)
