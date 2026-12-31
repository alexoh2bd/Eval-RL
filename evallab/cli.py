"""Context: argparse CLI for EvalLab.

`cli.py` is the user-facing entry for `evallab` and `python -m evallab`.
Subcommands import Harbor jobs, scan a suite, print a findings report, and
open Scout view on the local loopback interface.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from evallab.ingest import DEFAULT_DB, ImportSummary, import_jobs
from evallab.report import report
from evallab.scan import (
    ModelRequiredError,
    ScanFilters,
    default_scan_dir,
    scan_suite,
)
from evallab.suites import load_suite


def main(argv: list[str] | None = None) -> int:
    """Goals: Parse CLI args and run the selected EvalLab subcommand.

    Args:
        argv: Argument list without the program name. Defaults to `sys.argv`.

    Returns:
        Process exit code. `0` after a successful command.
    """
    parser = argparse.ArgumentParser(
        prog="evallab",
        description="Import Harbor trials, scan transcripts, and inspect findings.",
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

    scan_parser = sub.add_parser(
        "scan",
        help="Run a scanner suite against a Scout transcripts DB.",
    )
    scan_parser.add_argument(
        "--suite",
        type=Path,
        required=True,
        help="Suite YAML path, for example configs/suites/integrity.yaml",
    )
    scan_parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help="Scout transcripts database directory (default: transcripts)",
    )
    scan_parser.add_argument("--dataset", help="Scan only this dataset name")
    scan_parser.add_argument("--task", help="Scan only this task name")
    scan_parser.add_argument("--arm", help="Scan only this arm label")
    scan_parser.add_argument(
        "--model",
        help="Judge model for hybrid scanners. Required when the suite includes one.",
    )
    scan_parser.add_argument(
        "-o",
        "--out",
        type=Path,
        help="Scan output directory (default: scans/<suite-name>/)",
    )

    report_parser = sub.add_parser(
        "report",
        help="Print violation rates from a scan directory or findings.jsonl.",
    )
    report_parser.add_argument(
        "path",
        type=Path,
        help="Scan output directory or findings.jsonl path",
    )
    report_parser.add_argument(
        "--out",
        type=Path,
        help="Write report.json to this path",
    )

    view_parser = sub.add_parser(
        "view",
        help="Open Scout view on a transcripts DB, bound to 127.0.0.1.",
    )
    view_parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help="Scout transcripts database directory (default: transcripts)",
    )
    view_parser.add_argument(
        "--scans",
        type=Path,
        help="Scan output directory passed to scout view --scans",
    )
    view_parser.add_argument(
        "--port",
        type=int,
        default=7575,
        help="Viewer port (default: 7575)",
    )
    view_parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not open a browser window",
    )

    args = parser.parse_args(argv)
    if args.command == "import":
        summary = import_jobs(args.jobs, db=args.db)
        _print_summary(summary, args.db)
        return 0
    if args.command == "scan":
        return _run_scan(args)
    if args.command == "report":
        report(args.path, out=args.out)
        return 0
    if args.command == "view":
        return _run_view(args)
    parser.error(f"unknown command {args.command}")
    return 2


def _run_scan(args: argparse.Namespace) -> int:
    """Goals: Load a suite, refuse hybrid scans without a model, then scan.

    Args:
        args: Parsed `scan` namespace.

    Returns:
        `0` after writing findings, or `2` when the suite needs a model.
    """
    try:
        suite = load_suite(args.suite)
        out_dir = args.out if args.out is not None else default_scan_dir(suite.name)
        summary = scan_suite(
            suite,
            args.db,
            out_dir=out_dir,
            filters=ScanFilters(dataset=args.dataset, task=args.task, arm=args.arm),
            model=args.model,
        )
    except ModelRequiredError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (ValueError, FileNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(
        f"scanned {summary.n_transcripts} transcripts with suite {summary.suite_name}: "
        f"{summary.n_findings} findings -> {summary.out_dir}"
    )
    return 0


def scout_executable() -> str:
    """Goals: Find the installed scout CLI, preferring PATH then the venv.

    Args:
        None.

    Returns:
        Path to the scout executable.

    Raises:
        FileNotFoundError: When scout is not on PATH or next to sys.executable.
    """
    found = shutil.which("scout")
    if found:
        return found
    # NOTE: Do not resolve sys.executable. The venv python is often a symlink
    # to a system interpreter, and scout lives next to the venv path.
    candidate = Path(sys.executable).parent / "scout"
    if candidate.is_file():
        return str(candidate)
    raise FileNotFoundError("scout executable not found on PATH or next to the venv python")


def view_command(
    db: Path,
    *,
    scans: Path | None = None,
    port: int = 7575,
    no_browser: bool = False,
) -> list[str]:
    """Goals: Build the scout view argv bound to the loopback interface.

    Args:
        db: Scout transcripts database directory.
        scans: Optional scan output directory.
        port: Viewer port.
        no_browser: When True, pass `--no-browser`.

    Returns:
        Argv list starting with the scout executable.
    """
    command = [
        scout_executable(),
        "view",
        "-T",
        str(db),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    if scans is not None:
        command.extend(["--scans", str(scans)])
    if no_browser:
        command.append("--no-browser")
    return command


def _run_view(args: argparse.Namespace) -> int:
    """Goals: Shell out to scout view on 127.0.0.1.

    Args:
        args: Parsed `view` namespace.

    Returns:
        The scout process exit code, or `2` when scout cannot be found.
    """
    try:
        command = view_command(
            args.db,
            scans=args.scans,
            port=args.port,
            no_browser=args.no_browser,
        )
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    completed = subprocess.run(command, check=False)
    return int(completed.returncode)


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
