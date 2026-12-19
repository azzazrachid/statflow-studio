"""Discoveries: a few verified, clearly exploratory patterns in the data (§6.1, ADR 0018).

Every pair of suitable variables is tested once; Benjamini–Hochberg is applied over *all* tests run, and a
pattern is shown only if it survives the correction **and** has at least a small-to-medium effect. At most
``limit`` are shown, strongest first. Each discovery names the node that analyses it properly.
"""

from __future__ import annotations

import itertools
import re
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from statflow_core.advisor.profile import ColumnProfile, profile
from statflow_core.stats.posthoc import adjust_p

Q = 0.05
FLOOR = {"rho": 0.2, "d": 0.3, "eta_sq": 0.04, "v": 0.15}
MIN_N = 20
MIN_GROUP = 5
MAX_NUMERIC = 30
MAX_CATEGORICAL = 15

TEXT = {
    "en": {
        "prefix": "Exploratory",
        "correlation": "{a} and {b} tend to go {dir} together (Spearman ρ = {v}, n = {n}).",
        "up": "up",
        "down": "in opposite directions",
        "difference": "{y} differs between the {g} groups: highest in {hi} (mean {mhi}), lowest in {lo} "
        "(mean {mlo}); {eff}, n = {n}.",
        "association": "{a} and {b} are associated (Cramér's V = {v}, n = {n}).",
        "note": "Found by testing {tested} pairs of variables; Benjamini–Hochberg correction over all of "
        "them. Exploratory: check it with a planned analysis before drawing conclusions.",
    },
    "fr": {
        "prefix": "Exploratoire",
        "correlation": "{a} et {b} tendent à varier {dir} (ρ de Spearman = {v}, n = {n}).",
        "up": "dans le même sens",
        "down": "en sens inverse",
        "difference": "{y} diffère selon {g} : le plus élevé pour {hi} (moyenne {mhi}), le plus bas pour "
        "{lo} (moyenne {mlo}) ; {eff}, n = {n}.",
        "association": "{a} et {b} sont liés (V de Cramér = {v}, n = {n}).",
        "note": "Trouvé en testant {tested} paires de variables, avec la correction de Benjamini–Hochberg "
        "sur l'ensemble. Exploratoire : à vérifier par une analyse planifiée avant de conclure.",
    },
    "ar": {
        "prefix": "استكشافي",
        "correlation": "يميل {a} و{b} إلى التغيّر {dir} (سبيرمان ρ = {v}، n = {n}).",
        "up": "في الاتجاه نفسه",
        "down": "في اتجاهين متعاكسين",
        "difference": "يختلف {y} بين مجموعات {g}: الأعلى في {hi} (المتوسط {mhi}) والأدنى في {lo} "
        "(المتوسط {mlo})؛ {eff}، n = {n}.",
        "association": "يرتبط {a} و{b} (كرامر V = {v}، n = {n}).",
        "note": "وُجد باختبار {tested} زوجاً من المتغيرات مع تصحيح بنجاميني-هوشبيرغ على جميعها. "
        "استكشافي: تحقق منه بتحليل مخطط قبل الاستنتاج.",
    },
}


def _f(x: float, digits: int = 2) -> str:
    s = f"{x:.{digits}f}"
    return s.replace("0.", ".", 1) if abs(x) < 1 and digits >= 2 and s.lstrip("-").startswith("0.") else s


def _stem(name: str) -> str | None:
    m = re.fullmatch(r"(.*?)[_\s.-]*\d+[a-z]?", name, flags=re.IGNORECASE)
    return m.group(1).lower() if m and m.group(1) else None


def _is_identifier(c: ColumnProfile) -> bool:
    return (c.kind != "numeric" and c.unique == c.n and c.n > 30) or bool(
        re.search(r"(^|[_\s])(id|code|key)$", c.name.lower())
    )


def _usable(c: ColumnProfile, n_rows: int) -> bool:
    return not _is_identifier(c) and c.missing <= 0.5 * n_rows and c.unique >= 2


