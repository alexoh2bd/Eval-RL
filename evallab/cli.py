"""Context: argparse CLI for EvalLab.

`cli.py` is the user-facing entry for `evallab` and `python -m evallab`.
Wave 1 implements `import` only. Scan, report, and view land in later waves.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from evallab.ingest import DEFAULT_DB, ImportSummary, import_jobs


def main(argv: list[str] | None = None) -> int:
    """Goals: Parse CLI args and run the selected EvalLab subcommand.

    Args:
        argv: Argument list without the program name. Defaults to `sys.argv`.

    Returns:
        Process exit code. `0` after a successful import.
    """
    parser = argparse.ArgumentParser(
        prog="evallab",
        description="Import Harbor trials and inspect EvalLab transcripts.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    import_parser = sub.add_parser(
        "import",
        help="Import Harbor job directories into a Scout transcripts DB.",
    )
    import_parser.add_argument(
        "jobs",
        nargs="+",
        type=Path,
        help="Harbor job dir(s), or a parent dir of jobs",
    )
    import_parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help="Scout transcripts database directory (default: transcripts)",
    )
    args = parser.parse_args(argv)
    if args.command == "import":
        summary = import_jobs(args.jobs, db=args.db)
        _print_summary(summary, args.db)
        return 0
    parser.error(f"unknown command {args.command}")
    return 2


def _print_summary(summary: ImportSummary, db: Path) -> None:
    """Goals: Print the import summary for a completed `evallab import`.

    Args:
        summary: Counts and dataset names from `import_jobs`.
        db: Database directory that received the transcripts.

    Returns:
        None. Writes the summary to stdout.
    """
    datasets = ", ".join(summary.datasets) if summary.datasets else "(none)"
    print(
        f"imported {summary.n_trials_imported} trials from {summary.n_jobs} jobs "
        f"({summary.n_skipped} skipped) into {db}"
    )
    print(f"datasets: {datasets}")
