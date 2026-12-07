"""Reads and checks the two input files: criteria (JSON) and applicants (CSV)."""

import csv
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from src.models import (
    Applicant,
    Criterion,
    InputError,
    InvalidApplicantError,
    RejectedRow,
    ScholarshipConfig,
)

WEIGHT_TOTAL = 100.0


def _require(data: dict[str, Any], key: str, where: str) -> Any:
    if key not in data:
        raise InputError(f"{where}: missing '{key}'")
    return data[key]


def _number(data: dict[str, Any], key: str, where: str) -> float:
    value = _require(data, key, where)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise InputError(f"{where}: '{key}' must be a number")
    return float(value)


def _build_criterion(item: Any) -> Criterion:
    if not isinstance(item, dict):
        raise InputError("each criterion must be a JSON object")
    name = str(_require(item, "name", "a criterion"))
    where = f"criterion {name!r}"
    column = str(_require(item, "column", where))
    weight = _number(item, "weight", where)
    if weight <= 0:
        raise InputError(f"{where}: weight must be above 0")
    kind = _require(item, "kind", where)

    if kind == "scale":
        low, high = _number(item, "min", where), _number(item, "max", where)
        if high <= low:
            raise InputError(f"{where}: max must be greater than min")
        return Criterion(name, column, weight, "scale", low, high)

    if kind == "mapping":
        raw_mapping = _require(item, "mapping", where)
        if not isinstance(raw_mapping, dict) or not raw_mapping:
            raise InputError(f"{where}: 'mapping' must be a non-empty object")
        mapping: dict[str, float] = {}
        for label, share in raw_mapping.items():
            if isinstance(share, bool) or not isinstance(share, int | float):
                raise InputError(
                    f"{where}: mapping value for {label!r} must be a number"
                )
            if not 0 <= share <= 1:
                raise InputError(f"{where}: mapping value for {label!r} must be 0 to 1")
            mapping[str(label).strip().lower()] = float(share)
        return Criterion(name, column, weight, "mapping", mapping=mapping)

    raise InputError(f"{where}: kind must be 'scale' or 'mapping'")


def load_config(path: Path) -> ScholarshipConfig:
    """Read criteria.json. Raises InputError with a clear message if it is unusable."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InputError(f"{path.name} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise InputError(f"{path.name}: expected a JSON object at the top level")

    where = path.name
    awards = int(_number(data, "awards", where))
    if awards < 1:
        raise InputError(f"{where}: 'awards' must be at least 1")

    raw_criteria = _require(data, "criteria", where)
    if not isinstance(raw_criteria, list) or not raw_criteria:
        raise InputError(f"{where}: 'criteria' must be a non-empty list")
    criteria = tuple(_build_criterion(item) for item in raw_criteria)

    names = [criterion.name for criterion in criteria]
    if len(set(names)) != len(names):
        raise InputError(f"{where}: criterion names must be unique")
    total = sum(criterion.weight for criterion in criteria)
    if abs(total - WEIGHT_TOTAL) > 0.01:
        raise InputError(
            f"{where}: weights add up to {total:g}, they must add up to 100"
        )

    tie_breakers = tuple(data.get("tie_breakers", []))
    unknown = [name for name in tie_breakers if name not in names]
    if unknown:
        raise InputError(f"{where}: tie_breakers name unknown criteria: {unknown}")

    threshold = float(data.get("fairness_threshold", 0.8))
    if not 0 < threshold <= 1:
        raise InputError(f"{where}: 'fairness_threshold' must be above 0 and at most 1")
    min_group_size = int(data.get("min_group_size", 10))
    if min_group_size < 1:
        raise InputError(f"{where}: 'min_group_size' must be at least 1")

    min_expected_awards = float(data.get("min_expected_awards", 5))
    if min_expected_awards <= 0:
        raise InputError(f"{where}: 'min_expected_awards' must be above 0")

    return ScholarshipConfig(
        name=str(_require(data, "scholarship", where)),
        awards=awards,
        criteria=criteria,
        tie_breakers=tie_breakers,
        fairness_attributes=tuple(str(a) for a in data.get("fairness_attributes", [])),
        fairness_threshold=threshold,
        min_group_size=min_group_size,
        min_expected_awards=min_expected_awards,
    )


def read_rows(path: Path) -> Iterator[dict[str, str]]:
    """Generator: one CSV row at a time, so large files never sit fully in memory."""
    with open(path, newline="", encoding="utf-8-sig") as file:
        yield from csv.DictReader(file)


def check_columns(path: Path, config: ScholarshipConfig) -> None:
    """Fail early, with a clear message, if the CSV lacks columns we need."""
    with open(path, newline="", encoding="utf-8-sig") as file:
        header = csv.DictReader(file).fieldnames or []
    needed = ["applicant_id", "name", *(c.column for c in config.criteria)]
    missing = [column for column in needed if column not in header]
    if missing:
        raise InputError(
            f"{path.name} is empty or missing columns: {', '.join(missing)}"
        )


def parse_applicant(row: dict[str, str], config: ScholarshipConfig) -> Applicant:
    """Check one row against the rules. Return an Applicant or raise."""
    applicant_id = (row.get("applicant_id") or "").strip()
    if not applicant_id:
        raise InvalidApplicantError("Missing applicant_id")
    name = (row.get("name") or "").strip()
    if not name:
        raise InvalidApplicantError("Missing name")

    values: dict[str, float | str] = {}
    for criterion in config.criteria:
        raw = (row.get(criterion.column) or "").strip()
        if not raw:
            raise InvalidApplicantError(f"Missing {criterion.column}")
        if criterion.kind == "scale":
            try:
                number = float(raw)
            except ValueError:
                raise InvalidApplicantError(
                    f"{criterion.column} is not a number: {raw!r}"
                ) from None
            # This comparison is also False for nan, so nan is rejected too.
            if not criterion.min_value <= number <= criterion.max_value:
                raise InvalidApplicantError(
                    f"{criterion.column} out of range "
                    f"{criterion.min_value:g}-{criterion.max_value:g}: {raw!r}"
                )
            values[criterion.column] = number
        else:
            label = raw.lower()
            if label not in criterion.mapping:
                raise InvalidApplicantError(
                    f"{criterion.column} has unknown value: {raw!r}"
                )
            values[criterion.column] = label

    attributes = {
        attribute: (row.get(attribute) or "").strip() or "Unknown"
        for attribute in config.fairness_attributes
    }
    return Applicant(applicant_id, name, values, attributes)


def load_applicants(
    path: Path, config: ScholarshipConfig
) -> tuple[list[Applicant], list[RejectedRow]]:
    """Read every row; return the usable applicants and the rejected rows with reasons."""
    check_columns(path, config)
    applicants: list[Applicant] = []
    rejected: list[RejectedRow] = []
    first_seen: dict[str, int] = (
        {}
    )  # applicant_id -> row number; a dict makes lookups fast

    for number, row in enumerate(read_rows(path), start=1):
        try:
            applicant = parse_applicant(row, config)
            if applicant.applicant_id in first_seen:
                raise InvalidApplicantError(
                    f"Duplicate applicant_id {applicant.applicant_id!r} "
                    f"(first seen on row {first_seen[applicant.applicant_id]})"
                )
        except InvalidApplicantError as error:
            rejected.append(RejectedRow(number, str(error), row))
        else:
            first_seen[applicant.applicant_id] = number
            applicants.append(applicant)
    return applicants, rejected
