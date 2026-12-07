from pathlib import Path

import pytest

from main import main

ROOT = Path(__file__).resolve().parents[1]
INPUTS = [
    "--criteria",
    str(ROOT / "data" / "criteria.json"),
    "--applicants",
    str(ROOT / "data" / "applicants.csv"),
]


def test_rank_command_writes_files_and_prints_a_summary(tmp_path: Path, capsys):
    assert main(["rank", *INPUTS, "--output-dir", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert "Rows read   : 406 | scored: 401 | rejected: 5" in output
    assert "COMMITTEE DECISION NEEDED" in output
    assert "Fairness review" in output
    assert (tmp_path / "ranking.csv").exists()


def test_explain_command_for_a_ranked_applicant(capsys):
    assert main(["explain", "A401", *INPUTS]) == 0
    assert "Decision needed" in capsys.readouterr().out


def test_explain_command_for_a_rejected_applicant(capsys):
    assert main(["explain", "A403", *INPUTS]) == 1
    assert "was rejected" in capsys.readouterr().out


def test_explain_command_for_an_unknown_applicant(capsys):
    assert main(["explain", "A999", *INPUTS]) == 1
    assert "not found" in capsys.readouterr().err


def test_missing_input_file_gives_a_clear_error(tmp_path: Path, capsys):
    code = main(
        [
            "rank",
            "--criteria",
            str(tmp_path / "nope.json"),
            "--output-dir",
            str(tmp_path),
        ]
    )
    assert code == 1
    assert "file not found" in capsys.readouterr().err


def test_invalid_criteria_file_gives_a_clear_error(tmp_path: Path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    code = main(["rank", "--criteria", str(bad), "--output-dir", str(tmp_path)])
    assert code == 1
    assert "not valid JSON" in capsys.readouterr().err


def test_running_with_no_command_shows_usage():
    with pytest.raises(SystemExit):
        main([])
