"""Dashboard Builder (lite): KPI suggestions and misleading-chart warnings (ADR 0020).

KPI tiles quote numbers that executed nodes already produced (row counts, descriptive means, effect sizes,
reliability, model fit, the Data Quality Score); nothing is computed here except counting chart rows.
Chart warnings inspect Vega-Lite specs, so they also apply to charts the user changed.
"""

from __future__ import annotations

import html
import re
from typing import Any

import pandas as pd

from statflow_core import __version__
from statflow_core.graph.executor import topological_order
from statflow_core.graph.model import Workflow
from statflow_core.nodes.registry import NodeRegistry, get_registry
from statflow_core.reports.interpret import fmt_number
from statflow_core.story import _effect, _n, _report

MAX_PIE_SLICES = 6

WARNINGS: dict[str, dict[str, str]] = {
    "en": {
        "truncated_axis": (
            "The bars do not start at zero, which exaggerates differences. Start the axis at zero."
        ),
        "dual_axis": "Two different y-axes in one chart invite false comparisons. Use two charts instead.",
        "pie_many": "A pie with more than {k} slices is hard to read. Use a sorted bar chart.",
        "three_d": "3-D effects distort sizes. Use a flat chart.",
        "missing_n": "The number of cases behind this chart is not shown.",
    },
    "fr": {
        "truncated_axis": (
            "Les barres ne partent pas de zéro, ce qui exagère les écarts. Faites partir l'axe de zéro."
        ),
        "dual_axis": (
            "Deux axes verticaux différents incitent à de fausses comparaisons. Utilisez deux graphiques."
        ),
        "pie_many": "Un camembert de plus de {k} parts est difficile à lire. Utilisez des barres triées.",
        "three_d": "Les effets 3D déforment les tailles. Utilisez un graphique plat.",
        "missing_n": "Le nombre de cas derrière ce graphique n'est pas indiqué.",
    },
    "ar": {
        "truncated_axis": "لا تبدأ الأعمدة من الصفر، مما يضخّم الفروق. اجعل المحور يبدأ من الصفر.",
        "dual_axis": "وجود محورين رأسيين مختلفين يدعو إلى مقارنات خاطئة. استخدم مخططين.",
        "pie_many": "المخطط الدائري بأكثر من {k} أجزاء صعب القراءة. استخدم أعمدة مرتبة.",
        "three_d": "التأثيرات ثلاثية الأبعاد تشوّه الأحجام. استخدم مخططاً مسطحاً.",
        "missing_n": "عدد الحالات وراء هذا المخطط غير معروض.",
    },
}

KPI_TEXT: dict[str, dict[str, str]] = {
    "en": {
        "rows": "Records",
        "mean": "Mean {col}",
        "alpha": "Reliability (α)",
        "adj_r2": "Adjusted R²",
        "score": "Data quality score",
        "effect": "Effect size ({label})",
        "n": "n = {n}",
    },
    "fr": {
        "rows": "Observations",
        "mean": "Moyenne {col}",
        "alpha": "Fiabilité (α)",
        "adj_r2": "R² ajusté",
        "score": "Score de qualité des données",
        "effect": "Taille d'effet ({label})",
        "n": "n = {n}",
    },
    "ar": {
        "rows": "السجلات",
        "mean": "متوسط {col}",
        "alpha": "الثبات (α)",
        "adj_r2": "R² المعدّل",
        "score": "مؤشر جودة البيانات",
        "effect": "حجم الأثر ({label})",
        "n": "n = {n}",
    },
}


def _layers(spec: dict[str, Any]) -> list[dict[str, Any]]:
    out = [spec]
    for key in ("layer", "concat", "hconcat", "vconcat"):
        for sub in spec.get(key, []) or []:
            if isinstance(sub, dict):
                out += _layers(sub)
    if isinstance(spec.get("spec"), dict):
        out += _layers(spec["spec"])
    return out


def _mark(layer: dict[str, Any]) -> str:
    m = layer.get("mark")
    return str(m.get("type", "") if isinstance(m, dict) else m or "").lower()


def _rows(spec: dict[str, Any]) -> list[dict[str, Any]]:
    data = spec.get("data")
    values = data.get("values") if isinstance(data, dict) else None
    return values if isinstance(values, list) else []


