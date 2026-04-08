"""generate reports from silo analysis results."""

import json
from .silo_detector import SiloAnalysis


def _bus_factor_color(bus_factor: int) -> str:
    """return ansi color code based on bus factor risk."""
    if bus_factor >= 3:
        return "\033[32m"  # green - healthy
    if bus_factor == 2:
        return "\033[33m"  # yellow - warning
    return "\033[31m"  # red - silo / high risk


RESET = "\033[0m"


def _silo_summary(analysis: SiloAnalysis) -> dict:
    """build a summary dict from silo analysis."""
    file_silos = [
        {
            "filepath": fs.filepath,
            "bus_factor": fs.bus_factor,
            "total_commits": fs.total_commits,
            "top_contributor": fs.top_contributor[0],
            "top_contributor_pct": round(fs.top_contributor[1], 1),
            "contributor_count": len(fs.contributors),
        }
        for fs in analysis.file_stats
        if fs.is_silo
    ]

    dir_summaries = [
        {
            "directory": ds.directory,
            "bus_factor": ds.bus_factor,
            "total_files": ds.total_files,
            "silo_files": ds.silo_files,
            "silo_pct": ds.silo_pct_raw,
            "contributors": ds.contributors,
        }
        for ds in analysis.directory_stats
    ]

    return {
        "root_directory": analysis.root_directory,
        "total_files_analyzed": analysis.total_files,
        "silo_files": analysis.silo_files,
        "silo_pct": round(
            analysis.silo_files / analysis.total_files * 100, 1
        ) if analysis.total_files > 0 else 0.0,
        "silo_directories": analysis.silo_directories,
        "total_directories": len(analysis.directory_stats),
        "file_silos": file_silos,
        "directory_summaries": dir_summaries,
    }


def text_silo_report(analysis: SiloAnalysis) -> str:
    """generate a human-readable silo report."""
    summary = _silo_summary(analysis)
    lines = []

    silo_pct = summary["silo_pct"]
    color = _bus_factor_color(0 if silo_pct > 50 else 2 if silo_pct > 20 else 3)

    lines.append(f"\n{'='*60}")
    lines.append(f"  knowledge silo report")
    lines.append(f"{'='*60}")
    lines.append(f"  files analyzed:         {summary['total_files_analyzed']}")
    lines.append(f"  silo files (bf=1):      {summary['silo_files']}")
    lines.append(f"  silo percentage:        {color}{silo_pct:.1f}%{RESET}")
    lines.append(f"  directories:            {summary['total_directories']}")
    lines.append(f"  silo directories:       {summary['silo_directories']}")

    # directory breakdown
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

    # top silo risks
    file_silos = summary["file_silos"]
    if file_silos:
        lines.append(f"\n  top silo risks ({len(file_silos)} files):")
        for fs in file_silos[:20]:
            lines.append(
                f"    ! {fs['filepath']:40s}  "
                f"{fs['top_contributor']} owns {fs['top_contributor_pct']:.0f}% "
                f"({fs['total_commits']} commits)"
            )
        if len(file_silos) > 20:
            lines.append(f"    ... and {len(file_silos) - 20} more")

    lines.append(f"{'='*60}\n")
    return "\n".join(lines)


def json_silo_report(analysis: SiloAnalysis) -> str:
    """generate a json silo report."""
    return json.dumps(_silo_summary(analysis), indent=2)
