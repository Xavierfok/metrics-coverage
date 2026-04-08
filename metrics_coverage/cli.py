"""command-line interface for the metrics coverage analyzer."""

import argparse
import sys

from .scanner import scan_directory
from .reporter import text_report, json_report, summary_report
from .silo_detector import analyze_silos
from .silo_report import text_silo_report, json_silo_report

SUBCOMMANDS = {"coverage", "silo"}


def _coverage_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="metrics-coverage coverage",
        description="scan for metrics instrumentation coverage",
    )
    parser.add_argument(
        "directory", nargs="?", default=".",
        help="directory to scan (default: current directory)",
    )
    parser.add_argument(
        "--format", "-f", choices=["text", "json"], default="text",
        help="output format (default: text)",
    )
    parser.add_argument(
        "--min-coverage", type=float, default=0.0,
        help="fail if coverage is below this threshold (0-100)",
    )
    parser.add_argument(
        "--exclude", nargs="*", default=[],
        help="additional directories to exclude",
    )
    parser.add_argument(
        "--endpoints-only", action="store_true",
        help="only report on endpoint/handler functions",
    )
    return parser


def _silo_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="metrics-coverage silo",
        description="detect knowledge silos via git history analysis",
    )
    parser.add_argument(
        "directory", nargs="?", default=".",
        help="git repository to analyze (default: current directory)",
    )
    parser.add_argument(
        "--format", "-f", choices=["text", "json"], default="text",
        help="output format (default: text)",
    )
    parser.add_argument(
        "--threshold", "-t", type=int, default=1,
        help="bus factor threshold to flag as risky (default: 1)",
    )
    parser.add_argument(
        "--since", "-s", type=str, default=None,
        help="only consider commits after this date (e.g. '6 months ago', '2024-01-01')",
    )
    parser.add_argument(
        "--exclude", nargs="*", default=[],
        help="additional directories to exclude",
    )
    return parser


def _run_coverage(args: argparse.Namespace) -> int:
    """run the metrics coverage scan."""
    exclude_dirs = {
        ".git", ".venv", "venv", "node_modules", "__pycache__",
        ".tox", ".mypy_cache", ".pytest_cache", "vendor", "dist",
        "build", ".eggs", "egg-info",
    }
    exclude_dirs.update(args.exclude)

    reports = scan_directory(args.directory, exclude_dirs=exclude_dirs)

    if args.endpoints_only:
        for report in reports:
            report.functions = [f for f in report.functions if f.is_endpoint]

    if args.format == "json":
        print(json_report(reports))
    else:
        print(text_report(reports))

    if args.min_coverage > 0:
        summary = summary_report(reports)
        if summary["coverage_pct"] < args.min_coverage:
            print(
                f"FAIL: coverage {summary['coverage_pct']:.1f}% "
                f"is below threshold {args.min_coverage:.1f}%",
                file=sys.stderr,
            )
            return 1

    return 0


def _run_silo(args: argparse.Namespace) -> int:
    """run the knowledge silo analysis."""
    exclude_dirs = {
        ".git", ".venv", "venv", "node_modules", "__pycache__",
        ".tox", ".mypy_cache", ".pytest_cache", "vendor", "dist",
        "build", ".eggs", "egg-info",
    }
    exclude_dirs.update(args.exclude)

    try:
        analysis = analyze_silos(
            args.directory,
            since=args.since,
            exclude_dirs=exclude_dirs,
        )
    except RuntimeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(json_silo_report(analysis))
    else:
        print(text_silo_report(analysis))

    return 0


def main(argv: list[str] | None = None) -> int:
    args_list = argv if argv is not None else sys.argv[1:]

    # detect subcommand from first positional arg
    command = args_list[0] if args_list and args_list[0] in SUBCOMMANDS else None
    rest = args_list[1:] if command else args_list

    if command == "silo":
        return _run_silo(_silo_parser().parse_args(rest))
    else:
        # "coverage" subcommand or legacy mode (no subcommand)
        return _run_coverage(_coverage_parser().parse_args(rest))


if __name__ == "__main__":
    sys.exit(main())
