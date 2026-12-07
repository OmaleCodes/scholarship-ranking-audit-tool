"""End-to-end tests on the real sample data in data/."""

import csv
import json
import random
from pathlib import Path

from src.audit import explain_applicant
from src.models import STATUS_TIE
from src.pipeline import evaluate, write_outputs

ROOT = Path(__file__).resolve().parents[1]
CRITERIA = ROOT / "data" / "criteria.json"
APPLICANTS = ROOT / "data" / "applicants.csv"
OUTPUT_FILES = [
    "ranking.csv",
    "rejected_applicants.csv",
    "audit_trail.json",
    "fairness_report.txt",
    "explanations.txt",
]


def test_sample_data_counts():
    result = evaluate(CRITERIA, APPLICANTS)
    assert result.rows_read == 406
    assert len(result.ranked) == 401
    assert len(result.rejected) == 5


def test_every_kind_of_spreadsheet_mistake_is_caught():
    reasons = " | ".join(row.reason for row in evaluate(CRITERIA, APPLICANTS).rejected)
    for expected in [
        "Duplicate",
        "out of range",
        "Missing",
        "unknown value",
        "not a number",
    ]:
        assert expected in reasons


def test_sample_data_contains_a_tie_at_the_cutoff():
    result = evaluate(CRITERIA, APPLICANTS)
    tied = [item for item in result.ranked if item.status == STATUS_TIE]
    assert len(tied) == 2
    assert tied[0].rank == tied[1].rank


def test_all_output_files_are_written(tmp_path: Path):
    write_outputs(evaluate(CRITERIA, APPLICANTS), tmp_path)
    for name in OUTPUT_FILES:
        assert (tmp_path / name).stat().st_size > 0


def test_audit_trail_records_every_applicant_and_criterion(tmp_path: Path):
    write_outputs(evaluate(CRITERIA, APPLICANTS), tmp_path)
    trail = json.loads((tmp_path / "audit_trail.json").read_text(encoding="utf-8"))
    assert len(trail["applicants"]) == 401
    for entry in trail["applicants"]:
        assert len(entry["criteria"]) == 5
        assert (
            round(sum(c["points"] for c in entry["criteria"]), 2)
            == entry["total_score"]
        )


def test_audit_trail_fingerprints_match_the_input_files(tmp_path: Path):
    import hashlib

    write_outputs(evaluate(CRITERIA, APPLICANTS), tmp_path)
    run = json.loads((tmp_path / "audit_trail.json").read_text(encoding="utf-8"))["run"]
    assert (
        run["criteria_file_sha256"] == hashlib.sha256(CRITERIA.read_bytes()).hexdigest()
    )
    assert (
        run["applicants_file_sha256"]
        == hashlib.sha256(APPLICANTS.read_bytes()).hexdigest()
    )


def test_two_runs_produce_identical_files(tmp_path: Path):
    for name in ("first", "second"):
        write_outputs(evaluate(CRITERIA, APPLICANTS), tmp_path / name)
    for filename in OUTPUT_FILES:
        assert (tmp_path / "first" / filename).read_bytes() == (
            tmp_path / "second" / filename
        ).read_bytes()


def test_shuffling_the_input_rows_does_not_change_the_ranking(tmp_path: Path):
    with open(APPLICANTS, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        columns = reader.fieldnames
        rows = [row for row in reader if row["name"] != "Duplicate Entry"]
    shuffled = tmp_path / "shuffled.csv"
    random.Random(3).shuffle(rows)
    with open(shuffled, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    write_outputs(evaluate(CRITERIA, APPLICANTS), tmp_path / "original")
    write_outputs(evaluate(CRITERIA, shuffled), tmp_path / "shuffled")
    assert (tmp_path / "original" / "ranking.csv").read_bytes() == (
        tmp_path / "shuffled" / "ranking.csv"
    ).read_bytes()


def test_explanation_shows_the_working_for_the_top_applicant():
    result = evaluate(CRITERIA, APPLICANTS)
    text = explain_applicant(result.ranked[0], result.config, len(result.ranked))
    assert "Rank 1 of 401" in text
    assert "How the score was built" in text
    for criterion in result.config.criteria:
        assert criterion.name in text
    assert "Not used in scoring" in text


def test_explanation_for_a_tied_applicant_asks_for_a_decision():
    result = evaluate(CRITERIA, APPLICANTS)
    tied = next(item for item in result.ranked if item.status == STATUS_TIE)
    assert "committee must decide" in explain_applicant(tied, result.config, 401)