def chart_n(spec: dict[str, Any]) -> int | None:
    """Cases behind a chart, as the chart node recorded it (``usermeta.statflow.n``), or the sum of an
    ``n`` field present on every data row. Rows are never counted: they may be aggregates."""
    meta = spec.get("usermeta")
    n = meta.get("statflow", {}).get("n") if isinstance(meta, dict) else None
    if isinstance(n, int | float):
        return int(n)
    rows = _rows(spec)
    if rows and all(isinstance(r, dict) and isinstance(r.get("n"), int | float) for r in rows):
        return int(sum(r["n"] for r in rows))
    return None


def chart_warnings(spec: dict[str, Any], language: str = "en") -> list[dict[str, str]]:
    w = WARNINGS.get(language, WARNINGS["en"])
    found: list[str] = []
    layers = _layers(spec)
    for layer in layers:
        mark = _mark(layer)
        enc = layer.get("encoding", {}) or {}
        if mark in ("bar", "area"):
            for axis in ("x", "y"):
                ch = enc.get(axis) or {}
                if ch.get("type") != "quantitative" or (axis == "x" and "x2" not in enc and mark == "area"):
                    continue
                scale = ch.get("scale") or {}
                domain = scale.get("domain")
                low = domain[0] if isinstance(domain, list) and domain else None
                if scale.get("zero") is False or (isinstance(low, int | float) and low > 0):
                    found.append("truncated_axis")
        if mark == "arc":
            field = (enc.get("color") or {}).get("field") or (enc.get("theta") or {}).get("field")
            rows = _rows(spec) or _rows(layer)
            if field and len({r.get(field) for r in rows if isinstance(r, dict)}) > MAX_PIE_SLICES:
                found.append("pie_many")
        if "3d" in mark:
            found.append("three_d")
    resolve = spec.get("resolve", {}) or {}
    if (resolve.get("scale") or {}).get("y") == "independent" or (resolve.get("axis") or {}).get(
        "y"
    ) == "independent":
        found.append("dual_axis")
    meta = " ".join(str(spec.get(k, "")) for k in ("description", "usermeta")).lower()
    if re.search(r"\b3-?d\b", meta):
        found.append("three_d")
    if chart_n(spec) is None:
        found.append("missing_n")
    return [{"id": k, "message": w[k].format(k=MAX_PIE_SLICES)} for k in dict.fromkeys(found)]


def build_dashboard(
    workflow: Workflow | dict[str, Any],
    results: dict[str, Any],
    *,
    language: str = "en",
    registry: NodeRegistry | None = None,
) -> dict[str, Any]:
    wf = workflow if isinstance(workflow, Workflow) else Workflow.model_validate(workflow)
    registry = registry or get_registry()
    lang = language if language in KPI_TEXT else "en"
    t = KPI_TEXT[lang]
    nodes = {n.id: n for n in wf.nodes}
    kpis: list[dict[str, Any]] = []
    charts: list[dict[str, Any]] = []

    def kpi(nid: str, key: str, label: str, value: Any, digits: int = 2, note: str = "") -> None:
        kpis.append(
            {
                "id": f"{nid}:{key}",
                "node": nid,
                "key": key,
                "label": label,
                "value": fmt_number(value, digits),
                "note": note,
            }
        )

    for nid in topological_order(wf):
        res = results.get(nid)
        if res is None or res.status not in ("done", "cached"):
            continue
        node_type = nodes[nid].type
        rep = _report(res)
        if rep is not None:
            v = rep.values
            n = _n(v)[1]
            note = t["n"].format(n=n) if n is not None else ""
            if isinstance(v.get("score"), int | float):
                kpi(nid, "score", t["score"], v["score"], 0)
            if isinstance(v.get("alpha"), int | float):
                kpi(nid, "alpha", t["alpha"], v["alpha"], note=note)
            if isinstance(v.get("adj_r2"), int | float):
                kpi(nid, "adj_r2", t["adj_r2"], v["adj_r2"], note=note)
            eff = _effect(v)
            if eff is not None:
                kpi(nid, eff[0], t["effect"].format(label=eff[1]), eff[2], note=note)
            for i, spec in enumerate(rep.charts):
                charts.append(_chart(nid, spec, i, rep.title, lang))
            continue
        if "chart" in res.outputs and isinstance(res.outputs["chart"], dict):
            label = nodes[nid].label or registry.get(node_type).data["name"]
            charts.append(_chart(nid, res.outputs["chart"], None, label, lang))
            continue
        table = next((x for x in res.outputs.values() if isinstance(x, pd.DataFrame)), None)
        if table is None:
            continue
        if not registry.get(node_type).inputs:
            kpi(nid, "rows", t["rows"], len(table), 0)
        elif node_type == "explore.describe" and {"variable", "mean", "n"} <= set(table.columns):
            for _, row in table.iterrows():
                if pd.notna(row["mean"]):
                    kpi(
                        nid,
                        f"mean.{row['variable']}",
                        t["mean"].format(col=row["variable"]),
                        row["mean"],
                        note=t["n"].format(n=int(row["n"])),
                    )
    return {"kpis": kpis, "charts": charts}


