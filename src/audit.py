"""Audit trail, output files and plain-English explanations.

The explanations are rule-based: they are built from the stored scoring steps with
fixed sentence templates. No AI model or external service is used.
"""

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

from src import __version__
from src.models import (
    STATUS_AWARDED,
    STATUS_TIE,
    RankedApplicant,
    RejectedRow,
    ScholarshipConfig,
)


def file_sha256(path: Path) -> str:
    """A fingerprint of an input file, so a ranking can be tied to the exact data used."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_audit_trail(
    ranked: list[RankedApplicant],
    config: ScholarshipConfig,
    rejected_count: int,
    criteria_sha256: str,
    applicants_sha256: str,
) -> dict[str, Any]:
    """Everything needed to re-check a ranking: inputs, settings and every scoring step."""
    return {
        "run": {
            "tool_version": __version__,
            "scholarship": config.name,
            "awards": config.awards,
            "tie_breakers": list(config.tie_breakers),
            "criteria_file_sha256": criteria_sha256,
            "applicants_file_sha256": applicants_sha256,
            "rows_scored": len(ranked),
            "rows_rejected": rejected_count,
        },
        "applicants": [
            {
                "applicant_id": item.scored.applicant.applicant_id,
                "name": item.scored.applicant.name,
                "rank": item.rank,
                "status": item.status,
                "total_score": item.scored.total,
                "note": item.note,
                "criteria": [
                    {
                        "criterion": result.criterion,
                        "column": result.column,
                        "raw_value": result.raw_value,
                        "normalised": result.normalised,
                        "weight": result.weight,
                        "points": result.points,
                    }
                    for result in item.scored.results
                ],
            }
            for item in ranked
        ],
    }


def write_json(data: dict[str, Any], path: Path) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def write_ranking_csv(
    ranked: list[RankedApplicant], config: ScholarshipConfig, path: Path
) -> None:
    names = [criterion.name for criterion in config.criteria]
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(
            ["rank", "applicant_id", "name", "total_score", "status", *names, "note"]
        )
        for item in ranked:
            applicant = item.scored.applicant
            writer.writerow(
                [
                    item.rank,
                    applicant.applicant_id,
                    applicant.name,
                    f"{item.scored.total:.2f}",
                    item.status,
                    *(f"{item.scored.points_for(name):.2f}" for name in names),
                    item.note,
                ]
            )


def write_rejected_csv(rejected: list[RejectedRow], path: Path) -> None:
    columns: list[str] = []
    for row in rejected:
        for column in row.raw:
            if column not in columns:
                columns.append(column)
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["row_number", "reason", *columns])
        writer.writeheader()
        for row in rejected:
            writer.writerow(
                {"row_number": row.row_number, "reason": row.reason, **row.raw}
            )


def explain_applicant(
    item: RankedApplicant, config: ScholarshipConfig, scored_count: int
) -> str:
    """Explain, in plain English, which criteria produced this applicant's score."""
    scored = item.scored
    applicant = scored.applicant
    by_name = {criterion.name: criterion for criterion in config.criteria}

    lines = [
        f"Applicant {applicant.applicant_id} - {applicant.name}",
        (
            f"Rank {item.rank} of {scored_count} | Total score {scored.total:.2f} / 100 "
            f"| Status: {item.status}"
        ),
        "",
        "How the score was built:",
    ]
    for result in scored.results:
        criterion = by_name[result.criterion]
        if criterion.kind == "scale":
            what = (
                f"{result.column} = {float(result.raw_value):g} "
                f"(range {criterion.min_value:g}-{criterion.max_value:g})"
            )
        else:
            what = f"{result.column} = {result.raw_value}"
        lines.append(
            f"  {result.criterion:<20}{what:<42}{result.normalised:>7.1%}"
            f" x {result.weight:g} = {result.points:>5.2f}"
        )

    biggest = max(scored.results, key=lambda r: r.points)
    most_lost = max(scored.results, key=lambda r: r.weight - r.points)
    gap = most_lost.weight - most_lost.points
    lines.append("")
    lines.append(
        f"Biggest contribution : {biggest.criterion} ({biggest.points:.2f} points)"
    )
    if gap > 0:
        lines.append(
            f"Most points lost     : {most_lost.criterion} ({gap:.2f} of {most_lost.weight:g})"
        )
    else:
        lines.append("Most points lost     : none (full marks on every criterion)")
    if item.note:
        lines.append(f"Tie handling         : {item.note}")
    if item.status == STATUS_TIE:
        lines.append(
            "Decision needed      : tied at the cut-off - a committee must decide."
        )
    if config.fairness_attributes:
        lines.append(
            f"Not used in scoring  : {', '.join(config.fairness_attributes)} "
            "(only used in the fairness review)"
        )
    return "\n".join(lines)


def write_explanations(
    ranked: list[RankedApplicant], config: ScholarshipConfig, path: Path
) -> None:
    """Explanations for everyone awarded or tied at the cut-off."""
    selected = [item for item in ranked if item.status in (STATUS_AWARDED, STATUS_TIE)]
    blocks = [explain_applicant(item, config, len(ranked)) for item in selected]
    text = ("\n\n" + "-" * 70 + "\n\n").join(blocks)
    path.write_text(text + "\n", encoding="utf-8")
