from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from .config import ensure_parent_dir


class RunLogger:
    """Lightweight JSON logger for agent steps."""

    def __init__(self) -> None:
        self.events: List[Dict[str, Any]] = []

    def log(self, event_type: str, payload: Dict[str, Any]) -> None:
        self.events.append(
            {
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "type": event_type,
                "payload": payload,
            }
        )

    def dump(self, path: str | Path) -> None:
        ensure_parent_dir(path)
        with Path(path).open("w", encoding="utf-8") as f:
            json.dump(self.events, f, indent=2)