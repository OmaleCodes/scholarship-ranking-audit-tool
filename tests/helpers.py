"""Small builders used by several test files."""

from src.models import Applicant, Criterion, ScholarshipConfig
from src.ranking import rank_applicants
from src.scorer import score_all


def make_config(awards: int = 2, **overrides) -> ScholarshipConfig:
    criteria = (
        Criterion("academic", "gpa", 50, "scale", 0, 5),
        Criterion(
            "need",
            "income",
            30,
            "mapping",
            mapping={"low": 1.0, "middle": 0.6, "high": 0.2},
        ),
        Criterion("essay", "essay", 20, "scale", 0, 10),
    )
    settings = {
        "name": "Test",
        "awards": awards,
        "criteria": criteria,
        "tie_breakers": ("academic", "need"),
        "fairness_attributes": ("zone",),
        "fairness_threshold": 0.8,
        "min_group_size": 5,
        "min_expected_awards": 1.0,
    }
    settings.update(overrides)
    return ScholarshipConfig(**settings)


def make_applicant(
    applicant_id: str,
    gpa: float = 4.0,
    income: str = "middle",
    essay: float = 5.0,
    zone: str = "North",
    **attributes: str,
) -> Applicant:
    return Applicant(
        applicant_id,
        f"Name {applicant_id}",
        {"gpa": gpa, "income": income, "essay": essay},
        {"zone": zone, **attributes},
    )


def rank(applicants: list[Applicant], config: ScholarshipConfig):
    return rank_applicants(score_all(applicants, config), config)
