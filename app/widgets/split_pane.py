from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.services.repo_scanner import GitBranch, GitRepository, RepoScanResult


COMMIT_LIST_EMPTY_TEXT = "Select a repository or branch to view commit history."


class InfoPanel(QFrame):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._title_label = QLabel(title, self)
        self._body_text = QPlainTextEdit(self)
        self._body_text.setReadOnly(True)
        self._body_text.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)

        layout = QVBoxLayout(self)
        layout.addWidget(self._title_label)
        layout.addWidget(self._body_text)

    def set_body(self, text: str) -> None:
        self._body_text.setPlainText(text)


class CommitListPanel(QFrame):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._title_label = QLabel(title, self)
        self._context_label = QLabel(self)
        self._table = QTableWidget(self)
        self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels(["SHA", "Date", "Author", "Subject"])
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.setStyleSheet(
            "QTableWidget::item:hover {"
            "background-color: transparent;"
            "color: palette(text);"
            "}"
        )
        self._table.cellClicked.connect(self._handle_cell_clicked)

        layout = QVBoxLayout(self)
        layout.addWidget(self._title_label)
        layout.addWidget(self._context_label)
        layout.addWidget(self._table)

        self.show_commits([], COMMIT_LIST_EMPTY_TEXT)

    def show_commits(
        self,
        commits: list[tuple[str, str, str, str]],
        context_text: str,
    ) -> None:
        self._context_label.setText(context_text)
        self._table.setRowCount(len(commits))

        for row, commit in enumerate(commits):
            for col, value in enumerate(commit):
                self._table.setItem(row, col, QTableWidgetItem(value))

        self._table.clearSelection()

    def _handle_cell_clicked(self, row: int, column: int) -> None:
        del column
        self._table.selectRow(row)


