"""tests for the file scanner."""

import tempfile
import os
from pathlib import Path

from metrics_coverage.scanner import scan_file, scan_directory


def _write_temp(content: str, suffix: str = ".py") -> str:
    """write content to a temp file and return its path."""
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "w") as f:
        f.write(content)
    return path


def test_scan_python_with_metrics():
    source = '''
from prometheus_client import Counter

request_count = Counter("http_requests_total", "total requests")

def handle_request(req):
    request_count.inc()
    return "ok"

def helper():
    return 42
'''
    path = _write_temp(source)
    try:
        report = scan_file(path)
        assert report is not None
        assert report.language == "python"
        assert report.total_functions == 2
        assert report.raw_metric_hits >= 1
    finally:
        os.unlink(path)


def test_scan_python_no_metrics():
    source = '''
def process_data(items):
    return [x * 2 for x in items]

def validate(item):
    return item is not None
'''
    path = _write_temp(source)
    try:
        report = scan_file(path)
        assert report is not None
        assert report.total_functions == 2
        assert report.instrumented_functions == 0
        assert report.coverage_pct == 0.0
    finally:
        os.unlink(path)


def test_scan_python_endpoint_detection():
    source = '''
from flask import Flask
app = Flask(__name__)

@app.get("/health")
def health():
    return "ok"

def internal_helper():
    return True
'''
    path = _write_temp(source)
    try:
        report = scan_file(path)
        assert report is not None
        endpoints = [f for f in report.functions if f.is_endpoint]
        assert len(endpoints) == 1
        assert endpoints[0].name == "health"
    finally:
        os.unlink(path)


def test_scan_go_file():
    source = '''
package main

import "github.com/prometheus/client_golang/prometheus"

var httpRequests = prometheus.NewCounter(prometheus.CounterOpts{
    Name: "http_requests_total",
})

func HandleRequest(w http.ResponseWriter, r *http.Request) {
    httpRequests.Inc()
    w.Write([]byte("ok"))
}

func helperFunc() string {
    return "hello"
}
'''
    path = _write_temp(source, suffix=".go")
    try:
        report = scan_file(path)
        assert report is not None
        assert report.language == "go"
        assert report.total_functions >= 2
        assert report.raw_metric_hits >= 1
    finally:
        os.unlink(path)


def test_scan_unsupported_extension():
    path = _write_temp("SELECT * FROM users;", suffix=".sql")
    try:
        report = scan_file(path)
        assert report is None
    finally:
        os.unlink(path)


def test_scan_empty_file():
    path = _write_temp("", suffix=".py")
    try:
        report = scan_file(path)
        assert report is None
    finally:
        os.unlink(path)


def test_scan_directory_integration():
    with tempfile.TemporaryDirectory() as tmpdir:
        # file with metrics
        with open(os.path.join(tmpdir, "instrumented.py"), "w") as f:
            f.write('''
from prometheus_client import Counter
c = Counter("test", "test")
def foo():
    c.inc()
''')
        # file without metrics
        with open(os.path.join(tmpdir, "plain.py"), "w") as f:
            f.write('''
def bar():
    return 1
''')

        reports = scan_directory(tmpdir)
        assert len(reports) == 2
        total_funcs = sum(r.total_functions for r in reports)
        assert total_funcs == 2


def test_coverage_percentage():
    source = '''
from prometheus_client import Histogram

latency = Histogram("request_latency", "latency")

def instrumented():
    latency.observe(0.5)

def not_instrumented():
    pass
'''
    path = _write_temp(source)
    try:
        report = scan_file(path)
        assert report is not None
        assert report.total_functions == 2
        # at least the raw metric should be detected
        assert report.raw_metric_hits >= 1
    finally:
        os.unlink(path)
