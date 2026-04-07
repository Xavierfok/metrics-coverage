"""tests for the CLI interface."""

import os
import tempfile

from metrics_coverage.cli import main


def test_cli_default_text_output(capsys):
    with tempfile.TemporaryDirectory() as tmpdir:
        with open(os.path.join(tmpdir, "app.py"), "w") as f:
            f.write("def hello(): pass\n")

        result = main([tmpdir])
        assert result == 0

        captured = capsys.readouterr()
        assert "metrics coverage report" in captured.out


def test_cli_json_output(capsys):
    with tempfile.TemporaryDirectory() as tmpdir:
        with open(os.path.join(tmpdir, "app.py"), "w") as f:
            f.write("def hello(): pass\n")

        result = main([tmpdir, "--format", "json"])
        assert result == 0

        captured = capsys.readouterr()
        import json
        data = json.loads(captured.out)
        assert "coverage_pct" in data


def test_cli_min_coverage_pass(capsys):
    with tempfile.TemporaryDirectory() as tmpdir:
        # empty dir = 100% coverage
        result = main([tmpdir, "--min-coverage", "50"])
        assert result == 0


def test_cli_min_coverage_fail(capsys):
    with tempfile.TemporaryDirectory() as tmpdir:
        with open(os.path.join(tmpdir, "app.py"), "w") as f:
            f.write("def hello(): pass\ndef world(): pass\n")

        result = main([tmpdir, "--min-coverage", "50"])
        assert result == 1


def test_cli_exclude_dirs(capsys):
    with tempfile.TemporaryDirectory() as tmpdir:
        excluded = os.path.join(tmpdir, "generated")
        os.makedirs(excluded)
        with open(os.path.join(excluded, "auto.py"), "w") as f:
            f.write("def generated_func(): pass\n")
        with open(os.path.join(tmpdir, "app.py"), "w") as f:
            f.write("def real_func(): pass\n")

        result = main([tmpdir, "--format", "json", "--exclude", "generated"])
        assert result == 0

        import json
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert data["total_functions"] == 1
