"""The whole job: load, score, rank, check fairness, write the outputs."""

from dataclasses import dataclass
from pathlib import Path

from src.audit import (
    build_audit_trail,
    file_sha256,
    write_explanations,
    write_json,
    write_ranking_csv,
    write_rejected_csv,
)
from src.fairness import GroupResult, fairness_checks, format_fairness_report
from src.loader import load_applicants, load_config
from src.models import RankedApplicant, RejectedRow, ScholarshipConfig
from src.ranking import rank_applicants
from src.scorer import score_all


@dataclass
class Evaluation:
    config: ScholarshipConfig
    ranked: list[RankedApplicant]
    rejected: list[RejectedRow]
    fairness: list[GroupResult]
    criteria_sha256: str
    applicants_sha256: str

    @property
    def rows_read(self) -> int:
        return len(self.ranked) + len(self.rejected)


def evaluate(criteria_path: Path, applicants_path: Path) -> Evaluation:
    """Do all the work in memory. Nothing is written here."""
    config = load_config(criteria_path)
    applicants, rejected = load_applicants(applicants_path, config)
    ranked = rank_applicants(score_all(applicants, config), config)
    return Evaluation(
        config=config,
        ranked=ranked,
        rejected=rejected,
        fairness=fairness_checks(ranked, config),
        criteria_sha256=file_sha256(criteria_path),
        applicants_sha256=file_sha256(applicants_path),
    )


def write_outputs(evaluation: Evaluation, output_dir: Path) -> list[Path]:
    """Write the five result files and return their paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    config = evaluation.config
    paths = {
        "ranking": output_dir / "ranking.csv",
        "rejected": output_dir / "rejected_applicants.csv",
        "audit": output_dir / "audit_trail.json",
        "fairness": output_dir / "fairness_report.txt",
        "explanations": output_dir / "explanations.txt",
    }
    write_ranking_csv(evaluation.ranked, config, paths["ranking"])
    write_rejected_csv(evaluation.rejected, paths["rejected"])
    write_json(
        build_audit_trail(
            evaluation.ranked,
            config,
            len(evaluation.rejected),
            evaluation.criteria_sha256,
            evaluation.applicants_sha256,
        ),
        paths["audit"],
    )
    paths["fairness"].write_text(
        format_fairness_report(evaluation.fairness, config), encoding="utf-8"
    )
    write_explanations(evaluation.ranked, config, paths["explanations"])
    return list(paths.values())
