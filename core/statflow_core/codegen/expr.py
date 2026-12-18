"""Translate StatFlow expressions (ADR 0011) into pandas or base-R code for exported scripts.

The translation walks the same parsed tree the evaluator uses, so only the safe expression language is
accepted. Each function maps to an equivalent idiom; missing values follow the evaluator (row means and
sums skip them).
"""

from __future__ import annotations

import ast
import json
from collections.abc import Callable
from typing import ClassVar

from statflow_core.data.expressions import parse

PY_BIN = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.Div: "/",
    ast.FloorDiv: "//",
    ast.Mod: "%",
    ast.Pow: "**",
}
R_BIN = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.Div: "/",
    ast.FloorDiv: "%/%",
    ast.Mod: "%%",
    ast.Pow: "^",
}
CMP = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}


class UnsupportedExpression(ValueError):
    pass


def py_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def r_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)  # JSON string syntax is valid R string syntax


class _Translator:
    def __init__(self, table: str, names: dict[str, str]) -> None:
        self.table = table
        self.names = names

    def column_name(self, node: ast.Name) -> str:
        return self.names.get(node.id, node.id)

    def args(self, node: ast.Call) -> list[str]:
        return [self.visit(a) for a in node.args]

    def visit(self, node: ast.AST) -> str:
        method: Callable[[ast.AST], str] | None = getattr(self, "visit_" + type(node).__name__, None)
        if method is None:
            raise UnsupportedExpression(f"Cannot translate {type(node).__name__}")
        return method(node)

    def visit_Expression(self, node: ast.Expression) -> str:
        return self.visit(node.body)


class PythonExpr(_Translator):
    CONSTANTS: ClassVar[dict[str, str]] = {
        "true": "True",
        "false": "False",
        "True": "True",
        "False": "False",
        "missing": "np.nan",
        "pi": "np.pi",
    }

    def visit_Constant(self, node: ast.Constant) -> str:
        if isinstance(node.value, str):
            return py_string(node.value)
        return "np.nan" if node.value is None else repr(node.value)

    def visit_Name(self, node: ast.Name) -> str:
        if node.id in self.CONSTANTS and node.id not in self.names:
            return self.CONSTANTS[node.id]
        return f"{self.table}[{py_string(self.column_name(node))}]"

    def visit_BinOp(self, node: ast.BinOp) -> str:
        return f"({self.visit(node.left)} {PY_BIN[type(node.op)]} {self.visit(node.right)})"

    def visit_UnaryOp(self, node: ast.UnaryOp) -> str:
        if isinstance(node.op, ast.Not):
            return f"(~{self.visit(node.operand)})"
        return f"({'-' if isinstance(node.op, ast.USub) else '+'}{self.visit(node.operand)})"

    def visit_BoolOp(self, node: ast.BoolOp) -> str:
        op = " & " if isinstance(node.op, ast.And) else " | "
        return "(" + op.join(self.visit(v) for v in node.values) + ")"

    def visit_Compare(self, node: ast.Compare) -> str:
        parts, left = [], node.left
        for op, comp in zip(node.ops, node.comparators, strict=True):
            lhs = self.visit(left)
            if isinstance(op, ast.In | ast.NotIn):
                values = ", ".join(self.visit(e) for e in comp.elts)  # type: ignore[attr-defined]
                test = f"{lhs}.isin([{values}])"
                parts.append(f"(~{test})" if isinstance(op, ast.NotIn) else test)
            else:
                parts.append(f"({lhs} {CMP[type(op)]} {self.visit(comp)})")
            left = comp
        return parts[0] if len(parts) == 1 else "(" + " & ".join(parts) + ")"

    def visit_IfExp(self, node: ast.IfExp) -> str:
        return self._if_else([self.visit(node.test), self.visit(node.body), self.visit(node.orelse)])

    def _if_else(self, a: list[str]) -> str:
        return f"pd.Series(np.where({a[0]}, {a[1]}, {a[2]}), index={self.table}.index)"

    def visit_List(self, node: ast.List) -> str:
        return "[" + ", ".join(self.visit(e) for e in node.elts) + "]"

    visit_Tuple = visit_List

    def visit_Call(self, node: ast.Call) -> str:
        fn = node.func.id if isinstance(node.func, ast.Name) else ""
        a = self.args(node)
        num = lambda x: f"pd.to_numeric({x}, errors='coerce')"  # noqa: E731
        date = lambda x: f"pd.to_datetime({x})"  # noqa: E731
        simple = {
            "abs": "np.abs",
            "sqrt": "np.sqrt",
            "log": "np.log",
            "log10": "np.log10",
            "exp": "np.exp",
            "floor": "np.floor",
            "ceil": "np.ceil",
        }
        if fn in simple:
            return f"{simple[fn]}({num(a[0])})"
        if fn == "round":
            return f"np.round({num(a[0])}, {a[1] if len(a) > 1 else 0})"
        if fn in ("mean", "median", "sum") or (fn in ("min", "max") and len(a) == 1):
            return f"{num(a[0])}.{fn}()"
        if fn == "sd":
            return f"{num(a[0])}.std(ddof=1)"
        if fn in ("min", "max", "row_mean", "row_sum", "row_min", "row_max"):
            agg = fn.replace("row_", "")
            return f"pd.concat([{', '.join(num(x) for x in a)}], axis=1).{agg}(axis=1)"
        if fn == "row_count":
            return f"pd.concat([{', '.join(a)}], axis=1).notna().sum(axis=1)"
        if fn == "count":
            return f"{a[0]}.notna().sum()"
        if fn == "zscore":
            return f"(({num(a[0])} - {num(a[0])}.mean()) / {num(a[0])}.std(ddof=1))"
        if fn == "rank":
            return f"{num(a[0])}.rank(method='average')"
        if fn == "lag":
            return f"{a[0]}.shift({a[1] if len(a) > 1 else 1})"
        if fn == "if_else":
            return self._if_else(a)
        if fn == "is_missing":
            return f"{a[0]}.isna()"
        if fn == "not_missing":
            return f"{a[0]}.notna()"
        if fn == "coalesce":
            out = a[0]
            for x in a[1:]:
                out = f"{out}.fillna({x})"
            return out
        strs = {"lower": "str.lower()", "upper": "str.upper()", "trim": "str.strip()", "length": "str.len()"}
        if fn in strs:
            return f"{a[0]}.astype('string').{strs[fn]}"
        if fn == "contains":
            return f"{a[0]}.astype('string').str.contains({a[1]}, regex=False)"
        if fn in ("starts_with", "ends_with"):
            return f"{a[0]}.astype('string').str.{fn.replace('_with', 'swith')}({a[1]})"
        if fn == "concat":
            return " + ".join(f"{x}.astype('string')" if x.startswith(self.table) else x for x in a)
        if fn == "number":
            return num(a[0])
        if fn == "text":
            return f"{a[0]}.astype('string')"
        if fn in ("year", "month", "day"):
            return f"{date(a[0])}.dt.{fn}"
        if fn == "weekday":
            return f"({date(a[0])}.dt.dayofweek + 1)"
        if fn == "days_between":
            return f"({date(a[1])} - {date(a[0])}).dt.days"
        if fn == "today":
            return "pd.Timestamp.today().normalize()"
        raise UnsupportedExpression(f"Function '{fn}' has no Python translation")


