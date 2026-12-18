"""stats.power — power, sample size or detectable effect (noncentral t, F and χ²; Fisher z for r).

Power functions come from statsmodels; the equation is solved with Brent's method to 1e-10 so that results
match R's power.t.test(strict = TRUE) to many digits.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from scipy import optimize, stats

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.report import Table

NAMES = {
    "t_two": "Two-sample t-test",
    "t_paired": "Paired t-test",
    "t_one": "One-sample t-test",
    "anova": "One-way ANOVA",
    "correlation": "Correlation (Fisher z)",
    "chi_square": "Chi-square test",
}
SYMBOLS = {"t_two": "d", "t_paired": "d_z", "t_one": "d", "anova": "f", "correlation": "r", "chi_square": "w"}
UNITS = {
    "t_two": "participants per group",
    "t_paired": "pairs",
    "t_one": "participants",
    "anova": "participants per group",
    "correlation": "participants",
    "chi_square": "participants",
}


def power_function(test: str, alpha: float, groups: int, df: int) -> Callable[[float, float], float]:
    from statsmodels.stats.power import FTestAnovaPower, GofChisquarePower, TTestIndPower, TTestPower

    if test == "t_two":
        return lambda es, n: float(TTestIndPower().power(es, n, alpha, ratio=1.0, alternative="two-sided"))
    if test in ("t_paired", "t_one"):
        return lambda es, n: float(TTestPower().power(es, n, alpha, alternative="two-sided"))
    if test == "anova":
        return lambda es, n: float(FTestAnovaPower().power(es, n * groups, alpha, k_groups=groups))
    if test == "chi_square":
        return lambda es, n: float(GofChisquarePower().power(es, n, df + 1, alpha))

    def corr(es: float, n: float) -> float:  # Fisher z approximation (as pwr::pwr.r.test)
        if n <= 3:
            return 0.0
        z = math.atanh(es) * math.sqrt(n - 3)
        c = float(stats.norm.ppf(1 - alpha / 2))
        return float(stats.norm.sf(c - z) + stats.norm.cdf(-c - z))

    return corr


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    test, solve = params["test"], params["solve_for"]
    alpha = params["alpha"]
    pw = power_function(test, alpha, params["groups"], params["df"])
    effect, power, n = params["effect"], params["power"], float(params["n"])
    if test == "correlation" and effect >= 1:
        raise NodeError(
            "A correlation must be below 1.",
            why="r runs from −1 to 1.",
            fix="Enter e.g. 0.3.",
            code="invalid_parameter",
        )
    lo_n = 2.0 if test != "correlation" else 4.0
    try:
        if solve == "n":
            hi = 10.0
            while pw(effect, hi) < power:
                hi *= 2
                if hi > 1e7 or math.isnan(pw(effect, hi)):
                    raise NodeError(
                        "This power cannot be reached with a realistic sample.",
                        why="The effect size is too small.",
                        fix="Check the effect size.",
                        code="unreachable",
                    )
            n = optimize.brentq(lambda x: pw(effect, x) - power, lo_n, hi, xtol=1e-10, rtol=1e-14)
        elif solve == "power":
            power = pw(effect, n)
        else:
            hi = 0.999 if test == "correlation" else 10.0
            if pw(hi, n) < power:
                raise NodeError(
                    "This power cannot be reached with this sample size.",
                    why="The sample is too small.",
                    fix="Increase the sample size.",
                    code="unreachable",
                )
            effect = optimize.brentq(lambda e: pw(e, n) - power, 1e-6, hi, xtol=1e-12, rtol=1e-14)
    except ValueError as exc:
        raise NodeError(
            "The calculation did not converge.", why=str(exc), fix="Check the values.", code="no_convergence"
        ) from exc
    n_needed = math.ceil(n - 1e-9)
    total = n_needed * (2 if test == "t_two" else params["groups"] if test == "anova" else 1)
    sym = SYMBOLS[test]
    values = {"n_exact": n, "n": n_needed, "n_total": total, "power": power, "effect": effect, "alpha": alpha}
    if solve == "n":
        ctx.warn(f"Plan for dropouts: add the share you expect to lose to the {total} participants.")
    report = ctx.report(
        title=f"Power analysis: {NAMES[test]}",
        method=f"Power analysis ({NAMES[test]})",
        values=values,
        template_values={
            "solve_for": solve,
            "unit": UNITS[test],
            "n_needed": n_needed,
            "n": n_needed,
            "effect_word": f"an effect of {sym} = {effect:g}",
            "test_name": NAMES[test],
            "symbol": sym,
        },
        tables=[
            Table(
                "Power analysis",
                [
                    ("effect", f"Effect ({sym})", "num3"),
                    ("alpha", "α", "num3"),
                    ("power", "Power", "num3"),
                    ("n", "n", "int"),
                    ("n_total", "Total N", "int"),
                ],
                [values],
            )
        ],
    )
    return {"report": report}
