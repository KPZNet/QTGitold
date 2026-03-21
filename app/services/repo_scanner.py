from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
import shutil
import subprocess
from typing import Callable


@dataclass(frozen=True)
class GitBranch:
    name: str
    is_current: bool
    upstream: str | None
    commit_sha: str | None
    commit_subject: str | None
    sync_status: str | None = None
    behind_count: int = 0
    ahead_count: int = 0


@dataclass(frozen=True)
class GitRepository:
    name: str
    path: Path
    local_branches: list[GitBranch]


@dataclass(frozen=True)
class PullResult:
    repository: GitRepository
    success: bool
    output: str
    error: str


@dataclass(frozen=True)
class CheckoutResult:
    repository: GitRepository
    branch_name: str
    success: bool
    output: str
    error: str


@dataclass(frozen=True)
class RepoScanResult:
    root_directory: Path
    repositories: list[GitRepository]
    scanned_directories: int
    error_message: str | None = None


def find_git_repositories(root_directory: Path) -> RepoScanResult:
    directory = root_directory.expanduser().resolve()
    repositories: list[GitRepository] = []
    scanned_directories = 0

    if not directory.exists():
        return RepoScanResult(
            root_directory=directory,
            repositories=[],
            scanned_directories=0,
            error_message=f"Directory does not exist: {directory}",
        )

    if not directory.is_dir():
        return RepoScanResult(
            root_directory=directory,
            repositories=[],
            scanned_directories=0,
            error_message=f"Path is not a directory: {directory}",
        )

    try:
        stack = [directory]

        while stack:
            current_directory = stack.pop()
            scanned_directories += 1

            git_dir = current_directory / ".git"
            if git_dir.is_dir():
                local_branches = _read_branches(current_directory)
                repositories.append(
                    GitRepository(
                        name=current_directory.name or str(current_directory),
                        path=current_directory,
                        local_branches=local_branches,
                    )
                )
                continue

            child_directories = []
            for child in current_directory.iterdir():
                if child.is_dir() and child.name not in {".git", ".venv", "__pycache__"}:
                    child_directories.append(child)

            stack.extend(sorted(child_directories, reverse=True))
    except OSError as exc:
        return RepoScanResult(
            root_directory=directory,
            repositories=sorted(repositories, key=lambda repo: repo.name.lower()),
            scanned_directories=scanned_directories,
            error_message=f"Unable to scan {directory}: {exc}",
        )

    repositories.sort(key=lambda repo: (repo.name.lower(), str(repo.path).lower()))
    return RepoScanResult(
        root_directory=directory,
        repositories=repositories,
        scanned_directories=scanned_directories,
    )


def scan_repositories_live(
    root_directory: Path,
    on_repo_scanned: Callable[[GitRepository], None],
    on_complete: Callable[[RepoScanResult], None],
) -> None:
    """Like ``find_git_repositories`` but calls *on_repo_scanned* for every repo
    as soon as its branches have been read, then calls *on_complete* at the end.
    Designed to run in a background thread so the UI can show live progress.
    """
    directory = root_directory.expanduser().resolve()
    repositories: list[GitRepository] = []
    scanned_directories = 0

    if not directory.exists():
        on_complete(RepoScanResult(
            root_directory=directory,
            repositories=[],
            scanned_directories=0,
            error_message=f"Directory does not exist: {directory}",
        ))
        return

    if not directory.is_dir():
        on_complete(RepoScanResult(
            root_directory=directory,
            repositories=[],
            scanned_directories=0,
            error_message=f"Path is not a directory: {directory}",
        ))
        return

    try:
        stack = [directory]

        while stack:
            current_directory = stack.pop()
            scanned_directories += 1

            git_dir = current_directory / ".git"
            if git_dir.is_dir():
                local_branches = _read_branches(current_directory)
                repo = GitRepository(
                    name=current_directory.name or str(current_directory),
                    path=current_directory,
                    local_branches=local_branches,
                )
                repositories.append(repo)
                on_repo_scanned(repo)
                continue

            child_directories = []
            for child in current_directory.iterdir():
                if child.is_dir() and child.name not in {".git", ".venv", "__pycache__"}:
                    child_directories.append(child)

            stack.extend(sorted(child_directories, reverse=True))
    except OSError as exc:
        sorted_repos = sorted(repositories, key=lambda r: (r.name.lower(), str(r.path).lower()))
        on_complete(RepoScanResult(
            root_directory=directory,
            repositories=sorted_repos,
            scanned_directories=scanned_directories,
            error_message=f"Unable to scan {directory}: {exc}",
        ))
        return

    sorted_repos = sorted(repositories, key=lambda r: (r.name.lower(), str(r.path).lower()))
    on_complete(RepoScanResult(
        root_directory=directory,
        repositories=sorted_repos,
        scanned_directories=scanned_directories,
    ))


