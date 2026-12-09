"""Settings dialog for the sync server connection (URL + token).

The dialog is written in the language of the page that opened it (Czech
tab → Czech, English tab → English).
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout,
)

from .i18n import tr


class SyncSettingsDialog(QDialog):
    """Edit the sync server URL and bearer token, optionally test them.

    The server URL is stored in QSettings. The bearer token is stored in the
    operating system's credential manager and migrated from the old
    ``sync/token`` setting after a verified write.
    """

    def __init__(self, parent, settings, lang: str = "cs") -> None:
        super().__init__(parent)
        self.setWindowTitle(tr(lang, "sync.title"))
        self._settings = settings
        self._lang = lang

        self.ed_url = QLineEdit()
        self.ed_url.setPlaceholderText(
            "https://ghelgenserver-1.taile8591e.ts.net:8445")
        self.ed_token = QLineEdit()
        self.ed_token.setEchoMode(QLineEdit.Password)
        self.ed_token.setPlaceholderText(tr(lang, "sync.token_hint"))

        form = QFormLayout()
        form.addRow(tr(lang, "sync.url"), self.ed_url)
        form.addRow(tr(lang, "sync.token"), self.ed_token)

        self.lbl_status = QLabel(tr(lang, "sync.intro"))
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setStyleSheet("color: gray;")

        self.btn_test = QPushButton(tr(lang, "sync.test"))
        self.btn_test.clicked.connect(self._on_test)

        note = QLabel(tr(lang, "sync.note"))
        note.setWordWrap(True)
        note.setStyleSheet("color: gray;")

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        test_row = QHBoxLayout()
        test_row.addWidget(self.btn_test)
        test_row.addWidget(self.lbl_status, 1)
        layout.addLayout(test_row)
        layout.addWidget(note)
        layout.addWidget(buttons)

        self.ed_url.setText(
            settings.value("sync/server_url", "", type=str))
        from ..credentials import CredentialStoreError, load_sync_token
        try:
            self.ed_token.setText(load_sync_token(settings))
        except CredentialStoreError as exc:
            self.lbl_status.setText(f"❌ {exc}")
            self.lbl_status.setStyleSheet("color: #b00020;")

    # ----- connection test (plan Stage G: clear URL/token/Tailscale errors)
    def _on_test(self) -> None:
        url = self.ed_url.text().strip().rstrip("/")
        token = self.ed_token.text().strip()
        if not url or not token:
            self.lbl_status.setText(tr(self._lang, "sync.fill_first"))
            return
        self.btn_test.setEnabled(False)
        self.lbl_status.setText(tr(self._lang, "sync.testing"))
        try:
            from ..sync import SyncClient, SyncError
            # No local DB needed for a probe: the explicit device_id keeps
            # SyncClient from touching any file.
            client = SyncClient(":memory:", url, token, device_id="probe",
                                lang=self._lang)
            info = client.info(refresh=True)
        except SyncError as exc:
            self.lbl_status.setText(self._explain(str(exc), self._lang))
            return
        except Exception as exc:                      # noqa: BLE001 — UI
            self.lbl_status.setText(f"❌ {exc}")
            return
        finally:
            self.btn_test.setEnabled(True)
        if info.get("legacy"):
            self.lbl_status.setText(tr(self._lang, "sync.legacy"))
            return
        languages = info.get("languages") or {}
        if self._lang not in languages:
            self.lbl_status.setText(
                tr(self._lang, "sync.unsupported_lang", lang=self._lang))
            return
        count = (languages.get(self._lang) or {}).get("words", 0)
        self.lbl_status.setText(
            tr(self._lang, "sync.ok", protocol=info.get("protocol"),
               count=count, lang=self._lang))

    @staticmethod
    def _explain(message: str, lang: str = "cs") -> str:
        """Turn a transport error into an actionable hint (in ``lang``)."""
        low = message.lower()
        if "token" in low or "401" in low:
            return tr(lang, "sync.err.401")
        if "не вдалося приєднатися" in low or "nepodarilo sa" in low:
            return tr(lang, "sync.err.unreachable")
        if "503" in low:
            return tr(lang, "sync.err.503")
        if "не є json" in low or "nie json" in low or "неплат" in low:
            return tr(lang, "sync.err.not_json")
        return f"❌ {message}"

    def accept(self) -> None:
        from ..credentials import CredentialStoreError, save_sync_token
        try:
            save_sync_token(self._settings, self.ed_token.text())
        except CredentialStoreError as exc:
            self.lbl_status.setText(f"❌ {exc}")
            self.lbl_status.setStyleSheet("color: #b00020;")
            return
        self._settings.setValue("sync/server_url",
                                self.ed_url.text().strip().rstrip("/"))
        super().accept()
