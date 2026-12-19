"""Discoveries: exploratory scan with Benjamini–Hochberg over every test run (ADR 0018)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from statflow_core import paths
from statflow_core.insights import discover
from statflow_core.stats.posthoc import adjust_p


@pytest.fixture(scope="module")
def students() -> pd.DataFrame:
    return pd.read_csv(paths.sample_data_dir() / "students.csv")


def test_students_discoveries_are_real_and_corrected(students):
    out = discover(students)
    assert 1 <= len(out["discoveries"]) <= 3
    assert out["tested"] >= 20
    for d in out["discoveries"]:
        assert d["exploratory"] is True
        assert d["p_adjusted"] < 0.05 and d["p_adjusted"] >= d["p"]
        assert d["node"]["type"].startswith("stats.")
        assert d["sentence"].startswith("Exploratory")


def test_adjusted_p_values_match_bh_over_all_tests(students):
    out = discover(students, limit=100)
    allp = [t["p"] for t in out["all_tests"]]
    adj = adjust_p(allp, "BH")
    by_key = {t["key"]: a for t, a in zip(out["all_tests"], adj, strict=True)}
    for d in out["discoveries"]:
        assert d["p_adjusted"] == pytest.approx(by_key[d["key"]], rel=1e-12)


def test_statistics_match_scipy(students):
    out = discover(students, limit=100)
    for d in out["discoveries"]:
        if d["kind"] == "correlation":
            a, b = d["variables"]
            sub = students[[a, b]].dropna()
            rho, p = stats.spearmanr(sub[a], sub[b])
            assert d["effect"]["value"] == pytest.approx(rho)
            assert d["p"] == pytest.approx(p)
        if d["kind"] == "difference" and d["test"] == "welch_t":
            y, g = d["variables"]
            sub = students[[y, g]].dropna()
            lv = sorted(sub[g].unique())
            t = stats.ttest_ind(sub[y][sub[g] == lv[0]], sub[y][sub[g] == lv[1]], equal_var=False)
            assert d["p"] == pytest.approx(t.pvalue)


def test_pure_noise_gives_no_discoveries():
    rng = np.random.default_rng(1)
    df = pd.DataFrame({f"noise_{chr(97 + i)}": rng.normal(size=200) for i in range(12)})
    df["grp"] = rng.choice(["a", "b", "c"], size=200)
    out = discover(df)
    assert out["tested"] == 66 + 12  # 12·11/2 correlations + 12 group comparisons
    assert out["discoveries"] == []


def test_items_of_the_same_scale_are_not_discoveries():
    rng = np.random.default_rng(2)
    base = rng.normal(size=300)
    df = pd.DataFrame({f"sat{i}": base + rng.normal(scale=0.5, size=300) for i in range(1, 4)})
    out = discover(df)
    assert out["tested"] == 0 and out["discoveries"] == []


def test_sentences_in_french_and_arabic(students):
    fr = discover(students, language="fr")["discoveries"][0]["sentence"]
    ar = discover(students, language="ar")["discoveries"][0]["sentence"]
    assert fr.startswith("Exploratoire") and ar.startswith("استكشافي")


def test_discover_endpoint():
    from fastapi.testclient import TestClient

    from statflow_core.api.app import create_app

    client = TestClient(create_app())
    wf = {
        "nodes": [{"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}],
        "edges": [],
    }
    res = client.post("/api/insights/discover", json={"workflow": wf, "node_id": "r"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["discoveries"] and "all_tests" not in body
    bad = client.post("/api/insights/discover", json={"workflow": wf, "node_id": "missing"})
    assert bad.status_code == 422
