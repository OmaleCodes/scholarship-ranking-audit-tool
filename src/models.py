"""Data models and error types for the Scholarship Ranking Audit Tool."""

from dataclasses import dataclass, field

STATUS_AWARDED = "AWARDED"
STATUS_TIE = "TIE_AT_CUTOFF"
STATUS_NOT_AWARDED = "NOT_AWARDED"


class InputError(Exception):
    """An input file cannot be used at all (missing columns, bad settings, ...)."""


class InvalidApplicantError(Exception):
    """One applicant row breaks a rule. The message says which rule."""


@dataclass(frozen=True)
class Criterion:
    """One scoring rule, e.g. 'academic: gpa on a 0-5 scale is worth 40 points'."""

    name: str
    column: str
    weight: float
    kind: str  # "scale" (a number between min and max) or "mapping" (a label)
    min_value: float = 0.0
    max_value: float = 1.0
    mapping: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class ScholarshipConfig:
    """Everything read from criteria.json."""

    name: str
    awards: int
    criteria: tuple[Criterion, ...]
    tie_breakers: tuple[str, ...]
    fairness_attributes: tuple[str, ...] = ()
    fairness_threshold: float = 0.8
    min_group_size: int = 10
    min_expected_awards: float = 5.0


@dataclass(frozen=True)
class Applicant:
    """A checked applicant. `values` are used for scoring; `attributes` only for audits."""

    applicant_id: str
    name: str
    values: dict[str, float | str]
    attributes: dict[str, str]


@dataclass(frozen=True)
class RejectedRow:
    """A CSV row that could not be scored, with the reason."""

    row_number: int  # 1 = first data row (the header is not counted)
    reason: str
    raw: dict[str, str]


@dataclass(frozen=True)
class CriterionResult:
    """How one criterion contributed to one applicant's score (the audit trail)."""

    criterion: str
    column: str
    raw_value: float | str
    normalised: float  # 0.0 to 1.0
    weight: float
    points: float


@dataclass(frozen=True)
class ScoredApplicant:
    applicant: Applicant
    results: tuple[CriterionResult, ...]
    total: float

    def points_for(self, criterion_name: str) -> float:
        for result in self.results:
            if result.criterion == criterion_name:
                return result.points
        raise KeyError(criterion_name)


@dataclass(frozen=True)
class RankedApplicant:
    scored: ScoredApplicant
    rank: int
    status: str
    tied_with: tuple[str, ...]
    note: str
