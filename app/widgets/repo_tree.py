from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QPoint, Signal, QModelIndex
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtWidgets import QMenu, QStyle, QTreeView, QVBoxLayout, QWidget

from app.services.repo_scanner import GitBranch, GitRepository


ITEM_KIND_ROLE = Qt.ItemDataRole.UserRole + 1
REPOSITORY_ROLE = Qt.ItemDataRole.UserRole + 2
BRANCH_ROLE = Qt.ItemDataRole.UserRole + 3
PULL_STATUS_ROLE = Qt.ItemDataRole.UserRole + 4


class RepoTreeWidget(QWidget):
    selection_changed = Signal(object, object)
    branch_double_clicked = Signal(object, object)
    select_all_branches_requested = Signal(object, object)
    branch_delete_requested = Signal(object, object, bool)  # (repository, branch, force)
    branch_sync_to_remote_requested = Signal(object, object)  # (repository, branch)
    remotes_requested = Signal(object)  # (repository)
    clean_branches_requested = Signal(object)  # (repository)

    def __init__(self) -> None:
        super().__init__()
        self._model = QStandardItemModel(self)
        self._model.setHorizontalHeaderLabels(["Git Repositories"])
        self._root_directory: Path | None = None
        self._dimmed_icon_cache: dict[tuple[int, float], QIcon] = {}

        self._tree = QTreeView(self)
        self._tree.setModel(self._model)
        self._tree.setHeaderHidden(False)
        self._tree.setRootIsDecorated(True)
        self._tree.setUniformRowHeights(True)
        self._tree.setAlternatingRowColors(False)
        self._tree.setMinimumWidth(260)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.selectionModel().currentChanged.connect(self._handle_current_changed)
        self._tree.doubleClicked.connect(self._handle_double_clicked)
        self._tree.customContextMenuRequested.connect(self._show_context_menu)

        self._repo_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon)
        self._active_branch_dirty_icon = self._create_left_arrow_icon("#1565c0")  # Blue left arrow
        self._active_branch_dirty_ahead_icon = self._create_right_up_arrows_icon("#1565c0")  # Blue right and up arrows
        self._active_branch_in_sync_icon = self._create_circle_icon("#2e7d32")  # Green circle
        self._active_branch_behind_icon = self._create_down_arrow_icon("#c62828")  # Red down arrow
        self._active_branch_ahead_icon = self._create_up_arrow_icon("#1565c0")  # Blue up arrow
        self._active_branch_diverged_icon = self._create_both_arrows_icon("#1565c0", "#c62828")  # Both arrows
        self._active_branch_unknown_icon = self._create_circle_icon("#616161")  # Gray circle
        self._local_branch_icon = self._create_circle_icon("#bdbdbd")  # Light gray circle

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._tree)

        self._show_empty_state("Browse for a directory to scan for Git repositories.")

    def set_root_directory(self, directory: Path) -> None:
        self._root_directory = directory

    def clear_selection(self) -> None:
        """Clear any tree selection so no repository/branch is active."""
        selection_model = self._tree.selectionModel()
        if selection_model is None:
            return

        selection_model.clearSelection()
        selection_model.setCurrentIndex(
            QModelIndex(),
            selection_model.SelectionFlag.NoUpdate,
        )
        self.selection_changed.emit(None, None)

    def begin_live_scan(self, directory: Path) -> None:
        """Clear the tree and show a placeholder while a background scan runs."""
        self._root_directory = directory
        self._model.removeRows(0, self._model.rowCount())
        item = QStandardItem("Scanning repositories\u2026")
        item.setEditable(False)
        item.setSelectable(False)
        item.setData("placeholder", ITEM_KIND_ROLE)
        self._model.appendRow(item)
        self.clear_selection()

    def add_repository(self, repository: GitRepository) -> None:
        """Append one repository in sorted order; called live during a background scan."""
        # Remove the initial 'Scanning…' placeholder on first real result.
        if self._model.rowCount() == 1:
            first = self._model.item(0)
            if first is not None and first.data(ITEM_KIND_ROLE) == "placeholder":
                self._model.removeRow(0)

        repo_item = QStandardItem(repository.name)
        repo_item.setEditable(False)
        repo_item.setToolTip(str(repository.path))
        repo_item.setIcon(self._repo_icon)
        repo_item.setData("repo", ITEM_KIND_ROLE)
        repo_item.setData(repository, REPOSITORY_ROLE)

        if not repository.local_branches:
            empty_item = QStandardItem("No local branches")
            empty_item.setEditable(False)
            empty_item.setSelectable(False)
            empty_item.setToolTip(str(repository.path))
            empty_item.setData("placeholder", ITEM_KIND_ROLE)
            repo_item.appendRow(empty_item)
        else:
            repo_branch_icon = self._repository_branch_icon(repository)
            for branch in repository.local_branches:
                repo_item.appendRow(self._build_branch_item(branch, repository, repo_branch_icon))

        # Insert at the correct alphabetical position.
        key = (repository.name.lower(), str(repository.path).lower())
        insert_row = self._model.rowCount()
        for row in range(self._model.rowCount()):
            existing = self._model.item(row)
            if existing is None:
                continue
            existing_repo: GitRepository | None = existing.data(REPOSITORY_ROLE)
            if existing_repo is None:
                continue
            if key < (existing_repo.name.lower(), str(existing_repo.path).lower()):
                insert_row = row
                break

        self._model.insertRow(insert_row, repo_item)
        self._tree.expand(self._model.indexFromItem(repo_item))
        self._tree.resizeColumnToContents(0)

    def set_pull_status(self, repository_path: Path, status: str) -> None:
        """Update the pull-status label for the matching repo row (thread-safe via Qt signal)."""
        for row in range(self._model.rowCount()):
            item = self._model.item(row)
            if item is None:
                continue
            repo: GitRepository | None = item.data(REPOSITORY_ROLE)
            if repo is not None and repo.path == repository_path:
                item.setData(status, PULL_STATUS_ROLE)
                self._refresh_repo_label(item)
                break

    def clear_pull_statuses(self) -> None:
        for row in range(self._model.rowCount()):
            item = self._model.item(row)
            if item is None:
                continue
            item.setData(None, PULL_STATUS_ROLE)
            self._refresh_repo_label(item)

    def _refresh_repo_label(self, item: QStandardItem) -> None:
        repo: GitRepository | None = item.data(REPOSITORY_ROLE)
        if repo is None:
            return
        status: str | None = item.data(PULL_STATUS_ROLE)
        label = repo.name if not status else f"{repo.name}  [{status}]"
        item.setText(label)
        self._tree.resizeColumnToContents(0)

    def set_repositories(self, repositories: list[GitRepository]) -> None:
        self._model.removeRows(0, self._model.rowCount())

        if not repositories:
            if self._root_directory is None:
                self._show_empty_state("Browse for a directory to scan for Git repositories.")
            else:
                self._show_empty_state(f"No Git repositories found in {self._root_directory}")
            return

        for repository in repositories:
            repo_item = QStandardItem(repository.name)
            repo_item.setEditable(False)
            repo_item.setToolTip(str(repository.path))
            repo_item.setIcon(self._repo_icon)
            repo_item.setData("repo", ITEM_KIND_ROLE)
            repo_item.setData(repository, REPOSITORY_ROLE)

            if not repository.local_branches:
                empty_item = QStandardItem("No local branches")
                empty_item.setEditable(False)
                empty_item.setSelectable(False)
                empty_item.setToolTip(str(repository.path))
                empty_item.setData("placeholder", ITEM_KIND_ROLE)
                repo_item.appendRow(empty_item)
            else:
                repo_branch_icon = self._repository_branch_icon(repository)
                for branch in repository.local_branches:
                    repo_item.appendRow(self._build_branch_item(branch, repository, repo_branch_icon))

            self._model.appendRow(repo_item)

        self._tree.expandAll()
        self._tree.resizeColumnToContents(0)
        self.clear_selection()

    def _show_empty_state(self, message: str) -> None:
        self._model.removeRows(0, self._model.rowCount())
        item = QStandardItem(message)
        item.setEditable(False)
        item.setSelectable(False)
        item.setData("placeholder", ITEM_KIND_ROLE)
        self._model.appendRow(item)

    def _build_branch_item(
        self,
        branch: GitBranch,
        repository: GitRepository,
        icon: QIcon,
    ) -> QStandardItem:
        branch_label = branch.name

        item = QStandardItem(branch_label)
        item.setEditable(False)
        item.setToolTip(f"{repository.path} :: {branch.name}")
        item.setData("branch", ITEM_KIND_ROLE)
        item.setData(repository, REPOSITORY_ROLE)
        item.setData(branch, BRANCH_ROLE)

        # Active branches use the sync status icon; non-active branches use light gray circle
        if branch.is_current:
            item.setIcon(icon)
        else:
            item.setIcon(self._local_branch_icon)

        if branch.is_current:
            font = QFont(item.font())
            font.setBold(True)
            item.setFont(font)
            item.setForeground(QBrush(QColor("#0b6e4f")))

        return item

    def _handle_current_changed(self, current, previous) -> None:
        del previous

        if not current.isValid():
            self.selection_changed.emit(None, None)
            return

        item = self._model.itemFromIndex(current)
        item_kind = item.data(ITEM_KIND_ROLE)
        if item_kind == "repo":
            self.selection_changed.emit(item.data(REPOSITORY_ROLE), None)
            return

        if item_kind == "branch":
            self.selection_changed.emit(
                item.data(REPOSITORY_ROLE),
                item.data(BRANCH_ROLE),
            )
            return

        self.selection_changed.emit(None, None)

    def _handle_double_clicked(self, index) -> None:
        if not index.isValid():
            return

        item = self._model.itemFromIndex(index)
        if item.data(ITEM_KIND_ROLE) != "branch":
            return

        self.branch_double_clicked.emit(
            item.data(REPOSITORY_ROLE),
            item.data(BRANCH_ROLE),
        )

    def _show_context_menu(self, position) -> None:
        index = self._tree.indexAt(position)
        if not index.isValid():
            return

        item = self._model.itemFromIndex(index)
        item_kind = item.data(ITEM_KIND_ROLE)

        # Handle context menu for repositories
        if item_kind == "repo":
            repository: GitRepository | None = item.data(REPOSITORY_ROLE)
            if repository is None:
                return

            menu = QMenu(self)
            action = menu.addAction("Remotes")
            action.triggered.connect(
                lambda checked=False, repo=repository: self.remotes_requested.emit(repo)
            )
            menu.addSeparator()
            clean_action = menu.addAction("Clean Branches")
            clean_action.triggered.connect(
                lambda checked=False, repo=repository: self.clean_branches_requested.emit(repo)
            )
            menu.exec(self._tree.viewport().mapToGlobal(position))
            return

        # Handle context menu for branches
        if item_kind != "branch":
            return

        repository: GitRepository | None = item.data(REPOSITORY_ROLE)
        branch: GitBranch | None = item.data(BRANCH_ROLE)
        if repository is None or branch is None:
            return

        menu = QMenu(self)
        
        action = menu.addAction("Select All Branches")
        action.triggered.connect(
            lambda checked=False, repo=repository, selected_branch=branch: self.select_all_branches_requested.emit(
                repo,
                selected_branch,
            )
        )
        
        menu.addSeparator()
        
        if branch.is_current:
            sync_action = menu.addAction("Sync to Remote")
            sync_action.triggered.connect(
                lambda checked=False, repo=repository, selected_branch=branch: self.branch_sync_to_remote_requested.emit(
                    repo,
                    selected_branch,
                )
            )
            menu.addSeparator()

        delete_action = menu.addAction("Delete Local Branch")
        delete_action.triggered.connect(
            lambda checked=False, repo=repository, selected_branch=branch: self.branch_delete_requested.emit(
                repo,
                selected_branch,
                False,
            )
        )
        
        menu.exec(self._tree.viewport().mapToGlobal(position))

    def _branch_icon(self, sync_status: str | None) -> QIcon:
        if sync_status == "in_sync":
            return self._active_branch_in_sync_icon

        if sync_status == "behind":
            return self._active_branch_behind_icon

        if sync_status == "ahead":
            return self._active_branch_ahead_icon

        if sync_status == "diverged":
            return self._active_branch_diverged_icon

        return self._active_branch_unknown_icon

    def _repository_branch_icon(self, repository: GitRepository) -> QIcon:
        active_branch = next(
            (branch for branch in repository.local_branches if branch.is_current),
            None,
        )
        if active_branch is None:
            return self._local_branch_icon

        if repository.has_uncommitted_changes and active_branch.sync_status == "ahead":
            return self._active_branch_dirty_ahead_icon

        if repository.has_uncommitted_changes:
            return self._active_branch_dirty_icon

        return self._branch_icon(active_branch.sync_status)

    def _cached_icon_with_opacity(self, icon: QIcon, opacity: float) -> QIcon:
        key = (icon.cacheKey(), opacity)
        cached = self._dimmed_icon_cache.get(key)
        if cached is not None:
            return cached

        cached = self._icon_with_opacity(icon, opacity)
        self._dimmed_icon_cache[key] = cached
        return cached

    def _icon_with_opacity(self, icon: QIcon, opacity: float) -> QIcon:
        base = icon.pixmap(14, 14)
        dimmed = QPixmap(base.size())
        dimmed.fill(Qt.GlobalColor.transparent)

        painter = QPainter(dimmed)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setOpacity(opacity)
        painter.drawPixmap(0, 0, base)
        painter.end()

        return QIcon(dimmed)

    def _create_circle_icon(self, color: str) -> QIcon:
        icon_size = 14
        circle_diameter = 10
        offset = (icon_size - circle_diameter) // 2

        pixmap = QPixmap(icon_size, icon_size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(Qt.PenStyle.NoPen))
        painter.setBrush(QBrush(QColor(color)))
        painter.drawEllipse(offset, offset, circle_diameter, circle_diameter)
        painter.end()

        return QIcon(pixmap)

    def _create_left_arrow_icon(self, color: str) -> QIcon:
        """Create a left-pointing line with square arrow tip icon."""
        icon_size = 14
        pixmap = QPixmap(icon_size, icon_size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor(color), 1.5))
        painter.setBrush(QBrush(QColor(color)))

        center_y = icon_size // 2
        line_start = 11
        line_end = 4
        square_size = 2

        # Horizontal line (shaft)
        painter.drawLine(line_start, center_y, line_end + square_size, center_y)

        # Square arrow tip pointing left
        painter.drawRect(line_end - square_size, center_y - square_size, square_size * 2, square_size * 2)
        painter.end()

        return QIcon(pixmap)

    def _create_right_up_arrows_icon(self, color: str) -> QIcon:
        """Create double up arrows icon with square tips (uncommitted changes + ahead).

        Displays two vertical lines side by side with square arrow tips pointing up.
        """
        icon_size = 14
        pixmap = QPixmap(icon_size, icon_size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor(color), 1.5))
        painter.setBrush(QBrush(QColor(color)))

        square_size = 1.5
        shaft_top = 2
        shaft_bottom = 10

        # Left vertical line at x=4
        left_x = 4
        painter.drawLine(left_x, shaft_bottom, left_x, shaft_top + int(square_size) + 1)
        # Square arrow tip pointing up
        painter.drawRect(int(left_x - square_size), shaft_top - 1, int(square_size * 2), int(square_size * 2))

        # Right vertical line at x=10
        right_x = 10
        painter.drawLine(right_x, shaft_bottom, right_x, shaft_top + int(square_size) + 1)
        # Square arrow tip pointing up
        painter.drawRect(int(right_x - square_size), shaft_top - 1, int(square_size * 2), int(square_size * 2))
        painter.end()

        return QIcon(pixmap)

    def _create_down_arrow_icon(self, color: str) -> QIcon:
        """Create a downward line with square arrow tip icon (red for behind)."""
        icon_size = 14
        pixmap = QPixmap(icon_size, icon_size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor(color), 1.5))
        painter.setBrush(QBrush(QColor(color)))

        center_x = icon_size // 2
        line_start = 2
        line_end = 11
        square_size = 2

        # Vertical line (shaft)
        painter.drawLine(center_x, line_start, center_x, line_end - square_size)

        # Square arrow tip pointing down
        painter.drawRect(center_x - square_size, line_end - square_size, square_size * 2, square_size * 2)
        painter.end()

        return QIcon(pixmap)

    def _create_up_arrow_icon(self, color: str) -> QIcon:
        """Create an upward line with square arrow tip icon (blue for ahead)."""
        icon_size = 14
        pixmap = QPixmap(icon_size, icon_size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor(color), 1.5))
        painter.setBrush(QBrush(QColor(color)))

        center_x = icon_size // 2
        line_start = 11
        line_end = 2
        square_size = 2

        # Vertical line (shaft)
        painter.drawLine(center_x, line_start, center_x, line_end + square_size)

        # Square arrow tip pointing up
        painter.drawRect(center_x - square_size, line_end - square_size, square_size * 2, square_size * 2)
        painter.end()

        return QIcon(pixmap)

    def _create_both_arrows_icon(self, up_color: str, down_color: str) -> QIcon:
        """Create a both-arrows icon (up and down for diverged).

        Displays vertical lines with square tips on the left (blue up) and right (red down)
        for clear visual distinction of diverged state.
        """
        icon_size = 14
        pixmap = QPixmap(icon_size, icon_size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        square_size = 1.5

        # Position left and right lines
        left_x = 3
        right_x = 11

        # Up line on left (blue)
        painter.setPen(QPen(QColor(up_color), 1.5))
        painter.setBrush(QBrush(QColor(up_color)))
        # Vertical line pointing up
        painter.drawLine(left_x, 10, left_x, 4)
        # Square arrow tip pointing up
        painter.drawRect(int(left_x - square_size), 2, int(square_size * 2), int(square_size * 2))

        # Down line on right (red)
        painter.setPen(QPen(QColor(down_color), 1.5))
        painter.setBrush(QBrush(QColor(down_color)))
        # Vertical line pointing down
        painter.drawLine(right_x, 4, right_x, 10)
        # Square arrow tip pointing down
        painter.drawRect(int(right_x - square_size), 10, int(square_size * 2), int(square_size * 2))
        painter.end()

        return QIcon(pixmap)

    def _create_split_circle_icon(self, left_color: str, right_color: str) -> QIcon:
        """Deprecated: use _create_both_arrows_icon instead."""
        return self._create_both_arrows_icon(left_color, right_color)

