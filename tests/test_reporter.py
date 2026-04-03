"""tests for the report generator."""

import json

from metrics_coverage.scanner import FileReport, FunctionInfo
from metrics_coverage.reporter import summary_report, text_report, json_report


def _make_reports() -> list[FileReport]:
    return [
        FileReport(
            filepath="app/api.py",
            language="python",
            functions=[
                FunctionInfo(name="handle_request", filepath="app/api.py", line=10, is_endpoint=True, has_metrics=True, metrics_found=["prometheus_counter"]),
                FunctionInfo(name="health_check", filepath="app/api.py", line=20, is_endpoint=True, has_metrics=False),
                FunctionInfo(name="helper", filepath="app/api.py", line=30, has_metrics=False),
            ],
            raw_metric_hits=3,
        ),
        FileReport(
            filepath="app/worker.py",
            language="python",
            functions=[
                FunctionInfo(name="process_task", filepath="app/worker.py", line=5, has_metrics=True, metrics_found=["statsd"]),
            ],
            raw_metric_hits=2,
        ),
    ]


def test_summary_report_totals():
    reports = _make_reports()
    summary = summary_report(reports)

    assert summary["files_scanned"] == 2
    assert summary["total_functions"] == 4
    assert summary["instrumented_functions"] == 2
    assert summary["coverage_pct"] == 50.0
    assert summary["total_metric_hits"] == 5


def test_summary_report_endpoints():
    reports = _make_reports()
    summary = summary_report(reports)

    assert summary["endpoints_total"] == 2
    assert summary["endpoints_instrumented"] == 1


def test_summary_report_by_language():
    reports = _make_reports()
    summary = summary_report(reports)

    assert "python" in summary["by_language"]
    py = summary["by_language"]["python"]
    assert py["files"] == 2
    assert py["functions"] == 4
    assert py["instrumented"] == 2


def test_summary_uninstrumented_list():
    reports = _make_reports()
    summary = summary_report(reports)

    uninstrumented = summary["uninstrumented_functions"]
    assert len(uninstrumented) == 2
    names = {f["name"] for f in uninstrumented}
    assert "health_check" in names
    assert "helper" in names


def test_text_report_contains_key_info():
    reports = _make_reports()
    text = text_report(reports)

    assert "metrics coverage report" in text
    assert "50.0%" in text
    assert "health_check" in text


def test_json_report_valid():
    reports = _make_reports()
    output = json_report(reports)
    data = json.loads(output)

    assert data["coverage_pct"] == 50.0
    assert data["files_scanned"] == 2


def test_empty_reports():
    summary = summary_report([])
    assert summary["files_scanned"] == 0
    assert summary["total_functions"] == 0
    assert summary["coverage_pct"] == 100.0


def test_no_functions_100_coverage():
    reports = [FileReport(filepath="config.py", language="python", raw_metric_hits=0)]
    summary = summary_report(reports)
    assert summary["coverage_pct"] == 100.0
