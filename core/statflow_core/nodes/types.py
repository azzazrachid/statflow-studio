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
    # values the interpretation template was filled with: kept (not sent to the UI) so the same
    # sentences can be rendered again in another language without re-running the node
    template_values: dict[str, Any] | None = None

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def interpret(self, **values: Any) -> str:
        """Fill the manifest's interpretation_template with real outputs only."""
        from statflow_core.reports.interpret import render_interpretation

        template = self.manifest.get("interpretation_template", "")
        if isinstance(template, dict):
            return self.interpret_layers(**values)["answer"]
        self.template_values = values
        return render_interpretation(template, values) if template else ""

    def interpret_layers(self, **values: Any) -> dict[str, str]:
        """Three layers (answer, explanation, technical) from a structured interpretation_template."""
        from statflow_core.reports.interpret import render_interpretation

        template = self.manifest.get("interpretation_template") or {}
        if isinstance(template, str):
            template = {"answer": template}
        self.template_values = values
        return {
            layer: render_interpretation(template[layer], values) if template.get(layer) else ""
            for layer in ("answer", "explanation", "technical")
        }

    def report(
        self,
        *,
        title: str,
        method: str,
        values: dict[str, Any],
        template_values: dict[str, Any] | None = None,
        **parts: Any,
    ) -> Any:
        """Build a three-layer :class:`~statflow_core.stats.report.Report` for a ``report_block`` port."""
        from statflow_core.stats.report import Report

        layers = self.interpret_layers(**{**values, **(template_values or {})})
        report = Report(
            title=title,
            method=method,
            values=values,
            answer=layers["answer"],
            explanation=layers["explanation"],
            technical=layers["technical"],
            **parts,
        )
        report.warnings = self.warnings  # same list: warnings added later still appear
        report.citations = list(self.manifest.get("citations", []))
        self.extra["interpretation"] = layers["answer"]
        self.extra["status"] = report.overall_status()
        return report
