"""Study Mode data model (Phase 4, §14.1): one anonymous session per participant, saved as JSON.

No name or e-mail is stored anywhere: a generated participant code and broad profile bands only.
"""

from __future__ import annotations

import json
import secrets
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from statflow_core.paths import user_data_dir

CONDITIONS = ("statflow", "external")
SETS = ("A", "B")
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def new_participant_code() -> str:
    """An anonymous, untraceable code such as P-7KQ4M2."""
    return "P-" + "".join(secrets.choice(_CODE_ALPHABET) for _ in range(6))


def _known(cls: type, data: dict[str, Any]) -> dict[str, Any]:
    names = set(getattr(cls, "__dataclass_fields__", {}))
    return {k: v for k, v in data.items() if k in names}


@dataclass
class Profile:
    age_band: str = ""
    gender: str = ""
    field_of_study: str = ""
    stats_experience: str = ""  # none | some | good
    languages: list[str] = field(default_factory=list)
    consent: bool = False


@dataclass
class TaskRecord:
    task_id: str
    set: str = "A"
    started_at: str = ""
    finished_at: str = ""
    seconds: float = 0.0
    interactions: int = 0
    methods: list[str] = field(default_factory=list)
    result_hash: str = ""
    success: bool = False
    identical_rerun: bool | None = None


@dataclass
class Questionnaire:
    sus: list[int] = field(default_factory=list)  # 10 answers, 1..5
    tlx: dict[str, int] = field(default_factory=dict)  # 6 scales, 0..100
    transparency: list[int] = field(default_factory=list)  # 8 answers, 1..5
    quiz: list[int] = field(default_factory=list)  # 0/1 per item
    # the participant's own words: kept in the local session file only, never in the exported CSV
    quiz_answers: list[str] = field(default_factory=list)


@dataclass
class StudySession:
    participant: str = field(default_factory=new_participant_code)
    condition: str = "statflow"  # statflow | external
    set: str = "A"
    started_at: str = field(default_factory=now)
    finished_at: str = ""
    profile: Profile = field(default_factory=Profile)
    tasks: list[TaskRecord] = field(default_factory=list)
    questionnaire: Questionnaire = field(default_factory=Questionnaire)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> StudySession:
        q = d.get("questionnaire") or {}
        return cls(
            participant=str(d.get("participant") or new_participant_code()),
            condition=str(d.get("condition", "statflow")),
            set=str(d.get("set", "A")),
            started_at=str(d.get("started_at") or now()),
            finished_at=str(d.get("finished_at", "")),
            profile=Profile(**_known(Profile, d.get("profile") or {})),
            tasks=[TaskRecord(**_known(TaskRecord, t)) for t in d.get("tasks") or []],
            questionnaire=Questionnaire(**_known(Questionnaire, q)),
        )


def _safe_name(participant: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in participant) or "anonymous"


class SessionStore:
    """Sessions as JSON files under the user data directory (a crash does not lose them).

    A participant takes part in both conditions (within-subject design), so there is one file per
    participant **and** condition: ``P-7KQ4M2_statflow.json`` and ``P-7KQ4M2_external.json``.
    """

    def __init__(self, directory: Path | None = None):
        self.directory = directory or user_data_dir() / "study"

    def path(self, participant: str, condition: str = "") -> Path:
        suffix = f"_{_safe_name(condition)}" if condition else ""
        return self.directory / f"{_safe_name(participant)}{suffix}.json"

    def save(self, session: StudySession) -> Path:
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.path(session.participant, session.condition)
        path.write_text(json.dumps(session.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def load(self, participant: str, condition: str = "") -> StudySession:
        path = self.path(participant, condition)
        return StudySession.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def sessions(self) -> list[StudySession]:
        if not self.directory.is_dir():
            return []
        out = []
        for path in sorted(self.directory.glob("*.json")):
            try:
                out.append(StudySession.from_dict(json.loads(path.read_text(encoding="utf-8"))))
            except (ValueError, KeyError):
                continue  # an unrelated or damaged file is skipped, never fatal
        return out
