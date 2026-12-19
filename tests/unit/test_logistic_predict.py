"""Logistic regression Predict mode (brief §5.5): parity, no leakage, reproducibility, constraints."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.nodes.registry import get_registry
from statflow_core.nodes.validation import validate_params
from statflow_core.stats.predict import run_predict

REG = get_registry()
MTCARS = Path(__file__).parents[1] / "reference" / "datasets" / "mtcars.csv"


class Ctx:
    def __init__(self):
        self.warnings: list[str] = []

    def warn(self, m):
        self.warnings.append(m)


def _wf(path, params):
    return Workflow.model_validate(
        {
            "nodes": [
                {"id": "r", "type": "io.read_csv", "params": {"path": str(path)}},
                {"id": "l", "type": "stats.logistic_regression", "params": params},
            ],
            "edges": [{"source": "r", "source_port": "table", "target": "l", "target_port": "table"}],
        }
    )


def test_unpenalised_coefficients_match_statsmodels():
    df = pd.read_csv(MTCARS)
    params = {"validation": "cv", "folds": 4, "penalty": "none", "standardize": False, "max_iter": 10000}
    r = run_predict(df, "vs", ["mpg", "wt"], params, Ctx())
    fit = sm.Logit(df["vs"], sm.add_constant(df[["mpg", "wt"]])).fit(disp=False, tol=1e-12)
    got = [row["coefficient"] for row in r["coef_rows"]]
    np.testing.assert_allclose(got, fit.params.to_numpy(), rtol=1e-4)


def test_preprocessing_is_learned_on_training_rows_only():
    """Changing test rows must not change anything learned: training probabilities stay identical."""
    rng = np.random.default_rng(7)
    n = 200
    df = pd.DataFrame({"x": rng.normal(size=n), "g": rng.choice(["a", "b", "c"], n)})
    df["y"] = np.where(df["x"] + rng.normal(size=n) > 0, "yes", "no")
    params = {
        "validation": "split",
        "test_size": 0.25,
        "seed": 3,
        "missing": "impute",
        "threshold_rule": "youden",
    }
    first = run_predict(df, "y", ["x", "g"], params, Ctx())
    test_rows = first["data"].index[first["data"]["set"] == "test"]
    changed = df.copy()
    changed.loc[test_rows, "x"] = changed.loc[test_rows, "x"] * 100 + 50  # extreme values, only in test rows
    changed.loc[test_rows[:5], "x"] = np.nan
    changed.loc[test_rows[5:10], "g"] = "unseen"
    second = run_predict(changed, "y", ["x", "g"], params, Ctx())
    col = "probability_yes"
    train = first["data"]["set"] == "train"
    np.testing.assert_allclose(second["data"].loc[train, col], first["data"].loc[train, col])
    assert second["threshold"] == first["threshold"]
    assert second["coef_rows"] == first["coef_rows"]


def test_same_seed_same_result_and_test_rows_reported(odd_dir):
    rng = np.random.default_rng(11)
    df = pd.DataFrame({"âge": rng.normal(40, 10, 150), "revenu": rng.normal(size=150)})
    df["achat"] = np.where(df["revenu"] + rng.normal(size=150) > 0.3, "oui", "non")
    path = odd_dir / "données clients.csv"
    df.to_csv(path, index=False)
    params = {"outcome": "achat", "predictors": ["âge", "revenu"], "mode": "predict", "event": "oui"}
    a = Executor(REG, OutputCache()).run(_wf(path, params))["l"]
    b = Executor(REG, OutputCache()).run(_wf(path, params))["l"]
    assert a.status == "done", a.error
    va, vb = a.outputs["report"].values, b.outputs["report"].values
    assert va == vb and va["n_test"] == 30 and va["n_train"] == 120
    assert va["tp"] + va["fn"] + va["fp"] + va["tn"] == 30
    assert 0 <= va["auc_low"] <= va["auc"] <= va["auc_high"] <= 1
    assert len(a.outputs["report"].charts) == 2  # ROC and calibration
    other_seed = Executor(REG, OutputCache()).run(_wf(path, {**params, "seed": 1}))["l"]
    assert other_seed.outputs["report"].values != va
    fr = Executor(REG, OutputCache()).run(_wf(path, params), language="fr")["l"]
    assert "AUC" in fr.outputs["report"].answer and "plis" not in fr.outputs["report"].answer


def test_explain_mode_is_unchanged_by_default(odd_dir):
    res = Executor(REG, OutputCache()).run(
        _wf("sample://students.csv", {"outcome": "tutoring", "predictors": ["study_hours"]})
    )["l"]
    assert res.status == "done" and "p" in res.outputs["report"].values


def test_l1_needs_a_compatible_solver():
    m = REG.get("stats.logistic_regression")
    base = {"outcome": "y", "predictors": ["x"], "mode": "predict", "penalty": "l1"}
    issues = validate_params(m, {**base, "solver": "lbfgs"})
    assert [i.param for i in issues if i.code == "constraint"] == ["solver"]
    assert not [i for i in validate_params(m, {**base, "solver": "saga"}) if i.code == "constraint"]
    assert not [
        i
        for i in validate_params(m, {**base, "solver": "lbfgs", "mode": "explain"})
        if i.code == "constraint"
    ]


def test_rare_events_and_folds_guard():
    rng = np.random.default_rng(5)
    df = pd.DataFrame({"x": rng.normal(size=100)})
    df["y"] = ["e"] * 3 + ["n"] * 97
    from statflow_core.nodes.types import NodeError

    with pytest.raises(NodeError) as err:
        run_predict(df, "y", ["x"], {"validation": "cv", "folds": 5}, Ctx())
    assert err.value.code == "too_many_folds"
    df["y"] = ["e"] * 8 + ["n"] * 92
    r = run_predict(df, "y", ["x"], {"validation": "cv", "folds": 4}, Ctx())
    assert next(c for c in r["checks"] if c.id == "rare_events").status == "amber"
