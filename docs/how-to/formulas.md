# Formulas in Filter and Compute

**Filter rows** keeps the rows where a condition is true; **Compute new variable** creates a column from
a formula. Both use the same small, safe formula language (it cannot run programs or touch files).

## Column names

Type a column name as it is: `age`, `final_grade`. If the name has spaces, accents or non-Latin letters,
put it between back ticks: `` `note finale` ``, `` `العمر` ``.

## Conditions (Filter)

| You write | Meaning |
|---|---|
| `age >= 18` | at least 18 |
| `track = 'Day'` or `track == 'Day'` | equal (text in quotes) |
| `track <> 'Online'` or `track != 'Online'` | not equal |
| `age >= 18 and tutoring = 'Yes'` | both (`AND` also works) |
| `track = 'Day' or track = 'Evening'` | either (`OR`) |
| `not is_missing(final_grade)` | has a value |
| `track in ['Day', 'Evening']` | one of a list |

## Calculations (Compute)

| Formula | Result |
|---|---|
| `math_score / 10` | arithmetic: `+ - * / ** %` |
| `row_mean(q1, q2, q3)` | mean of several columns in each row (also `row_sum`, `row_min`, `row_max`, `row_count`) |
| `zscore(study_hours)` | standardised value (also `mean`, `median`, `sd`, `min`, `max`, `sum`, `count`, `rank`, `lag`) |
| `log(income)` | `abs`, `sqrt`, `log`, `log10`, `exp`, `round(x, 1)`, `floor`, `ceil` |
| `if_else(final_grade >= 10, 'pass', 'fail')` | choose between two values |
| `coalesce(phone, email)` | first value that is not missing |
| `lower(gender)` | text: `lower`, `upper`, `trim`, `length`, `contains`, `starts_with`, `ends_with`, `concat` |
| `year(birth_date)` | dates: `year`, `month`, `day`, `weekday`, `days_between(a, b)`, `today()` |
| `number(code)` / `text(code)` | convert |

Constants: `true`, `false`, `missing`, `pi`. Missing values stay missing through calculations.

If something is wrong, the node says which column or function it does not know and suggests the closest
name.
