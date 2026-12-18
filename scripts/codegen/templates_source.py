"""Source of the R and Python code templates of the built-in nodes (ADR 0016).

Run  uv run python scripts/codegen/templates_source.py  to write them into each node.yaml
(the ``code_template`` block is replaced; everything else in the manifest is kept).

Conventions: ``{{ inp }}`` is the input table variable, ``{{ out }}`` the variable the step assigns;
statistical steps also assign ``{{ out }}_p``. Temporary Python names start with ``_``, R names with ``.``.
Python code avoids f-strings (their braces clash with Jinja) and uses %-formatting.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

T: dict[str, dict[str, str]] = {}

# ============================================================================ io
T["io.read_csv"] = {
    "python": """{{ out }} = pd.read_csv({{ path | py }}, sep={{ csv_sep | py }}, decimal={{ decimal | py }}, encoding={{ csv_encoding | py }})
print({{ out }}.shape)""",
    "r": """{{ out }} <- read.csv({{ path | r }}, sep = {{ csv_sep | r }}, dec = {{ decimal | r }}, fileEncoding = {{ csv_encoding_r | r }},
  check.names = FALSE, na.strings = c("", "NA"))
print(dim({{ out }}))""",
}
T["io.read_excel"] = {
    "python": """{{ out }} = pd.read_excel({{ path | py }}, sheet_name={{ (sheet or 0) | py }}, header={{ header_row - 1 }})""",
    "r": """{{ out }} <- as.data.frame(readxl::read_excel({{ path | r }}, sheet = {{ (sheet or 1) | r }}, skip = {{ header_row - 1 }}))""",
}
T["io.read_parquet"] = {
    "python": """{{ out }} = pd.read_parquet({{ path | py }}{% if column_list %}, columns={{ column_list | py }}{% endif %})""",
    "r": """{{ out }} <- as.data.frame(arrow::read_parquet({{ path | r }}{% if column_list %}, col_select = {{ column_list | r }}{% endif %}))""",
}
T["io.read_spss"] = {
    "python": """import pyreadstat
{{ out }}, _meta = pyreadstat.read_sav({{ path | py }}, apply_value_formats={{ apply_labels | py }})""",
    "r": """{{ out }} <- haven::read_sav({{ path | r }})
{{ out }} <- as.data.frame({% if apply_labels %}haven::as_factor({{ out }}){% else %}haven::zap_labels({{ out }}){% endif %})""",
}
T["io.read_stata"] = {
    "python": """import pyreadstat
{{ out }}, _meta = pyreadstat.read_dta({{ path | py }}, apply_value_formats={{ apply_labels | py }})""",
    "r": """{{ out }} <- haven::read_dta({{ path | r }})
{{ out }} <- as.data.frame({% if apply_labels %}haven::as_factor({{ out }}){% else %}haven::zap_labels({{ out }}){% endif %})""",
}
T["io.read_sqlite"] = {
    "python": """with sqlite3.connect({{ path | py }}) as _con:
    {{ out }} = pd.read_sql_query({{ sql | py }}, _con)""",
    "r": """.con <- DBI::dbConnect(RSQLite::SQLite(), {{ path | r }})
{{ out }} <- DBI::dbGetQuery(.con, {{ sql | r }})
DBI::dbDisconnect(.con)""",
}
T["survey.read_survey"] = {
    "python": """{% if excel %}{{ out }} = pd.read_excel({{ path | py }}, dtype=object)
{% else %}{{ out }} = pd.read_csv({{ path | py }}, sep={{ csv_sep | py }}, encoding={{ csv_encoding | py }}, dtype=str, keep_default_na=False)
{% endif %}
{{ out }} = {{ out }}.replace({"": pd.NA, "N/A": pd.NA, "n/a": pd.NA})
{% if plan %}
{% if plan.complete_only %}{{ out }} = {{ out }}[{{ out }}["submitdate"].notna()]  # completed responses only
{% endif %}
{% if plan.drop %}{{ out }} = {{ out }}.drop(columns={{ plan.drop | py }})  # technical columns
{% endif %}
{% if plan.rename %}{{ out }} = {{ out }}.rename(columns={{ plan.rename | py }})
{% endif %}
{{ out }} = {{ out }}.reset_index(drop=True)
{% for col in plan.numeric %}
{{ out }}[{{ col | py }}] = pd.to_numeric({{ out }}[{{ col | py }}])
{% endfor %}
{% for col, mapping in plan.answer_maps.items() %}
{{ out }}[{{ col | py }}] = {{ out }}[{{ col | py }}].map({{ mapping | py }}).astype("Int64")
{% endfor %}
{% endif %}""",
    "r": """{% if excel %}{{ out }} <- as.data.frame(readxl::read_excel({{ path | r }}, col_types = "text"))
{% else %}{{ out }} <- read.csv({{ path | r }}, sep = {{ csv_sep | r }}, fileEncoding = {{ csv_encoding_r | r }}, colClasses = "character",
  check.names = FALSE, na.strings = c("", "N/A", "n/a"))
{% endif %}
{% if plan %}
{% if plan.complete_only %}{{ out }} <- {{ out }}[!is.na({{ out }}$submitdate), , drop = FALSE]  # completed responses only
{% endif %}
{% if plan.drop %}{{ out }} <- {{ out }}[, setdiff(names({{ out }}), {{ plan.drop | r }}), drop = FALSE]  # technical columns
{% endif %}
{% if plan.rename %}.old <- {{ plan.rename.keys() | list | r }}
names({{ out }})[match(.old, names({{ out }}))] <- {{ plan.rename.values() | list | r }}
{% endif %}
rownames({{ out }}) <- NULL
{% for col in plan.numeric %}
{{ out }}[[{{ col | r }}]] <- as.numeric({{ out }}[[{{ col | r }}]])
{% endfor %}
{% for col, mapping in plan.answer_maps.items() %}
{{ out }}[[{{ col | r }}]] <- unname({{ mapping | r }}[{{ out }}[[{{ col | r }}]]])
{% endfor %}
{% endif %}""",
}

# ============================================================================ prep
T["prep.clean_text"] = {
    "python": """{{ out }} = {{ inp }}.copy()
{% if columns %}_cols = {{ columns | py }}
{% else %}_cols = [c for c in {{ inp }}.columns if not pd.api.types.is_numeric_dtype({{ inp }}[c]) and not pd.api.types.is_datetime64_any_dtype({{ inp }}[c])]
{% endif %}
for _c in _cols:
    _s = {{ out }}[_c].astype("string")
{% if trim %}
    _s = _s.str.strip()
{% endif %}
{% if collapse %}
    _s = _s.str.replace(r"\\s+", " ", regex=True)
{% endif %}
{% if case != 'keep' %}
    _s = _s.str.{{ case }}()
{% endif %}
{% if empty_to_missing %}
    _s = _s.mask(_s == "")
{% endif %}
    {{ out }}[_c] = _s""",
    "r": """{{ out }} <- {{ inp }}
{% if columns %}.cols <- {{ columns | r }}
{% else %}.cols <- names({{ inp }})[!vapply({{ inp }}, function(v) is.numeric(v) || inherits(v, c("Date", "POSIXt")), logical(1))]
{% endif %}
for (.c in .cols) {
  .s <- as.character({{ out }}[[.c]])
{% if trim %}
  .s <- trimws(.s)
{% endif %}
{% if collapse %}
  .s <- gsub("\\\\s+", " ", .s)
{% endif %}
{% if case == 'lower' %}
  .s <- tolower(.s)
{% elif case == 'upper' %}
  .s <- toupper(.s)
{% elif case == 'title' %}
  .s <- gsub("(^|\\\\s)(\\\\w)", "\\\\1\\\\U\\\\2", tolower(.s), perl = TRUE)
{% endif %}
{% if empty_to_missing %}
  .s[.s == ""] <- NA
{% endif %}
  {{ out }}[[.c]] <- .s
}""",
}
T["prep.compute"] = {
    "python": """{{ out }} = {{ inp }}.copy()
{{ out }}[{{ name | py }}] = {{ formula | pyexpr(out) }}""",
    "r": """{{ out }} <- {{ inp }}
{{ out }}[[{{ name | r }}]] <- {{ formula | rexpr(out) }}""",
}
T["prep.convert_types"] = {
    "python": """{{ out }} = {{ inp }}.copy()
