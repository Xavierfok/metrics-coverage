"""tests for the knowledge silo detector."""

import pytest
from unittest.mock import patch

from metrics_coverage.silo_detector import (
    FileContributorStats,
    DirectorySiloStats,
    SiloAnalysis,
    _parse_log_output,
    get_file_contributors,
    group_by_directory,
    analyze_silos,
)


# --- unit tests for FileContributorStats ---

def test_bus_factor_single_contributor():
    stats = FileContributorStats(
        filepath="app.py",
        contributors={"alice": 10},
    )
    assert stats.bus_factor == 1
    assert stats.is_silo is True


def test_bus_factor_two_equal_contributors():
    stats = FileContributorStats(
        filepath="app.py",
        contributors={"alice": 5, "bob": 5},
    )
    # each owns 50%, need both for 80%
    assert stats.bus_factor == 2
    assert stats.is_silo is False


def test_bus_factor_dominant_contributor():
    stats = FileContributorStats(
        filepath="app.py",
        contributors={"alice": 9, "bob": 1},
    )
    # alice owns 90% >= 80%, bus factor = 1
    assert stats.bus_factor == 1
    assert stats.is_silo is True


def test_bus_factor_three_contributors():
    stats = FileContributorStats(
        filepath="app.py",
        contributors={"alice": 5, "bob": 3, "charlie": 2},
    )
    # alice=50%, alice+bob=80%, bus factor = 2
    assert stats.bus_factor == 2
    assert stats.is_silo is False


def test_bus_factor_empty():
    stats = FileContributorStats(filepath="app.py", contributors={})
    assert stats.bus_factor == 0
    assert stats.total_commits == 0
    assert stats.is_silo is False


def test_top_contributor():
    stats = FileContributorStats(
        filepath="app.py",
        contributors={"alice": 8, "bob": 2},
    )
    name, pct = stats.top_contributor
    assert name == "alice"
    assert pct == 80.0


def test_top_contributor_empty():
    stats = FileContributorStats(filepath="app.py", contributors={})
    name, pct = stats.top_contributor
    assert name == ""
    assert pct == 0.0


# --- unit tests for DirectorySiloStats ---

def test_directory_stats_aggregation():
    file1 = FileContributorStats("src/a.py", {"alice": 10})
    file2 = FileContributorStats("src/b.py", {"alice": 5, "bob": 5})
    dir_stats = DirectorySiloStats(directory="src", file_stats=[file1, file2])

    assert dir_stats.total_files == 2
    assert dir_stats.silo_files == 1  # only file1 is a silo
    assert dir_stats.contributors == {"alice": 15, "bob": 5}


def test_directory_bus_factor():
    file1 = FileContributorStats("src/a.py", {"alice": 10})
    file2 = FileContributorStats("src/b.py", {"alice": 10})
    dir_stats = DirectorySiloStats(directory="src", file_stats=[file1, file2])

    # all commits from alice, bus factor = 1
    assert dir_stats.bus_factor == 1


def test_directory_bus_factor_healthy():
    file1 = FileContributorStats("src/a.py", {"alice": 5, "bob": 3, "charlie": 2})
    file2 = FileContributorStats("src/b.py", {"bob": 5, "charlie": 5})
    dir_stats = DirectorySiloStats(directory="src", file_stats=[file1, file2])

    # alice=5, bob=8, charlie=7, total=20
    # sorted: bob=8(40%), charlie=7(75%), alice=5(100%) -> bf=3
    assert dir_stats.bus_factor == 3


def test_directory_silo_pct():
    file1 = FileContributorStats("src/a.py", {"alice": 10})
    file2 = FileContributorStats("src/b.py", {"alice": 5, "bob": 5})
    dir_stats = DirectorySiloStats(directory="src", file_stats=[file1, file2])

    assert dir_stats.silo_pct == 50.0


def test_directory_silo_pct_empty():
    dir_stats = DirectorySiloStats(directory="src", file_stats=[])
    assert dir_stats.silo_pct == 0.0


# --- unit tests for _parse_log_output ---

def test_parse_log_output_basic():
    output = "alice\n\nfile1.py\nfile2.py\n\nbob\n\nfile1.py\n"
    result = _parse_log_output(output)

    assert "file1.py" in result
    assert result["file1.py"] == {"alice": 1, "bob": 1}
    assert result["file2.py"] == {"alice": 1}


def test_parse_log_output_empty():
    result = _parse_log_output("")
    assert result == {}


def test_parse_log_output_multiple_commits_same_author():
    output = "alice\n\nfile1.py\n\nalice\n\nfile1.py\n"
    result = _parse_log_output(output)

    assert result["file1.py"] == {"alice": 2}


# --- unit tests for group_by_directory ---

