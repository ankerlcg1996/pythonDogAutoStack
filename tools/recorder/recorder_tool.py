from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class RecordedEvent:
    timestamp_ms: float
    event_type: str
    payload: dict[str, Any]


@dataclass(slots=True)
class RecorderSession:
    name: str
    started_at_ms: float = field(default_factory=lambda: time.time() * 1000)
    events: list[RecordedEvent] = field(default_factory=list)


class RecorderTool:
    """轻量级录制会话工具，用于记录动作、输入与截图线索。"""

    def start_session(self, name: str) -> RecorderSession:
        return RecorderSession(name=name)

    def record_mouse_event(self, session: RecorderSession, *, action: str, x: int, y: int, button: str = "left") -> None:
        session.events.append(RecordedEvent(time.time() * 1000, "mouse", {"action": action, "x": x, "y": y, "button": button}))

    def record_key_event(self, session: RecorderSession, *, action: str, key: str) -> None:
        session.events.append(RecordedEvent(time.time() * 1000, "keyboard", {"action": action, "key": key}))

    def record_capture_event(self, session: RecorderSession, *, path: str | Path, note: str = "") -> None:
        session.events.append(RecordedEvent(time.time() * 1000, "capture", {"path": str(path), "note": note}))

    def save_session(self, session: RecorderSession, path: str | Path) -> Path:
        target_path = Path(path).expanduser().resolve()
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(
            json.dumps(
                {
                    "name": session.name,
                    "started_at_ms": session.started_at_ms,
                    "events": [asdict(event) for event in session.events],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return target_path

    def load_session(self, path: str | Path) -> RecorderSession:
        target_path = Path(path).expanduser().resolve()
        raw = json.loads(target_path.read_text(encoding="utf-8"))
        return RecorderSession(
            name=raw["name"],
            started_at_ms=raw["started_at_ms"],
            events=[RecordedEvent(**event) for event in raw.get("events", [])],
        )

    def generate_step_draft(self, session: RecorderSession) -> list[str]:
        steps: list[str] = []
        for event in session.events:
            if event.event_type == "mouse":
                steps.append(f"mouse.{event.payload['action']}({event.payload['x']}, {event.payload['y']})")
            elif event.event_type == "keyboard":
                steps.append(f"keyboard.{event.payload['action']}('{event.payload['key']}')")
            elif event.event_type == "capture":
                steps.append(f"capture('{event.payload['path']}')")
        return steps
