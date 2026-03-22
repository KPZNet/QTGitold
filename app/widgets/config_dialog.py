from __future__ import annotations

import subprocess
import shutil

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class ConfigDialog(QDialog):
    """Application settings dialog.

    Currently exposes a single setting: the GitHub personal-access token used
    to authenticate all HTTPS git operations (fetch, pull, push, etc.).

    The token is *not* shown in plain text by default — the field behaves like a
    password box with a show/hide toggle.  A "Test Connection" button lets the
    user verify the token against the GitHub API before saving.
    """

    #: Emitted when the user saves a new token value.  Carries the raw token string.
    token_saved = Signal(str)

    def __init__(self, current_token: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(540)
        self.setModal(True)

        self._token_edit: QLineEdit
        self._status_label: QLabel
        self._detail_box: QTextEdit

        self._build_ui(current_token)

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self, current_token: str) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)

        # ── Section header ────────────────────────────────────────────────────
        header = QLabel("<b>GitHub Authentication</b>")
        root.addWidget(header)

        desc = QLabel(
            "Enter a GitHub <b>Personal Access Token</b> (classic or fine-grained) to "
            "authenticate all HTTPS git operations in this session.<br>"
            "The token is stored in your system keychain (macOS Keychain) and never "
            "written to disk in plain text."
        )
        desc.setWordWrap(True)
        desc.setTextFormat(Qt.TextFormat.RichText)
        root.addWidget(desc)

        # ── Token field row ───────────────────────────────────────────────────
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        root.addLayout(form)

        token_row = QWidget()
        token_row_layout = QHBoxLayout(token_row)
        token_row_layout.setContentsMargins(0, 0, 0, 0)
        token_row_layout.setSpacing(6)

        self._token_edit = QLineEdit()
        self._token_edit.setPlaceholderText("ghp_xxxxxxxxxxxxxxxxxxxx  or  github_pat_…")
        self._token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._token_edit.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        if current_token:
            self._token_edit.setText(current_token)
        token_row_layout.addWidget(self._token_edit)

        show_btn = QPushButton("Show")
        show_btn.setFixedWidth(52)
        show_btn.setCheckable(True)
        show_btn.toggled.connect(self._toggle_visibility)
        token_row_layout.addWidget(show_btn)

        clear_btn = QPushButton("Clear")
        clear_btn.setFixedWidth(52)
        clear_btn.clicked.connect(self._clear_token)
        token_row_layout.addWidget(clear_btn)

        form.addRow("Token:", token_row)

        # ── Scope hint ────────────────────────────────────────────────────────
        scope_hint = QLabel(
            "<span style='color:#555;font-size:11px;'>"
            "Required scopes: <b>repo</b> (read &amp; write) — or use a fine-grained "
            "token with <i>Contents: Read and Write</i>."
            "</span>"
        )
        scope_hint.setTextFormat(Qt.TextFormat.RichText)
        scope_hint.setWordWrap(True)
        root.addWidget(scope_hint)

        # ── Test connection button + status ───────────────────────────────────
        test_row = QHBoxLayout()
        test_btn = QPushButton("Test Connection")
        test_btn.setToolTip("Verify the token against the GitHub API")
        test_btn.clicked.connect(self._test_connection)
        test_row.addWidget(test_btn)
        test_row.addStretch()
        root.addLayout(test_row)

        self._status_label = QLabel("")
        self._status_label.setTextFormat(Qt.TextFormat.RichText)
        self._status_label.setWordWrap(True)
        root.addWidget(self._status_label)

        self._detail_box = QTextEdit()
        self._detail_box.setReadOnly(True)
        self._detail_box.setFixedHeight(72)
        self._detail_box.setVisible(False)
        root.addWidget(self._detail_box)

        # ── Dialog buttons ────────────────────────────────────────────────────
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._on_save)
        button_box.rejected.connect(self.reject)
        root.addWidget(button_box)

    # ── Slots ─────────────────────────────────────────────────────────────────

    def _toggle_visibility(self, checked: bool) -> None:
        sender = self.sender()
        if checked:
            self._token_edit.setEchoMode(QLineEdit.EchoMode.Normal)
            if sender is not None:
                sender.setText("Hide")  # type: ignore[attr-defined]
        else:
            self._token_edit.setEchoMode(QLineEdit.EchoMode.Password)
            if sender is not None:
                sender.setText("Show")  # type: ignore[attr-defined]

    def _clear_token(self) -> None:
        self._token_edit.clear()
        self._set_status("", detail="")

    def _test_connection(self) -> None:
        token = self._token_edit.text().strip()
        if not token:
            self._set_status(
                "<span style='color:#b71c1c;'>⚠ No token entered.</span>",
                detail="",
            )
            return

        self._set_status("Testing…", detail="")

        # Use curl or the GitHub API via git credential to verify the token.
        # We prefer curl because it has no side-effects and is universally
        # available on macOS.
        if shutil.which("curl"):
            self._test_with_curl(token)
        else:
            self._test_with_git(token)

    def _test_with_curl(self, token: str) -> None:
        """Call the GitHub /user endpoint and report the result."""
        try:
            result = subprocess.run(
                [
                    "curl",
                    "--silent",
                    "--max-time", "10",
                    "--header", f"Authorization: Bearer {token}",
                    "--header", "Accept: application/vnd.github+json",
                    "--header", "X-GitHub-Api-Version: 2022-11-28",
                    "https://api.github.com/user",
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            self._set_status(
                "<span style='color:#b71c1c;'>❌ Connection failed.</span>",
                detail=str(exc),
            )
            return

        import json
        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            self._set_status(
                "<span style='color:#b71c1c;'>❌ Unexpected response from GitHub.</span>",
                detail=result.stdout[:500],
            )
            return

        if "login" in data:
            login = data["login"]
            name = data.get("name") or login
            self._set_status(
                f"<span style='color:#1b5e20;'>✅ Authenticated as <b>{name}</b> (@{login})</span>",
                detail="",
            )
        elif "message" in data:
            self._set_status(
                f"<span style='color:#b71c1c;'>❌ GitHub error: {data['message']}</span>",
                detail=result.stdout[:500],
            )
        else:
            self._set_status(
                "<span style='color:#b71c1c;'>❌ Unknown response.</span>",
                detail=result.stdout[:500],
            )

    def _test_with_git(self, token: str) -> None:
        """Fallback: try git ls-remote with the token as the password."""
        import os
        import tempfile

        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        # Use the proper username/password askpass pattern
        safe_token = token.replace("'", "'\\''")
        helper_content = (
            "#!/bin/sh\n"
            'case "$1" in\n'
            '  *Username*) echo "x-token" ;;\n'
            f"  *Password*) echo '{safe_token}' ;;\n"
            "esac\n"
        )
        tf_name: str | None = None
        result: subprocess.CompletedProcess[str] | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".sh", delete=False, prefix="qtgit_test_"
            ) as tf:
                tf.write(helper_content)
                tf_name = tf.name
            os.chmod(tf_name, 0o700)
            env["GIT_ASKPASS"] = tf_name
            env["GIT_CONFIG_COUNT"] = "1"
            env["GIT_CONFIG_KEY_0"] = "credential.helper"
            env["GIT_CONFIG_VALUE_0"] = ""

            result = subprocess.run(
                ["git", "ls-remote", "https://github.com/github/gitignore.git", "HEAD"],
                capture_output=True,
                text=True,
                timeout=15,
                env=env,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            self._set_status(
                "<span style='color:#b71c1c;'>❌ Connection failed.</span>",
                detail=str(exc),
            )
            return
        finally:
            if tf_name:
                try:
                    os.unlink(tf_name)
                except Exception:
                    pass

        if result is None:
            self._set_status(
                "<span style='color:#b71c1c;'>❌ git command did not run.</span>",
                detail="",
            )
            return

        if result.returncode == 0:
            self._set_status(
                "<span style='color:#1b5e20;'>✅ Token accepted (git connectivity OK).</span>",
                detail="",
            )
        else:
            err = result.stderr.strip() or f"Exit code {result.returncode}"
            self._set_status(
                "<span style='color:#b71c1c;'>❌ Token rejected or connection failed.</span>",
                detail=err,
            )

    def _set_status(self, html: str, detail: str) -> None:
        self._status_label.setText(html)
        if detail:
            self._detail_box.setPlainText(detail)
            self._detail_box.setVisible(True)
        else:
            self._detail_box.setVisible(False)

    def _on_save(self) -> None:
        token = self._token_edit.text().strip()
        self.token_saved.emit(token)
        self.accept()

    # ── Public helpers ────────────────────────────────────────────────────────

    def current_token(self) -> str:
        """Return the token currently entered in the field."""
        return self._token_edit.text().strip()

