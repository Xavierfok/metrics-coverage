"""metrics instrumentation patterns for different languages and libraries."""

import re
from dataclasses import dataclass


@dataclass
class MetricsPattern:
    """a pattern that identifies metrics instrumentation in source code."""
    name: str
    language: str
    regex: re.Pattern
    description: str


# python patterns
PYTHON_PATTERNS = [
    MetricsPattern(
        name="prometheus_counter",
        language="python",
        regex=re.compile(r"\b(?:Counter|Gauge|Histogram|Summary|Info|Enum)\s*\("),
        description="prometheus client metric declaration",
    ),
    MetricsPattern(
        name="prometheus_decorator",
        language="python",
        regex=re.compile(r"@\w+\.(?:count_exceptions|track_inprogress|time)\b"),
        description="prometheus decorator instrumentation",
    ),
    MetricsPattern(
        name="statsd",
        language="python",
        regex=re.compile(r"\bstatsd\.(?:incr|decr|gauge|timing|timer|histogram|set)\s*\("),
        description="statsd metric call",
    ),
    MetricsPattern(
        name="datadog",
        language="python",
        regex=re.compile(r"\bstatsd\.(?:increment|decrement|gauge|histogram|distribution|timing|timed|set|service_check|event)\s*\("),
        description="datadog dogstatsd metric call",
    ),
    MetricsPattern(
        name="opentelemetry",
        language="python",
        regex=re.compile(r"\b(?:meter\.create_(?:counter|up_down_counter|histogram|observable_counter|observable_gauge|observable_up_down_counter))\s*\("),
        description="opentelemetry meter metric",
    ),
    MetricsPattern(
        name="logging_metrics",
        language="python",
        regex=re.compile(r"\blogger\.(?:info|warning|error|debug|critical)\s*\(.+(?:metric|count|duration|latency|rate)"),
        description="structured logging with metric keywords",
    ),
]

# go patterns
GO_PATTERNS = [
    MetricsPattern(
        name="prometheus_go",
        language="go",
        regex=re.compile(r"\bprometheus\.(?:NewCounter|NewGauge|NewHistogram|NewSummary|NewCounterVec|NewGaugeVec|NewHistogramVec|NewSummaryVec)\s*\("),
        description="prometheus go client metric",
    ),
    MetricsPattern(
        name="prometheus_go_observe",
        language="go",
        regex=re.compile(r"\.(?:Inc|Dec|Add|Set|Observe|WithLabelValues)\s*\("),
        description="prometheus go metric operation",
    ),
    MetricsPattern(
        name="statsd_go",
        language="go",
        regex=re.compile(r"\b(?:statsd|stats)\.(?:Incr|Decr|Gauge|Timing|Histogram|Count|TimeInMilliseconds)\s*\("),
        description="statsd go metric call",
    ),
    MetricsPattern(
        name="otel_go",
        language="go",
        regex=re.compile(r"\bmeter\.(?:Int64Counter|Float64Counter|Int64UpDownCounter|Float64UpDownCounter|Int64Histogram|Float64Histogram)\s*\("),
        description="opentelemetry go metric",
    ),
]

# javascript/typescript patterns
JS_PATTERNS = [
    MetricsPattern(
        name="prom_client",
        language="javascript",
        regex=re.compile(r"\bnew\s+(?:client\.)?(?:Counter|Gauge|Histogram|Summary)\s*\("),
        description="prom-client metric declaration",
    ),
    MetricsPattern(
        name="statsd_js",
        language="javascript",
        regex=re.compile(r"\b(?:statsd|StatsD|metrics)\.(?:increment|decrement|gauge|timing|histogram|set)\s*\("),
        description="node-statsd metric call",
    ),
    MetricsPattern(
        name="datadog_js",
        language="javascript",
        regex=re.compile(r"\b(?:dogstatsd|dd_metrics)\.(?:increment|decrement|gauge|histogram|distribution)\s*\("),
        description="datadog node.js metric call",
    ),
    MetricsPattern(
        name="otel_js",
        language="javascript",
        regex=re.compile(r"\bmeter\.create(?:Counter|UpDownCounter|Histogram|ObservableCounter|ObservableGauge|ObservableUpDownCounter)\s*\("),
        description="opentelemetry js metric",
    ),
]

# ruby patterns
RUBY_PATTERNS = [
    MetricsPattern(
        name="prometheus_ruby",
        language="ruby",
        regex=re.compile(r"\bPrometheus::Client::(?:Counter|Gauge|Histogram|Summary)\.new\b"),
        description="prometheus ruby client metric",
    ),
    MetricsPattern(
        name="statsd_ruby",
        language="ruby",
        regex=re.compile(r"\bStatsD\.(?:increment|decrement|gauge|measure|histogram|set|timing)\b"),
        description="statsd ruby metric call",
    ),
]

# java patterns
JAVA_PATTERNS = [
    MetricsPattern(
        name="micrometer",
        language="java",
        regex=re.compile(r"\b(?:Counter|Gauge|Timer|DistributionSummary|LongTaskTimer)\.(?:builder|register)\s*\("),
        description="micrometer metric",
    ),
    MetricsPattern(
        name="prometheus_java",
        language="java",
        regex=re.compile(r"\b(?:Counter|Gauge|Histogram|Summary)\.build\s*\("),
        description="prometheus java client metric",
    ),
    MetricsPattern(
        name="dropwizard",
        language="java",
        regex=re.compile(r"\bmetrics\.(?:counter|meter|histogram|timer|gauge)\s*\("),
        description="dropwizard metrics",
    ),
]

LANGUAGE_EXTENSIONS = {
    ".py": "python",
    ".go": "go",
    ".js": "javascript",
    ".ts": "javascript",
    ".jsx": "javascript",
    ".tsx": "javascript",
    ".rb": "ruby",
    ".java": "java",
    ".kt": "java",
}

ALL_PATTERNS = PYTHON_PATTERNS + GO_PATTERNS + JS_PATTERNS + RUBY_PATTERNS + JAVA_PATTERNS


def get_patterns_for_language(language: str) -> list[MetricsPattern]:
    """return all metrics patterns for a given language."""
    return [p for p in ALL_PATTERNS if p.language == language]
