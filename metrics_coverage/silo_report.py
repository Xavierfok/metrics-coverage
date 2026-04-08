"""generate reports from silo analysis results."""

import json
from .silo_detector import SiloAnalysis


def _bus_factor_color(bf: int) -> str:
    """return ansi color code based on bus factor risk level."""
    if bf >= 3:
        return "\033[32m"  # green - healthy
    if bf == 2:
        return "\033[33m"  # yellow - moderate risk
    return "\033[31m"  # red - high risk (0 or 1)


RESET = "\033[0m"


def _silo_summary(analysis: SiloAnalysis, threshold: int = 1) -> dict:
    """build a summary dict from silo analysis, filtering by bus factor threshold."""
    file_silos = [
        {
            "filepath": fs.filepath,
            "bus_factor": fs.bus_factor,
            "total_commits": fs.total_commits,
            "top_contributor": fs.top_contributor[0],
            "top_contributor_pct": round(fs.top_contributor[1], 1),
            "contributors": fs.contributors,
        }
        for fs in analysis.file_stats
        if fs.bus_factor <= threshold
    ]

    dir_summaries = [
        {
            "directory": ds.directory,
            "bus_factor": ds.bus_factor,
            "total_files": ds.total_files,
            "silo_files": ds.silo_files,
            "silo_pct": ds.silo_pct,
            "contributors": ds.contributors,
        }
        for ds in analysis.directory_stats
    ]

    total_flagged = len(file_silos)
    total_files = analysis.total_files

    return {
        "root_directory": analysis.root_directory,
        "total_files_analyzed": total_files,
        "threshold": threshold,
        "flagged_files": total_flagged,
        "flagged_pct": round(
            total_flagged / total_files * 100, 1
        ) if total_files > 0 else 0.0,
        "silo_directories": sum(
            1 for ds in analysis.directory_stats if ds.bus_factor <= threshold
        ),
        "total_directories": len(analysis.directory_stats),
        "file_details": file_silos,
        "directory_summaries": dir_summaries,
    }


def text_silo_report(analysis: SiloAnalysis, threshold: int = 1) -> str:
    """generate a human-readable silo report."""
    summary = _silo_summary(analysis, threshold=threshold)
    lines = []

    flagged_pct = summary["flagged_pct"]
    color = _bus_factor_color(0 if flagged_pct > 50 else 2 if flagged_pct > 20 else 3)

    lines.append(f"\n{'='*60}")
    lines.append(f"  knowledge silo report")
    lines.append(f"{'='*60}")
    lines.append(f"  files analyzed:         {summary['total_files_analyzed']}")
    lines.append(f"  flagged files (bf<={threshold}):  {summary['flagged_files']}")
    lines.append(f"  flagged percentage:     {color}{flagged_pct:.1f}%{RESET}")
    lines.append(f"  directories:            {summary['total_directories']}")
    lines.append(f"  flagged directories:    {summary['silo_directories']}")

    if summary["directory_summaries"]:
        lines.append(f"\n  directory breakdown:")
        sorted_dirs = sorted(
            summary["directory_summaries"],
            key=lambda d: d["silo_pct"],
            reverse=True,
        )
        for ds in sorted_dirs:
            bf_color = _bus_factor_color(ds["bus_factor"])
            lines.append(
                f"    {ds['directory']:30s}  bf={bf_color}{ds['bus_factor']}{RESET}  "
                f"{ds['silo_files']}/{ds['total_files']} silo files "
                f"({ds['silo_pct']:.0f}%)"
            )

    file_details = summary["file_details"]
    if file_details:
        lines.append(f"\n  top silo risks ({len(file_details)} files with bf<={threshold}):")
        for fs in file_details[:20]:
            lines.append(
                f"    ! {fs['filepath']:40s}  "
                f"{fs['top_contributor']} owns {fs['top_contributor_pct']:.0f}% "
                f"({fs['total_commits']} commits)"
            )
        if len(file_details) > 20:
            lines.append(f"    ... and {len(file_details) - 20} more")

    lines.append(f"{'='*60}\n")
    return "\n".join(lines)


def json_silo_report(analysis: SiloAnalysis, threshold: int = 1) -> str:
    """generate a json silo report."""
    return json.dumps(_silo_summary(analysis, threshold=threshold), indent=2)