def _read_branches(repo_path: Path) -> list[GitBranch]:
    if shutil.which("git") is None:
        return []

    try:
        completed = subprocess.run(
            [
                "git",
                "-C",
                str(repo_path),
                "for-each-ref",
                "--format=%(refname:short)\t%(HEAD)\t%(upstream:short)\t%(objectname:short)\t%(subject)",
                "refs/heads",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    local_branches: list[GitBranch] = []
    for line in completed.stdout.splitlines():
        branch = _parse_branch_line(line)
        if branch is None:
            continue

        if branch.is_current and branch.upstream:
            sync_status, behind_count, ahead_count = _read_branch_sync_status(
                repo_path,
                branch.name,
                branch.upstream,
            )
            branch = replace(
                branch,
                sync_status=sync_status,
                behind_count=behind_count,
                ahead_count=ahead_count,
            )

        local_branches.append(branch)

    local_branches.sort(key=lambda branch: (not branch.is_current, branch.name.lower()))
    return local_branches


def _parse_branch_line(line: str) -> GitBranch | None:
    if not line.strip():
        return None

    parts = line.split("\t", maxsplit=4)
    if len(parts) != 5:
        return None

    short_name, head_marker, upstream, commit_sha, commit_subject = parts
    branch_name = short_name.strip()
    if not branch_name:
        return None

    return GitBranch(
        name=branch_name,
        is_current=head_marker.strip() == "*",
        upstream=upstream.strip() or None,
        commit_sha=commit_sha.strip() or None,
        commit_subject=commit_subject.strip() or None,
    )


def _read_branch_sync_status(
    repo_path: Path,
    branch_name: str,
    upstream: str,
) -> tuple[str | None, int, int]:
    try:
        completed = subprocess.run(
            [
                "git",
                "-C",
                str(repo_path),
                "rev-list",
                "--left-right",
                "--count",
                f"{upstream}...{branch_name}",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None, 0, 0

    counts = completed.stdout.strip().split()
    if len(counts) != 2:
        return None, 0, 0

    try:
        behind_count = int(counts[0])
        ahead_count = int(counts[1])
    except ValueError:
        return None, 0, 0

    if behind_count == 0 and ahead_count == 0:
        return "in_sync", behind_count, ahead_count

    if behind_count > 0 and ahead_count > 0:
        return "diverged", behind_count, ahead_count

    if behind_count > 0:
        return "behind", behind_count, ahead_count

    return "ahead", behind_count, ahead_count


def pull_repository(
    repository: GitRepository,
    on_progress: Callable[[GitRepository, str], None],
) -> PullResult:
    """Run ``git pull`` for the active branch of *repository*.

    Calls *on_progress* with a human-readable status string at each stage so
    callers can update the UI while the pull is in progress.  This function is
    designed to be called from a background thread.
    """
    if shutil.which("git") is None:
        message = "git not found on PATH"
        on_progress(repository, message)
        return PullResult(
            repository=repository,
            success=False,
            output="",
            error=message,
        )

    on_progress(repository, "Pulling…")

    try:
        completed = subprocess.run(
            ["git", "-C", str(repository.path), "pull", "--ff-only"],
            capture_output=True,
            text=True,
        )
    except OSError as exc:
        on_progress(repository, f"Error: {exc}")
        return PullResult(
            repository=repository,
            success=False,
            output="",
            error=str(exc),
        )

    stdout = completed.stdout.strip()
    stderr = completed.stderr.strip()

    if completed.returncode == 0:
        summary = stdout.splitlines()[0] if stdout else "Already up to date."
        on_progress(repository, f"Done: {summary}")
        return PullResult(
            repository=repository,
            success=True,
            output=stdout,
            error=stderr,
        )

    error_line = stderr.splitlines()[0] if stderr else f"Exit code {completed.returncode}"
    on_progress(repository, f"Failed: {error_line}")
    return PullResult(
        repository=repository,
        success=False,
        output=stdout,
        error=stderr,
    )


def checkout_branch(repository: GitRepository, branch_name: str) -> CheckoutResult:
    if shutil.which("git") is None:
        return CheckoutResult(
            repository=repository,
            branch_name=branch_name,
            success=False,
            output="",
            error="git not found on PATH",
        )

    try:
        completed = subprocess.run(
            ["git", "-C", str(repository.path), "checkout", branch_name],
            capture_output=True,
            text=True,
        )
    except OSError as exc:
        return CheckoutResult(
            repository=repository,
            branch_name=branch_name,
            success=False,
            output="",
            error=str(exc),
        )

    stdout = completed.stdout.strip()
    stderr = completed.stderr.strip()
    return CheckoutResult(
        repository=repository,
        branch_name=branch_name,
        success=completed.returncode == 0,
        output=stdout,
        error=stderr,
    )