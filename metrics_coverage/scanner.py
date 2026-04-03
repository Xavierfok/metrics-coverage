"""scan source files for metrics instrumentation and instrumentable functions."""

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path

from .patterns import (
    LANGUAGE_EXTENSIONS,
    MetricsPattern,
    get_patterns_for_language,
)


@dataclass
class FunctionInfo:
    """represents a function/method found in source code."""
    name: str
    filepath: str
    line: int
    is_endpoint: bool = False
    has_metrics: bool = False
    metrics_found: list[str] = field(default_factory=list)


@dataclass
class FileReport:
    """metrics coverage report for a single file."""
    filepath: str
    language: str
    functions: list[FunctionInfo] = field(default_factory=list)
    raw_metric_hits: int = 0

    @property
    def total_functions(self) -> int:
        return len(self.functions)

    @property
    def instrumented_functions(self) -> int:
        return sum(1 for f in self.functions if f.has_metrics)

    @property
    def coverage_pct(self) -> float:
        if self.total_functions == 0:
            return 100.0
        return (self.instrumented_functions / self.total_functions) * 100


# patterns that suggest a function is an endpoint/handler
ENDPOINT_PATTERNS = [
    re.compile(r"@(?:app|router|blueprint)\.(?:get|post|put|patch|delete|route)\b"),  # flask/fastapi
    re.compile(r"@(?:api_view|action)\b"),  # django
    re.compile(r"def\s+(?:get|post|put|patch|delete|head|options)\s*\(self"),  # django class views
    re.compile(r"func\s+\w*[Hh]andler\b"),  # go handlers
    re.compile(r"\.(?:get|post|put|patch|delete)\s*\(\s*['\"/]"),  # express.js
    re.compile(r"def\s+\w+_controller\b"),  # ruby controllers
]


def _detect_python_functions(filepath: str, source: str) -> list[FunctionInfo]:
    """extract function definitions from python source using AST."""
    functions = []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return functions

    lines = source.splitlines()

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("_") and node.name != "__init__":
                continue

            is_endpoint = False
            for decorator in node.decorator_list:
                dec_line = lines[decorator.lineno - 1] if decorator.lineno <= len(lines) else ""
                for ep in ENDPOINT_PATTERNS:
                    if ep.search(dec_line):
                        is_endpoint = True
                        break

            functions.append(FunctionInfo(
                name=node.name,
                filepath=filepath,
                line=node.lineno,
                is_endpoint=is_endpoint,
            ))

    return functions


def _detect_generic_functions(filepath: str, source: str, language: str) -> list[FunctionInfo]:
    """extract function definitions using regex for non-python languages."""
    functions = []

    func_patterns = {
        "go": re.compile(r"^func\s+(?:\(\w+\s+\*?\w+\)\s+)?(\w+)\s*\(", re.MULTILINE),
        "javascript": re.compile(r"(?:^|\s)(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(|(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?(?:\([^)]*\)|[^=])\s*=>", re.MULTILINE),
        "ruby": re.compile(r"^\s*def\s+(\w+)", re.MULTILINE),
        "java": re.compile(r"(?:public|private|protected)\s+\w+\s+(\w+)\s*\(", re.MULTILINE),
    }

    pattern = func_patterns.get(language)
    if not pattern:
        return functions

    lines = source.splitlines()

    for match in pattern.finditer(source):
        name = match.group(1) or (match.group(2) if match.lastindex and match.lastindex >= 2 else None)
        if not name:
            continue

        line_no = source[:match.start()].count("\n") + 1

        is_endpoint = False
        context_start = max(0, line_no - 3)
        context = "\n".join(lines[context_start:line_no])
        for ep in ENDPOINT_PATTERNS:
            if ep.search(context):
                is_endpoint = True
                break

        functions.append(FunctionInfo(
            name=name,
            filepath=filepath,
            line=line_no,
            is_endpoint=is_endpoint,
        ))

    return functions


def _check_function_metrics(func: FunctionInfo, source: str, patterns: list[MetricsPattern]) -> None:
    """check if a function body contains metrics instrumentation."""
    lines = source.splitlines()
    func_start = func.line - 1
    func_end = min(func_start + 50, len(lines))

    func_body = "\n".join(lines[func_start:func_end])

    for pattern in patterns:
        if pattern.regex.search(func_body):
            func.has_metrics = True
            func.metrics_found.append(pattern.name)


def scan_file(filepath: str) -> FileReport | None:
    """scan a single file for metrics coverage."""
    path = Path(filepath)
    ext = path.suffix.lower()
    language = LANGUAGE_EXTENSIONS.get(ext)

    if not language:
        return None

    try:
        source = path.read_text(encoding="utf-8", errors="ignore")
    except (OSError, PermissionError):
        return None

    if not source.strip():
        return None

    report = FileReport(filepath=str(path), language=language)
    patterns = get_patterns_for_language(language)

    # count raw metric pattern hits across the file
    for pattern in patterns:
        report.raw_metric_hits += len(pattern.regex.findall(source))

    # detect functions
    if language == "python":
        report.functions = _detect_python_functions(filepath, source)
    else:
        report.functions = _detect_generic_functions(filepath, source, language)

    # check each function for metrics
    for func in report.functions:
        _check_function_metrics(func, source, patterns)

    return report


def scan_directory(directory: str, exclude_dirs: set[str] | None = None) -> list[FileReport]:
    """scan all supported files in a directory tree."""
    if exclude_dirs is None:
        exclude_dirs = {
            ".git", ".venv", "venv", "node_modules", "__pycache__",
            ".tox", ".mypy_cache", ".pytest_cache", "vendor", "dist",
            "build", ".eggs", "egg-info",
        }

    root = Path(directory)
    reports = []

    for ext in LANGUAGE_EXTENSIONS:
        for filepath in root.rglob(f"*{ext}"):
            if any(excluded in filepath.parts for excluded in exclude_dirs):
                continue
            report = scan_file(str(filepath))
            if report:
                reports.append(report)

    return reports