for _c in {{ columns | py }}:
{% if to == 'number' %}
    _s = {{ out }}[_c].astype("string").str.strip(){% if decimal_comma %}.str.replace(".", "", regex=False).str.replace(",", ".", regex=False){% endif %}

    {{ out }}[_c] = pd.to_numeric(_s, errors="coerce")
{% elif to == 'text' %}
    {{ out }}[_c] = {{ out }}[_c].astype("string")
{% elif to == 'category' %}
    {{ out }}[_c] = {{ out }}[_c].astype("category")
{% elif to == 'ordered' %}
    _levels = {{ order_list | py }} or sorted({{ out }}[_c].dropna().unique())
    {{ out }}[_c] = pd.Categorical({{ out }}[_c], categories=_levels, ordered=True)
{% elif to == 'date' %}
    {{ out }}[_c] = pd.to_datetime({{ out }}[_c], errors="coerce", dayfirst=True, format="mixed")
{% else %}
    _map = {"yes": True, "no": False, "true": True, "false": False, "1": True, "0": False, "oui": True, "non": False, "نعم": True, "لا": False}
    {{ out }}[_c] = {{ out }}[_c].astype("string").str.strip().str.lower().map(_map).astype("boolean")
{% endif %}""",
    "r": """{{ out }} <- {{ inp }}
for (.c in {{ columns | r }}) {
{% if to == 'number' %}
  .s <- trimws(as.character({{ out }}[[.c]]))
{% if decimal_comma %}
  .s <- gsub(",", ".", gsub(".", "", .s, fixed = TRUE), fixed = TRUE)
{% endif %}
  {{ out }}[[.c]] <- suppressWarnings(as.numeric(.s))
{% elif to == 'text' %}
  {{ out }}[[.c]] <- as.character({{ out }}[[.c]])
{% elif to == 'category' %}
  {{ out }}[[.c]] <- factor({{ out }}[[.c]])
{% elif to == 'ordered' %}
  .levels <- {% if order_list %}{{ order_list | r }}{% else %}sort(unique(na.omit({{ out }}[[.c]]))){% endif %}

  {{ out }}[[.c]] <- factor({{ out }}[[.c]], levels = .levels, ordered = TRUE)
{% elif to == 'date' %}
  {{ out }}[[.c]] <- as.Date(as.character({{ out }}[[.c]]), tryFormats = c("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"), optional = TRUE)
{% else %}
  .map <- c(yes = TRUE, no = FALSE, true = TRUE, false = FALSE, "1" = TRUE, "0" = FALSE, oui = TRUE, non = FALSE)
  {{ out }}[[.c]] <- unname(.map[tolower(trimws(as.character({{ out }}[[.c]])))])
{% endif %}
}""",
}
T["prep.dates"] = {
    "python": """{{ out }} = {{ inp }}.copy()
{% macro parse(col) %}{% if format == 'excel_serial' %}pd.to_datetime(pd.to_numeric({{ inp }}[{{ col | py }}], errors="coerce"), unit="D", origin="1899-12-30"){% elif format == 'iso' %}pd.to_datetime({{ inp }}[{{ col | py }}], errors="coerce", format="ISO8601"){% elif format == 'month_first' %}pd.to_datetime({{ inp }}[{{ col | py }}], errors="coerce", dayfirst=False, format="mixed"){% else %}pd.to_datetime({{ inp }}[{{ col | py }}], errors="coerce", dayfirst=True, format="mixed"){% endif %}{% endmacro %}
_d = {{ parse(column) }}
{{ out }}[{{ column | py }}] = _d
{% for part in ['year', 'month', 'day', 'quarter'] %}
{% if params[part] %}
{{ out }}[{{ (column ~ '_' ~ part) | py }}] = _d.dt.{{ part }}.astype("Int64")
{% endif %}
{% endfor %}
{% if weekday %}
{{ out }}[{{ (column ~ '_weekday') | py }}] = (_d.dt.dayofweek + 1).astype("Int64")
{% endif %}
{% if days_until %}
{{ out }}[{{ ('days_' ~ column ~ '_to_' ~ days_until) | py }}] = ({{ parse(days_until) }} - _d).dt.days
{% endif %}""",
    "r": """{{ out }} <- {{ inp }}
{% macro parse(col) %}{% if format == 'excel_serial' %}as.Date(as.numeric({{ inp }}[[{{ col | r }}]]), origin = "1899-12-30"){% elif format == 'iso' %}as.Date(as.character({{ inp }}[[{{ col | r }}]]), format = "%Y-%m-%d"){% elif format == 'month_first' %}as.Date(as.character({{ inp }}[[{{ col | r }}]]), tryFormats = c("%m/%d/%Y", "%m-%d-%Y"), optional = TRUE){% else %}as.Date(as.character({{ inp }}[[{{ col | r }}]]), tryFormats = c("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"), optional = TRUE){% endif %}{% endmacro %}
.d <- {{ parse(column) }}
{{ out }}[[{{ column | r }}]] <- .d
{% if year %}
{{ out }}[[{{ (column ~ '_year') | r }}]] <- as.integer(format(.d, "%Y"))
{% endif %}
{% if month %}
{{ out }}[[{{ (column ~ '_month') | r }}]] <- as.integer(format(.d, "%m"))
{% endif %}
{% if day %}
{{ out }}[[{{ (column ~ '_day') | r }}]] <- as.integer(format(.d, "%d"))
{% endif %}
{% if quarter %}
{{ out }}[[{{ (column ~ '_quarter') | r }}]] <- (as.integer(format(.d, "%m")) - 1) %/% 3 + 1
{% endif %}
{% if weekday %}
{{ out }}[[{{ (column ~ '_weekday') | r }}]] <- as.integer(format(.d, "%u"))
{% endif %}
{% if days_until %}
{{ out }}[[{{ ('days_' ~ column ~ '_to_' ~ days_until) | r }}]] <- as.numeric({{ parse(days_until) }} - .d)
{% endif %}""",
}
T["prep.filter"] = {
    "python": """_mask = pd.Series({{ condition | pyexpr(inp) }}, index={{ inp }}.index).fillna(False).astype(bool)
{{ out }} = {{ inp }}[{% if invert %}~_mask{% else %}_mask{% endif %}].reset_index(drop=True)
print("%d of %d rows kept" % (len({{ out }}), len({{ inp }})))""",
    "r": """.mask <- {{ condition | rexpr(inp) }}
.mask[is.na(.mask)] <- FALSE
{{ out }} <- {{ inp }}[{% if invert %}!.mask{% else %}.mask{% endif %}, , drop = FALSE]
rownames({{ out }}) <- NULL
cat(nrow({{ out }}), "of", nrow({{ inp }}), "rows kept\\n")""",
}
T["prep.join"] = {
    "python": """{{ out }} = {{ inputs.left }}.merge({{ inputs.right }}, left_on={{ on | py }}, right_on={{ (right_on or on) | py }}, how={{ how | py }})""",
    "r": """{{ out }} <- merge({{ inputs.left }}, {{ inputs.right }}, by.x = {{ on | r }}, by.y = {{ (right_on or on) | r }},
  all.x = {{ (how in ['left', 'outer']) | r }}, all.y = {{ (how in ['right', 'outer']) | r }}, sort = FALSE)""",
}
T["prep.missing_values"] = {
    "python": """{{ out }} = {{ inp }}.copy()
_cols = {% if columns %}{{ columns | py }}{% else %}list({{ out }}.columns){% endif %}

