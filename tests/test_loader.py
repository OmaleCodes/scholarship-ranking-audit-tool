import copy
import csv
import json
from pathlib import Path

import pytest

from src.loader import load_applicants, load_config, parse_applicant
from src.models import InputError, InvalidApplicantError
from tests.helpers import make_config

BASE_CONFIG = {
    "scholarship": "Test",
    "awards": 2,
    "criteria": [
        {
            "name": "academic",
            "column": "gpa",
            "weight": 60,
            "kind": "scale",
            "min": 0,
            "max": 5,
        },
        {
            "name": "need",
            "column": "income",
            "weight": 40,
            "kind": "mapping",
            "mapping": {"low": 1, "high": 0.2},
        },
    ],
    "tie_breakers": ["academic"],
    "fairness_attributes": ["zone"],
}


def write_config(tmp_path: Path, mutate=None) -> Path:
    data = copy.deepcopy(BASE_CONFIG)
    if mutate:
        mutate(data)
    path = tmp_path / "criteria.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_valid_config_is_loaded(tmp_path: Path):
    config = load_config(write_config(tmp_path))
    assert config.awards == 2
    assert [c.name for c in config.criteria] == ["academic", "need"]
    assert config.tie_breakers == ("academic",)


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda d: d["criteria"][0].update(weight=50), "add up to"),
        (lambda d: d.update(tie_breakers=["speed"]), "unknown criteria"),
        (lambda d: d.update(awards=0), "at least 1"),
        (lambda d: d["criteria"][0].update(kind="other"), "kind must be"),
        (lambda d: d["criteria"][1].update(name="academic"), "unique"),
        (lambda d: d["criteria"][0].update(max=0), "greater than min"),
        (lambda d: d.update(fairness_threshold=1.5), "fairness_threshold"),
        (lambda d: d["criteria"][1]["mapping"].update(low=2), "0 to 1"),
        (lambda d: d.pop("awards"), "missing 'awards'"),
    ],
)
def test_bad_config_is_rejected_with_a_clear_message(tmp_path: Path, mutate, message):
    with pytest.raises(InputError, match=message):
        load_config(write_config(tmp_path, mutate))


def test_config_that_is_not_json_is_rejected(tmp_path: Path):
    path = tmp_path / "criteria.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(InputError, match="not valid JSON"):
        load_config(path)


def test_missing_config_file_raises_file_not_found(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "nope.json")


def row(**changes: str) -> dict[str, str]:
    base = {
        "applicant_id": "A1",
        "name": "Ada Test",
        "zone": "North",
        "gpa": "4.0",
        "income": "low",
        "essay": "7",
    }
    base.update(changes)
    return base


def test_valid_row_is_parsed():
    applicant = parse_applicant(row(), make_config())
    assert applicant.values == {"gpa": 4.0, "income": "low", "essay": 7.0}
    assert applicant.attributes == {"zone": "North"}


def test_labels_are_case_insensitive_and_trimmed():
    applicant = parse_applicant(row(income="  LOW "), make_config())
    assert applicant.values["income"] == "low"


def test_missing_audit_attribute_becomes_unknown():
    assert parse_applicant(row(zone=""), make_config()).attributes == {
        "zone": "Unknown"
    }


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"applicant_id": " "}, "Missing applicant_id"),
        ({"name": ""}, "Missing name"),
        ({"gpa": ""}, "Missing gpa"),
        ({"gpa": "abc"}, "not a number"),
        ({"gpa": "6"}, "out of range"),
        ({"gpa": "-1"}, "out of range"),
        ({"gpa": "nan"}, "out of range"),
        ({"gpa": "inf"}, "out of range"),
        ({"income": "unknown"}, "unknown value"),
        ({"essay": "11"}, "out of range"),
    ],
)
def test_bad_rows_are_rejected_with_a_reason(changes, message):
    with pytest.raises(InvalidApplicantError, match=message):
        parse_applicant(row(**changes), make_config())


def write_csv(path: Path, rows: list[dict[str, str]], columns=None) -> Path:
    columns = columns or ["applicant_id", "name", "zone", "gpa", "income", "essay"]
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_duplicate_ids_keep_the_first_and_reject_the_rest(tmp_path: Path):
    path = write_csv(
        tmp_path / "a.csv", [row(), row(name="Copy"), row(applicant_id="A2")]
    )
    applicants, rejected = load_applicants(path, make_config())
    assert [a.applicant_id for a in applicants] == ["A1", "A2"]
    assert applicants[0].name == "Ada Test"
    assert rejected[0].row_number == 2
    assert "Duplicate applicant_id" in rejected[0].reason


def test_rejected_rows_keep_their_row_number_and_original_values(tmp_path: Path):
    path = write_csv(tmp_path / "a.csv", [row(), row(applicant_id="A2", gpa="9")])
    _, rejected = load_applicants(path, make_config())
    assert rejected[0].row_number == 2
    assert rejected[0].raw["gpa"] == "9"


def test_missing_column_is_a_clear_error(tmp_path: Path):
    path = write_csv(
        tmp_path / "a.csv", [row()], columns=["applicant_id", "name", "gpa"]
    )
    with pytest.raises(InputError, match="missing columns: income, essay"):
        load_applicants(path, make_config())


def test_empty_file_is_a_clear_error(tmp_path: Path):
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(InputError, match="empty or missing columns"):
        load_applicants(path, make_config())


def test_header_only_file_gives_no_applicants(tmp_path: Path):
    path = write_csv(tmp_path / "a.csv", [])
    assert load_applicants(path, make_config()) == ([], [])
