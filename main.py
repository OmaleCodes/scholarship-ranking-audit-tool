"""Command-line entry point for the Scholarship Ranking Audit Tool.

Examples:
    python main.py rank
    python main.py rank --criteria data/criteria.json --applicants data/applicants.csv
    python main.py explain A017
"""

import argparse
import sys
from pathlib import Path

from src.audit import explain_applicant
from src.fairness import FLAG_REVIEW
from src.models import STATUS_TIE, InputError
from src.pipeline import Evaluation, evaluate, write_outputs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main.py",
        description=(
            "Rank scholarship applicants with transparent, repeatable rules, "
            "and produce an audit trail and a fairness review."
        ),
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    def add_inputs(sub: argparse.ArgumentParser) -> None:
        sub.add_argument(
            "--criteria",
            type=Path,
            default=Path("data/criteria.json"),
            help="scoring rules (default: data/criteria.json)",
        )
        sub.add_argument(
            "--applicants",
            type=Path,
            default=Path("data/applicants.csv"),
            help="applicants CSV (default: data/applicants.csv)",
        )

    rank = subcommands.add_parser("rank", help="score, rank and write all result files")
    add_inputs(rank)
    rank.add_argument(
        "--output-dir",
        type=Path,
        default=Path("output"),
        help="folder for the result files (default: output)",
    )

    explain = subcommands.add_parser("explain", help="explain one applicant's score")
    explain.add_argument("applicant_id", help="for example A017")
    add_inputs(explain)
    return parser


def print_summary(evaluation: Evaluation, output_dir: Path) -> None:
    config, ranked = evaluation.config, evaluation.ranked
    print("Scholarship Ranking Audit Tool")
    print(f"Scholarship : {config.name} ({config.awards} awards)")
    print(
        f"Rows read   : {evaluation.rows_read} | scored: {len(ranked)} "
        f"| rejected: {len(evaluation.rejected)}"
    )
    if evaluation.rejected:
        print("\nRejected rows (not ranked, listed in rejected_applicants.csv):")
        for row in evaluation.rejected:
            print(f"  row {row.row_number}: {row.reason}")

    print(f"\n{'Rank':<6}{'ID':<7}{'Name':<24}{'Score':>7}  Status")
    for item in ranked[: config.awards + 3]:
        applicant = item.scored.applicant
        print(
            f"{item.rank:<6}{applicant.applicant_id:<7}{applicant.name:<24}"
            f"{item.scored.total:>7.2f}  {item.status}"
        )

    tied_ranks = sorted({item.rank for item in ranked if item.status == STATUS_TIE})
    for rank in tied_ranks:
        group = [item for item in ranked if item.rank == rank]
        ids = ", ".join(item.scored.applicant.applicant_id for item in group)
        print(
            f"\nCOMMITTEE DECISION NEEDED: {ids} are tied at rank {rank} "
            f"(score {group[0].scored.total:.2f}) across the cut-off."
        )

    flagged = [result for result in evaluation.fairness if result.flag == FLAG_REVIEW]
    print("\nFairness review:")
    if flagged:
        for result in flagged:
            print(
                f"  REVIEW  {result.attribute} = {result.group}: award rate "
                f"{result.rate:.1%} ({result.ratio:.2f} x the overall rate)"
            )
        print("  (A flag is a prompt for human review, not proof of bias.)")
    else:
        print("  No groups flagged.")
    print(f"\nFiles written to {output_dir}/")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        evaluation = evaluate(args.criteria, args.applicants)
    except FileNotFoundError as error:
        print(f"Error: file not found: {error.filename}", file=sys.stderr)
        return 1
    except InputError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    if args.command == "rank":
        write_outputs(evaluation, args.output_dir)
        print_summary(evaluation, args.output_dir)
        return 0

    for item in evaluation.ranked:
        if item.scored.applicant.applicant_id == args.applicant_id:
            print(explain_applicant(item, evaluation.config, len(evaluation.ranked)))
            return 0
    for row in evaluation.rejected:
        if row.raw.get("applicant_id", "").strip() == args.applicant_id:
            print(f"{args.applicant_id} was rejected, so it has no score: {row.reason}")
            return 1
    print(f"Error: applicant {args.applicant_id!r} not found", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