{% if num_codes or text_codes %}
for _c in _cols:  # user-missing codes
    if pd.api.types.is_numeric_dtype({{ out }}[_c]):
        {{ out }}[_c] = {{ out }}[_c].mask({{ out }}[_c].isin({{ num_codes | py }}))
    else:
        {{ out }}[_c] = {{ out }}[_c].mask({{ out }}[_c].astype("string").str.strip().isin({{ text_codes | py }}).fillna(False))
{% endif %}
{% if strategy == 'drop_rows' %}
{{ out }} = {{ out }}.dropna(subset=_cols).reset_index(drop=True)
{% elif strategy in ['mean', 'median'] %}
for _c in _cols:
    if pd.api.types.is_numeric_dtype({{ out }}[_c]):
        {{ out }}[_c] = {{ out }}[_c].fillna({{ out }}[_c].{{ strategy }}())
{% elif strategy == 'mode' %}
for _c in _cols:
    _m = {{ out }}[_c].mode(dropna=True)
    if not _m.empty:
        {{ out }}[_c] = {{ out }}[_c].fillna(_m.iloc[0])
{% elif strategy == 'value' %}
for _c in _cols:
    {{ out }}[_c] = {{ out }}[_c].fillna(float({{ value | py }}) if pd.api.types.is_numeric_dtype({{ out }}[_c]) else {{ value | py }})
{% elif strategy == 'flag' %}
for _c in _cols:
    if {{ out }}[_c].isna().any():
        {{ out }}[_c + "_missing"] = {{ out }}[_c].isna().astype(int)
{% endif %}""",
    "r": """{{ out }} <- {{ inp }}
.cols <- {% if columns %}{{ columns | r }}{% else %}names({{ out }}){% endif %}

{% if num_codes or text_codes %}
for (.c in .cols) {  # user-missing codes
  if (is.numeric({{ out }}[[.c]])) {
    {{ out }}[[.c]][{{ out }}[[.c]] %in% {{ num_codes | r }}] <- NA
  } else {
    {{ out }}[[.c]][trimws(as.character({{ out }}[[.c]])) %in% {{ text_codes | r }}] <- NA
  }
}
{% endif %}
{% if strategy == 'drop_rows' %}
{{ out }} <- {{ out }}[complete.cases({{ out }}[.cols]), , drop = FALSE]
{% elif strategy in ['mean', 'median'] %}
for (.c in .cols) if (is.numeric({{ out }}[[.c]])) {{ out }}[[.c]][is.na({{ out }}[[.c]])] <- {{ strategy }}({{ out }}[[.c]], na.rm = TRUE)
{% elif strategy == 'mode' %}
for (.c in .cols) {
  .t <- table({{ out }}[[.c]])
  if (length(.t)) {{ out }}[[.c]][is.na({{ out }}[[.c]])] <- type.convert(names(.t)[which.max(.t)], as.is = TRUE)
}
{% elif strategy == 'value' %}
for (.c in .cols) {{ out }}[[.c]][is.na({{ out }}[[.c]])] <- if (is.numeric({{ out }}[[.c]])) as.numeric({{ value | r }}) else {{ value | r }}
{% elif strategy == 'flag' %}
for (.c in .cols) if (anyNA({{ out }}[[.c]])) {{ out }}[[paste0(.c, "_missing")]] <- as.integer(is.na({{ out }}[[.c]]))
{% endif %}""",
}
T["prep.outliers"] = {
    "python": """{{ out }} = {{ inp }}.copy()
_cols = {% if columns %}{{ columns | py }}{% else %}[c for c in {{ inp }}.columns if pd.api.types.is_numeric_dtype({{ inp }}[c]) and not pd.api.types.is_bool_dtype({{ inp }}[c])]{% endif %}

_any = pd.Series(False, index={{ inp }}.index)
for _c in _cols:
    _x = {{ inp }}[_c].dropna().astype(float)
{% if method == 'iqr' %}
    _q1, _q3 = np.quantile(_x, [0.25, 0.75])
    _lo, _hi = _q1 - {{ k }} * (_q3 - _q1), _q3 + {{ k }} * (_q3 - _q1)
{% else %}
    _lo, _hi = _x.mean() - {{ k }} * _x.std(ddof=1), _x.mean() + {{ k }} * _x.std(ddof=1)
{% endif %}
    _m = (({{ inp }}[_c] < _lo) | ({{ inp }}[_c] > _hi)).fillna(False)
    _any |= _m
{% if action == 'flag' %}
    {{ out }}[_c + "_outlier"] = _m.astype(int)
{% elif action == 'missing' %}
    {{ out }}[_c] = {{ out }}[_c].mask(_m)
{% elif action == 'winsorize' %}
    {{ out }}[_c] = {{ out }}[_c].clip(_lo, _hi)
{% endif %}
{% if action == 'remove' %}
{{ out }} = {{ out }}[~_any].reset_index(drop=True)
{% endif %}
print("%d value(s) outside the limits" % _any.sum())""",
    "r": """{{ out }} <- {{ inp }}
.cols <- {% if columns %}{{ columns | r }}{% else %}names({{ inp }})[vapply({{ inp }}, is.numeric, logical(1))]{% endif %}

.any <- rep(FALSE, nrow({{ inp }}))
for (.c in .cols) {
  .x <- {{ inp }}[[.c]]
{% if method == 'iqr' %}
  .q <- quantile(.x, c(0.25, 0.75), na.rm = TRUE, type = 7)
  .lo <- .q[[1]] - {{ k }} * diff(.q); .hi <- .q[[2]] + {{ k }} * diff(.q)
{% else %}
  .lo <- mean(.x, na.rm = TRUE) - {{ k }} * sd(.x, na.rm = TRUE); .hi <- mean(.x, na.rm = TRUE) + {{ k }} * sd(.x, na.rm = TRUE)
{% endif %}
  .m <- !is.na(.x) & (.x < .lo | .x > .hi)
  .any <- .any | .m
{% if action == 'flag' %}
  {{ out }}[[paste0(.c, "_outlier")]] <- as.integer(.m)
{% elif action == 'missing' %}
  {{ out }}[[.c]][.m] <- NA
{% elif action == 'winsorize' %}
  {{ out }}[[.c]] <- pmin(pmax(.x, .lo), .hi)
{% endif %}
}
{% if action == 'remove' %}
{{ out }} <- {{ out }}[!.any, , drop = FALSE]
{% endif %}
cat(sum(.any), "value(s) outside the limits\\n")""",
}
T["prep.pivot_longer"] = {
    "python": """{{ out }} = {{ inp }}.melt(id_vars=[c for c in {{ inp }}.columns if c not in {{ columns | py }}], value_vars={{ columns | py }},
    var_name={{ names_to | py }}, value_name={{ values_to | py }})
{% if drop_missing %}
{{ out }} = {{ out }}.dropna(subset=[{{ values_to | py }}]).reset_index(drop=True)
{% endif %}""",
    "r": """{{ out }} <- as.data.frame(tidyr::pivot_longer({{ inp }}, cols = tidyr::all_of({{ columns | r }}), names_to = {{ names_to | r }},
  values_to = {{ values_to | r }}, values_drop_na = {{ drop_missing | r }}))""",
}
T["prep.pivot_wider"] = {
    "python": """{{ out }} = {{ inp }}.pivot_table(index={{ id_columns | py }}, columns={{ names_from | py }}, values={{ values_from | py }}, aggfunc={{ aggregate | py }}).reset_index()
{{ out }}.columns.name = None""",
    "r": """{{ out }} <- as.data.frame(tidyr::pivot_wider({{ inp }}, id_cols = tidyr::all_of({{ id_columns | r }}), names_from = tidyr::all_of({{ names_from | r }}),
  values_from = tidyr::all_of({{ values_from | r }}), values_fn = {% if aggregate == 'first' %}function(v) v[1]{% elif aggregate == 'count' %}length{% else %}function(v) {{ aggregate }}(v, na.rm = TRUE){% endif %}))""",
}
T["prep.recode"] = {
    "python": """_s = {{ inp }}[{{ column | py }}]
