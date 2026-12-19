"""Code inspector (brief §6, ADR 0024): executed code is the file that runs; generated code follows
the settings."""

from __future__ import annotations

import hashlib
import importlib

from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.codegen.inspect import code_view
from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.nodes.registry import NodeRegistry, get_registry
from statflow_core.paths import toolbox_dirs

REG = get_registry()


def _wf(params: dict, node_type: str = "stats.logistic_regression") -> Workflow:
    return Workflow.model_validate(
        {
            "nodes": [
                {"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
                {"id": "n", "type": node_type, "params": params},
            ],
            "edges": [{"source": "r", "source_port": "table", "target": "n", "target_port": "table"}],
        }
    )


def test_executed_code_is_the_file_the_engine_imports():
    params = {"outcome": "tutoring", "predictors": ["math_score"], "mode": "predict"}
    view = code_view(_wf(params), "n", REG)
    manifest = REG.get("stats.logistic_regression")
    module = manifest.module()
    with open(module.__file__, encoding="utf-8") as f:
        loaded = f.read()
    node_file = view["executed"]["files"][0]
    assert node_file["code"] == loaded
    assert node_file["sha256"] == hashlib.sha256(loaded.encode()).hexdigest()
    helpers = {f["module"]: f for f in view["executed"]["files"][1:]}
    assert "statflow_core.stats.predict" in helpers
    with open(importlib.import_module("statflow_core.stats.predict").__file__, encoding="utf-8") as f:
        assert helpers["statflow_core.stats.predict"]["code"] == f.read()
    assert '"mode": "predict"' in view["executed"]["call"]
    assert view["executed"]["param_lines"]["mode"]  # the line that reads params["mode"]


def test_changing_test_size_updates_executed_and_equivalent_code():
    base = {"outcome": "tutoring", "predictors": ["math_score"], "mode": "predict"}
    a = code_view(_wf({**base, "test_size": 0.2}), "n", REG)
    b = code_view(_wf({**base, "test_size": 0.3}), "n", REG)
    assert '"test_size": 0.2' in a["executed"]["call"] and '"test_size": 0.3' in b["executed"]["call"]
    for lang in (0, 1):
        assert (
            "0.3" in b["equivalent"][lang]["code"]
            and a["equivalent"][lang]["code"] != b["equivalent"][lang]["code"]
        )
    py = a["equivalent"][0]
    lines = py["code"].splitlines()
    assert any("test_size=0.2" in lines[i - 1] for i in py["param_lines"]["test_size"])
    script = a["standalone"]["python"]["code"].splitlines()
    assert all(
        "test_size=0.2" in script[i - 1] for i in a["standalone"]["python"]["param_lines"]["test_size"]
    )


def test_standalone_script_is_self_contained():
    view = code_view(_wf({"column": "age"}, "viz.histogram"), "n", REG)
    py = view["standalone"]["python"]["code"]
    assert 'pd.read_csv("students.csv"' in py and "os.chdir" in py and "_md.version" in py
    assert "sessionInfo()" in view["standalone"]["r"]["code"]
    assert ":\\\\" not in py and ":/" not in py.split("Generated")[1]  # no absolute paths of this computer


def test_dependencies_and_claims():
    view = code_view(_wf({"outcome": "tutoring", "predictors": ["math_score"]}), "n", REG)
    names = {d["package"] for d in view["dependencies"]["python"]}
    assert {"numpy", "pandas", "scipy", "statsmodels", "scikit-learn"} <= names
    assert all(d["version"] and d["licence"] for d in view["dependencies"]["python"])
    assert view["dependencies"]["r"][0]["package"].startswith("R")
    for e in view["equivalent"]:
        assert e["claim"]["level"] in ("exact", "tolerance", "approximate", "not_available", "unverified")
    settings = {s["id"]: s for s in view["explanation"]["settings"]}
    assert settings["outcome"]["value"] == "tutoring" and settings["threshold"]["default"]


def test_custom_node_copy_edit_and_recompute(odd_dir):
    registry = NodeRegistry().discover(toolbox_dirs())
    client = TestClient(create_app(registry=registry, token=""))
    res = client.post("/api/nodes/customize", json={"type": "explore.describe"}).json()
    assert res["type"] == "custom.describe" and "explore.describe" in registry
    wf = Workflow.model_validate(
        {
            "nodes": [
                {"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
                {"id": "d", "type": "custom.describe", "params": {}},
            ],
            "edges": [{"source": "r", "source_port": "table", "target": "d", "target_port": "table"}],
        }
    )
    ex = Executor(registry, OutputCache())
    assert ex.run(wf)["d"].status == "done"
    assert ex.run(wf)["d"].status == "cached"
    manifest = registry.get("custom.describe")
    code = (manifest.directory / "impl.py").read_text(encoding="utf-8") + "\n# edited\n"
    bad = client.put("/api/nodes/source", json={"type": "custom.describe", "code": "def run(:"})
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "syntax_error"
    builtin = client.put("/api/nodes/source", json={"type": "explore.describe", "code": code})
    assert builtin.status_code == 422 and builtin.json()["detail"]["code"] == "read_only"
    assert client.put("/api/nodes/source", json={"type": "custom.describe", "code": code}).status_code == 200
    assert ex.run(wf)["d"].status == "done"  # the edited code is part of the cache key
    view = client.post("/api/nodes/code", json={"workflow": wf.model_dump(), "node_id": "d"}).json()
    assert view["executed"]["files"][0]["code"].endswith("# edited\n")
    assert all(e["claim"]["level"] in ("unverified", "not_available") for e in view["equivalent"])
