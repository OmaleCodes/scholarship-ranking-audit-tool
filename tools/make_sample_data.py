"""Creates data/applicants.csv from scratch. Every applicant is SYNTHETIC (made up).

Run from the project root:
    python -m tools.make_sample_data

The random seed is fixed, so the same file is produced every time. A few things are
added on purpose so the demo shows every feature:
  * one applicant who ties exactly with the last awarded place (cut-off tie);
  * five rows with typical spreadsheet mistakes (these get rejected);
  * private-school applicants are given somewhat higher GPAs and incomes, and
    applicants from the North East get fewer community-service hours (as if they
    had fewer volunteering opportunities). These are deliberate features of the
    made-up data, so the fairness review has something to find. They are not
    findings about real schools or regions.
"""

import csv
import random
from pathlib import Path

from src.loader import load_config, parse_applicant
from src.ranking import rank_applicants
from src.scorer import score_all

ROOT = Path(__file__).resolve().parents[1]

FIRST = ["Ada", "Bola", "Chidi", "Dayo", "Emeka", "Funmi", "Gbenga", "Hauwa", "Ife", "Jide",
         "Kemi", "Lola", "Musa", "Ngozi", "Obi", "Peju", "Qudus", "Rita", "Sade", "Tunde",
         "Uche", "Vera", "Wale", "Yemi", "Zainab"]  # fmt: skip
LAST = ["Adeyemi", "Bello", "Chukwu", "Danjuma", "Eze", "Falola", "Garba", "Hassan",
        "Ibrahim", "Johnson", "Kalu", "Lawal", "Musa", "Nwosu", "Okafor", "Peters", "Salami",
        "Taiwo", "Umar", "Yakubu"]  # fmt: skip
ZONES = [
    "North Central",
    "North East",
    "North West",
    "South East",
    "South South",
    "South West",
]
COLUMNS = ["applicant_id", "name", "zone", "school_type", "gender", "gpa",
           "household_income_band", "service_hours", "essay_score", "interview_score"]  # fmt: skip


def make_row(rng: random.Random, number: int) -> dict[str, str]:
    private = rng.random() < 0.3
    income_weights = [0.10, 0.40, 0.50] if private else [0.45, 0.40, 0.15]
    gpa = rng.gauss(3.7 + (0.35 if private else 0.0), 0.55)
    zone = rng.choice(ZONES)
    hours = rng.randint(0, 200)
    if zone == "North East":
        hours = int(hours * 0.35)  # deliberate skew, see the note at the top
    return {
        "applicant_id": f"A{number:03d}",
        "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
        "zone": zone,
        "school_type": "Private" if private else "Public",
        "gender": rng.choice(["F", "M"]),
        "gpa": f"{min(5.0, max(2.0, gpa)):.2f}",
        "household_income_band": rng.choices(["low", "middle", "high"], income_weights)[
            0
        ],
        "service_hours": str(hours),
        "essay_score": str(rng.randint(3, 10)),
        "interview_score": str(rng.randint(3, 10)),
    }


def main() -> None:
    rng = random.Random(42)
    rows = [make_row(rng, number) for number in range(1, 401)]

    # Add an applicant identical in every scored field to the last awarded place.
    config = load_config(ROOT / "data" / "criteria.json")
    scored = score_all([parse_applicant(row, config) for row in rows], config)
    last_award = rank_applicants(scored, config)[config.awards - 1].scored.applicant
    clone = dict(
        next(row for row in rows if row["applicant_id"] == last_award.applicant_id)
    )
    clone.update({"applicant_id": "A401", "name": "Ifeoma Danjuma"})
    rows.append(clone)

    # Typical spreadsheet mistakes.
    rows.append(
        {**rows[9], "name": "Duplicate Entry"}
    )  # repeats an existing applicant_id
    rows.append({**make_row(rng, 403), "gpa": "6.2"})  # GPA above the 5.0 scale
    rows.append({**make_row(rng, 404), "essay_score": ""})  # missing value
    rows.append(
        {**make_row(rng, 405), "household_income_band": "unknown"}
    )  # not a valid band
    rows.append({**make_row(rng, 406), "service_hours": "many"})  # not a number

    with open(
        ROOT / "data" / "applicants.csv", "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} synthetic applicant rows to data/applicants.csv")


if __name__ == "__main__":
    main()