def discover(df: pd.DataFrame, limit: int = 3, language: str = "en") -> dict[str, Any]:
    prof = profile(df)
    n_rows = len(df)
    numeric = [
        c.name
        for c in prof.columns
        if c.kind == "numeric" and c.measure in ("scale", "ordinal") and c.unique > 5 and _usable(c, n_rows)
    ][:MAX_NUMERIC]
    categorical = [
        c.name
        for c in prof.columns
        if c.measure in ("nominal", "binary", "ordinal")
        and c.name not in numeric
        and 2 <= c.unique <= 8
        and _usable(c, n_rows)
    ][:MAX_CATEGORICAL]
    stems: dict[str, list[str]] = {}
    for name in numeric + categorical:
        s = _stem(name)
        if s:
            stems.setdefault(s, []).append(name)
    scale_items = {n for v in stems.values() if len(v) >= 3 for n in v}

    def same_scale(a: str, b: str) -> bool:
        return a in scale_items and b in scale_items and _stem(a) == _stem(b)

    tests: list[dict[str, Any]] = []
    for a, b in itertools.combinations(numeric, 2):
        if same_scale(a, b):
            continue
        sub = df[[a, b]].apply(pd.to_numeric, errors="coerce").dropna()
        if len(sub) < MIN_N or sub[a].nunique() < 2 or sub[b].nunique() < 2:
            continue
        rho, p = stats.spearmanr(sub[a], sub[b])
        tests.append(
            {
                "key": f"cor:{a}:{b}",
                "kind": "correlation",
                "test": "spearman",
                "variables": [a, b],
                "p": float(p),
                "effect": {"name": "rho", "value": float(rho)},
                "n": len(sub),
            }
        )
    for g in categorical:
        for y in numeric:
            if same_scale(g, y):
                continue
            sub = df[[y, g]].dropna()
            sub = sub.assign(**{y: pd.to_numeric(sub[y], errors="coerce")}).dropna()
            counts = sub[g].value_counts()
            levels = sorted(counts[counts >= MIN_GROUP].index, key=str)
            sub = sub[sub[g].isin(levels)]
            if len(levels) < 2 or len(sub) < MIN_N:
                continue
            groups = [sub[y][sub[g] == lv].to_numpy(float) for lv in levels]
            means = {str(lv): float(x.mean()) for lv, x in zip(levels, groups, strict=True)}
            if len(levels) == 2:
                res = stats.ttest_ind(groups[0], groups[1], equal_var=False)
                n1, n2 = len(groups[0]), len(groups[1])
                sp = np.sqrt(
                    ((n1 - 1) * groups[0].var(ddof=1) + (n2 - 1) * groups[1].var(ddof=1)) / (n1 + n2 - 2)
                )
                d = float((groups[1].mean() - groups[0].mean()) / sp) if sp > 0 else 0.0
                test, p, effect = "welch_t", float(res.pvalue), {"name": "d", "value": d}
            else:
                res = stats.f_oneway(*groups)
                grand = sub[y].mean()
                ss_b = sum(len(x) * (x.mean() - grand) ** 2 for x in groups)
                ss_t = float(((sub[y] - grand) ** 2).sum())
                test, p = "anova", float(res.pvalue)
                effect = {"name": "eta_sq", "value": float(ss_b / ss_t) if ss_t > 0 else 0.0}
            tests.append(
                {
                    "key": f"diff:{y}:{g}",
                    "kind": "difference",
                    "test": test,
                    "variables": [y, g],
                    "p": p,
                    "effect": effect,
                    "n": len(sub),
                    "means": means,
                    "levels": len(levels),
                }
            )
    for a, b in itertools.combinations(categorical, 2):
        if same_scale(a, b):
            continue
        sub = df[[a, b]].dropna()
        table = pd.crosstab(sub[a], sub[b])
        if table.shape[0] < 2 or table.shape[1] < 2 or len(sub) < MIN_N:
            continue
        chi2, p, _dof, expected = stats.chi2_contingency(table, correction=False)
        if (expected < 1).any() or (expected < 5).mean() > 0.2:
            continue
        v = float(np.sqrt(chi2 / (len(sub) * (min(table.shape) - 1))))
        tests.append(
            {
                "key": f"assoc:{a}:{b}",
                "kind": "association",
                "test": "chi_square",
                "variables": [a, b],
                "p": float(p),
                "effect": {"name": "v", "value": v},
                "n": len(sub),
            }
        )

    adj = adjust_p([t["p"] for t in tests], "BH")
    for t, q in zip(tests, adj, strict=True):
        t["p_adjusted"] = q
    keep = [
        t for t in tests if t["p_adjusted"] < Q and abs(t["effect"]["value"]) >= FLOOR[t["effect"]["name"]]
    ]
    keep.sort(key=lambda t: abs(t["effect"]["value"]) / FLOOR[t["effect"]["name"]], reverse=True)
    txt = TEXT.get(language, TEXT["en"])
    shown = [_finish(t, txt) for t in keep[:limit]]
    return {
        "tested": len(tests),
        "significant": len(keep),
        "discoveries": shown,
        "note": txt["note"].format(tested=len(tests)),
        "all_tests": tests,
    }


def _finish(t: dict[str, Any], txt: dict[str, str]) -> dict[str, Any]:
    a, b = t["variables"]
    v = t["effect"]["value"]
    if t["kind"] == "correlation":
        body = txt["correlation"].format(a=a, b=b, dir=txt["up"] if v > 0 else txt["down"], v=_f(v), n=t["n"])
        node = {"type": "stats.correlation", "params": {"columns": [a, b], "method": "spearman"}}
        chart = {"type": "viz.scatter_plot", "params": {"x": b, "y": a}}
    elif t["kind"] == "difference":
        hi = max(t["means"], key=t["means"].get)
        lo = min(t["means"], key=t["means"].get)
        eff = f"d = {_f(v)}" if t["effect"]["name"] == "d" else f"η² = {_f(v)}"
        body = txt["difference"].format(
            y=a,
            g=b,
            hi=hi,
            lo=lo,
            mhi=f"{t['means'][hi]:.2f}",
            mlo=f"{t['means'][lo]:.2f}",
            eff=eff,
            n=t["n"],
        )
        node_type = "stats.t_test_independent" if t["levels"] == 2 else "stats.anova_oneway"
        node = {"type": node_type, "params": {"outcome": a, "group": b}}
        chart = {"type": "viz.box_plot", "params": {"column": a, "group": b}}
    else:
        body = txt["association"].format(a=a, b=b, v=_f(v), n=t["n"])
        node = {"type": "stats.chi_square", "params": {"row": a, "column": b}}
        chart = {"type": "viz.bar_chart", "params": {"x": a, "group": b, "statistic": "percent"}}
    return {
        **{k: t[k] for k in ("key", "kind", "test", "variables", "p", "p_adjusted", "effect", "n")},
        "exploratory": True,
        "sentence": f"{txt['prefix']}: {body}",
        "node": node,
        "chart": chart,
    }
