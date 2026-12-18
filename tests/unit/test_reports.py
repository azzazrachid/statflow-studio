"""Report documents: structure, formats (HTML / Word / PDF) in en / fr / ar, and the export API."""

from __future__ import annotations

import base64
import io
import struct
import zlib

import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.nodes.registry import get_registry
from statflow_core.reports.document import build_document, cell
from statflow_core.reports.render import render

from ..conftest import wf

WF = wf(
    [
        {"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
        {"id": "f", "type": "prep.filter", "params": {"condition": "age >= 19"}},
        {
            "id": "tt",
            "type": "stats.t_test_independent",
            "params": {"outcome": "final_grade", "group": "tutoring"},
        },
        {"id": "an", "type": "stats.anova_oneway", "params": {"outcome": "final_grade", "group": "track"}},
        {"id": "box", "type": "viz.box_plot", "params": {"column": "final_grade", "group": "track"}},
    ],
    [
        ("read", "table", "f", "table"),
        ("f", "table", "tt", "table"),
        ("f", "table", "an", "table"),
        ("f", "table", "box", "table"),
    ],
)


def _png() -> str:
    """A valid 1 × 1 PNG (what the UI sends for a chart)."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    raw = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    raw += chunk(b"IDAT", zlib.compress(b"\x00\x00\x72\xb2")) + chunk(b"IEND", b"")
    return base64.b64encode(raw).decode()


@pytest.fixture(scope="module")
def results():
    return Executor(get_registry(), OutputCache()).run(Workflow.model_validate(WF))


def test_document_sections_and_numbers_come_from_nodes(results):
    doc = build_document(WF, results, title="Tutoring", charts={"box": [_png()]})
    headings = [b.text for b in doc.blocks if b.kind == "heading" and b.level == 1]
    assert headings == [
        "Key findings",
        "Data",
        "Results",
        "Methods",
        "References",
        "Appendix: workflow steps",
    ]
    tt = results["tt"].outputs["report"]
    texts = " ".join(b.text for b in doc.blocks) + " ".join(i for b in doc.blocks for i in b.items)
    assert tt.answer in texts and tt.technical in texts
    assert any(b.kind == "image" for b in doc.blocks)
    table = next(b for b in doc.blocks if b.kind == "table" and "Welch" in b.text)
    assert cell(tt.values["p"], "p") in table.rows[0]
    refs = next(b for b in doc.blocks if b.style == "references").items
    assert refs == sorted(refs, key=str.casefold) and any(r.startswith("Welch, B. L.") for r in refs)
    steps = next(b for b in doc.blocks if b.style == "steps").items
    assert steps[0].startswith("1. Read CSV (File: students.csv")


def test_beginner_level_hides_technical_text(results):
    doc = build_document(WF, results, level="beginner")
    tt = results["tt"].outputs["report"]
    assert tt.technical not in " ".join(b.text for b in doc.blocks)


@pytest.mark.parametrize("lang", ["en", "fr", "ar"])
@pytest.mark.parametrize("fmt", ["html", "docx", "pdf"])
def test_every_format_renders(results, lang, fmt):
    doc = build_document(
        WF, results, title="Rapport é تقرير", author="Manel", language=lang, charts={"box": [_png()]}
    )
    data = render(doc, fmt)
    if fmt == "html":
        page = data.decode("utf-8")
        assert ('dir="rtl"' in page) == (lang == "ar") and "Rapport é تقرير" in page
    elif fmt == "docx":
        from docx import Document

        d = Document(io.BytesIO(data))
        text = "\n".join(p.text for p in d.paragraphs)
        assert "Rapport é تقرير" in text and len(d.tables) >= 2 and len(d.inline_shapes) == 1
    else:
        assert data.startswith(b"%PDF-") and len(data) > 5000


def test_export_api_returns_files_and_writes_paths(odd_dir):
    c = TestClient(create_app(token=""))
    body = c.post(
        "/api/export/report", json={"workflow": WF, "format": "html", "title": "Mon rapport"}
    ).json()
    assert body["filename"] == "Mon_rapport.html" and base64.b64decode(body["content_base64"]).startswith(
        b"<!DOCTYPE html>"
    )
    target = odd_dir / "rapport final.docx"
    body = c.post("/api/export/report", json={"workflow": WF, "format": "docx", "path": str(target)}).json()
    assert target.is_file() and body["bytes"] == target.stat().st_size
    code = c.post("/api/export/code", json={"workflow": WF, "language": "r", "title": "Analyse"}).json()
    assert code["filename"] == "Analyse.R" and "t.test(" in code["content"]
    assert c.post("/api/export/report", json={"workflow": WF, "format": "odt"}).status_code == 422