class RightSplitPane(QSplitter):
    def __init__(self) -> None:
        super().__init__(Qt.Orientation.Vertical)
        self._summary_panel = InfoPanel("Details")
        self._commits_panel = CommitListPanel("Recent Commits (Last 30)")
        self._latest_result: RepoScanResult | None = None

        self.addWidget(self._summary_panel)
        self.addWidget(self._commits_panel)
        self.setCollapsible(0, False)
        self.setCollapsible(1, False)
        self.setSizes([420, 260])

        self._summary_panel.set_body("Choose a directory from the toolbar to begin.")
        self._commits_panel.show_commits([], COMMIT_LIST_EMPTY_TEXT)

    def update_context(self, directory: Path, result: RepoScanResult) -> None:
        self._latest_result = result
        summary_text = (
            f"Root directory: {directory}\n"
            f"Repositories found: {len(result.repositories)}\n"
            f"Directories scanned: {result.scanned_directories}"
        )
        details_text = ""

        if result.error_message:
            details_text = result.error_message
            self._show_top_only(f"{summary_text}\n\n{details_text}")
            self._commits_panel.show_commits([], "Commit history unavailable due to scan error.")
            return

        if not result.repositories:
            details_text = (
                "No Git repositories were found. Use Browse to pick a different directory."
            )
            self._show_top_only(f"{summary_text}\n\n{details_text}")
            self._commits_panel.show_commits([], "No repositories found.")
            return

        details_text = self._repo_overview_text(result)
        self._show_top_only(f"{summary_text}\n\n{details_text}")
        self._commits_panel.show_commits([], COMMIT_LIST_EMPTY_TEXT)

    def show_selection(
        self,
        repository: GitRepository | None,
        branch: GitBranch | None,
    ) -> None:
        if repository is None:
            if self._latest_result is not None:
                self._show_repo_overview(self._latest_result)
            self._commits_panel.show_commits([], COMMIT_LIST_EMPTY_TEXT)
            return

        if branch is None:
            self._show_top_only(self._build_repository_details(repository))
            commits = self._recent_commit_rows(repository.path, "HEAD", 30)
            self._commits_panel.show_commits(commits, f"{repository.name} - HEAD")
            return

        self._show_top_only(self._build_branch_details(repository, branch))
        commits = self._recent_commit_rows(repository.path, branch.name, 30)
        self._commits_panel.show_commits(commits, f"{repository.name} - {branch.name}")

    def _repo_overview_text(self, result: RepoScanResult) -> str:
        repo_lines = []
        for repository in result.repositories[:12]:
            active_branch = next(
                (branch.name for branch in repository.local_branches if branch.is_current),
                "no active branch",
            )
            repo_lines.append(
                f"{repository.path} [local: {len(repository.local_branches)}, active: {active_branch}]"
            )

        if len(result.repositories) > 12:
            repo_lines.append("...")

        return "Repositories:\n" + "\n".join(repo_lines)

    def _show_repo_overview(self, result: RepoScanResult) -> None:
        overview = self._repo_overview_text(result)
        self._show_top_only(overview)

    def _show_top_only(self, text: str) -> None:
        self._summary_panel.set_body(text)

    def _sync_label(self, branch: GitBranch) -> str:
        if not branch.is_current:
            return "N/A (only tracked for active branch)"

        if branch.sync_status == "in_sync":
            return "In sync with upstream"

        if branch.sync_status == "ahead":
            return "Ahead of upstream"

        if branch.sync_status == "behind":
            return "Behind upstream"

        if branch.upstream:
            return "Unknown"

        return "No upstream"

    def _build_repository_details(self, repository: GitRepository) -> str:
        active_branch = next(
            (branch for branch in repository.local_branches if branch.is_current),
            None,
        )
        tracked_branch_count = sum(
            1 for branch in repository.local_branches if branch.upstream is not None
        )

        worktree_summary = self._worktree_summary(repository.path)
        remotes = self._remote_summary(repository.path)
        last_commit = self._latest_commit_summary(repository.path, "HEAD")
        stash_count = self._stash_count(repository.path)

        detail_lines = [
            "Repository Overview",
            f"Name: {repository.name}",
            f"Path: {repository.path}",
            f"Total local branches: {len(repository.local_branches)}",
            f"Branches tracking upstream: {tracked_branch_count}",
            f"Active branch: {active_branch.name if active_branch else 'Unknown'}",
            f"Stashes: {stash_count}",
            "",
            "Working Tree",
            f"Branch headline: {worktree_summary['headline']}",
            f"Clean: {'Yes' if worktree_summary['clean'] else 'No'}",
            f"Staged files: {worktree_summary['staged']}",
            f"Unstaged files: {worktree_summary['unstaged']}",
            f"Untracked files: {worktree_summary['untracked']}",
            f"Conflicts: {worktree_summary['conflicts']}",
            "",
            "Remotes",
        ]

        if remotes:
            detail_lines.extend(remotes)
        else:
            detail_lines.append("No remotes configured.")

        detail_lines.extend(
            [
                "",
                "Latest Commit (HEAD)",
                f"SHA: {last_commit['sha']}",
                f"Author: {last_commit['author']}",
                f"Date: {last_commit['date']}",
                f"Subject: {last_commit['subject']}",
                "",
                "Tip: click any branch on the left for branch-specific diagnostics.",
            ]
        )
        return "\n".join(detail_lines)

    def _build_branch_details(self, repository: GitRepository, branch: GitBranch) -> str:
        ahead_count = branch.ahead_count
        behind_count = branch.behind_count

        if not branch.is_current and branch.upstream:
            computed_ahead, computed_behind = self._ahead_behind_counts(
                repository.path,
                branch.name,
                branch.upstream,
            )
            if computed_ahead is not None and computed_behind is not None:
                ahead_count = computed_ahead
                behind_count = computed_behind

        branch_commit = self._latest_commit_summary(repository.path, branch.name)
        recent_commits = self._recent_commits(repository.path, branch.name, 5)
        worktree_summary = self._worktree_summary(repository.path)

        detail_lines = [
            "Branch Overview",
            f"Repository: {repository.name}",
            f"Path: {repository.path}",
            f"Branch: {branch.name}",
            f"Active branch: {'Yes' if branch.is_current else 'No'}",
            f"Upstream: {branch.upstream or 'None'}",
            f"Sync: {self._sync_label(branch) if branch.is_current else 'Computed from upstream'}",
            f"Ahead of upstream: {ahead_count}",
            f"Behind upstream: {behind_count}",
            "",
            "Branch Tip Commit",
            f"SHA: {branch_commit['sha']}",
            f"Author: {branch_commit['author']}",
            f"Date: {branch_commit['date']}",
            f"Subject: {branch_commit['subject']}",
            "",
            "Workspace State",
            f"Current checkout headline: {worktree_summary['headline']}",
            f"Working tree clean: {'Yes' if worktree_summary['clean'] else 'No'}",
            "",
            "Recent Commits",
        ]

        if recent_commits:
            detail_lines.extend(recent_commits)
        else:
            detail_lines.append("No commit history available for this branch.")

        return "\n".join(detail_lines)

    def _worktree_summary(self, repository_path: Path) -> dict[str, object]:
        result = {
            "headline": "Unavailable",
            "clean": False,
            "staged": 0,
            "unstaged": 0,
            "untracked": 0,
            "conflicts": 0,
        }

        output = self._run_git_command(
            repository_path,
            "status",
            "--porcelain=v1",
            "--branch",
        )
        if output is None:
            return result

        lines = output.splitlines()
        if not lines:
            return result

        if lines[0].startswith("## "):
            result["headline"] = lines[0][3:]
        else:
            result["headline"] = lines[0]

        status_lines = lines[1:]
        result["clean"] = len(status_lines) == 0

        for entry in status_lines:
            if len(entry) < 2:
                continue

            code = entry[:2]
            staged_delta, unstaged_delta, untracked_delta, conflicts_delta = (
                self._status_deltas(code)
            )
            result["staged"] = int(result["staged"]) + staged_delta
            result["unstaged"] = int(result["unstaged"]) + unstaged_delta
            result["untracked"] = int(result["untracked"]) + untracked_delta
            result["conflicts"] = int(result["conflicts"]) + conflicts_delta

        return result

    def _status_deltas(self, code: str) -> tuple[int, int, int, int]:
        if code == "??":
            return 0, 0, 1, 0

        conflicts_delta = 0
        if code in {"UU", "AA", "DD"} or code[0] == "U" or code[1] == "U":
            conflicts_delta = 1

        staged_delta = 1 if code[0] != " " else 0
        unstaged_delta = 1 if code[1] != " " else 0
        return staged_delta, unstaged_delta, 0, conflicts_delta

    def _remote_summary(self, repository_path: Path) -> list[str]:
        output = self._run_git_command(repository_path, "remote", "-v")
        if output is None:
            return []

        remote_map: dict[str, dict[str, str]] = {}
        for line in output.splitlines():
            parts = line.split(maxsplit=2)
            if len(parts) != 3:
                continue

            name, url, kind = parts
            kind = kind.strip()
            if name not in remote_map:
                remote_map[name] = {}

            if kind == "(fetch)":
                remote_map[name]["fetch"] = url
            elif kind == "(push)":
                remote_map[name]["push"] = url

        lines = []
        for remote_name in sorted(remote_map):
            fetch_url = remote_map[remote_name].get("fetch", "Unknown")
            push_url = remote_map[remote_name].get("push", "Unknown")
            lines.append(f"{remote_name}: fetch={fetch_url} | push={push_url}")

        return lines

    def _latest_commit_summary(self, repository_path: Path, revspec: str) -> dict[str, str]:
        output = self._run_git_command(
            repository_path,
            "log",
            "-1",
            "--date=iso",
            "--pretty=format:%h%n%an%n%ad%n%s",
            revspec,
        )
        if output is None:
            return {
                "sha": "Unknown",
                "author": "Unknown",
                "date": "Unknown",
                "subject": "Unknown",
            }

        parts = output.splitlines()
        while len(parts) < 4:
            parts.append("Unknown")

        return {
            "sha": parts[0] or "Unknown",
            "author": parts[1] or "Unknown",
            "date": parts[2] or "Unknown",
            "subject": parts[3] or "Unknown",
        }

    def _stash_count(self, repository_path: Path) -> int:
        output = self._run_git_command(repository_path, "stash", "list")
        if output is None or not output.strip():
            return 0

        return len(output.splitlines())

    def _ahead_behind_counts(
        self,
        repository_path: Path,
        branch_name: str,
        upstream: str,
    ) -> tuple[int | None, int | None]:
        output = self._run_git_command(
            repository_path,
            "rev-list",
            "--left-right",
            "--count",
            f"{upstream}...{branch_name}",
        )
        if output is None:
            return None, None

        counts = output.split()
        if len(counts) != 2:
            return None, None

        try:
            behind = int(counts[0])
            ahead = int(counts[1])
        except ValueError:
            return None, None

        return ahead, behind

    def _recent_commits(
        self,
        repository_path: Path,
        branch_name: str,
        limit: int,
    ) -> list[str]:
        output = self._run_git_command(
            repository_path,
            "log",
            "-n",
            str(limit),
            "--date=short",
            "--pretty=format:%h  %ad  %s",
            branch_name,
        )
        if output is None:
            return []

        lines = [line for line in output.splitlines() if line.strip()]
        return lines

    def _recent_commit_rows(
        self,
        repository_path: Path,
        revspec: str,
        limit: int,
    ) -> list[tuple[str, str, str, str]]:
        output = self._run_git_command(
            repository_path,
            "log",
            "-n",
            str(limit),
            "--date=short",
            "--pretty=format:%h%x1f%ad%x1f%an%x1f%s",
            revspec,
        )
        if output is None:
            return []

        rows: list[tuple[str, str, str, str]] = []
        for line in output.splitlines():
            if not line.strip():
                continue

            parts = line.split("\x1f", maxsplit=3)
            if len(parts) != 4:
                continue

            sha, date, author, subject = [part.strip() for part in parts]
            rows.append((sha or "-", date or "-", author or "-", subject or "-"))

        return rows

    def _run_git_command(self, repository_path: Path, *args: str) -> str | None:
        if shutil.which("git") is None:
            return None

        try:
            completed = subprocess.run(
                ["git", "-C", str(repository_path), *args],
                capture_output=True,
                text=True,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            return None

        return completed.stdout.strip()