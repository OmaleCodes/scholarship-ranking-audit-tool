from src.fairness import (
    FLAG_OK,
    FLAG_REVIEW,
    FLAG_SMALL,
    fairness_checks,
    format_fairness_report,
)
from tests.helpers import make_applicant, make_config, rank


def two_zone_data(north_gpas, south_gpas):
    north = [
        make_applicant(f"N{i}", gpa=g, zone="North") for i, g in enumerate(north_gpas)
    ]
    south = [
        make_applicant(f"S{i}", gpa=g, zone="South") for i, g in enumerate(south_gpas)
    ]
    return north + south


def by_group(results):
    return {r.group: r for r in results}


def test_group_with_far_fewer_awards_is_flagged_for_review():
    config = make_config(awards=3)
    data = two_zone_data([5.0, 4.9, 4.8, 4.0, 3.9], [3.0, 2.9, 2.8, 2.7, 2.6])
    results = by_group(fairness_checks(rank(data, config), config))
    assert results["North"].awarded == 3 and results["North"].flag == FLAG_OK
    assert results["South"].awarded == 0 and results["South"].flag == FLAG_REVIEW
    assert results["South"].ratio == 0.0


def test_even_awards_are_not_flagged():
    config = make_config(awards=2)
    data = two_zone_data([5.0, 3.0, 3.0, 3.0, 3.0], [4.9, 2.0, 2.0, 2.0, 2.0])
    results = fairness_checks(rank(data, config), config)
    assert {r.flag for r in results} == {FLAG_OK}


def test_small_groups_are_not_judged():
    config = make_config(awards=2)
    data = two_zone_data([5.0, 4.0, 3.0, 3.0, 3.0], [2.0, 2.0, 2.0, 2.0, 2.0])
    data += [make_applicant("E0", zone="East"), make_applicant("E1", zone="East")]
    results = by_group(fairness_checks(rank(data, config), config))
    assert results["East"].flag == FLAG_SMALL
    assert results["East"].ratio is None


def test_groups_expecting_very_few_awards_are_not_judged():
    config = make_config(awards=3, min_expected_awards=10.0)
    data = two_zone_data([5.0, 4.9, 4.8, 4.0, 3.9], [3.0, 2.9, 2.8, 2.7, 2.6])
    assert {r.flag for r in fairness_checks(rank(data, config), config)} == {FLAG_SMALL}


def test_no_applicants_gives_no_results():
    assert fairness_checks([], make_config()) == []


def test_report_says_a_flag_is_not_proof_of_bias():
    config = make_config(awards=3)
    data = two_zone_data([5.0, 4.9, 4.8, 4.0, 3.9], [3.0, 2.9, 2.8, 2.7, 2.6])
    report = format_fairness_report(fairness_checks(rank(data, config), config), config)
    assert "not proof of bias" in report
    assert "NOT used in scoring" in report
    assert "REVIEW" in report
