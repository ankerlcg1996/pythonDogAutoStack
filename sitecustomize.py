from __future__ import annotations

import sys
from pathlib import Path


def _safe_resolve(path_text: str) -> str:
    try:
        return str(Path(path_text).resolve()).lower()
    except Exception:
        return path_text.lower()


PROJECT_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT_TEXT = str(PROJECT_ROOT).lower()
PACKAGE_ROOTS = {
    str((PROJECT_ROOT / "app").resolve()).lower(),
    str((PROJECT_ROOT / "core").resolve()).lower(),
    str((PROJECT_ROOT / "tools").resolve()).lower(),
    str((PROJECT_ROOT / "src").resolve()).lower(),
}


def _cleanup_source_roots() -> None:
    if not any(_safe_resolve(path_item) == PROJECT_ROOT_TEXT for path_item in sys.path if path_item):
        return

    cleaned = []
    for path_item in sys.path:
        if not path_item:
            cleaned.append(path_item)
            continue
        if _safe_resolve(path_item) in PACKAGE_ROOTS:
            continue
        cleaned.append(path_item)
    sys.path[:] = cleaned


_cleanup_source_roots()

# Ensure stdlib threading is cached before third-party startup code runs.
import threading  # noqa: E402,F401
