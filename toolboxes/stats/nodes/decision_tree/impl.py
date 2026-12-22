"""stats.decision_tree — CART classification tree, readable leaf rules, importance, optional hold-out."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import require
from statflow_core.stats.report import Check, Table

MAX_CLASSES = 20


def design(df: pd.DataFrame, predictors: list[str], categorical: list[str]) -> pd.DataFrame:
    """Numeric predictors as they are; text columns and listed codes one-hot encoded."""
    parts = []
    for c in predictors:
        s = df[c]
        if c in categorical or not pd.api.types.is_numeric_dtype(s):
            dummies = pd.get_dummies(s.astype("string").fillna("(missing)"), prefix=c, dtype=float)
            parts.append(dummies)
        else:
            parts.append(s.astype(float).rename(c))
    return pd.concat(parts, axis=1)


def rules(model: Any, feature_names: list[str], classes: list[str]) -> list[dict[str, Any]]:
    """One row per leaf: the if/then path, its cases and its predicted class."""
    t = model.tree_
    rows: list[dict[str, Any]] = []

    def walk(node: int, path: list[str]) -> None:
        if t.children_left[node] == t.children_right[node]:
            n = int(t.n_node_samples[node])
            counts = np.asarray(t.value[node][0], dtype=float)
            cls = int(np.argmax(counts))
            rows.append(
                {
                    "rule": " and ".join(path) or "every case",
                    "n": n,
                    "predicted": classes[cls],
                    # scikit-learn stores the class distribution (proportions in recent versions)
                    "share": float(counts[cls] / counts.sum()) if counts.sum() else 0.0,
                }
            )
            return
        name = feature_names[t.feature[node]]
        thr = float(t.threshold[node])
        walk(t.children_left[node], [*path, f"{name} <= {thr:.3g}"])
        walk(t.children_right[node], [*path, f"{name} > {thr:.3g}"])

    walk(0, [])
    return rows


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split
    from sklearn.tree import DecisionTreeClassifier

    df = inputs["table"]
    outcome = params["outcome"]
    predictors = list(params["predictors"] or [])
    require(df, outcome, "outcome")
    for c in predictors:
        require(df, c, "predictor")
    if outcome in predictors:
        raise NodeError(
            f"The outcome {outcome} is also a predictor.",
            why="A variable cannot predict itself: the tree would be trivial.",
            fix="Remove the outcome from the predictors.",
            code="outcome_in_predictors",
        )
    used = [outcome, *predictors]
    d = df[used].dropna()
    dropped = len(df) - len(d)
    if dropped:
        ctx.warn(f"{dropped} row(s) with a missing value were left out.")
    y = d[outcome].astype(str)
    classes = sorted(y.unique())
    if len(classes) < 2:
        raise NodeError(
            f"The outcome {outcome} has only one value.",
            why="A classification tree needs at least two outcome values.",
            fix="Choose another outcome column.",
            code="constant_outcome",
        )
    if len(classes) > MAX_CLASSES:
        raise NodeError(
            f"The outcome {outcome} has {len(classes)} different values.",
            why="That is a numeric outcome: a classification tree would have one class per value.",
            fix="Use a regression (or group the values into a few categories first).",
            code="too_many_classes",
        )
    X = design(d[predictors], predictors, list(params["categorical"] or []))
    n = len(d)
    counts = y.value_counts()
    min_class = int(counts.min())
    criterion, depth_max = params["criterion"], int(params["max_depth"])
    min_split, min_leaf = int(params["min_samples_split"]), int(params["min_samples_leaf"])
    alpha, seed = float(params["ccp_alpha"]), int(params["seed"])
    weight = "balanced" if params["class_weight"] == "balanced" else None

    def make() -> Any:
        return DecisionTreeClassifier(
            criterion=criterion,
            max_depth=depth_max,
            min_samples_split=min_split,
            min_samples_leaf=min_leaf,
            ccp_alpha=alpha,
            class_weight=weight,
            random_state=seed,
        )

    model = make().fit(X, y)
    pred = model.predict(X)
    accuracy = float(accuracy_score(y, pred))
    baseline = float(counts.max() / n)
    n_test = test_pct = accuracy_test = None
    if params["validation"] == "split":
        stratify = y if min_class >= 2 else None
        X_tr, X_te, y_tr, y_te = train_test_split(
            X, y, test_size=float(params["test_size"]), random_state=seed, stratify=stratify
        )
        held = make().fit(X_tr, y_tr)
        accuracy_test = float(accuracy_score(y_te, held.predict(X_te)))
        n_test, test_pct = len(y_te), 100 * accuracy_test
    leaves = rules(model, list(X.columns), list(model.classes_))
    imp = dict(zip(X.columns, (float(v) for v in model.feature_importances_), strict=True))
    # importances of one-hot columns add up to their source variable
    by_var = {v: sum(w for c, w in imp.items() if c == v or c.startswith(v + "_")) for v in predictors}
    top_feature = max(by_var, key=lambda v: by_var[v])
    top_importance = by_var[top_feature]
    depth = int(model.get_depth())
    first = model.tree_
    root = (
        f"{X.columns[first.feature[0]]} <= {float(first.threshold[0]):.3g}"
        if depth
        else "no split (the tree is one leaf)"
    )
    # leakage heuristic: one predictor alone almost determines the outcome
    suspicious = []
    for v in predictors:
        s = d[v]
        if pd.api.types.is_numeric_dtype(s) and s.nunique() > 1:
            r = float(np.corrcoef(s.astype(float), pd.factorize(y)[0])[0, 1]) if len(classes) == 2 else 0.0
            if abs(r) > 0.98:
                suspicious.append(f"{v} (r = {r:.2f})")
    values: dict[str, Any] = {
        "n": n,
        "leaves": len(leaves),
        "depth": depth,
        "accuracy": accuracy,
        "baseline": baseline,
        "top_importance": top_importance,
    }
    if accuracy_test is not None:
        values["accuracy_test"] = accuracy_test
        values["n_test"] = n_test
    for v in predictors:
        values[f"importance.{v}"] = by_var[v]
    checks = [
        Check(
            "enough_cases",
            "Enough cases",
            "green" if n >= 100 else "amber" if n >= 30 else "red",
            f"{n} cases with complete data.",
            "Trees are unstable with few cases." if n < 30 else "",
        ),
        Check(
            "class_sizes",
            "Enough cases per outcome value",
            "green" if min_class >= 5 else "amber",
            f"Smallest group: {min_class} case(s) of {counts.idxmin()}.",
            "Rare values may be missed; consider class weights." if min_class < 5 else "",
        ),
        Check(
            "possible_leakage",
            "Predictors known before the outcome",
            "amber" if suspicious else "green",
            f"Almost determines the outcome: {', '.join(suspicious)}."
            if suspicious
            else "No predictor alone almost determines the outcome.",
            "Check that it is measured before the outcome; otherwise the tree just repeats it."
            if suspicious
            else "",
        ),
        Check(
            "overfitting",
            "Tested on new cases",
            "green" if test_pct is not None else "grey",
            f"Accuracy on held-out cases: {test_pct:.0f} %."
            if test_pct is not None
            else "Not tested on new cases: the accuracy below is on the same data the tree learned from.",
            "" if test_pct is not None else "Choose Train/test split in the settings to check overfitting.",
        ),
    ]
    report = ctx.report(
        title=f"Decision tree: {outcome}",
        method=f"Classification tree (CART, {criterion})",
        values=values,
        template_values={
            "outcome": outcome,
            "top_feature": top_feature,
            "metric_pct": 100 * accuracy,
            "baseline_pct": 100 * baseline,
            "test_pct": test_pct,
            "n_test": n_test,
            "root": root,
            "used": ", ".join(v for v in predictors if by_var[v] > 0) or "no variable",
            "leaves": len(leaves),
            "min_leaf": min_leaf,
            "criterion": criterion,
            "max_depth": depth_max,
            "pruning": "none" if alpha == 0 else f"{alpha:g}",
            "depth": depth,
            "n": n,
        },
        tables=[
            Table(
                "Leaves (rules)",
                [
                    ("rule", "Rule", "text"),
                    ("n", "Cases", "int"),
                    ("predicted", "Predicted", "text"),
                    ("share", "Purity", "bounded"),
                ],
                leaves,
            ),
            Table(
                "Variable importance",
                [("variable", "Variable", "text"), ("importance", "Importance", "bounded")],
                [{"variable": v, "importance": w} for v, w in sorted(by_var.items(), key=lambda x: -x[1])],
                note="Gini importance summed over a variable's one-hot columns; "
                "it favours variables with many values.",
            ),
        ],
        checks=checks,
    )
    data = d.reset_index(drop=True)
    data["predicted"] = pred
    proba = model.predict_proba(X)
    data["probability"] = proba[np.arange(len(pred)), np.argmax(proba, axis=1)]
    return {"report": report, "table": pd.DataFrame(leaves), "data": data}