class RExpr(_Translator):
    CONSTANTS: ClassVar[dict[str, str]] = {
        "true": "TRUE",
        "false": "FALSE",
        "True": "TRUE",
        "False": "FALSE",
        "missing": "NA",
        "pi": "pi",
    }

    def visit_Constant(self, node: ast.Constant) -> str:
        if isinstance(node.value, bool):
            return "TRUE" if node.value else "FALSE"
        if isinstance(node.value, str):
            return r_string(node.value)
        return "NA" if node.value is None else repr(node.value)

    def visit_Name(self, node: ast.Name) -> str:
        if node.id in self.CONSTANTS and node.id not in self.names:
            return self.CONSTANTS[node.id]
        return f"{self.table}[[{r_string(self.column_name(node))}]]"

    def visit_BinOp(self, node: ast.BinOp) -> str:
        return f"({self.visit(node.left)} {R_BIN[type(node.op)]} {self.visit(node.right)})"

    def visit_UnaryOp(self, node: ast.UnaryOp) -> str:
        if isinstance(node.op, ast.Not):
            return f"(!{self.visit(node.operand)})"
        return f"({'-' if isinstance(node.op, ast.USub) else '+'}{self.visit(node.operand)})"

    def visit_BoolOp(self, node: ast.BoolOp) -> str:
        op = " & " if isinstance(node.op, ast.And) else " | "
        return "(" + op.join(self.visit(v) for v in node.values) + ")"

    def visit_Compare(self, node: ast.Compare) -> str:
        parts, left = [], node.left
        for op, comp in zip(node.ops, node.comparators, strict=True):
            lhs = self.visit(left)
            if isinstance(op, ast.In | ast.NotIn):
                values = ", ".join(self.visit(e) for e in comp.elts)  # type: ignore[attr-defined]
                test = f"({lhs} %in% c({values}))"
                parts.append(f"(!{test})" if isinstance(op, ast.NotIn) else test)
            else:
                parts.append(f"({lhs} {CMP[type(op)]} {self.visit(comp)})")
            left = comp
        return parts[0] if len(parts) == 1 else "(" + " & ".join(parts) + ")"

    def visit_IfExp(self, node: ast.IfExp) -> str:
        return f"ifelse({self.visit(node.test)}, {self.visit(node.body)}, {self.visit(node.orelse)})"

    def visit_List(self, node: ast.List) -> str:
        return "c(" + ", ".join(self.visit(e) for e in node.elts) + ")"

    visit_Tuple = visit_List

    def visit_Call(self, node: ast.Call) -> str:
        fn = node.func.id if isinstance(node.func, ast.Name) else ""
        a = self.args(node)
        num = lambda x: f"suppressWarnings(as.numeric({x}))"  # noqa: E731
        date = lambda x: f"as.Date({x})"  # noqa: E731
        simple = {
            "abs": "abs",
            "sqrt": "sqrt",
            "log": "log",
            "log10": "log10",
            "exp": "exp",
            "floor": "floor",
            "ceil": "ceiling",
        }
        if fn in simple:
            return f"{simple[fn]}({num(a[0])})"
        if fn == "round":
            return f"round({num(a[0])}, {a[1] if len(a) > 1 else 0})"
        if fn in ("mean", "median", "sum") or (fn in ("min", "max") and len(a) == 1):
            return f"{fn}({num(a[0])}, na.rm = TRUE)"
        if fn == "sd":
            return f"sd({num(a[0])}, na.rm = TRUE)"
        cols = lambda: f"cbind({', '.join(num(x) for x in a)})"  # noqa: E731
        if fn in ("row_mean", "row_sum"):
            r = "rowMeans" if fn == "row_mean" else "rowSums"
            out = f"{r}({cols()}, na.rm = TRUE)"
            # a row with no answer at all is missing, as in StatFlow (rowSums would give 0)
            return f"ifelse(rowSums(!is.na({cols()})) == 0, NA, {out})"
        if fn in ("min", "max", "row_min", "row_max"):
            agg = fn.replace("row_", "")
            fn_r = f"function(v) if (all(is.na(v))) NA else {agg}(v, na.rm = TRUE)"
            return f"suppressWarnings(apply({cols()}, 1, {fn_r}))"
        if fn == "row_count":
            return f"rowSums(!is.na(cbind({', '.join(a)})))"
        if fn == "count":
            return f"sum(!is.na({a[0]}))"
        if fn == "zscore":
            return f"as.numeric(scale({num(a[0])}))"
        if fn == "rank":
            return f"rank({num(a[0])}, na.last = 'keep')"
        if fn == "lag":
            k = a[1] if len(a) > 1 else "1"
            return f"c(rep(NA, {k}), head({a[0]}, -{k}))"
        if fn == "if_else":
            return f"ifelse({a[0]}, {a[1]}, {a[2]})"
        if fn == "is_missing":
            return f"is.na({a[0]})"
        if fn == "not_missing":
            return f"!is.na({a[0]})"
        if fn == "coalesce":
            out = a[-1]
            for x in reversed(a[:-1]):
                out = f"ifelse(is.na({x}), {out}, {x})"
            return out
        if fn == "lower":
            return f"tolower({a[0]})"
        if fn == "upper":
            return f"toupper({a[0]})"
        if fn == "trim":
            return f"trimws({a[0]})"
        if fn == "length":
            return f"nchar({a[0]})"
        if fn == "contains":
            return f"grepl({a[1]}, {a[0]}, fixed = TRUE)"
        if fn == "starts_with":
            return f"startsWith(as.character({a[0]}), {a[1]})"
        if fn == "ends_with":
            return f"endsWith(as.character({a[0]}), {a[1]})"
        if fn == "concat":
            return f"paste0({', '.join(a)})"
        if fn == "number":
            return num(a[0])
        if fn == "text":
            return f"as.character({a[0]})"
        fmt = {"year": "%Y", "month": "%m", "day": "%d"}
        if fn in fmt:
            return f"as.integer(format({date(a[0])}, '{fmt[fn]}'))"
        if fn == "weekday":
            return f"as.integer(format({date(a[0])}, '%u'))"
        if fn == "days_between":
            return f"as.numeric({date(a[1])} - {date(a[0])})"
        if fn == "today":
            return "Sys.Date()"
        raise UnsupportedExpression(f"Function '{fn}' has no R translation")


def to_python(expression: str, table: str) -> str:
    tree, names = parse(expression)
    return PythonExpr(table, names).visit(tree)


def to_r(expression: str, table: str) -> str:
    tree, names = parse(expression)
    return RExpr(table, names).visit(tree)