_num = pd.to_numeric(_s, errors="coerce")
_txt = _s.astype("string")
_done = pd.Series(False, index=_s.index)
_new = pd.Series(None, index=_s.index, dtype=object)
{% for rule in rules %}
_m = {% if rule.is_else %}~_done{% else %}({{ rule.py }}) & ~_done{% endif %}

_new[_m] = {{ rule.target | py }}
_done |= _m
{% endfor %}
{% if other == 'keep' %}
_new[~_done] = _s[~_done]
{% endif %}
{{ out }} = {{ inp }}.copy()
{{ out }}[{{ (new_name or column) | py }}] = {% if ordered %}pd.Categorical(_new, categories={{ rules | map(attribute='target') | unique | list | py }}, ordered=True){% else %}_new.infer_objects(){% endif %}""",
    "r": """.s <- {{ inp }}[[{{ column | r }}]]
.num <- suppressWarnings(as.numeric(as.character(.s)))
.txt <- as.character(.s)
.done <- rep(FALSE, length(.s))
.new <- rep(NA_character_, length(.s))
{% for rule in rules %}
.m <- {% if rule.is_else %}!.done{% else %}({{ rule.r }}) & !.done{% endif %}

.new[.m] <- {{ rule.target | string | r }}
.done <- .done | .m
{% endfor %}
{% if other == 'keep' %}
.new[!.done] <- .txt[!.done]
{% endif %}
{{ out }} <- {{ inp }}
{{ out }}[[{{ (new_name or column) | r }}]] <- {% if ordered %}factor(.new, levels = unique({{ rules | map(attribute='target') | map('string') | list | r }}), ordered = TRUE){% else %}type.convert(.new, as.is = TRUE){% endif %}""",
}
T["prep.remove_duplicates"] = {
    "python": """{{ out }} = {{ inp }}.drop_duplicates(subset={{ (columns or none) | py }}, keep={{ keep | py }}).reset_index(drop=True)
print("%d duplicate row(s) removed" % (len({{ inp }}) - len({{ out }})))""",
    "r": """{{ out }} <- {{ inp }}[!duplicated({{ inp }}{% if columns %}[{{ columns | r }}]{% endif %}, fromLast = {{ (keep == 'last') | r }}), , drop = FALSE]
cat(nrow({{ inp }}) - nrow({{ out }}), "duplicate row(s) removed\\n")""",
}
T["prep.select_columns"] = {
    "python": """{{ out }} = {{ inp }}[{% if keep %}{{ keep | py }}{% else %}[c for c in {{ inp }}.columns if c not in {{ drop | py }}]{% endif %}].copy()
{% if rename_map %}
{{ out }} = {{ out }}.rename(columns={{ rename_map | py }})
{% endif %}""",
    "r": """{{ out }} <- {{ inp }}[, {% if keep %}{{ keep | r }}{% else %}setdiff(names({{ inp }}), {{ drop | r }}){% endif %}, drop = FALSE]
{% if rename_map %}
names({{ out }})[match({{ rename_map.keys() | list | r }}, names({{ out }}))] <- {{ rename_map.values() | list | r }}
{% endif %}""",
}
T["prep.sort"] = {
    "python": """{{ out }} = {{ inp }}.sort_values({{ by | py }}, ascending={{ (not descending) | py }}, kind="stable").reset_index(drop=True)""",
    "r": """{{ out }} <- {{ inp }}[order({% for b in by %}{{ inp }}[[{{ b | r }}]], {% endfor %}decreasing = {{ descending | r }}), , drop = FALSE]""",
}

# ============================================================================ explore
T["explore.describe"] = {
    "python": """{{ out }} = {{ inp }}[{% if columns %}{{ columns | py }}{% else %}list({{ inp }}.columns){% endif %}].describe(include="all").T
print({{ out }})""",
    "r": """{{ out }} <- summary({{ inp }}[{% if columns %}{{ columns | r }}{% else %}names({{ inp }}){% endif %}])
print({{ out }})""",
}
T["explore.frequencies"] = {
    "python": """for _c in {% if columns %}{{ columns | py }}{% else %}[c for c in {{ inp }}.columns if not pd.api.types.is_numeric_dtype({{ inp }}[c])]{% endif %}:
    _f = {{ inp }}[_c].value_counts(dropna=False){% if order == 'values' %}.sort_index(){% endif %}

    print(pd.DataFrame({"n": _f, "percent": (100 * _f / _f.sum()).round(1)}))
{{ out }} = _f""",
    "r": """for (.c in {% if columns %}{{ columns | r }}{% else %}names({{ inp }})[!vapply({{ inp }}, is.numeric, logical(1))]{% endif %}) {
  .f <- table({{ inp }}[[.c]], useNA = "ifany", dnn = .c){% if order == 'count' %}; .f <- sort(.f, decreasing = TRUE){% endif %}

  print(cbind(n = .f, percent = round(100 * prop.table(.f), 1)))
}
{{ out }} <- .f""",
}
T["explore.crosstab"] = {
    "python": """{{ out }} = pd.crosstab({{ inp }}[{{ row | py }}], {{ inp }}[{{ column | py }}]{% if weight %}, values={{ inp }}[{{ weight | py }}], aggfunc="sum"{% endif %}).fillna(0)
print({{ out }})
{% if percent != 'none' %}
print((100 * pd.crosstab({{ inp }}[{{ row | py }}], {{ inp }}[{{ column | py }}]{% if weight %}, values={{ inp }}[{{ weight | py }}], aggfunc="sum"{% endif %}, normalize={{ {'row': 'index', 'column': 'columns', 'total': 'all'}[percent] | py }})).round(1))
{% endif %}""",
    "r": """{{ out }} <- xtabs({% if weight %}{{ weight | bt }} {% endif %}~ {{ row | bt }} + {{ column | bt }}, data = {{ inp }})
print({{ out }})
{% if percent != 'none' %}
print(round(100 * prop.table({{ out }}{% if percent == 'row' %}, 1{% elif percent == 'column' %}, 2{% endif %}), 1))
{% endif %}""",
}
T["explore.data_dictionary"] = {
    "python": """{{ out }} = pd.DataFrame({"type": {{ inp }}.dtypes.astype(str), "non_missing": {{ inp }}.notna().sum(),
    "missing": {{ inp }}.isna().sum(), "distinct": {{ inp }}.nunique()})
print({{ out }})""",
    "r": """str({{ inp }})
{{ out }} <- data.frame(variable = names({{ inp }}), type = vapply({{ inp }}, function(v) class(v)[1], ""),
  missing = colSums(is.na({{ inp }})), distinct = vapply({{ inp }}, function(v) length(unique(na.omit(v))), 0L))
print({{ out }}, row.names = FALSE)""",
}
T["explore.data_quality"] = {
    "python": """{{ out }} = pd.DataFrame({"missing_pct": (100 * {{ inp }}.isna().mean()).round(1), "distinct": {{ inp }}.nunique()})
print({{ out }})
print("Duplicate rows:", {{ inp }}.duplicated().sum())
# StatFlow's Data Quality Score (ADR 0013) is computed in the app.""",
    "r": """{{ out }} <- data.frame(missing_pct = round(100 * colMeans(is.na({{ inp }})), 1))
print({{ out }})
cat("Duplicate rows:", sum(duplicated({{ inp }})), "\\n")
# StatFlow's Data Quality Score (ADR 0013) is computed in the app.""",
}

