from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, QSettings


class AppSettings:
    _LAST_DIRECTORY_KEY = "browser/lastDirectory"
    _RECENT_DIRECTORIES_KEY = "browser/recentDirectories"
    _WINDOW_GEOMETRY_KEY = "window/geometry"
    _MAIN_SPLITTER_SIZES_KEY = "window/mainSplitterSizes"
    _RIGHT_SPLITTER_SIZES_KEY = "window/rightSplitterSizes"
    _MAX_RECENT_DIRECTORIES = 5

    def __init__(self, settings: QSettings | None = None) -> None:
        self._settings = settings or QSettings()

    def load_last_directory(self, fallback_directory: Path) -> Path:
        stored_directory = self._settings.value(self._LAST_DIRECTORY_KEY, "", str)
        directory = self._coerce_directory(stored_directory)
        if directory is not None:
            return directory

        return fallback_directory.expanduser().resolve()

    def recent_directories(self) -> list[Path]:
        raw_value = self._settings.value(self._RECENT_DIRECTORIES_KEY, [])

        if isinstance(raw_value, str):
            candidate_paths = [raw_value]
        else:
            candidate_paths = list(raw_value)

        recent_directories: list[Path] = []
        for candidate in candidate_paths:
            directory = self._coerce_directory(candidate)
            if directory is None or directory in recent_directories:
                continue
            recent_directories.append(directory)

        return recent_directories[: self._MAX_RECENT_DIRECTORIES]

    def save_browsed_directory(self, directory: Path) -> list[Path]:
        normalized_directory = directory.expanduser().resolve()

        recent_directories = [
            item for item in self.recent_directories() if item != normalized_directory
        ]
        recent_directories.insert(0, normalized_directory)
        recent_directories = recent_directories[: self._MAX_RECENT_DIRECTORIES]

        self._settings.setValue(self._LAST_DIRECTORY_KEY, str(normalized_directory))
        self._settings.setValue(
            self._RECENT_DIRECTORIES_KEY,
            [str(item) for item in recent_directories],
        )
        self._settings.sync()

        return recent_directories

    def clear_recent_directories(self) -> None:
        self._settings.remove(self._LAST_DIRECTORY_KEY)
        self._settings.remove(self._RECENT_DIRECTORIES_KEY)
        self._settings.sync()

    def load_window_geometry(self) -> QByteArray | None:
        geometry = self._settings.value(
            self._WINDOW_GEOMETRY_KEY,
            QByteArray(),
            QByteArray,
        )
        if geometry.isEmpty():
            return None

        return geometry

    def save_window_geometry(self, geometry: QByteArray) -> None:
        self._settings.setValue(self._WINDOW_GEOMETRY_KEY, geometry)
        self._settings.sync()

    def load_main_splitter_sizes(self) -> list[int] | None:
        return self._load_sizes(self._MAIN_SPLITTER_SIZES_KEY)

    def save_main_splitter_sizes(self, sizes: list[int]) -> None:
        self._save_sizes(self._MAIN_SPLITTER_SIZES_KEY, sizes)

    def load_right_splitter_sizes(self) -> list[int] | None:
        return self._load_sizes(self._RIGHT_SPLITTER_SIZES_KEY)

    def save_right_splitter_sizes(self, sizes: list[int]) -> None:
        self._save_sizes(self._RIGHT_SPLITTER_SIZES_KEY, sizes)

    def _load_sizes(self, key: str) -> list[int] | None:
        raw_value = self._settings.value(key, [])
        if isinstance(raw_value, str):
            raw_sizes = [raw_value]
        else:
            raw_sizes = list(raw_value)

        sizes: list[int] = []
        for raw_size in raw_sizes:
            try:
                size = int(raw_size)
            except (TypeError, ValueError):
                continue

            if size > 0:
                sizes.append(size)

        return sizes or None

    def _save_sizes(self, key: str, sizes: list[int]) -> None:
        self._settings.setValue(key, [int(size) for size in sizes if int(size) > 0])
        self._settings.sync()

    def _coerce_directory(self, value: object) -> Path | None:
        if not value:
            return None

        directory = Path(str(value)).expanduser().resolve()
        if not directory.exists() or not directory.is_dir():
            return None

        return directory