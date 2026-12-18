"""Runtime types shared by node implementations."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class NodeError(Exception):
    """A user-facing error: what happened, why, and how to fix it.

    Node implementations raise this instead of generic exceptions so the UI can show a plain-language
    message and a Fix suggestion (simplicity contract, rule 7).
    """

    def __init__(self, message: str, *, why: str = "", fix: str = "", code: str = "node_error") -> None:
        super().__init__(message)
        self.message = message
        self.why = why
        self.fix = fix
        self.code = code

    def to_dict(self) -> dict[str, str]:
        return {"message": self.message, "why": self.why, "fix": self.fix, "code": self.code}


@dataclass
class NodeContext:
    """Information a node may need besides its inputs and parameters."""

    node_id: str
    manifest_dir: Path
    data_dir: Path
    manifest: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def interpret(self, **values: Any) -> str:
        """Fill the manifest's interpretation_template with real outputs only."""
        from statflow_core.reports.interpret import render_interpretation

        template = self.manifest.get("interpretation_template", "")
        return render_interpretation(template, values) if template else ""
