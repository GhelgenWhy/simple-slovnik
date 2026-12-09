"""Conflict archive viewer + restore (plan Stage G).

The sync client never silently throws a version away: losing local rows
are archived in ``sync_conflicts`` (with a reason), and losing server rows
are archived too. This dialog shows those versions and lets the user put a
chosen one back into the dictionary. Its interface follows the language of
the page that opened it (Czech tab → Czech, English tab → English).
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QPlainTextEdit, QVBoxLayout,
)

from ..db import add_word, list_conflicts, update_word
from ..lang import get_language
from .i18n import status_label, tr

_REASONS = (
    "push_conflict",
    "push_lost_local",
    "push_conflict_pending_local",
    "pull_overwrite",
    "pull_kept_local",
)


class ConflictDialog(QDialog):
    """List the archived versions and restore one of them."""

    def __init__(self, parent, db_path: str, lang: str = "cs") -> None:
        super().__init__(parent)
        self.db_path = db_path
        self.lang = get_language(lang)
        self.ui = self.lang.code
        self.headword = self.lang.headword
        self.setWindowTitle(tr(self.ui, "conflict.title"))
        self.resize(760, 480)

        self.entries = list_conflicts(db_path, limit=200)

        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._on_select)
        for entry in self.entries:
            row = entry["row"]
            head = row.get(self.headword, row.get("cs", "?"))
            label = self._reason(entry["reason"])
            self.list.addItem(QListWidgetItem(
                f"[{entry['conflict_at']}] {head} — {label}"))

        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)

        self.note = QLabel(tr(self.ui, "conflict.note"))
        self.note.setWordWrap(True)
        self.note.setStyleSheet("color: gray;")

        # The reason row stores arbitrary JSON; the dialog needs the language
        # of the archive entry. Czech archives live in ``cs``; the English
        # page archives English rows under the same table (row-agnostic), so
        # the page's language decides how a restore is interpreted.
        self.btn_restore = QPushButton(tr(self.ui, "conflict.restore"))
        self.btn_restore.clicked.connect(self._on_restore)
        self.btn_restore.setEnabled(False)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)

        row = QHBoxLayout()
        row.addWidget(self.btn_restore)
        row.addStretch(1)

        layout = QVBoxLayout(self)
        layout.addWidget(self.list, 1)
        layout.addWidget(self.detail, 1)
        layout.addWidget(self.note)
        layout.addLayout(row)
        layout.addWidget(buttons)
        if self.entries:
            self.list.setCurrentRow(0)
        else:
            self.detail.setPlainText(tr(self.ui, "conflict.empty"))

    def _reason(self, reason: str) -> str:
        """Localised reason label (raw code when it is unknown)."""
        if reason in _REASONS:
            return tr(self.ui, f"conflict.reason.{reason}")
        return reason

    def _current(self) -> dict | None:
        index = self.list.currentRow()
        if index < 0 or index >= len(self.entries):
            return None
        return self.entries[index]

    def _on_select(self, _row: int) -> None:
        entry = self._current()
        self.btn_restore.setEnabled(entry is not None)
        if entry is None:
            return
        row = entry["row"]
        lines = [f"{tr(self.ui, 'conflict.reason')} {self._reason(entry['reason'])}",
                 f"{tr(self.ui, 'conflict.time')} {entry['conflict_at']}", ""]
        for key in (self.headword, "uk", "ru", "pos", "note",
                    "updated_at", "device_id", "deleted"):
            if key in row:
                lines.append(f"{key}: {row.get(key)}")
        # The status is always shown: an archived version from before the
        # field existed must say so, because restoring it keeps the current
        # status instead of resetting it.
        if row.get("status"):
            lines.append(f"status: {status_label(self.ui, row['status'])} "
                         f"({row['status']})")
        else:
            lines.append(tr(self.ui, "conflict.status_missing"))
        self.detail.setPlainText("\n".join(lines))

    def _on_restore(self) -> None:
        entry = self._current()
        if entry is None:
            return
        row = entry["row"]
        head = (row.get(self.headword) or row.get("cs") or "").strip()
        if not head:
            QMessageBox.warning(self, "—", tr(self.ui, "conflict.no_headword"))
            return
        answer = QMessageBox.question(
            self, tr(self.ui, "conflict.restore_title"),
            tr(self.ui, "conflict.restore_body", head=head),
        )
        if answer != QMessageBox.Yes:
            return
        from ..db import search_words
        existing = search_words(self.db_path, head, limit=10,
                                lang=self.lang.code)
        match = next((w for w in existing if w.cs.casefold() == head.casefold()),
                     None)
        fields = dict(
            uk=row.get("uk") or "",
            ru=row.get("ru") or "",
            pos=row.get("pos") or "",
            note=row.get("note") or "",
        )
        # Restore the status too — but only when the archived version has
        # one: an entry saved before the field existed must not reset a
        # status the word has now.
        if row.get("status"):
            fields["status"] = row["status"]
        try:
            if match is not None:
                update_word(self.db_path, match.id, lang=self.lang.code,
                            cs=head, **fields)
            else:
                add_word(self.db_path, head, lang=self.lang.code, **fields)
        except Exception as exc:                      # noqa: BLE001 — UI
            QMessageBox.critical(
                self, tr(self.ui, "conflict.error_title"),
                tr(self.ui, "conflict.restore_failed", error=exc))
            return
        QMessageBox.information(
            self, tr(self.ui, "conflict.done_title"),
            tr(self.ui, "conflict.restored", head=head))
        self.accept()


def conflict_count(db_path: str) -> int:
    """Cheap helper for button labels/tooltips."""
    return len(list_conflicts(db_path, limit=1000))
