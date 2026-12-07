import random

from src.models import STATUS_AWARDED, STATUS_NOT_AWARDED, STATUS_TIE
from tests.helpers import make_applicant, make_config, rank


def summary(ranked):
    return [(r.scored.applicant.applicant_id, r.rank, r.status) for r in ranked]


def test_higher_total_ranks_first():
    ranked = rank(
        [make_applicant("LOW", gpa=2.0), make_applicant("TOP", gpa=5.0)], make_config()
    )
    assert [r.scored.applicant.applicant_id for r in ranked] == ["TOP", "LOW"]
    assert [r.rank for r in ranked] == [1, 2]


def test_tie_breaker_separates_equal_totals():
    # Both total 62: A = 40 + 6 + 16, B = 30 + 30 + 2. Academic is the first tie-breaker.
    a = make_applicant("A", gpa=4.0, income="high", essay=8)
    b = make_applicant("B", gpa=3.0, income="low", essay=1)
    ranked = rank([b, a], make_config())
    assert ranked[0].scored.total == ranked[1].scored.total == 62.0
    assert summary(ranked) == [("A", 1, STATUS_AWARDED), ("B", 2, STATUS_AWARDED)]
    assert "tie-breakers" in ranked[0].note


def test_identical_applicants_share_a_rank_and_the_next_rank_skips():
    twins = [make_applicant("A"), make_applicant("B")]
    ranked = rank([*twins, make_applicant("C", gpa=1.0)], make_config(awards=3))
    assert [r.rank for r in ranked] == [1, 1, 3]
    assert ranked[0].tied_with == ("B",)
    assert "Unresolved tie" in ranked[0].note


def test_tie_across_the_cutoff_is_flagged_not_silently_broken():
    applicants = [
        make_applicant("TOP", gpa=5.0, income="low", essay=10),
        make_applicant("B"),
        make_applicant("C"),
        make_applicant("D", gpa=1.0),
    ]
    ranked = rank(applicants, make_config(awards=2))
    assert summary(ranked) == [
        ("TOP", 1, STATUS_AWARDED),
        ("B", 2, STATUS_TIE),
        ("C", 2, STATUS_TIE),
        ("D", 4, STATUS_NOT_AWARDED),
    ]


def test_tie_that_fits_inside_the_awards_is_awarded():
    applicants = [
        make_applicant("TOP", gpa=5.0),
        make_applicant("B"),
        make_applicant("C"),
    ]
    ranked = rank(applicants, make_config(awards=3))
    assert {r.status for r in ranked} == {STATUS_AWARDED}


def test_applicants_below_the_cutoff_are_not_awarded():
    ranked = rank(
        [make_applicant(f"A{i}", gpa=5 - i * 0.5) for i in range(4)], make_config()
    )
    assert [r.status for r in ranked] == [
        STATUS_AWARDED,
        STATUS_AWARDED,
        STATUS_NOT_AWARDED,
        STATUS_NOT_AWARDED,
    ]


def test_input_order_does_not_change_the_result():
    applicants = [
        make_applicant(f"A{i}", gpa=2 + (i % 4), essay=i % 7) for i in range(30)
    ]
    expected = summary(rank(applicants, make_config(awards=5)))
    for seed in range(5):
        shuffled = applicants[:]
        random.Random(seed).shuffle(shuffled)
        assert summary(rank(shuffled, make_config(awards=5))) == expected


def test_zone_does_not_influence_the_ranking():
    config = make_config()
    north = [make_applicant(f"A{i}", gpa=2 + i * 0.1, zone="North") for i in range(8)]
    south = [make_applicant(f"A{i}", gpa=2 + i * 0.1, zone="South") for i in range(8)]
    assert summary(rank(north, config)) == summary(rank(south, config))
