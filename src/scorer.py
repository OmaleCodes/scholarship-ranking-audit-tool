"""The rules-based scorer: every criterion turns a value into points, and we keep the working."""

from src.models import (
    Applicant,
    Criterion,
    CriterionResult,
    ScholarshipConfig,
    ScoredApplicant,
)


def normalise(criterion: Criterion, value: float | str) -> float:
    """Turn a raw value into a share between 0 and 1."""
    if criterion.kind == "scale":
        span = criterion.max_value - criterion.min_value
        return (float(value) - criterion.min_value) / span
    return criterion.mapping[str(value)]


def score_applicant(applicant: Applicant, config: ScholarshipConfig) -> ScoredApplicant:
    """Score one applicant. Only the criteria in the config are used; the audit-only
    attributes (zone, school type, gender) never reach this function's arithmetic."""
    results = []
    for criterion in config.criteria:
        raw = applicant.values[criterion.column]
        share = normalise(criterion, raw)
        points = round(share * criterion.weight, 2)
        results.append(
            CriterionResult(
                criterion=criterion.name,
                column=criterion.column,
                raw_value=raw,
                normalised=round(share, 4),
                weight=criterion.weight,
                points=points,
            )
        )
    total = round(sum(result.points for result in results), 2)
    return ScoredApplicant(applicant, tuple(results), total)


def score_all(
    applicants: list[Applicant], config: ScholarshipConfig
) -> list[ScoredApplicant]:
    return [score_applicant(applicant, config) for applicant in applicants]
