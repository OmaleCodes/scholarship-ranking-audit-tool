from src.scorer import score_applicant
from tests.helpers import make_applicant, make_config


def test_scale_criterion_gives_proportional_points():
    scored = score_applicant(make_applicant("A1", gpa=2.5), make_config())
    assert scored.points_for("academic") == 25.0  # half of 50


def test_mapping_criterion_uses_the_label():
    scored = score_applicant(make_applicant("A1", income="low"), make_config())
    assert scored.points_for("need") == 30.0


def test_total_is_the_sum_of_criterion_points():
    # gpa 4.0 -> 40, income middle -> 18, essay 5 -> 10
    applicant = make_applicant("A1", gpa=4.0, income="middle", essay=5.0)
    assert score_applicant(applicant, make_config()).total == 68.0


def test_full_marks_give_100():
    applicant = make_applicant("A1", gpa=5.0, income="low", essay=10.0)
    assert score_applicant(applicant, make_config()).total == 100.0


def test_zone_and_other_attributes_never_change_the_score():
    config = make_config()
    first = score_applicant(make_applicant("A1", zone="North", gender="F"), config)
    second = score_applicant(make_applicant("A1", zone="South", gender="M"), config)
    assert first.total == second.total


def test_every_criterion_is_recorded_for_the_audit_trail():
    scored = score_applicant(make_applicant("A1"), make_config())
    assert [r.criterion for r in scored.results] == ["academic", "need", "essay"]
    assert all(r.weight > 0 for r in scored.results)
