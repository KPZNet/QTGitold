#!/usr/bin/env python3
"""Regression tests for default commit selection in the right split pane."""

from pathlib import Path
from unittest.mock import Mock

from PySide6.QtWidgets import QApplication

from app.services.repo_scanner import GitBranch, GitRepository
from app.widgets.split_pane import RightSplitPane


def _app() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _sample_repository() -> GitRepository:
    branch = GitBranch(
        name="main",
        is_current=True,
        upstream="origin/main",
        commit_sha="abc1234",
        commit_subject="Initial commit",
        sync_status="in_sync",
    )
    return GitRepository(
        name="demo-repo",
        path=Path("/tmp/demo-repo"),
        local_branches=[branch],
    )


def test_first_commit_selected_for_repo_view() -> None:
    _app()
    pane = RightSplitPane()
    repository = _sample_repository()

    pane._recent_commit_rows = lambda *args, **kwargs: [
        ("abc1234", "2026-03-20", "Alice", "First"),
        ("def5678", "2026-03-19", "Bob", "Second"),
    ]
    pane._commit_frequency_data = lambda *args, **kwargs: {"2026-03-20": 1}

    pane.show_selection(repository, None)

    assert pane._commits_panel._table.currentRow() == 0
    assert pane._commits_panel._table.item(0, 0).text() == "abc1234"
    assert pane._selected_commit_sha == "abc1234"



def test_first_commit_selected_for_branch_view() -> None:
    _app()
    pane = RightSplitPane()
    repository = _sample_repository()
    branch = repository.local_branches[0]

    pane._recent_commit_rows = lambda *args, **kwargs: [
        ("fedcba9", "2026-03-18", "Carol", "Branch head"),
        ("9876543", "2026-03-17", "Dave", "Older commit"),
    ]
    pane._commit_frequency_data = lambda *args, **kwargs: {"2026-03-18": 2}

    pane.show_selection(repository, branch)

    assert pane._commits_panel._table.currentRow() == 0
    assert pane._commits_panel._table.item(0, 0).text() == "fedcba9"
    assert pane._selected_commit_sha == "fedcba9"



def test_empty_commit_list_clears_selected_commit() -> None:
    _app()
    pane = RightSplitPane()
    repository = _sample_repository()

    pane._recent_commit_rows = lambda *args, **kwargs: []
    pane._commit_frequency_data = lambda *args, **kwargs: {}
    pane._selected_commit_sha = "stale-sha"

    pane.show_selection(repository, None)

    assert pane._commits_panel._table.currentRow() == -1
    assert pane._selected_commit_sha is None


def test_first_commit_scrolled_into_view_for_repo_view() -> None:
    _app()
    pane = RightSplitPane()
    repository = _sample_repository()

    pane._recent_commit_rows = lambda *args, **kwargs: [
        ("abc1234", "2026-03-20", "Alice", "First"),
        ("def5678", "2026-03-19", "Bob", "Second"),
    ]
    pane._commit_frequency_data = lambda *args, **kwargs: {"2026-03-20": 1}
    pane._commits_panel._table.scrollToItem = Mock()

    pane.show_selection(repository, None)

    first_item = pane._commits_panel._table.item(0, 0)
    pane._commits_panel._table.scrollToItem.assert_called_once_with(
        first_item,
        pane._commits_panel._table.ScrollHint.PositionAtTop,
    )


def test_first_file_selected_and_scrolled_for_commit_view() -> None:
    _app()
    pane = RightSplitPane()
    repository = _sample_repository()

    pane._recent_commit_rows = lambda *args, **kwargs: [
        ("abc1234", "2026-03-20", "Alice", "First"),
        ("def5678", "2026-03-19", "Bob", "Second"),
    ]
    pane._commit_frequency_data = lambda *args, **kwargs: {"2026-03-20": 1}
    pane._commit_file_rows = lambda *args, **kwargs: [
        ("M", "12", "3", "src/main.py"),
        ("A", "5", "0", "README.md"),
    ]
    pane._commit_files_panel._table.scrollToItem = Mock()

    pane.show_selection(repository, None)

    assert pane._commit_files_panel._table.currentRow() == 0
    first_item = pane._commit_files_panel._table.item(0, 0)
    assert first_item.text() == "M"
    pane._commit_files_panel._table.scrollToItem.assert_called_once_with(
        first_item,
        pane._commit_files_panel._table.ScrollHint.PositionAtTop,
    )


if __name__ == "__main__":
    test_first_commit_selected_for_repo_view()
    test_first_commit_selected_for_branch_view()
    test_empty_commit_list_clears_selected_commit()
    test_first_commit_scrolled_into_view_for_repo_view()
    test_first_file_selected_and_scrolled_for_commit_view()
    print("commit selection tests passed")