# ============================================================================ stats
_PY_TWO_GROUPS = """_d = {{ inp }}[[{{ outcome | py }}, {{ group | py }}]].dropna()
_levels = {% if first and second %}[{{ first | py }}, {{ second | py }}]{% else %}sorted(_d[{{ group | py }}].unique())[:2]{% endif %}

_a = _d.loc[_d[{{ group | py }}] == _levels[0], {{ outcome | py }}].astype(float)
_b = _d.loc[_d[{{ group | py }}] == _levels[1], {{ outcome | py }}].astype(float)"""
_R_TWO_GROUPS = """.d <- {{ inp }}[complete.cases({{ inp }}[c({{ outcome | r }}, {{ group | r }})]), ]
.levels <- {% if first and second %}c({{ first | r }}, {{ second | r }}){% else %}sort(unique(as.character(.d[[{{ group | r }}]])))[1:2]{% endif %}

.d <- .d[as.character(.d[[{{ group | r }}]]) %in% .levels, ]
.d[[{{ group | r }}]] <- factor(as.character(.d[[{{ group | r }}]]), levels = .levels)"""

T["stats.t_test_independent"] = {
    "python": _PY_TWO_GROUPS
    + """
{{ out }} = stats.ttest_ind(_a, _b, equal_var={{ (variant == 'student') | py }}, alternative={{ alternative | py }})
_ci = {{ out }}.confidence_interval({{ confidence }})
print("%s vs %s: t(%.2f) = %.4f, p = %.4g" % (_levels[0], _levels[1], {{ out }}.df, {{ out }}.statistic, {{ out }}.pvalue))
print("Mean difference = %.4f, %d%% CI [%.4f, %.4f]" % (_a.mean() - _b.mean(), round({{ confidence }} * 100), _ci.low, _ci.high))
{{ out }}_p = {{ out }}.pvalue""",
    "r": _R_TWO_GROUPS
    + """
{{ out }} <- t.test({{ outcome | bt }} ~ {{ group | bt }}, data = .d, var.equal = {{ (variant == 'student') | r }},
  alternative = {{ alternative | replace('-', '.') | r }}, conf.level = {{ confidence }})
print({{ out }})
{{ out }}_p <- {{ out }}$p.value""",
}
T["stats.mann_whitney"] = {
    "python": _PY_TWO_GROUPS
    + """
{{ out }} = stats.mannwhitneyu(_a, _b, use_continuity={{ continuity | py }}, alternative={{ alternative | py }}, method={{ method | py }})
print("%s vs %s: U = %.1f, p = %.4g" % (_levels[0], _levels[1], {{ out }}.statistic, {{ out }}.pvalue))
{{ out }}_p = {{ out }}.pvalue""",
    "r": _R_TWO_GROUPS
    + """
{{ out }} <- wilcox.test({{ outcome | bt }} ~ {{ group | bt }}, data = .d, alternative = {{ alternative | replace('-', '.') | r }},
  exact = {{ {'auto': none, 'exact': true, 'asymptotic': false}[method] | r }}, correct = {{ continuity | r }})
print({{ out }})
{{ out }}_p <- {{ out }}$p.value""",
}
_PY_PAIRS = """{% if layout == 'long' %}
_w = {{ inp }}.pivot_table(index={{ subject | py }}, columns={{ group | py }}, values={{ outcome | py }}, aggfunc="first")
_levels = {% if level_first and level_second %}[{{ level_first | py }}, {{ level_second | py }}]{% else %}sorted(_w.columns)[:2]{% endif %}

_pair = _w[_levels].dropna()
_x, _y = _pair[_levels[0]].astype(float), _pair[_levels[1]].astype(float)
{% else %}
_pair = {{ inp }}[[{{ first | py }}, {{ second | py }}]].apply(pd.to_numeric, errors="coerce").dropna()
_x, _y = _pair[{{ first | py }}], _pair[{{ second | py }}]
{% endif %}"""
_R_PAIRS = """{% if layout == 'long' %}
.levels <- {% if level_first and level_second %}c({{ level_first | r }}, {{ level_second | r }}){% else %}sort(unique(as.character({{ inp }}[[{{ group | r }}]])))[1:2]{% endif %}

.a <- {{ inp }}[as.character({{ inp }}[[{{ group | r }}]]) == .levels[1], c({{ subject | r }}, {{ outcome | r }})]
.b <- {{ inp }}[as.character({{ inp }}[[{{ group | r }}]]) == .levels[2], c({{ subject | r }}, {{ outcome | r }})]
.pair <- na.omit(merge(.a, .b, by = {{ subject | r }}, suffixes = c(".first", ".second")))
.x <- .pair[[{{ (outcome ~ '.first') | r }}]]; .y <- .pair[[{{ (outcome ~ '.second') | r }}]]
{% else %}
.pair <- na.omit({{ inp }}[c({{ first | r }}, {{ second | r }})])
.x <- .pair[[{{ first | r }}]]; .y <- .pair[[{{ second | r }}]]
{% endif %}"""
T["stats.t_test_paired"] = {
    "python": _PY_PAIRS
    + """
{{ out }} = stats.ttest_rel(_x, _y, alternative={{ alternative | py }})
_ci = {{ out }}.confidence_interval({{ confidence }})
print("Paired t-test: t(%d) = %.4f, p = %.4g" % ({{ out }}.df, {{ out }}.statistic, {{ out }}.pvalue))
print("Mean difference = %.4f, %d%% CI [%.4f, %.4f]" % ((_x - _y).mean(), round({{ confidence }} * 100), _ci.low, _ci.high))
{{ out }}_p = {{ out }}.pvalue""",
    "r": _R_PAIRS
    + """
{{ out }} <- t.test(.x, .y, paired = TRUE, alternative = {{ alternative | replace('-', '.') | r }}, conf.level = {{ confidence }})
print({{ out }})
{{ out }}_p <- {{ out }}$p.value""",
}
T["stats.wilcoxon"] = {
    "python": _PY_PAIRS
    + """
{{ out }} = stats.wilcoxon(_x, _y, alternative={{ alternative | py }}, correction={{ continuity | py }}, method={{ {'auto': 'auto', 'exact': 'exact', 'asymptotic': 'approx'}[method] | py }})
print("Wilcoxon signed-rank test: V = %.1f, p = %.4g" % ({{ out }}.statistic, {{ out }}.pvalue))
{{ out }}_p = {{ out }}.pvalue""",
    "r": _R_PAIRS
    + """
{{ out }} <- wilcox.test(.x, .y, paired = TRUE, alternative = {{ alternative | replace('-', '.') | r }},
  exact = {{ {'auto': none, 'exact': true, 'asymptotic': false}[method] | r }}, correct = {{ continuity | r }})
print({{ out }})
{{ out }}_p <- {{ out }}$p.value""",
}
T["stats.t_test_one_sample"] = {
    "python": """_x = pd.to_numeric({{ inp }}[{{ column | py }}], errors="coerce").dropna()
{{ out }} = stats.ttest_1samp(_x, {{ mu }}, alternative={{ alternative | py }})
_ci = {{ out }}.confidence_interval({{ confidence }})
print("t(%d) = %.4f, p = %.4g; mean = %.4f, %d%% CI [%.4f, %.4f]" % ({{ out }}.df, {{ out }}.statistic, {{ out }}.pvalue, _x.mean(), round({{ confidence }} * 100), _ci.low, _ci.high))
{{ out }}_p = {{ out }}.pvalue""",
    "r": """{{ out }} <- t.test({{ inp }}[[{{ column | r }}]], mu = {{ mu }}, alternative = {{ alternative | replace('-', '.') | r }}, conf.level = {{ confidence }})
print({{ out }})
{{ out }}_p <- {{ out }}$p.value""",
}
_PY_GROUPS = """_d = {{ inp }}[[{{ outcome | py }}, {{ group | py }}]].dropna()
_levels = sorted(_d[{{ group | py }}].unique())
_groups = [_d.loc[_d[{{ group | py }}] == _l, {{ outcome | py }}].astype(float) for _l in _levels]"""
_R_GROUPS = """.d <- {{ inp }}[complete.cases({{ inp }}[c({{ outcome | r }}, {{ group | r }})]), ]
.d[[{{ group | r }}]] <- factor(.d[[{{ group | r }}]])"""
T["stats.anova_oneway"] = {
    "python": _PY_GROUPS
    + """
{% if variant == 'auto' %}
_variant = "welch" if stats.levene(*_groups, center="median").pvalue < 0.05 else "classic"  # Brown-Forsythe test
{% else %}
_variant = {{ variant | py }}
{% endif %}
if _variant == "classic":
    {{ out }} = stats.f_oneway(*_groups)
    print("One-way ANOVA: F(%d, %d) = %.4f, p = %.4g" % (len(_groups) - 1, len(_d) - len(_groups), {{ out }}.statistic, {{ out }}.pvalue))
{% if post_hoc in ['auto', 'tukey'] %}
    print(stats.tukey_hsd(*_groups))
{% endif %}
else:
    from statsmodels.stats.oneway import anova_oneway
    {{ out }} = anova_oneway(_groups, use_var="unequal")
    print("Welch's ANOVA: F(%d, %.2f) = %.4f, p = %.4g" % ({{ out }}.df_num, {{ out }}.df_denom, {{ out }}.statistic, {{ out }}.pvalue))
{% if post_hoc in ['auto', 'games_howell'] %}
    # Games-Howell comparisons: see StatFlow's report (not available in SciPy).
{% endif %}
{{ out }}_p = {{ out }}.pvalue""",
    "r": _R_GROUPS
    + """
{% if variant == 'auto' %}
.dev <- abs(.d[[{{ outcome | r }}]] - ave(.d[[{{ outcome | r }}]], .d[[{{ group | r }}]], FUN = median))
.equal <- anova(lm(.dev ~ .d[[{{ group | r }}]]))[["Pr(>F)"]][1] >= 0.05  # Brown-Forsythe test
{% else %}
.equal <- {{ (variant == 'classic') | r }}
{% endif %}
{{ out }} <- oneway.test({{ outcome | bt }} ~ {{ group | bt }}, data = .d, var.equal = .equal)
print({{ out }})
{% if post_hoc in ['auto', 'tukey'] %}
if (.equal) print(TukeyHSD(aov({{ outcome | bt }} ~ {{ group | bt }}, data = .d)))
{% endif %}
{{ out }}_p <- {{ out }}$p.value""",
}
T["stats.kruskal_wallis"] = {
    "python": _PY_GROUPS
    + """
{{ out }} = stats.kruskal(*_groups)
print("Kruskal-Wallis: H(%d) = %.4f, p = %.4g" % (len(_groups) - 1, {{ out }}.statistic, {{ out }}.pvalue))
{% if post_hoc == 'dunn' %}
# Dunn's comparisons ({{ adjust }} adjustment): see StatFlow's report, or the scikit-posthocs package.
{% endif %}
{{ out }}_p = {{ out }}.pvalue""",
    "r": _R_GROUPS
    + """
{{ out }} <- kruskal.test({{ outcome | bt }} ~ {{ group | bt }}, data = .d)
print({{ out }})
{% if post_hoc == 'dunn' %}
# Dunn's comparisons ({{ adjust }} adjustment): dunn.test::dunn.test(.d[[{{ outcome | r }}]], .d[[{{ group | r }}]], method = {{ adjust | r }})
{% endif %}
{{ out }}_p <- {{ out }}$p.value""",
}
T["stats.chi_square"] = {
    "python": """_tab = pd.crosstab({{ inp }}[{{ row | py }}], {{ inp }}[{{ column | py }}]{% if weight %}, values={{ inp }}[{{ weight | py }}], aggfunc="sum"{% endif %}).fillna(0)
print(_tab)
{{ out }} = stats.chi2_contingency(_tab, correction={{ correction | py }})
_v = np.sqrt({{ out }}.statistic / (_tab.values.sum() * (min(_tab.shape) - 1)))
print("Chi-square(%d) = %.4f, p = %.4g, Cramer's V = %.3f" % ({{ out }}.dof, {{ out }}.statistic, {{ out }}.pvalue, _v))
{{ out }}_p = {{ out }}.pvalue
{% if exact != 'never' %}
if _tab.shape == (2, 2){% if exact == 'auto' %} and ({{ out }}.expected_freq < 5).any(){% endif %}:
    print("Fisher's exact test: p = %.4g" % stats.fisher_exact(_tab.values).pvalue)
{% endif %}""",
    "r": """.tab <- xtabs({% if weight %}{{ weight | bt }} {% endif %}~ {{ row | bt }} + {{ column | bt }}, data = {{ inp }})
print(.tab)
{{ out }} <- chisq.test(.tab, correct = {{ correction | r }})
print({{ out }})
cat("Cramer's V =", sqrt(unname({{ out }}$statistic) / (sum(.tab) * (min(dim(.tab)) - 1))), "\\n")
{{ out }}_p <- {{ out }}$p.value
{% if exact != 'never' %}
if (all(dim(.tab) == 2){% if exact == 'auto' %} && any({{ out }}$expected < 5){% endif %}) print(fisher.test(.tab))
{% endif %}""",
}
T["stats.correlation"] = {
    "python": """_cols = {{ columns | py }}
for _i, _x in enumerate(_cols):
    for _y in _cols[_i + 1:]:
        _d = {{ inp }}[[_x, _y]].apply(pd.to_numeric, errors="coerce").dropna()
        {{ out }} = stats.{{ {'pearson': 'pearsonr', 'spearman': 'spearmanr', 'kendall': 'kendalltau'}[method] }}(_d[_x], _d[_y])
        print("%s ~ %s: {{ {'pearson': 'r', 'spearman': 'rho', 'kendall': 'tau'}[method] }} = %.4f, p = %.4g, n = %d" % (_x, _y, {{ out }}.statistic, {{ out }}.pvalue, len(_d)))
{{ out }}_p = {{ out }}.pvalue""",
    "r": """.cols <- {{ columns | r }}
for (.i in seq_along(.cols)) for (.j in seq_along(.cols)) if (.i < .j) {
  {{ out }} <- cor.test({{ inp }}[[.cols[.i]]], {{ inp }}[[.cols[.j]]], method = {{ method | r }}{% if method == 'pearson' %}, conf.level = {{ confidence }}{% endif %})
  cat(.cols[.i], "~", .cols[.j], ":\\n"); print({{ out }})
}
{{ out }}_p <- {{ out }}$p.value""",
}
T["stats.linear_regression"] = {
    "python": """import statsmodels.formula.api as smf
_d = {{ inp }}[{{ ([outcome] + predictors) | py }}].dropna()
{{ out }} = smf.ols({{ ('Q(' ~ (outcome | py) ~ ') ~ ' ~ py_rhs) | py }}, data=_d).fit()
print({{ out }}.summary())
print({{ out }}.conf_int(alpha={{ 1 - confidence }}))
{{ out }}_p = {{ out }}.f_pvalue""",
    "r": """{{ out }} <- lm({{ outcome | bt }} ~ {{ r_rhs }}, data = {{ inp }})
print(summary({{ out }}))
print(confint({{ out }}, level = {{ confidence }}))
.f <- summary({{ out }})$fstatistic
{{ out }}_p <- unname(pf(.f[1], .f[2], .f[3], lower.tail = FALSE))""",
}
T["stats.logistic_regression"] = {
    "python": """import statsmodels.formula.api as smf
_d = {{ inp }}[{{ ([outcome] + predictors) | py }}].dropna()
_event = {{ event | py }} or sorted(_d[{{ outcome | py }}].astype(str).unique())[1]
_d["_event"] = (_d[{{ outcome | py }}].astype(str) == _event).astype(int)
{{ out }} = smf.logit({{ ('_event ~ ' ~ py_rhs) | py }}, data=_d).fit(disp=False)
print({{ out }}.summary())
print("Odds ratios:"); print(np.exp({{ out }}.params))
{{ out }}_p = {{ out }}.llr_pvalue""",
    "r": """.d <- na.omit({{ inp }}[c({{ ([outcome] + predictors) | r }})])
.event <- {% if event %}{{ event | r }}{% else %}sort(unique(as.character(.d[[{{ outcome | r }}]])))[2]{% endif %}

.d$.event <- as.integer(as.character(.d[[{{ outcome | r }}]]) == .event)
{{ out }} <- glm(.event ~ {{ r_rhs }}, family = binomial, data = .d)
print(summary({{ out }}))
print(exp(cbind(OR = coef({{ out }}), confint.default({{ out }}, level = {{ confidence }}))))
{{ out }}_p <- pchisq({{ out }}$null.deviance - {{ out }}$deviance, {{ out }}$df.null - {{ out }}$df.residual, lower.tail = FALSE)""",
}
T["stats.power"] = {
    "python": """from statsmodels.stats import power as smp
{% set unknown = {'n': 'None', 'power': 'None', 'effect': 'None'} %}
{% if test in ['t_two', 't_paired', 't_one', 'anova', 'chi_square'] %}
{% if test == 't_two' %}_a = smp.TTestIndPower(); _kw = {}
{% elif test in ['t_paired', 't_one'] %}_a = smp.TTestPower(); _kw = {}
{% elif test == 'anova' %}_a = smp.FTestAnovaPower(); _kw = {"k_groups": {{ groups }}}
{% else %}_a = smp.GofChisquarePower(); _kw = {"n_bins": {{ df + 1 }}}
{% endif %}
{% set nobs = 'nobs1' if test == 't_two' else 'nobs' %}
{{ out }} = _a.solve_power(effect_size={{ 'None' if solve_for == 'effect' else effect }}, {{ nobs }}={{ 'None' if solve_for == 'n' else n }}, alpha={{ alpha }}, power={{ 'None' if solve_for == 'power' else power }}, **_kw)
print("{{ solve_for }} = %.4f" % {{ out }})
{% else %}
# correlation: Fisher z approximation
_z = stats.norm.ppf
{% if solve_for == 'n' %}{{ out }} = ((_z(1 - {{ alpha }} / 2) + _z({{ power }})) / np.arctanh({{ effect }})) ** 2 + 3
{% elif solve_for == 'power' %}{{ out }} = stats.norm.cdf(np.arctanh({{ effect }}) * np.sqrt({{ n }} - 3) - _z(1 - {{ alpha }} / 2))
{% else %}{{ out }} = np.tanh((_z(1 - {{ alpha }} / 2) + _z({{ power }})) / np.sqrt({{ n }} - 3))
{% endif %}
print("{{ solve_for }} = %.4f" % {{ out }})
{% endif %}""",
    "r": """{% set arg = {'n': 'n = NULL', 'power': 'power = NULL', 'effect': 'NULL'} %}
{% if test in ['t_two', 't_paired', 't_one'] %}
{{ out }} <- power.t.test({% if solve_for != 'n' %}n = {{ n }}, {% endif %}{% if solve_for != 'effect' %}delta = {{ effect }}, {% endif %}sd = 1, sig.level = {{ alpha }},
  {% if solve_for != 'power' %}power = {{ power }}, {% endif %}type = {{ {'t_two': 'two.sample', 't_paired': 'paired', 't_one': 'one.sample'}[test] | r }})
{% elif test == 'anova' %}
{{ out }} <- pwr::pwr.anova.test(k = {{ groups }}{% if solve_for != 'n' %}, n = {{ n }} / {{ groups }}{% endif %}{% if solve_for != 'effect' %}, f = {{ effect }}{% endif %}, sig.level = {{ alpha }}{% if solve_for != 'power' %}, power = {{ power }}{% endif %})
{% elif test == 'correlation' %}
{{ out }} <- pwr::pwr.r.test({% if solve_for != 'n' %}n = {{ n }}, {% endif %}{% if solve_for != 'effect' %}r = {{ effect }}, {% endif %}sig.level = {{ alpha }}{% if solve_for != 'power' %}, power = {{ power }}{% endif %})
{% else %}
{{ out }} <- pwr::pwr.chisq.test(df = {{ df }}{% if solve_for != 'n' %}, N = {{ n }}{% endif %}{% if solve_for != 'effect' %}, w = {{ effect }}{% endif %}, sig.level = {{ alpha }}{% if solve_for != 'power' %}, power = {{ power }}{% endif %})
{% endif %}
print({{ out }})""",
}
T["stats.adjust_p"] = {
    "python": """from statsmodels.stats.multitest import multipletests
_p = [{% for v in input_vars %}{{ v }}_p{{ ', ' if not loop.last }}{% endfor %}]
_reject, {{ out }}, _, _ = multipletests(_p, alpha={{ alpha }}, method={{ {'holm': 'holm', 'bonferroni': 'bonferroni', 'BH': 'fdr_bh'}[method] | py }})
print(pd.DataFrame({"p": _p, "adjusted_p": {{ out }}, "significant": _reject}))""",
    "r": """.p <- c({% for v in input_vars %}{{ v }}_p{{ ', ' if not loop.last }}{% endfor %})
{{ out }} <- p.adjust(.p, method = {{ method | r }})
print(data.frame(p = .p, adjusted_p = {{ out }}, significant = {{ out }} < {{ alpha }}))""",
}

