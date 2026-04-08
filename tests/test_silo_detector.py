"""tests for the knowledge silo detector."""

from unittest.mock import patch

from metrics_coverage.silo_detector import (
    FileContributorStats,
    DirectorySiloStats,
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
    # alice owns 90%, bus factor = 1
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

def _mock_run_git(responses: dict):
    """create a mock for _run_git that returns predefined responses."""
    def side_effect(args, cwd):
        key = " ".join(args)
        for pattern, response in responses.items():
            if pattern in key:
                return response
        return ""
    return side_effect


@patch("metrics_coverage.silo_detector._is_git_repo", return_value=True)
@patch("metrics_coverage.silo_detector._run_git")
def test_get_file_contributors(mock_git, mock_is_repo):
    mock_git.side_effect = _mock_run_git({
        "ls-files": "src/app.py\nsrc/utils.py\n",
        "src/app.py": "alice\nalice\nalice\nbob\n",
        "src/utils.py": "charlie\ncharlie\n",
    })

    stats = get_file_contributors("/fake/repo")
    assert len(stats) == 2

    app_stats = next(s for s in stats if s.filepath == "src/app.py")
    assert app_stats.contributors == {"alice": 3, "bob": 1}
    # alice has 75% (3/4), need bob too for >=80%, so bus_factor=2
    assert app_stats.bus_factor == 2

    utils_stats = next(s for s in stats if s.filepath == "src/utils.py")
    assert utils_stats.contributors == {"charlie": 2}
    assert utils_stats.is_silo is True


@patch("metrics_coverage.silo_detector._is_git_repo", return_value=True)
@patch("metrics_coverage.silo_detector._run_git")
def test_get_file_contributors_with_exclude(mock_git, mock_is_repo):
    mock_git.side_effect = _mock_run_git({
        "ls-files": "src/app.py\nvendor/lib.py\n",
        "src/app.py": "alice\n",
    })

    stats = get_file_contributors("/fake/repo", exclude_dirs={"vendor"})
    assert len(stats) == 1
    assert stats[0].filepath == "src/app.py"


@patch("metrics_coverage.silo_detector._is_git_repo", return_value=False)
def test_not_a_git_repo(mock_is_repo):
    try:
        get_file_contributors("/fake/not-a-repo")
        assert False, "should have raised RuntimeError"
    except RuntimeError as e:
        assert "not a git repository" in str(e)


@patch("metrics_coverage.silo_detector._is_git_repo", return_value=True)
@patch("metrics_coverage.silo_detector._run_git")
def test_analyze_silos_integration(mock_git, mock_is_repo):
    mock_git.side_effect = _mock_run_git({
        "ls-files": "src/a.py\nsrc/b.py\nlib/c.py\n",
        "src/a.py": "alice\nalice\nalice\n",
        "src/b.py": "alice\nbob\nbob\n",
        "lib/c.py": "charlie\n",
    })

    analysis = analyze_silos("/fake/repo")
    assert analysis.total_files == 3
    assert analysis.silo_files == 2  # src/a.py and lib/c.py
    assert len(analysis.directory_stats) == 2  # src and lib


@patch("metrics_coverage.silo_detector._is_git_repo", return_value=True)
@patch("metrics_coverage.silo_detector._run_git")
def test_empty_repo(mock_git, mock_is_repo):
    mock_git.side_effect = _mock_run_git({
        "ls-files": "",
    })

    analysis = analyze_silos("/fake/repo")
    assert analysis.total_files == 0
    assert analysis.silo_files == 0
    assert len(analysis.directory_stats) == 0
