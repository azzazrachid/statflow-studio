"""Story Mode: sentences come from executed nodes or from the user, and change with the audience."""

from __future__ import annotations

import re

import pytest

from statflow_core.graph import Workflow
from statflow_core.stats.report import Report
from statflow_core.story import AUDIENCES, SECTIONS, build_story, to_html

STEPS = {
    "tt": ("stats.t_test_independent", {"outcome": "final_grade", "group": "tutoring"}),
    "an": ("stats.anova_oneway", {"outcome": "final_grade", "group": "track"}),
    "co": ("stats.correlation", {"columns": ["study_hours", "final_grade"]}),
    "h": ("viz.histogram", {"column": "final_grade"}),
}


def workflow(steps=STEPS):
    nodes = [{"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}]
    nodes += [{"id": k, "type": t, "params": p} for k, (t, p) in steps.items()]
    edges = [{"source": "r", "source_port": "table", "target": k, "target_port": "table"} for k in steps]
    return Workflow.model_validate({"nodes": nodes, "edges": edges})


@pytest.fixture
def run(executor):
    wf = workflow()
    return wf, executor.run(wf)


def report(results, nid) -> Report:
    return next(v for v in results[nid].outputs.values() if isinstance(v, Report))


def test_story_has_six_parts_linked_to_nodes(run):
    wf, results = run
    s = build_story(wf, results, audience="manager", context="Our tutoring programme.")
    assert [sec.id for sec in s.sections] == list(SECTIONS)
    # the strongest clear result is chosen: the smallest p below .05
    ps = {k: report(results, k).values["p"] for k in ("tt", "an", "co")}
    assert s.main == min((p, k) for k, p in ps.items() if p < 0.05)[1]
    by = {sec.id: sec.sentences for sec in s.sections}
    assert by["context"][0].text == "Our tutoring programme." and by["context"][0].node is None
    assert by["context"][1].node == "r" and "300 records" in by["context"][1].text
    assert by["finding"][0].text == report(results, s.main).answer and by["finding"][0].node == s.main
    for sec in s.sections:
        for sent in sec.sentences:
            if sent.node and sent.node != "r":
                vals = report(results, sent.node).values
                assert all(k in vals for k in sent.keys)
    assert s.charts == ["h"]
    assert {c["id"] for c in s.candidates} == {"tt", "an", "co"}


def test_every_number_in_the_story_comes_from_the_node(run):
    wf, results = run
    for aud in AUDIENCES:
        s = build_story(wf, results, audience=aud, main="tt")
        rep = report(results, "tt")
        text = " ".join(x.text for sec in s.sections for x in sec.sentences if x.node == "tt")
        allowed = rep.answer + rep.explanation + rep.technical + " ".join(rep.warnings) + " 290 300 0 1 2 3"
        allowed += " ".join(f"{v:.2f}" for v in rep.values.values() if isinstance(v, float))
        allowed += " ".join(str(int(v)) for v in rep.values.values() if isinstance(v, int | float))
        allowed += f" {int(rep.values['n_a'] + rep.values['n_b'])}"
        for num in re.findall(r"\d+(?:\.\d+)?", text):
            assert num in allowed, (aud, num)


def test_audience_changes_the_evidence(run):
    wf, results = run
    ev = {
        aud: [
            x.text
            for x in next(
                sec
                for sec in build_story(wf, results, audience=aud, main="tt").sections
                if sec.id == "evidence"
            ).sentences
        ]
        for aud in AUDIENCES
    }
    rep = report(results, "tt")
    assert rep.technical in ev["teacher"] and any("Assumption checks" in x for x in ev["teacher"])
    assert rep.technical not in ev["manager"] and rep.explanation in ev["manager"]
    assert len(ev["executive"]) == 1 and "Cohen's d" in ev["executive"][0]
    assert "Cohen" not in ev["public"][0] and "cases" in ev["public"][0]


def test_user_choices_and_honest_wording(run):
    wf, results = run
    s = build_story(wf, results, main="an", question="Do tracks differ?", action="Keep all three tracks.")
    by = {sec.id: sec.sentences for sec in s.sections}
    assert (
        s.main == "an" and by["question"][0].text == "Do tracks differ?" and not by["question"][0].suggested
    )
    assert by["action"][0].text == "Keep all three tracks."
    if report(results, "an").values["p"] >= 0.05:
        assert "not proof that there is none" in by["implication"][0].text
    co = {sec.id: sec.sentences for sec in build_story(wf, results, main="co").sections}
    if report(results, "co").values["p"] < 0.05:
        assert any("not a cause" in x.text for x in co["implication"])
    assert co["action"][0].suggested


def test_story_without_results(executor):
    wf = workflow({"h": STEPS["h"]})
    s = build_story(wf, executor.run(wf), language="fr")
    assert s.main is None and "Pas encore" in s.sections[2].sentences[0].text


def test_html_export_escapes_rtl_and_removable_footer(run):
    wf, results = run
    s = build_story(wf, results, language="ar", context="<script>x</script>")
    page = to_html(s, {"h": ["iVBORw0KGgo="]}, chart_titles={"h": "Histogram"})
    assert 'dir="rtl"' in page and "&lt;script&gt;" in page and "<script>" not in page
    assert "data:image/png;base64,iVBORw0KGgo=" in page and 'id="statflow-footer"' in page
    assert "statflow-footer" not in to_html(s, footer=False)