# ============================================================================ survey
T["survey.reverse_items"] = {
    "python": """_items = {{ items | py }}
_low = {% if scale_min is not none %}{{ scale_min }}{% else %}{{ inp }}[_items].min().min()  # lowest answer given{% endif %}

_high = {% if scale_max is not none %}{{ scale_max }}{% else %}{{ inp }}[_items].max().max()  # highest answer given{% endif %}

{{ out }} = {{ inp }}.copy()
for _c in _items:
    {{ out }}[_c{% if mode == 'new' %} + {{ suffix | py }}{% endif %}] = _low + _high - {{ inp }}[_c]""",
    "r": """.items <- {{ items | r }}
.low <- {% if scale_min is not none %}{{ scale_min }}{% else %}min(unlist({{ inp }}[.items]), na.rm = TRUE)  # lowest answer given{% endif %}

.high <- {% if scale_max is not none %}{{ scale_max }}{% else %}max(unlist({{ inp }}[.items]), na.rm = TRUE)  # highest answer given{% endif %}

{{ out }} <- {{ inp }}
for (.c in .items) {{ out }}[[{% if mode == 'new' %}paste0(.c, {{ suffix | r }}){% else %}.c{% endif %}]] <- .low + .high - {{ inp }}[[.c]]""",
}
T["survey.scale_score"] = {
    "python": """_items = {{ inp }}[{{ items | py }}].apply(pd.to_numeric, errors="coerce")
_score = _items.mean(axis=1){% if method == 'sum' %} * {{ items | length }}{% endif %}

{{ out }} = {{ inp }}.copy()
{{ out }}[{{ name | py }}] = _score.where(_items.notna().sum(axis=1) >= {{ need }})  # at least {{ need }} of {{ items | length }} items answered
print({{ out }}[{{ name | py }}].describe())""",
    "r": """.items <- {{ inp }}[{{ items | r }}]
{{ out }} <- {{ inp }}
{{ out }}[[{{ name | r }}]] <- ifelse(rowSums(!is.na(.items)) >= {{ need }}, rowMeans(.items, na.rm = TRUE){% if method == 'sum' %} * {{ items | length }}{% endif %}, NA)
print(summary({{ out }}[[{{ name | r }}]]))""",
}
T["survey.reliability"] = {
    "python": """_x = {{ inp }}[{{ items | py }}].apply(pd.to_numeric, errors="coerce").dropna()
{% for c in reverse %}
_x[{{ c | py }}] = {{ scale_min if scale_min is not none else '_x.min().min()' }} + {{ scale_max if scale_max is not none else '_x.max().max()' }} - _x[{{ c | py }}]  # reversed
{% endfor %}
_k = _x.shape[1]
_cov = _x.cov()
{{ out }} = _k / (_k - 1) * (1 - np.trace(_cov) / _cov.values.sum())
print("Cronbach's alpha = %.3f (n = %d, k = %d)" % ({{ out }}, len(_x), _k))
for _c in _x.columns:
    print("  %s: corrected item-total r = %.3f" % (_c, _x[_c].corr(_x.drop(columns=_c).sum(axis=1))))""",
    "r": """.x <- na.omit({{ inp }}[{{ items | r }}])
{% for c in reverse %}
.x[[{{ c | r }}]] <- {{ scale_min if scale_min is not none else 'min(.x)' }} + {{ scale_max if scale_max is not none else 'max(.x)' }} - .x[[{{ c | r }}]]  # reversed
{% endfor %}
{{ out }} <- psych::alpha(.x, check.keys = FALSE)
print({{ out }})
print(psych::omega(.x, nfactors = 1, plot = FALSE)$omega.tot)""",
}
T["survey.efa"] = {
    "python": """# Needs the factor_analyzer package (pip install factor_analyzer).
from factor_analyzer import FactorAnalyzer, calculate_bartlett_sphericity, calculate_kmo
_x = {{ inp }}[{{ items | py }}].apply(pd.to_numeric, errors="coerce").dropna()
print("KMO = %.3f" % calculate_kmo(_x)[1])
print("Bartlett: chi2 = %.2f, p = %.4g" % calculate_bartlett_sphericity(_x))
{% if n_factors %}
_m = {{ n_factors }}
{% else %}
# parallel analysis: keep factors whose eigenvalue beats the 95th percentile of random data
_obs = np.sort(np.linalg.eigvalsh(np.corrcoef(_x.T)))[::-1]
_rng = np.random.default_rng({{ seed }})
_sim = np.array([np.sort(np.linalg.eigvalsh(np.corrcoef(_rng.standard_normal(_x.shape).T)))[::-1] for _ in range(100)])
_below = _obs <= np.percentile(_sim, 95, axis=0)
_m = max(1, int(np.argmax(_below)) if _below.any() else len(_obs))
{% endif %}
{{ out }} = FactorAnalyzer(n_factors=_m, rotation={{ (none if rotation == 'none' else rotation) | py }}, method="minres")
{{ out }}.fit(_x)
print(pd.DataFrame({{ out }}.loadings_, index=_x.columns, columns=["F%d" % (i + 1) for i in range(_m)]).round(2))""",
    "r": """.x <- na.omit({{ inp }}[{{ items | r }}])
print(psych::KMO(.x))
print(psych::cortest.bartlett(cor(.x), n = nrow(.x)))
{% if n_factors %}
.m <- {{ n_factors }}
{% else %}
set.seed({{ seed }})
.m <- max(1, psych::fa.parallel(.x, fa = "fa", plot = FALSE)$nfact)
{% endif %}
{{ out }} <- psych::fa(.x, nfactors = .m, fm = {{ method | r }}, rotate = {{ rotation | r }})
print({{ out }}$loadings, cutoff = {{ cutoff }})""",
}

