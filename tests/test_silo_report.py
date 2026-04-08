"""tests for the silo report generator."""

import json

from metrics_coverage.silo_detector import (
    FileContributorStats,
    DirectorySiloStats,
    SiloAnalysis,
)
from metrics_coverage.silo_report import text_silo_report, json_silo_report


def _make_analysis() -> SiloAnalysis:
    file_stats = [
        FileContributorStats("src/app.py", {"alice": 10}),
        FileContributorStats("src/utils.py", {"alice": 3, "bob": 3, "charlie": 4}),
        FileContributorStats("lib/helper.py", {"dave": 5}),
    ]
    dir_stats = [
        DirectorySiloStats("src", file_stats[:2]),
        DirectorySiloStats("lib", file_stats[2:]),
    ]
    return SiloAnalysis(
        root_directory="/fake/repo",
        file_stats=file_stats,
        directory_stats=dir_stats,
    )


def test_text_report_contains_key_info():
    analysis = _make_analysis()
    text = text_silo_report(analysis)

    assert "knowledge silo report" in text
    assert "files analyzed" in text
    assert "flagged files" in text
    assert "alice" in text


def test_text_report_shows_directories():
    analysis = _make_analysis()
    text = text_silo_report(analysis)

    assert "src" in text
    assert "lib" in text


def test_text_report_shows_silo_risks():
    analysis = _make_analysis()
    text = text_silo_report(analysis)

    # app.py and helper.py are silos (bus_factor=1)
    assert "src/app.py" in text
    assert "lib/helper.py" in text


def test_json_report_valid():
    analysis = _make_analysis()
    output = json_silo_report(analysis)
    data = json.loads(output)

    assert data["total_files_analyzed"] == 3
    assert data["flagged_files"] == 2
    assert len(data["file_details"]) == 2
    assert len(data["directory_summaries"]) == 2


def test_json_report_silo_details():
    analysis = _make_analysis()
    output = json_silo_report(analysis)
    data = json.loads(output)

    silo_files = {s["filepath"] for s in data["file_details"]}
    assert "src/app.py" in silo_files
    assert "lib/helper.py" in silo_files

    app_silo = next(s for s in data["file_details"] if s["filepath"] == "src/app.py")
    assert app_silo["bus_factor"] == 1
    assert app_silo["top_contributor"] == "alice"
    assert app_silo["top_contributor_pct"] == 100.0


def test_json_report_with_threshold():
    analysis = _make_analysis()
    # threshold=2 should include files with bus_factor <= 2
    output = json_silo_report(analysis, threshold=2)
    data = json.loads(output)

    assert data["threshold"] == 2
    # src/app.py bf=1, lib/helper.py bf=1 -> both <= 2, so 2 flagged
    # src/utils.py has bf=3 (alice=3,bob=3,charlie=4; need all 3 for 80%), not flagged
    assert data["flagged_files"] == 2


def test_text_report_with_threshold():
    analysis = _make_analysis()
    text = text_silo_report(analysis, threshold=2)

    assert "bf<=2" in text


def test_empty_analysis():
    analysis = SiloAnalysis(root_directory="/empty", file_stats=[], directory_stats=[])
    text = text_silo_report(analysis)
    assert "0" in text

    data = json.loads(json_silo_report(analysis))
    assert data["total_files_analyzed"] == 0
    assert data["flagged_pct"] == 0.0


def test_no_silos():
    file_stats = [
        FileContributorStats("a.py", {"alice": 5, "bob": 5}),
        FileContributorStats("b.py", {"charlie": 4, "dave": 6}),
    ]
    dir_stats = [DirectorySiloStats("(root)", file_stats)]
    analysis = SiloAnalysis(
        root_directory="/healthy",
        file_stats=file_stats,
        directory_stats=dir_stats,
    )

    data = json.loads(json_silo_report(analysis))
    assert data["flagged_files"] == 0
    assert len(data["file_details"]) == 0
