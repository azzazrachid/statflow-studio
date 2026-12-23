"""Metadata of one StatFlow Hub workflow package (a .sflow project plus what a user needs to choose it)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

BADGES = ("official", "verified", "community")


@dataclass
class HubWorkflow:
    id: str
    title: str
    description: str = ""
    category: str = "general"
    methods: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    author: str = ""
    version: str = "1.0.0"
    min_app_version: str = ""
    example_data: str = ""
    expected_outputs: list[str] = field(default_factory=list)
    badges: list[str] = field(default_factory=list)
    file: str = ""  # the .sflow, relative to where the package comes from
    installed: bool = False
    installed_at: str = ""
    path: str = ""  # resolved on the engine, never sent to the interface

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("path", None)
        d.pop("file", None)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> HubWorkflow:
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**known)