# ============================================================================ viz
T["viz.histogram"] = {
    "python": """_col = {% if column %}{{ column | py }}{% else %}{{ inp }}.select_dtypes("number").columns[0]{% endif %}

_x = pd.to_numeric({{ inp }}[_col], errors="coerce").dropna()
plt.figure()
plt.hist(_x, bins={{ (bins or 'auto') | py }}, color="#0072B2", edgecolor="white")
plt.xlabel(_col); plt.ylabel("Count")
plt.show()""",
    "r": """.col <- {% if column %}{{ column | r }}{% else %}names({{ inp }})[vapply({{ inp }}, is.numeric, logical(1))][1]{% endif %}

hist({{ inp }}[[.col]], breaks = {{ bins if bins else '"Sturges"' }}, col = "#0072B2", border = "white", main = .col, xlab = .col)""",
}
T["viz.box_plot"] = {
    "python": """{{ inp }}.boxplot(column={{ column | py }}{% if group %}, by={{ group | py }}{% endif %}, grid=False)
plt.show()""",
    "r": """boxplot({% if group %}{{ column | bt }} ~ {{ group | bt }}, data = {{ inp }}{% else %}{{ inp }}[[{{ column | r }}]], ylab = {{ column | r }}{% endif %}, col = "#56B4E9")""",
}
T["viz.bar_chart"] = {
    "python": """{% if statistic in ['count', 'percent'] %}
_t = {% if group %}pd.crosstab({{ inp }}[{{ x | py }}], {{ inp }}[{{ group | py }}]){% else %}{{ inp }}[{{ x | py }}].value_counts().sort_index(){% endif %}

{% if statistic == 'percent' %}
_t = 100 * _t / _t.sum()
{% endif %}
{% else %}
_t = {{ inp }}.groupby({% if group %}[{{ x | py }}, {{ group | py }}]{% else %}{{ x | py }}{% endif %})[{{ y | py }}].{{ statistic }}(){% if group %}.unstack(){% endif %}

{% endif %}
_t.plot.{{ 'barh' if horizontal else 'bar' }}()
plt.show()""",
    "r": """{% if statistic in ['count', 'percent'] %}
.t <- table({% if group %}{{ inp }}[[{{ group | r }}]], {% endif %}{{ inp }}[[{{ x | r }}]])
{% if statistic == 'percent' %}
.t <- 100 * prop.table(.t{% if group %}, 2{% endif %})
{% endif %}
{% else %}
.t <- tapply({{ inp }}[[{{ y | r }}]], list({% if group %}{{ inp }}[[{{ group | r }}]], {% endif %}{{ inp }}[[{{ x | r }}]]), {{ statistic }}, na.rm = TRUE)
{% endif %}
barplot(.t, beside = TRUE, horiz = {{ horizontal | r }}{% if group %}, legend.text = TRUE{% endif %})""",
}
T["viz.scatter_plot"] = {
    "python": """_d = {{ inp }}[[{{ x | py }}, {{ y | py }}]].apply(pd.to_numeric, errors="coerce").dropna()
plt.figure()
plt.scatter(_d[{{ x | py }}], _d[{{ y | py }}], alpha=0.6, color="#0072B2")
{% if trend %}
_slope, _intercept = np.polyfit(_d[{{ x | py }}], _d[{{ y | py }}], 1)
_xs = np.linspace(_d[{{ x | py }}].min(), _d[{{ x | py }}].max(), 100)
plt.plot(_xs, _intercept + _slope * _xs, color="#D55E00")
{% endif %}
plt.xlabel({{ x | py }}); plt.ylabel({{ y | py }})
plt.show()""",
    "r": """plot({{ y | bt }} ~ {{ x | bt }}, data = {{ inp }}, pch = 19, col = adjustcolor("#0072B2", 0.6))
{% if trend %}
abline(lm({{ y | bt }} ~ {{ x | bt }}, data = {{ inp }}), col = "#D55E00", lwd = 2)
{% endif %}""",
}


