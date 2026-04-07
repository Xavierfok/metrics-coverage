"""command-line interface for the metrics coverage analyzer."""

import argparse
import sys

from .scanner import scan_directory
from .reporter import text_report, json_report, summary_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="metrics-coverage",
        description="analyze metrics instrumentation coverage across a codebase",
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default=".",
        help="directory to scan (default: current directory)",
    )
    parser.add_argument(
        "--format", "-f",
        choices=["text", "json"],
        default="text",
        help="output format (default: text)",
    )
    parser.add_argument(
        "--min-coverage",
        type=float,
        default=0.0,
        help="fail if coverage is below this threshold (0-100)",
    )
    parser.add_argument(
        "--exclude",
        nargs="*",
        default=[],
        help="additional directories to exclude",
    )
    parser.add_argument(
        "--endpoints-only",
        action="store_true",
        help="only report on endpoint/handler functions",
    )

    args = parser.parse_args(argv)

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


if __name__ == "__main__":
    sys.exit(main())
