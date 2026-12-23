"""Study Mode scores (Appendix F): SUS, raw NASA-TLX, perceived transparency and the comprehension quiz.

The formulas are the published ones; every score is computed from the raw answers, never invented.
"""

from __future__ import annotations

SUS_ITEMS = 10
TLX_SCALES = ("mental", "physical", "temporal", "performance", "effort", "frustration")
TRANSPARENCY_ITEMS = 8
# Sauro & Lewis curved grading scale for the SUS (Quantifying the User Experience, 2nd ed., 2016,
# Table 8.5): the lower bound of each grade, from 241 industrial studies (68 = middle of C).
SUS_GRADES: tuple[tuple[float, str], ...] = (
    (84.1, "A+"),
    (80.8, "A"),
    (78.9, "A-"),
    (77.2, "B+"),
    (74.1, "B"),
    (72.6, "B-"),
    (71.1, "C+"),
    (65.0, "C"),
    (62.7, "C-"),
    (51.7, "D"),
    (0.0, "F"),
)


def _answers(answers: list[int], n: int, what: str) -> list[int]:
    if len(answers) != n:
        raise ValueError(f"{what} needs {n} answers, got {len(answers)}")
    for a in answers:
        if not isinstance(a, int) or not 1 <= a <= 5:
            raise ValueError(f"{what} answers must be integers from 1 to 5, got {a!r}")
    return answers


def sus_score(answers: list[int]) -> float:
    """Brooke's SUS score (0–100): odd items − 1, even items 5 − answer, sum × 2.5."""
    answers = _answers(answers, SUS_ITEMS, "SUS")
    total = sum(a - 1 if i % 2 == 0 else 5 - a for i, a in enumerate(answers))
    return total * 2.5


def sus_grade(score: float) -> str:
    """Grade on the Sauro & Lewis curved scale (scores are multiples of 2.5, so the bounds never tie)."""
    return next(grade for cutoff, grade in SUS_GRADES if score >= cutoff)


def nasa_tlx_mean(scores: dict[str, int]) -> float:
    """Raw NASA-TLX (Hart & Staveland 1988): mean of the six 0–100 scales. Every scale points the same way,
    performance included (0 = perfect, 100 = failure, as on the standard form), so nothing is reversed."""
    missing = [s for s in TLX_SCALES if s not in scores]
    if missing:
        raise ValueError("Missing NASA-TLX scales: " + ", ".join(missing))
    values = []
    for scale in TLX_SCALES:
        v = int(scores[scale])
        if not 0 <= v <= 100:
            raise ValueError(f"NASA-TLX '{scale}' must be 0–100, got {v}")
        values.append(v)
    return sum(values) / len(values)


def mean_item(answers: list[int], what: str = "scale", n: int = TRANSPARENCY_ITEMS) -> float:
    return sum(_answers(answers, n, what)) / n


def quiz_score(answers: list[int]) -> int:
    """Number of correct comprehension answers (one 0/1 per item)."""
    if any(a not in (0, 1) for a in answers):
        raise ValueError("Quiz answers must be 0 (wrong) or 1 (correct)")
    return sum(answers)
