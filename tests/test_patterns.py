"""tests for metrics pattern matching."""

from metrics_coverage.patterns import get_patterns_for_language, PYTHON_PATTERNS, GO_PATTERNS, JS_PATTERNS


def test_python_prometheus_counter():
    source = 'request_count = Counter("http_requests_total", "total requests")'
    patterns = get_patterns_for_language("python")
    matches = [p for p in patterns if p.regex.search(source)]
    assert any(m.name == "prometheus_counter" for m in matches)


def test_python_statsd():
    source = 'statsd.incr("page.views")'
    patterns = get_patterns_for_language("python")
    matches = [p for p in patterns if p.regex.search(source)]
    assert any(m.name == "statsd" for m in matches)


def test_python_opentelemetry():
    source = 'counter = meter.create_counter("requests")'
    patterns = get_patterns_for_language("python")
    matches = [p for p in patterns if p.regex.search(source)]
    assert any(m.name == "opentelemetry" for m in matches)


def test_go_prometheus():
    source = 'httpRequests := prometheus.NewCounterVec(prometheus.CounterOpts{'
    patterns = get_patterns_for_language("go")
    matches = [p for p in patterns if p.regex.search(source)]
    assert any(m.name == "prometheus_go" for m in matches)


def test_js_prom_client():
    source = 'const counter = new Counter({ name: "http_requests" })'
    patterns = get_patterns_for_language("javascript")
    matches = [p for p in patterns if p.regex.search(source)]
    assert any(m.name == "prom_client" for m in matches)


def test_no_false_positives():
    source = 'x = calculate_total(items)'
    patterns = get_patterns_for_language("python")
    matches = [p for p in patterns if p.regex.search(source)]
    assert len(matches) == 0


def test_language_filtering():
    py_patterns = get_patterns_for_language("python")
    go_patterns = get_patterns_for_language("go")
    js_patterns = get_patterns_for_language("javascript")

    assert all(p.language == "python" for p in py_patterns)
    assert all(p.language == "go" for p in go_patterns)
    assert all(p.language == "javascript" for p in js_patterns)
    assert len(py_patterns) > 0
    assert len(go_patterns) > 0
    assert len(js_patterns) > 0


def test_unknown_language_returns_empty():
    patterns = get_patterns_for_language("cobol")
    assert patterns == []
