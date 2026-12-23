"""The study's own analysis project (Phase 4): merged data → paired tests → Holm correction.

Built from the exported columns, so it always matches the data: one row per participant and condition,
pivoted to one row per participant, then a paired t-test and a Wilcoxon test for each outcome (SUS,
NASA-TLX, transparency, total task time) and one Holm correction over the eight p-values. The R script
is generated from the same workflow by the code generator, never written by hand.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from statflow_core import codegen
from statflow_core.graph import Workflow
from statflow_core.graph.model import Position, WorkflowEdge, WorkflowNode
from statflow_core.project.sflow import ProjectFile, save_project
from statflow_core.study.export import write_exports
from statflow_core.study.models import StudySession

# (short name, merged column, label)
OUTCOMES: tuple[tuple[str, str, str], ...] = (
    ("sus", "sus_score", "SUS score"),
    ("tlx", "tlx_mean", "NASA-TLX"),
    ("transparency", "transparency_mean", "Transparency"),
    ("time", "total_seconds", "Total task time"),
)


def _node(node_id: str, node_type: str, params: dict[str, Any], x: float, y: float, label: str):
    return WorkflowNode(id=node_id, type=node_type, params=params, position=Position(x=x, y=y), label=label)


def _edge(source: str, source_port: str, target: str, target_port: str) -> WorkflowEdge:
    return WorkflowEdge(
        id=f"e_{source}_{source_port}_{target}_{target_port}",
        source=source,
        source_port=source_port,
        target=target,
        target_port=target_port,
    )


def analysis_workflow() -> Workflow:
    nodes = [_node("read", "io.read_csv", {"path": "study_merged.csv"}, 0, 0, "Study data")]
    edges: list[WorkflowEdge] = []
    reports: list[str] = []
    y = -240.0
    for key, column, label in OUTCOMES:
        wide = f"wide_{key}"
        nodes.append(
            _node(
                wide,
                "prep.pivot_wider",
                {
                    "id_columns": ["participant"],
                    "names_from": "condition",
                    "values_from": column,
                    "aggregate": "first",
                },
                320,
                y,
                f"{label} per condition",
            )
        )
        edges.append(_edge("read", "table", wide, "table"))
        for kind, node_type, title in (
            ("paired", "stats.t_test_paired", f"Paired t-test: {label}"),
            ("wilcoxon", "stats.wilcoxon", f"Wilcoxon: {label}"),
        ):
            node_id = f"{kind}_{key}"
            nodes.append(
                _node(node_id, node_type, {"first": "external", "second": "statflow"}, 640, y, title)
            )
            edges.append(_edge(wide, "table", node_id, "table"))
            reports.append(node_id)
            y += 90
        y += 160
    nodes.append(
        _node(
            "describe",
            "explore.describe",
            {"columns": ["sus_score", "tlx_mean", "transparency_mean", "total_seconds"]},
            320,
            y,
            "Descriptives",
        )
    )
    edges.append(_edge("read", "table", "describe", "table"))
    nodes.append(_node("adjust", "stats.adjust_p", {"method": "holm"}, 960, 0, "Holm correction"))
    for i, node_id in enumerate(reports, 1):
        edges.append(_edge(node_id, "report", "adjust", f"test_{i}"))
    return Workflow(nodes=nodes, edges=edges)


def analysis_project() -> ProjectFile:
    return ProjectFile(
        title="Study analysis",
        workflow=analysis_workflow(),
        ui={"description": "Paired comparison of the two conditions, with Holm correction."},
    )


def build_analysis_project(sessions: list[StudySession], directory: Path) -> dict[str, Any]:
    """Write the merged CSV, the analysis project and its R script into ``directory``."""
    if not sessions:
        raise ValueError("No study session to analyse.")
    directory.mkdir(parents=True, exist_ok=True)
    paths = write_exports(sessions, directory)
    project = analysis_project()
    project_path = directory / "study_analysis.sflow"
    save_project(project, project_path)
    r_script = codegen.export(project.workflow, "r", title="Study analysis")
    r_path = directory / "study_analysis.R"
    r_path.write_text(r_script, encoding="utf-8")
    return {
        "directory": directory,
        "merged": paths["merged"],
        "project_path": project_path,
        "r_path": r_path,
        "project": project,
        "r_script": r_script,
    }