# ============================================================================ writer
def block(templates: dict[str, str]) -> str:
    lines = ["code_template:"]
    for lang in ("python", "r"):
        lines.append(f"  {lang}: |-")
        lines += [("    " + line) if line.strip() else "" for line in templates[lang].splitlines()]
    return "\n".join(lines) + "\n"


def main() -> None:
    manifests = {p: p.read_text(encoding="utf-8") for p in ROOT.glob("toolboxes/*/nodes/*/node.yaml")}
    by_id = {re.search(r"^id: (\S+)", t, re.M).group(1): p for p, t in manifests.items()}  # type: ignore[union-attr]
    missing = sorted(set(by_id) - set(T))
    if missing:
        raise SystemExit(f"No templates for: {', '.join(missing)}")
    for node_id, templates in T.items():
        path = by_id[node_id]
        text = manifests[path]
        replacement = block(templates)
        new, count = re.subn(
            r"^code_template:\n(?:(?:[ \t].*)?\n)*", lambda _m, r=replacement: r, text, flags=re.M
        )
        if count != 1:
            raise SystemExit(f"{path}: no code_template block")
        path.write_text(new, encoding="utf-8", newline="\n")
    print(f"Wrote code templates for {len(T)} nodes")


if __name__ == "__main__":
    main()
