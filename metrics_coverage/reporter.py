"""generate coverage reports from scan results."""

import json
from .scanner import FileReport


def _coverage_color(pct: float) -> str:
    """return ansi color code based on coverage percentage."""
    if pct >= 80:
        return "\033[32m"  # green
    if pct >= 50:
        return "\033[33m"  # yellow
    return "\033[31m"  # red


RESET = "\033[0m"


def summary_report(reports: list[FileReport]) -> dict:
    """generate a summary dict from scan results."""
    total_functions = sum(r.total_functions for r in reports)
    instrumented = sum(r.instrumented_functions for r in reports)
    total_metric_hits = sum(r.raw_metric_hits for r in reports)
    coverage = (instrumented / total_functions * 100) if total_functions > 0 else 100.0

    endpoints = [f for r in reports for f in r.functions if f.is_endpoint]
    endpoints_instrumented = sum(1 for e in endpoints if e.has_metrics)

    by_language: dict[str, dict] = {}
    for r in reports:
        lang = r.language
        if lang not in by_language:
            by_language[lang] = {"files": 0, "functions": 0, "instrumented": 0}
        by_language[lang]["files"] += 1
        by_language[lang]["functions"] += r.total_functions
        by_language[lang]["instrumented"] += r.instrumented_functions

    for lang, data in by_language.items():
        data["coverage_pct"] = round(
            (data["instrumented"] / data["functions"] * 100) if data["functions"] > 0 else 100.0, 1
        )

    uninstrumented = [
        {"name": f.name, "file": f.filepath, "line": f.line, "is_endpoint": f.is_endpoint}
        for r in reports
        for f in r.functions
        if not f.has_metrics
    ]

    return {
        "files_scanned": len(reports),
        "total_functions": total_functions,
        "instrumented_functions": instrumented,
        "coverage_pct": round(coverage, 1),
        "total_metric_hits": total_metric_hits,
        "endpoints_total": len(endpoints),
        "endpoints_instrumented": endpoints_instrumented,
        "by_language": by_language,
        "uninstrumented_functions": uninstrumented,
    }


def text_report(reports: list[FileReport]) -> str:
    """generate a human-readable text report."""
    summary = summary_report(reports)
    lines = []

    pct = summary["coverage_pct"]
    color = _coverage_color(pct)
    lines.append(f"\n{'='*60}")
    lines.append(f"  metrics coverage report")
    lines.append(f"{'='*60}")
    lines.append(f"  files scanned:          {summary['files_scanned']}")
    lines.append(f"  total functions:        {summary['total_functions']}")
    lines.append(f"  instrumented:           {summary['instrumented_functions']}")
    lines.append(f"  coverage:               {color}{pct:.1f}%{RESET}")
    lines.append(f"  raw metric hits:        {summary['total_metric_hits']}")

    if summary["endpoints_total"] > 0:
        lines.append(f"\n  endpoints:              {summary['endpoints_total']}")
        lines.append(f"  endpoints instrumented: {summary['endpoints_instrumented']}")

    if summary["by_language"]:
        lines.append(f"\n  by language:")
        for lang, data in sorted(summary["by_language"].items()):
            lc = _coverage_color(data["coverage_pct"])
            lines.append(
                f"    {lang:12s}  {data['files']} files, "
                f"{data['instrumented']}/{data['functions']} functions "
                f"({lc}{data['coverage_pct']:.1f}%{RESET})"
            )

    uninstrumented = summary["uninstrumented_functions"]
    if uninstrumented:
        # show endpoints first, then regular functions
        endpoints = [f for f in uninstrumented if f["is_endpoint"]]
        others = [f for f in uninstrumented if not f["is_endpoint"]]

        if endpoints:
            lines.append(f"\n  uninstrumented endpoints ({len(endpoints)}):")
            for f in endpoints[:20]:
                lines.append(f"    ! {f['file']}:{f['line']}  {f['name']}")
            if len(endpoints) > 20:
                lines.append(f"    ... and {len(endpoints) - 20} more")

        if others:
            lines.append(f"\n  uninstrumented functions ({len(others)}):")
            for f in others[:30]:
                lines.append(f"    - {f['file']}:{f['line']}  {f['name']}")
            if len(others) > 30:
                lines.append(f"    ... and {len(others) - 30} more")

    lines.append(f"{'='*60}\n")
    return "\n".join(lines)


def json_report(reports: list[FileReport]) -> str:
    """generate a json report."""
    return json.dumps(summary_report(reports), indent=2)
