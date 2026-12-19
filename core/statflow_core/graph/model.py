"""Workflow model: nodes and edges forming a DAG."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Position(BaseModel):
    x: float = 0.0
    y: float = 0.0


class WorkflowNode(BaseModel):
    id: str = Field(min_length=1)
    type: str = Field(min_length=1, description="Node type id, e.g. explore.describe")
    params: dict[str, Any] = Field(default_factory=dict)
    position: Position = Field(default_factory=Position)
    label: str | None = None
    version: str | None = Field(default=None, description="Node version of the params (ADR 0023)")
    provenance: dict[str, Any] | None = Field(
        default=None, description="Who set each parameter ({param: {by: user|ai, at}}); never hashed"
    )


class WorkflowEdge(BaseModel):
    id: str | None = None
    source: str
    source_port: str
    target: str
    target_port: str


class Workflow(BaseModel):
    nodes: list[WorkflowNode] = Field(default_factory=list)
    edges: list[WorkflowEdge] = Field(default_factory=list)

    def node(self, node_id: str) -> WorkflowNode:
        for n in self.nodes:
            if n.id == node_id:
                return n
        raise KeyError(node_id)
