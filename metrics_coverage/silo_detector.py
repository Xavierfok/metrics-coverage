"""detect knowledge silos by analyzing git history contributor patterns."""

import os
import subprocess
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class FileContributorStats:
    """contributor statistics for a single file."""
    filepath: str
    contributors: dict[str, int] = field(default_factory=dict)

    @property
    def total_commits(self) -> int:
        return sum(self.contributors.values())

    @property
    def bus_factor(self) -> int:
        """number of contributors who collectively own >= 80% of changes.

        returns 0 if there are no contributors.
        """
        if not self.contributors:
            return 0
        total = self.total_commits
        sorted_contribs = sorted(self.contributors.values(), reverse=True)
        cumulative = 0
        count = 0
        for commits in sorted_contribs:
            cumulative += commits
            count += 1
            if cumulative / total >= 0.8:
                return count
        return count

    @property
    def top_contributor(self) -> tuple[str, float]:
        """return (name, ownership_pct) of the top contributor."""
        if not self.contributors:
            return ("", 0.0)
        top = max(self.contributors, key=lambda k: self.contributors[k])
        pct = self.contributors[top] / self.total_commits * 100
        return (top, pct)

    @property
    def is_silo(self) -> bool:
        """true if a single contributor owns >= 80% of changes."""
        return self.bus_factor == 1


@dataclass
class DirectorySiloStats:
    """aggregated silo stats for a directory."""
    directory: str
    file_stats: list[FileContributorStats] = field(default_factory=list)

    @property
    def total_files(self) -> int:
        return len(self.file_stats)

    @property
    def silo_files(self) -> int:
        return sum(1 for f in self.file_stats if f.is_silo)

    @property
    def silo_pct(self) -> float:
        if self.total_files == 0:
            return 0.0
        return round(self.silo_files / self.total_files * 100, 1)

    @property
    def bus_factor(self) -> int:
        """directory-level bus factor based on aggregated commits."""
        combined: dict[str, int] = defaultdict(int)
        for fs in self.file_stats:
            for contributor, commits in fs.contributors.items():
                combined[contributor] += commits
        total = sum(combined.values())
        if total == 0:
            return 0
        sorted_contribs = sorted(combined.values(), reverse=True)
        cumulative = 0
        count = 0
        for commits in sorted_contribs:
            cumulative += commits
            count += 1
            if cumulative / total >= 0.8:
                return count
        return count

    @property
    def contributors(self) -> dict[str, int]:
        combined: dict[str, int] = defaultdict(int)
        for fs in self.file_stats:
            for contributor, commits in fs.contributors.items():
                combined[contributor] += commits
        return dict(combined)


@dataclass
class SiloAnalysis:
    """complete silo analysis result."""
    root_directory: str
    file_stats: list[FileContributorStats] = field(default_factory=list)
    directory_stats: list[DirectorySiloStats] = field(default_factory=list)

    @property
    def total_files(self) -> int:
        return len(self.file_stats)

    @property
    def silo_files(self) -> int:
        return sum(1 for f in self.file_stats if f.is_silo)

    @property
    def silo_directories(self) -> int:
        return sum(1 for d in self.directory_stats if d.bus_factor == 1)


def _run_git(args: list[str], cwd: str) -> str:
    """run a git command and return stdout."""
    result = subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git command failed: git {' '.join(args)}\n{result.stderr}")
    return result.stdout


def _is_git_repo(directory: str) -> bool:
    """check if a directory is inside a git repository."""
    try:
        subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            cwd=directory,
            capture_output=True,
            check=True,
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def _parse_log_output(output: str) -> dict[str, dict[str, int]]:
    """parse git log --format='%aN' --name-only output into per-file contributor counts.

    git log --format=%aN --name-only produces blocks like:
        author_name
        (blank)
        file1
        file2
        (blank)
        author_name
        (blank)
        file3
        ...

    each commit block is: author, blank separator, file list, blank separator.
    returns dict mapping filepath -> {contributor: commit_count}.
    """
    file_contributors: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    # states: "author" = expecting author line, "sep" = expecting blank after author,
    # "files" = reading file names until blank
    state = "author"
    current_author = None

    for line in output.splitlines():
        stripped = line.strip()

        if state == "author":
            if stripped:
                current_author = stripped
                state = "sep"
        elif state == "sep":
            # blank line between author and file list
            if not stripped:
                state = "files"
        elif state == "files" and current_author is not None:
            if stripped:
                file_contributors[stripped][current_author] += 1
            else:
                # blank line = end of this commit block
                state = "author"
                current_author = None

    return {fp: dict(contribs) for fp, contribs in file_contributors.items()}


def get_file_contributors(
    directory: str,
    since: str | None = None,
    exclude_dirs: set[str] | None = None,
) -> list[FileContributorStats]:
    """get per-file contributor statistics from git history.

    uses a single git log call to collect all data efficiently.
    """
    if not _is_git_repo(directory):
        raise RuntimeError(f"not a git repository: {directory}")

    log_args = ["log", "--format=%aN", "--name-only"]
    if since:
        log_args.append(f"--since={since}")

    output = _run_git(log_args, cwd=directory)
    file_contributors = _parse_log_output(output)

    file_stats = []
    for filepath, contributors in sorted(file_contributors.items()):
        if exclude_dirs and any(
            filepath.startswith(ex + "/") or filepath.startswith(ex + os.sep)
            for ex in exclude_dirs
        ):
            continue
        file_stats.append(FileContributorStats(
            filepath=filepath,
            contributors=contributors,
        ))

    return file_stats


def group_by_directory(file_stats: list[FileContributorStats]) -> list[DirectorySiloStats]:
    """group file stats into directory-level summaries."""
    dir_map: dict[str, list[FileContributorStats]] = defaultdict(list)

    for fs in file_stats:
        directory = str(Path(fs.filepath).parent)
        if directory == ".":
            directory = "(root)"
        dir_map[directory].append(fs)

    return [
        DirectorySiloStats(directory=d, file_stats=stats)
        for d, stats in sorted(dir_map.items())
    ]


def analyze_silos(
    directory: str,
    since: str | None = None,
    exclude_dirs: set[str] | None = None,
) -> SiloAnalysis:
    """run a complete silo analysis on a git repository.

    args:
        directory: path to the git repository root.
        since: optional date filter for git log (e.g. '6 months ago').
        exclude_dirs: directories to skip.

    returns:
        SiloAnalysis with file and directory level stats.
    """
    if exclude_dirs is None:
        exclude_dirs = {
            ".git", ".venv", "venv", "node_modules", "__pycache__",
            ".tox", ".mypy_cache", ".pytest_cache", "vendor", "dist",
            "build", ".eggs", "egg-info",
        }

    file_stats = get_file_contributors(directory, since=since, exclude_dirs=exclude_dirs)
    directory_stats = group_by_directory(file_stats)

    return SiloAnalysis(
        root_directory=directory,
        file_stats=file_stats,
        directory_stats=directory_stats,
    )
