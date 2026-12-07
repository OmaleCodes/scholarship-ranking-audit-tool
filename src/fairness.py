"""Fairness screening: do awards look very uneven across groups?

The attributes used here (zone, school type, gender) are NOT used in scoring.
A flag is a prompt for human review. It is not proof of bias, and with few
awards a gap can happen by chance.
"""

from collections import defaultdict
from dataclasses import dataclass

from src.models import (
    STATUS_AWARDED,
    STATUS_TIE,
    RankedApplicant,
    ScholarshipConfig,
)

FLAG_OK = "OK"
FLAG_REVIEW = "REVIEW"
FLAG_SMALL = "TOO_SMALL"


@dataclass(frozen=True)
class GroupResult:
    attribute: str
    group: str
    applicants: int
    awarded: int
    pending: int  # tied at the cut-off, waiting for a committee decision
    rate: float  # awarded / applicants
    ratio: float | None  # this group's rate divided by the overall rate
    flag: str


def _is_judgeable(
    group_size: int, overall_rate: float, config: ScholarshipConfig
) -> bool:
    """False-alert control: tiny groups, or groups that would expect only a handful
    of awards, are too small to say anything about."""
    return (
        group_size >= config.min_group_size
        and group_size * overall_rate >= config.min_expected_awards
    )


def fairness_checks(
    ranked: list[RankedApplicant], config: ScholarshipConfig
) -> list[GroupResult]:
    """Compare each group's award rate with the overall award rate."""
    awarded_total = sum(1 for item in ranked if item.status == STATUS_AWARDED)
    overall_rate = awarded_total / len(ranked) if ranked else 0.0

    results: list[GroupResult] = []
    for attribute in config.fairness_attributes:
        groups: dict[str, list[RankedApplicant]] = defaultdict(list)
        for item in ranked:
            groups[item.scored.applicant.attributes.get(attribute, "Unknown")].append(
                item
            )

        for group in sorted(groups):
            items = groups[group]
            awarded = sum(1 for item in items if item.status == STATUS_AWARDED)
            pending = sum(1 for item in items if item.status == STATUS_TIE)
            rate = awarded / len(items)
            if not _is_judgeable(len(items), overall_rate, config):
                ratio, flag = None, FLAG_SMALL
            elif overall_rate == 0:
                ratio, flag = None, FLAG_OK
            else:
                ratio = rate / overall_rate
                flag = FLAG_REVIEW if ratio < config.fairness_threshold else FLAG_OK
            results.append(
                GroupResult(
                    attribute, group, len(items), awarded, pending, rate, ratio, flag
                )
            )
    return results


def format_fairness_report(
    results: list[GroupResult], config: ScholarshipConfig
) -> str:
    threshold = f"{config.fairness_threshold:.0%}"
    lines = [
        f"Fairness review - {config.name}",
        "=" * 48,
        "These attributes were NOT used in scoring. They are only used here, after",
        "ranking, to check whether awards look very uneven between groups.",
        "",
        f"A group is marked REVIEW when its award rate is below {threshold} of the",
        "overall award rate. This is a rule of thumb in the spirit of the 'four-fifths",
        "rule'. It compares with the overall rate (not the single best group) because",
        "comparing with the best of several small groups causes false alarms.",
        "",
        f"Groups with fewer than {config.min_group_size} applicants, or that would expect fewer",
        f"than {config.min_expected_awards:g} awards at the overall rate, are marked TOO_SMALL and",
        "are not judged: there are too few awards to tell a real gap from chance.",
        "",
        "REVIEW is a prompt for people to look closer. It is not proof of bias.",
        "",
    ]
    for attribute in config.fairness_attributes:
        lines.append(attribute)
        lines.append(
            f"  {'Group':<16}{'Applicants':>10}{'Awarded':>9}{'Pending':>9}"
            f"{'Rate':>8}{'Vs all':>8}  Result"
        )
        for result in (r for r in results if r.attribute == attribute):
            ratio = f"{result.ratio:.2f}" if result.ratio is not None else "-"
            lines.append(
                f"  {result.group:<16}{result.applicants:>10}{result.awarded:>9}"
                f"{result.pending:>9}{result.rate:>8.1%}{ratio:>8}  {result.flag}"
            )
        lines.append("")
    lines.append("Pending = tied at the cut-off, waiting for a committee decision.")
    return "\n".join(lines) + "\n"
