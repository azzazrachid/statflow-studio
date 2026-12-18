"""A small, safe expression language for Filter and Compute (ADR 0011).

Expressions look like spreadsheet formulas written in Python syntax::

    final_grade >= 10 and track == "science"
    (q1 + q2 + q3) / 3
    row_mean(q1, q2, q3)
    if_else(age < 25, "young", "older")
    `study hours` * 60                 # backticks for names with spaces or symbols

They are parsed with :mod:`ast` and evaluated by walking a whitelist of node types — ``eval`` is never
used, attributes and imports are impossible, and only the functions below can be called. Values are
vectorised over whole columns (pandas Series); missing values propagate, and comparisons with a missing
value are false.
"""

from __future__ import annotations

import ast
import difflib
import math
import operator
import re
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from statflow_core.nodes.types import NodeError

MAX_LENGTH = 2000

_BIN: dict[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_CMP: dict[type, Callable[[Any, Any], Any]] = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


def _num(x: Any) -> Any:
    if isinstance(x, pd.Series) and not ptypes.is_numeric_dtype(x):
        return pd.to_numeric(x, errors="coerce")
    return x


def _date(x: Any) -> Any:
    """Dates from a column (Series) or a single value; a single value stays a scalar so it broadcasts."""
    if not isinstance(x, pd.Series):
        return x if isinstance(x, pd.Timestamp) else _date(pd.Series([x])).iloc[0]
    s = x
    if ptypes.is_datetime64_any_dtype(s):
        return s
    iso = pd.to_datetime(s, errors="coerce", format="ISO8601")
    if iso.notna().sum() >= 0.9 * s.notna().sum():
        return iso
    return pd.to_datetime(s, errors="coerce", dayfirst=True, format="mixed")


def _date_part(x: Any, part: str) -> Any:
    d = _date(x)
    return getattr(d.dt, part) if isinstance(d, pd.Series) else getattr(d, part, float("nan"))


def _days_between(a: Any, b: Any) -> Any:
    diff = _date(b) - _date(a)
    return diff.dt.days if isinstance(diff, pd.Series) else getattr(diff, "days", float("nan"))


def _text(x: Any) -> Any:
    if isinstance(x, pd.Series):
        return x.astype("string")
    return x if x is None else str(x)


def _rowwise(fn: str) -> Callable[..., pd.Series]:
    def f(*cols: Any) -> pd.Series:
        frame = pd.concat([_num(c) if isinstance(c, pd.Series) else pd.Series(c) for c in cols], axis=1)
        return getattr(frame, fn)(axis=1, skipna=True)

    return f


def _round(x: Any, digits: Any = 0) -> Any:
    x = _num(x)
    return x.round(int(digits)) if isinstance(x, pd.Series) else round(float(x), int(digits))


def _if_else(cond: Any, yes: Any, no: Any) -> Any:
    c = _truth(cond)
    if isinstance(c, pd.Series):
        idx = c.index
        y = yes if isinstance(yes, pd.Series) else pd.Series([yes] * len(idx), index=idx)
        n = no if isinstance(no, pd.Series) else pd.Series([no] * len(idx), index=idx)
        return y.where(c, n)
    return yes if c else no


def _coalesce(*values: Any) -> Any:
    out = values[0]
    for v in values[1:]:
        out = out.fillna(v) if isinstance(out, pd.Series) else (v if out is None or out != out else out)
    return out


def _series_fn(fn: Callable[[pd.Series], Any]) -> Callable[[Any], Any]:
    def f(x: Any) -> Any:
        return fn(_num(x) if isinstance(x, pd.Series) else pd.Series([x]))

    return f


def _str_fn(fn: Callable[..., Any]) -> Callable[..., Any]:
    def f(x: Any, *args: Any) -> Any:
        s = x if isinstance(x, pd.Series) else pd.Series([x])
        return fn(s.astype("string").str, *args)

    return f


FUNCTIONS: dict[str, Callable[..., Any]] = {
    # maths (element-wise)
    "abs": lambda x: _num(x).abs() if isinstance(x, pd.Series) else abs(x),
    "sqrt": lambda x: np.sqrt(_num(x)),
    "log": lambda x: np.log(_num(x)),
    "log10": lambda x: np.log10(_num(x)),
    "exp": lambda x: np.exp(_num(x)),
    "round": _round,
    "floor": lambda x: np.floor(_num(x)),
    "ceil": lambda x: np.ceil(_num(x)),
    # column summaries (one value, repeated on every row)
    "mean": _series_fn(lambda s: s.mean()),
    "median": _series_fn(lambda s: s.median()),
    "sd": _series_fn(lambda s: s.std(ddof=1)),
    "min": lambda *a: _rowwise("min")(*a) if len(a) > 1 else _series_fn(lambda s: s.min())(a[0]),
    "max": lambda *a: _rowwise("max")(*a) if len(a) > 1 else _series_fn(lambda s: s.max())(a[0]),
    "sum": _series_fn(lambda s: s.sum()),
    "count": lambda x: x.notna().sum() if isinstance(x, pd.Series) else int(x is not None),
    "zscore": lambda x: (_num(x) - _num(x).mean()) / _num(x).std(ddof=1),
    "rank": lambda x: _num(x).rank(method="average"),
    "lag": lambda x, k=1: x.shift(int(k)),
    # row-wise (e.g. scale scores of questionnaire items)
    "row_mean": _rowwise("mean"),
    "row_sum": _rowwise("sum"),
    "row_min": _rowwise("min"),
    "row_max": _rowwise("max"),
    "row_count": lambda *c: pd.concat(list(c), axis=1).notna().sum(axis=1),
    # logic and missing values
    "if_else": _if_else,
    "is_missing": lambda x: x.isna() if isinstance(x, pd.Series) else x is None,
    "not_missing": lambda x: x.notna() if isinstance(x, pd.Series) else x is not None,
    "coalesce": _coalesce,
    # text
    "lower": _str_fn(lambda s: s.lower()),
    "upper": _str_fn(lambda s: s.upper()),
    "trim": _str_fn(lambda s: s.strip()),
    "length": _str_fn(lambda s: s.len()),
    "contains": _str_fn(lambda s, t: s.contains(str(t), regex=False)),
    "starts_with": _str_fn(lambda s, t: s.startswith(str(t))),
    "ends_with": _str_fn(lambda s, t: s.endswith(str(t))),
    "concat": lambda *a: _rowwise_concat(*a),
    # conversion
    "number": lambda x: _num(x) if isinstance(x, pd.Series) else float(x),
    "text": _text,
    # dates
    "year": lambda d: _date_part(d, "year"),
    "month": lambda d: _date_part(d, "month"),
    "day": lambda d: _date_part(d, "day"),
    "weekday": lambda d: _date_part(d, "day_of_week") + 1,
    "days_between": _days_between,
    "today": lambda: pd.Timestamp.today().normalize(),
}

CONSTANTS: dict[str, Any] = {
    "true": True,
    "false": False,
    "True": True,
    "False": False,
    "missing": np.nan,
    "pi": math.pi,
}


def _rowwise_concat(*parts: Any) -> pd.Series:
    series = [p for p in parts if isinstance(p, pd.Series)]
    index = series[0].index if series else pd.RangeIndex(1)
    out = pd.Series([""] * len(index), index=index, dtype="string")
    for p in parts:
        out = out + (p.astype("string").fillna("") if isinstance(p, pd.Series) else str(p))
    return out


def _truth(x: Any) -> Any:
    if isinstance(x, pd.Series):
        if ptypes.is_bool_dtype(x):
            return x.fillna(False).astype(bool)
        return x.fillna(0).astype(bool)
    return bool(x) if x is not None and x == x else False


def _error(msg: str, why: str = "", fix: str = "") -> NodeError:
    return NodeError(
        msg,
        why=why,
        fix=fix or "Check the expression; see the examples in the help.",
        code="invalid_expression",
    )


class Evaluator:
    def __init__(self, df: pd.DataFrame, names: dict[str, str]) -> None:
        self.df = df
        self.names = names  # placeholder -> real column name (backtick names)

    def column(self, name: str) -> pd.Series:
        real = self.names.get(name, name)
        if real in self.df.columns:
            return self.df[real]
        if name in CONSTANTS:
            return CONSTANTS[name]
        close = difflib.get_close_matches(real, [str(c) for c in self.df.columns], n=3)
        raise _error(
            f"Unknown variable '{real}'.",
            why=("Did you mean " + ", ".join(f"'{c}'" for c in close) + "?")
            if close
            else "There is no column with this name.",
            fix="Put names with spaces or symbols between backticks, e.g. `study hours`.",
        )

    def eval(self, node: ast.AST) -> Any:
        if isinstance(node, ast.Expression):
            return self.eval(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, int | float | str | bool) or node.value is None:
                return node.value
            raise _error("Unsupported value in the expression.")
        if isinstance(node, ast.Name):
            return self.column(node.id)
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
            a, b = self.eval(node.left), self.eval(node.right)
            if isinstance(node.op, ast.Add) and (_is_text(a) or _is_text(b)):
                return _rowwise_concat(a, b)
            with np.errstate(divide="ignore", invalid="ignore"):
                out = _BIN[type(node.op)](_num(a), _num(b))
            return out.replace([np.inf, -np.inf], np.nan) if isinstance(out, pd.Series) else out
        if isinstance(node, ast.UnaryOp):
            v = self.eval(node.operand)
            if isinstance(node.op, ast.USub):
                return -_num(v)
            if isinstance(node.op, ast.UAdd):
                return _num(v)
            if isinstance(node.op, ast.Not):
                t = _truth(v)
                return ~t if isinstance(t, pd.Series) else not t
        if isinstance(node, ast.BoolOp):
            vals = [_truth(self.eval(v)) for v in node.values]
            out = vals[0]
            for v in vals[1:]:
                out = (out & v) if isinstance(node.op, ast.And) else (out | v)
            return out
        if isinstance(node, ast.Compare):
            left = self.eval(node.left)
            result: Any = True
            for op, comp in zip(node.ops, node.comparators, strict=True):
                if isinstance(op, ast.In | ast.NotIn):
                    if not isinstance(comp, ast.List | ast.Tuple | ast.Set):
                        raise _error('\'in\' needs a list, e.g. track in ["A", "B"].')
                    options = [self.eval(e) for e in comp.elts]
                    part = _isin(left, options)
                    if isinstance(op, ast.NotIn):
                        part = ~part if isinstance(part, pd.Series) else not part
                elif type(op) in _CMP:
                    right = self.eval(comp)
                    part = _compare(_CMP[type(op)], left, right)
                    left = right
                else:
                    raise _error("Unsupported comparison.")
                result = part if result is True else (result & part)
            return result
        if isinstance(node, ast.IfExp):
            return _if_else(self.eval(node.test), self.eval(node.body), self.eval(node.orelse))
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS:
                name = node.func.id if isinstance(node.func, ast.Name) else "?"
                close = difflib.get_close_matches(name, list(FUNCTIONS), n=3)
                raise _error(
                    f"Unknown function '{name}'.",
                    why=("Did you mean " + ", ".join(close) + "?") if close else "",
                    fix="Allowed functions: " + ", ".join(sorted(FUNCTIONS)) + ".",
                )
            if node.keywords:
                raise _error("Write function arguments without names, e.g. round(x, 1).")
            args = [self.eval(a) for a in node.args]
            try:
                return FUNCTIONS[node.func.id](*args)
            except TypeError as exc:
                raise _error(f"Wrong number of values for {node.func.id}().", why=str(exc)) from exc
        if isinstance(node, ast.List | ast.Tuple):
            raise _error("A list can only be used after 'in'.")
        raise _error(
            f"'{type(node).__name__}' is not allowed in expressions.",
            why="Only calculations, comparisons and the listed functions are allowed.",
        )


def _is_text(x: Any) -> bool:
    if isinstance(x, str):
        return True
    return (
        isinstance(x, pd.Series)
        and not ptypes.is_numeric_dtype(x)
        and not ptypes.is_bool_dtype(x)
        and not ptypes.is_datetime64_any_dtype(x)
    )


def _align(a: Any, b: Any) -> tuple[Any, Any]:
    """Compare text columns with text, numbers with numbers (e.g. a category '1' == 1)."""
    if isinstance(a, pd.Series) and isinstance(b, int | float) and not isinstance(b, bool) and _is_text(a):
        return pd.to_numeric(a.astype("string"), errors="coerce"), b
    if isinstance(a, pd.Series) and isinstance(b, str):
        if ptypes.is_datetime64_any_dtype(a):
            return a, pd.to_datetime(b, errors="coerce", dayfirst=True)
        return a.astype("string"), b
    return a, b


def _compare(fn: Callable[[Any, Any], Any], a: Any, b: Any) -> Any:
    if not isinstance(a, pd.Series) and isinstance(b, pd.Series):
        b2, a2 = _align(b, a)
    else:
        a2, b2 = _align(a, b)
    out = fn(a2, b2)
    if isinstance(out, pd.Series):
        return out.fillna(False).astype(bool)
    return out


def _isin(x: Any, options: list[Any]) -> Any:
    if isinstance(x, pd.Series):
        texts = {str(o) for o in options}
        if _is_text(x):
            return x.astype("string").isin(texts).fillna(False).astype(bool)
        return x.isin(options) | x.astype("string").isin(texts).fillna(False).astype(bool)
    return x in options


_BACKTICK = re.compile(r"`([^`]+)`")
_STRINGS = re.compile(r"(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')")


def parse(expression: str) -> tuple[ast.Expression, dict[str, str]]:
    text = (expression or "").strip()
    if not text:
        raise _error("The expression is empty.", fix="Write a formula, e.g. final_grade >= 10.")
    if len(text) > MAX_LENGTH:
        raise _error("The expression is too long.", why=f"More than {MAX_LENGTH} characters.")
    names: dict[str, str] = {}

    def sub(m: re.Match[str]) -> str:
        key = f"__col_{len(names)}__"
        names[key] = m.group(1)
        return key

    parts = _STRINGS.split(text)  # even indexes: code, odd indexes: quoted strings (left untouched)
    for i in range(0, len(parts), 2):
        code = _BACKTICK.sub(sub, parts[i])
        code = re.sub(r"(?<![=!<>])=(?!=)", "==", code)  # a single '=' means comparison (spreadsheet habit)
        code = code.replace("<>", "!=")
        code = re.sub(r"\bAND\b", "and", re.sub(r"\bOR\b", "or", re.sub(r"\bNOT\b", "not", code)))
        parts[i] = code
    text = "".join(parts)
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise _error(
            "The expression is not valid.",
            why=f"Problem near character {exc.offset or '?'}: {exc.msg}.",
            fix='Check brackets and quotes; text values need quotes, e.g. track == "science".',
        ) from exc
    return tree, names


def evaluate(df: pd.DataFrame, expression: str) -> Any:
    tree, names = parse(expression)
    return Evaluator(df, names).eval(tree)


def evaluate_series(df: pd.DataFrame, expression: str) -> pd.Series:
    value = evaluate(df, expression)
    if isinstance(value, pd.Series):
        return value.reindex(df.index)
    return pd.Series([value] * len(df), index=df.index)


def evaluate_mask(df: pd.DataFrame, expression: str) -> pd.Series:
    value = evaluate(df, expression)
    if not isinstance(value, pd.Series):
        raise _error(
            "The condition does not depend on any variable.",
            why="It is the same for every row.",
            fix="Use a variable, e.g. age >= 18.",
        )
    if not ptypes.is_bool_dtype(value):
        raise _error(
            "The expression is not a yes/no condition.",
            why='A filter needs a comparison such as age >= 18 or track == "science".',
        )
    return value.reindex(df.index).fillna(False).astype(bool)