def test_group_by_directory():
    files = [
        FileContributorStats("src/a.py", {"alice": 5}),
        FileContributorStats("src/b.py", {"bob": 3}),
        FileContributorStats("lib/c.py", {"charlie": 2}),
        FileContributorStats("readme.md", {"alice": 1}),
    ]
    dirs = group_by_directory(files)
    dir_names = {d.directory for d in dirs}
    assert dir_names == {"src", "lib", "(root)"}

    src_dir = next(d for d in dirs if d.directory == "src")
    assert src_dir.total_files == 2


# --- integration tests with mocked git ---

@patch("metrics_coverage.silo_detector._is_git_repo", return_value=True)
@patch("metrics_coverage.silo_detector._run_git")
def test_get_file_contributors(mock_git, mock_is_repo):
    log_output = "alice\n\nsrc/app.py\n\nalice\n\nsrc/app.py\n\nalice\n\nsrc/app.py\n\nbob\n\nsrc/app.py\n\ncharlie\n\nsrc/utils.py\n\ncharlie\n\nsrc/utils.py\n"
    mock_git.return_value = log_output

    stats = get_file_contributors("/fake/repo")
    assert len(stats) == 2

    app_stats = next(s for s in stats if s.filepath == "src/app.py")
    assert app_stats.contributors == {"alice": 3, "bob": 1}
    assert app_stats.bus_factor == 2  # alice=75% < 80%, need both

    utils_stats = next(s for s in stats if s.filepath == "src/utils.py")
    assert utils_stats.contributors == {"charlie": 2}
    assert utils_stats.is_silo is True


@patch("metrics_coverage.silo_detector._is_git_repo", return_value=True)
@patch("metrics_coverage.silo_detector._run_git")
def test_get_file_contributors_with_exclude(mock_git, mock_is_repo):
    log_output = "alice\n\nsrc/app.py\nvendor/lib.py\n"
    mock_git.return_value = log_output

    stats = get_file_contributors("/fake/repo", exclude_dirs={"vendor"})
    assert len(stats) == 1
    assert stats[0].filepath == "src/app.py"


@patch("metrics_coverage.silo_detector._is_git_repo", return_value=True)
@patch("metrics_coverage.silo_detector._run_git")
def test_get_file_contributors_with_since(mock_git, mock_is_repo):
    log_output = "alice\n\nsrc/app.py\n"
    mock_git.return_value = log_output

    stats = get_file_contributors("/fake/repo", since="6 months ago")
    mock_git.assert_called_once()
    call_args = mock_git.call_args[0][0]
    assert "--since=6 months ago" in call_args


@patch("metrics_coverage.silo_detector._is_git_repo", return_value=False)
def test_not_a_git_repo(mock_is_repo):
    with pytest.raises(RuntimeError, match="not a git repository"):
        get_file_contributors("/fake/not-a-repo")


@patch("metrics_coverage.silo_detector._is_git_repo", return_value=True)
@patch("metrics_coverage.silo_detector._run_git")
def test_analyze_silos_integration(mock_git, mock_is_repo):
    log_output = (
        "alice\n\nsrc/a.py\n\n"
        "alice\n\nsrc/a.py\n\n"
        "alice\n\nsrc/a.py\n\n"
        "alice\n\nsrc/b.py\n\n"
        "bob\n\nsrc/b.py\n\n"
        "bob\n\nsrc/b.py\n\n"
        "charlie\n\nlib/c.py\n"
    )
    mock_git.return_value = log_output

    analysis = analyze_silos("/fake/repo")
    assert analysis.total_files == 3
    assert analysis.silo_files == 2  # src/a.py and lib/c.py
    assert len(analysis.directory_stats) == 2  # src and lib


@patch("metrics_coverage.silo_detector._is_git_repo", return_value=True)
@patch("metrics_coverage.silo_detector._run_git")
def test_empty_repo(mock_git, mock_is_repo):
    mock_git.return_value = ""

    analysis = analyze_silos("/fake/repo")
    assert analysis.total_files == 0
    assert analysis.silo_files == 0
    assert len(analysis.directory_stats) == 0


# --- SiloAnalysis property tests ---

def test_silo_analysis_properties():
    file_stats = [
        FileContributorStats("a.py", {"alice": 10}),
        FileContributorStats("b.py", {"alice": 5, "bob": 5}),
    ]
    dir_stats = [
        DirectorySiloStats("(root)", file_stats),
    ]
    analysis = SiloAnalysis(
        root_directory="/repo",
        file_stats=file_stats,
        directory_stats=dir_stats,
    )
    assert analysis.total_files == 2
    assert analysis.silo_files == 1
    assert analysis.silo_directories == 0  # dir bus_factor != 1 because alice=15,bob=5 -> bf=1
    # actually alice=15, bob=5, total=20, alice=75% < 80% wait:
    # alice=15/20=75%, need bob too for 100%, bf=2. so silo_directories=0
