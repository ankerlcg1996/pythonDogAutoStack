from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any


class LoggerTool:
    """统一日志工具，支持控制台与文件日志。"""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        self.base_dir = Path(base_dir or Path.cwd() / "temp" / "logs").resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def get_logger(self, name: str, *, file_name: str | None = None, level: int = logging.INFO) -> logging.Logger:
        logger = logging.getLogger(name)
        logger.setLevel(level)
        if not logger.handlers:
            stream_handler = logging.StreamHandler()
            stream_handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
            logger.addHandler(stream_handler)
        if file_name is not None:
            target_path = self.base_dir / file_name
            target_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler_exists = any(getattr(handler, "baseFilename", None) == str(target_path) for handler in logger.handlers)
            if not file_handler_exists:
                file_handler = logging.FileHandler(target_path, encoding="utf-8")
                file_handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
                logger.addHandler(file_handler)
        return logger

    def write_structured_event(self, file_name: str, event: dict[str, Any]) -> Path:
        target_path = self.base_dir / file_name
        target_path.parent.mkdir(parents=True, exist_ok=True)
        with target_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
        return target_path

    def log_action(self, logger: logging.Logger, action: str, **kwargs) -> None:
        logger.info("动作=%s | %s", action, ", ".join(f"{key}={value}" for key, value in kwargs.items()))

    def log_match(self, logger: logging.Logger, matcher: str, success: bool, **kwargs) -> None:
        logger.info("识别=%s | success=%s | %s", matcher, success, ", ".join(f"{key}={value}" for key, value in kwargs.items()))

    def log_error(self, logger: logging.Logger, message: str, **kwargs) -> None:
        logger.error("%s | %s", message, ", ".join(f"{key}={value}" for key, value in kwargs.items()))
