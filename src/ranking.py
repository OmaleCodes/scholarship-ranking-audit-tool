"""Ranking with explicit tie handling. No randomness: the same input gives the same ranking."""

from collections import Counter
from itertools import groupby

from src.models import (
    STATUS_AWARDED,
    STATUS_NOT_AWARDED,
    STATUS_TIE,
    RankedApplicant,
    ScholarshipConfig,
    ScoredApplicant,
)


def rank_applicants(
    scored: list[ScoredApplicant], config: ScholarshipConfig
) -> list[RankedApplicant]:
    """Rank by total score, then by the tie-breaker criteria in the order given.

    Applicants who are still identical share a rank. If such a tie straddles the
    cut-off, nobody in it is silently picked: all are marked TIE_AT_CUTOFF for a
    committee decision. applicant_id is used only to put tied people in a steady
    display order - it never decides who wins.
    """

    def sort_key(item: ScoredApplicant) -> tuple[float, ...]:
        return (-item.total, *(-item.points_for(name) for name in config.tie_breakers))

    ordered = sorted(scored, key=lambda s: (sort_key(s), s.applicant.applicant_id))
    same_total = Counter(item.total for item in scored)
    chain = " > ".join(config.tie_breakers) or "none set"

    ranked: list[RankedApplicant] = []
    position = 0  # how many applicants are already ranked above this group
    for _, group_iter in groupby(ordered, key=sort_key):
        group = list(group_iter)
        size = len(group)

        if position + size <= config.awards:
            status = STATUS_AWARDED
        elif position < config.awards:
            status = STATUS_TIE  # the group straddles the cut-off line
        else:
            status = STATUS_NOT_AWARDED

        ids = [member.applicant.applicant_id for member in group]
        for member in group:
            own_id = member.applicant.applicant_id
            others = tuple(i for i in ids if i != own_id)
            if others:
                note = (
                    "Unresolved tie: identical total and tie-breaker points as "
                    + ", ".join(others)
                )
            elif same_total[member.total] > 1:
                note = (
                    f"Shares its total score with {same_total[member.total] - 1} other "
                    f"applicant(s); ordered by tie-breakers ({chain})"
                )
            else:
                note = ""
            ranked.append(RankedApplicant(member, position + 1, status, others, note))
        position += size
    return ranked