def _chart(nid: str, spec: dict[str, Any], index: int | None, title: str, lang: str) -> dict[str, Any]:
    t = spec.get("title")
    text = t.get("text") if isinstance(t, dict) else t
    return {
        "id": nid if index is None else f"{nid}:{index}",
        "node": nid,
        "index": index,
        "title": str(text or title),
        "n": chart_n(spec),
        "spec": spec,
        "warnings": chart_warnings(spec, lang),
    }


def dashboard_html(
    title: str,
    kpis: list[dict[str, Any]],
    charts: list[dict[str, Any]],
    images: dict[str, str],
    *,
    language: str = "en",
    footer: bool = True,
) -> str:
    """Self-contained HTML page: KPI tiles and chart PNGs (rendered by the UI)."""
    from statflow_core.story import TEXT

    esc = html.escape
    rtl = language == "ar"
    tiles = "".join(
        f'<div class="kpi"><div class="v">{esc(k["value"])}</div><div class="l">{esc(k["label"])}</div>'
        f'<div class="n">{esc(k.get("note", ""))}</div></div>'
        for k in kpis
    )
    figs = "".join(
        f'<figure><img alt="{esc(c["title"])}" src="data:image/png;base64,{esc(images[c["id"]])}">'
        f"<figcaption>{esc(c['title'])}"
        f"{' · n = ' + str(c['n']) if c.get('n') is not None else ''}</figcaption></figure>"
        for c in charts
        if c["id"] in images
    )
    foot = (
        '<footer id="statflow-footer">'
        f"{esc(TEXT.get(language, TEXT['en'])['footer'].format(v=__version__))}</footer>"
        if footer
        else ""
    )
    style = (
        "body{font-family:'Segoe UI',system-ui,'Noto Sans','Noto Sans Arabic',sans-serif;margin:2rem auto;"
        "max-width:72rem;padding:0 1.25rem;color:#1d2433}"
        ".kpis{display:grid;grid-template-columns:repeat(auto-fill,minmax(11rem,1fr));gap:.75rem}"
        ".kpi{border:1px solid #e3e6ec;border-radius:10px;padding:.9rem}"
        ".kpi .v{font-size:1.8rem;font-weight:650}"
        ".kpi .l{font-size:.85rem}.kpi .n{font-size:.75rem;color:#5b6475}"
        ".charts{display:grid;grid-template-columns:repeat(auto-fill,minmax(22rem,1fr));gap:1rem;margin-top:1.25rem}"
        "figure{margin:0;border:1px solid #e3e6ec;border-radius:10px;padding:.75rem}"
        "figure img{max-width:100%}"
        "figcaption{font-size:.8rem;color:#5b6475}footer{margin-top:2rem;font-size:.8rem;color:#5b6475}"
    )
    return (
        f'<!DOCTYPE html><html lang="{language}" dir="{"rtl" if rtl else "ltr"}"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title>'
        f"<style>{style}</style></head><body><h1>{esc(title)}</h1>"
        f'<div class="kpis">{tiles}</div><div class="charts">{figs}</div>{foot}</body></html>'
    )
