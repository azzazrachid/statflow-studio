"""Local-only usage log (Phase 4, §14.2): HEART metrics for the thesis, never sent anywhere.

Off by default; the user turns it on, reads the summary, exports or clears it. No data values, file
names or question texts are ever recorded: only event names and small numbers.
"""

from __future__ import annotations

import csv
import io
import json
import statistics
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from statflow_core.paths import user_data_dir

NAME = r"[a-z][a-z0-9_.-]{0,40}"
MAX_BYTES = 5 * 1024 * 1024
KEEP_LINES = 5000


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _valid_name(text: str) -> bool:
    import re

    return bool(re.fullmatch(NAME, text))


def clean(event: str, props: dict[str, Any] | None = None) -> dict[str, Any]:
    """Keep only what may leave the workflow: a known-shaped name and flat small values."""
    if not _valid_name(event):
        raise ValueError(f"Invalid event name {event!r}")
    kept: dict[str, Any] = {}
    for key, value in (props or {}).items():
        if not _valid_name(key):
            continue
        small = isinstance(value, bool | int | float) or (isinstance(value, str) and len(value) <= 60)
        if small:
            kept[key] = value
    return kept


def summary(events: list[dict[str, Any]]) -> dict[str, Any]:
    """HEART-style counts: adoption (features), task success, time to first value, errors."""
    runs = [e for e in events if e["event"] == "run"]
    firsts = [
        float(e["props"]["ms"])
        for e in events
        if e["event"] == "first_result" and isinstance(e["props"].get("ms"), int | float)
    ]
    days = sorted({str(e["at"])[:10] for e in events})
    by_event: dict[str, int] = {}
    for e in events:
        by_event[e["event"]] = by_event.get(e["event"], 0) + 1
    return {
        "events": len(events),
        "days": len(days),
        "by_event": by_event,
        "features": sorted(by_event),
        "runs": len(runs),
        "runs_with_errors": sum(1 for e in runs if e["props"].get("errors")),
        "node_errors": sum(int(e["props"].get("errors", 0)) for e in runs),
        "median_time_to_first_value_ms": statistics.median(firsts) if firsts else None,
    }


class Telemetry:
    """The event log of one computer (``<user data>/telemetry``): settings, events, summary, export."""

    def __init__(self, directory: Path | None = None):
        self.directory = directory or user_data_dir() / "telemetry"

    @property
    def settings_path(self) -> Path:
        return self.directory / "settings.json"

    @property
    def events_path(self) -> Path:
        return self.directory / "events.jsonl"

    def enabled(self) -> bool:
        try:
            return bool(json.loads(self.settings_path.read_text(encoding="utf-8")).get("enabled"))
        except (OSError, ValueError):
            return False

    def set_enabled(self, enabled: bool) -> bool:
        self.directory.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text(json.dumps({"enabled": bool(enabled)}), encoding="utf-8")
        return self.enabled()

    def record(self, event: str, props: dict[str, Any] | None = None) -> dict[str, Any] | None:
        """Append one event when the log is on; a disabled log records nothing."""
        entry = {"at": _now(), "event": event, "props": clean(event, props)}
        if not self.enabled():
            return None
        self.directory.mkdir(parents=True, exist_ok=True)
        with self.events_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        if self.events_path.stat().st_size > MAX_BYTES:
            lines = self.events_path.read_text(encoding="utf-8").splitlines()[-KEEP_LINES:]
            self.events_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return entry

    def events(self) -> list[dict[str, Any]]:
        if not self.events_path.is_file():
            return []
        out = []
        for line in self.events_path.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if isinstance(e, dict) and "event" in e:
                out.append(
                    {"at": str(e.get("at", "")), "event": str(e["event"]), "props": e.get("props") or {}}
                )
        return out

    def summary(self) -> dict[str, Any]:
        return summary(self.events())

    def export(self, fmt: str = "jsonl") -> str:
        events = self.events()
        if fmt == "csv":
            buf = io.StringIO()
            writer = csv.DictWriter(buf, fieldnames=["at", "event", "props"])
            writer.writeheader()
            writer.writerows({**e, "props": json.dumps(e["props"], ensure_ascii=False)} for e in events)
            return buf.getvalue()
        return "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events)

    def clear(self) -> int:
        if not self.events_path.is_file():
            return 0
        n = len(self.events())
        self.events_path.unlink()
        return n
