"""A single language's vocabulary page: search + list + CRUD + CSV (+ sync).

Extracted from the old monolithic ``MainWindow`` so the Czech and English
dictionaries can live side by side as two tabs with identical behaviour.
Each :class:`VocabularyPage` is parameterized by a language (``cs`` /
``en``) and touches only that language's table (see ``slovnik.db``); its
interface is written in that same language (Czech tab → Czech, English tab
→ English, see :mod:`slovnik.ui.i18n`).

Knowledge status (🔴 / 🟡 / 🟢) is visible in three places on this page:
a colour marker before every word, a filter row under the search field
(which combines with the text search and the "load more" paging) and a
quick switch without opening the dialog — right-click → Status, or
Ctrl+1/2/3 for the selected word (see ``MainWindow``).
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QTimer, QThread, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QListWidget, QListWidgetItem, QPushButton, QMenu,
    QMessageBox, QFileDialog, QDialog,
)

from ..analyzers import analyzer, spellchecker
from ..db import (count_by_status, count_words, delete_word, get_word,
                  iter_words, list_words, search_words, update_word)
from ..import_export import export_csv, import_csv
from ..lang import get_language
from ..models import Word, normalize_status
from ..sync import SyncClient, SyncError
from .i18n import all_label, status_choices, status_label, status_marker, tr


class _SyncWorker(QThread):
    """Runs one pull/push/full-upload round off the UI thread; reports via
    a signal.

    The run body is wrapped in try/except/finally on purpose: an unexpected
    exception (bad SQLite state, an unparsable response) must still emit
    ``done`` so the buttons are re-enabled instead of leaving the page
    stuck in "syncing" forever.
    """
    done = Signal(bool, str)  # ok, user-facing message

    def __init__(self, client: SyncClient, mode: str, parent=None,
                 lang: str = "cs"):
        super().__init__(parent)
        self._client = client
        self._mode = mode
        self._lang = lang

    def run(self) -> None:
        try:
            ok, message = self._run()
        except Exception as exc:                    # noqa: BLE001
            ok, message = False, tr(self._lang, "sync.error", error=exc)
        self.done.emit(ok, message)

    def _run(self) -> tuple[bool, str]:
        client = self._client
        lang = self._lang
        # Pull = device wins (unpushed local edits beat the server),
        # Push = server wins (its conflict rows are applied locally).
        if self._mode == "pull":
            result = client.pull(keep_dirty_local=True)
            message = tr(lang, "sync.pull.ok", pulled=result.pulled,
                         applied=result.pulled_applied)
        elif self._mode == "full":
            result = client.full_upload()
            message = tr(lang, "sync.full.ok", pushed=result.pushed)
        else:
            result = client.push(accept_server_conflicts=True)
            message = tr(lang, "sync.push.ok", pushed=result.pushed)
            if result.conflicts:
                message += tr(lang, "sync.push.conflicts",
                              n=len(result.conflicts))
        if not result.ok:
            message = tr(lang, "sync.error", error=result.error)
        else:
            if result.pending_left:
                message += tr(lang, "sync.pending", n=result.pending_left)
            if result.needs_full_upload:
                message += tr(lang, "sync.needs_full")
            if result.truncation_warning:
                message += f" ⚠ {result.truncation_warning}"
        return result.ok, message


class VocabularyPage(QWidget):
    """Search + list + CRUD + CSV (+ optional sync) for one language."""

    #: Rows fetched per list page ("load more" loads the next one).
    LIST_PAGE = 500

    def __init__(
        self,
        parent: Optional[QWidget],
        db_path: str,
        lang: str = "cs",
        settings: Optional[object] = None,
        status: Optional[object] = None,
        with_sync: bool = False,
    ) -> None:
        super().__init__(parent)
        self.db_path = db_path
        self.lang = get_language(lang)  # Language config (cs/en)
        self.ui = self.lang.code       # interface language of this page
        self._settings = settings       # QSettings (sync config, topmost…)
        self._status = status           # QStatusBar shared with the shell
        self._sync_worker: Optional[_SyncWorker] = None
        self._loaded = 0                # rows currently shown in the list
        self._total = 0
        self._status_filter: Optional[str] = None   # None = all statuses

        # --- Search bar
        self.search = QLineEdit()
        self.search.setPlaceholderText(
            tr(self.ui, "search.placeholder", title=self.lang.title))
        self.search.textChanged.connect(self._on_search_changed)

        # --- Status filter row (combines with search + paging)
        self.btn_filter_all = QPushButton(all_label(self.ui))
        self.btn_filter_all.setCheckable(True)
        self.btn_filter_all.setChecked(True)
        self.btn_filter_all.setToolTip(tr(self.ui, "status.all.tip"))
        self.btn_filter_all.clicked.connect(lambda: self._on_filter(None))
        self.btn_filter: dict[str, QPushButton] = {}
        filter_row = QHBoxLayout()
        filter_row.setSpacing(6)
        filter_row.addWidget(self.btn_filter_all)
        for code, label in status_choices(self.ui):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setToolTip(tr(self.ui, "status.filter.tip", label=label))
            btn.clicked.connect(lambda _=False, c=code: self._on_filter(c))
            self.btn_filter[code] = btn
            filter_row.addWidget(btn)
        filter_row.addStretch(1)

        # --- List
        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self._on_edit)
        # Right-click → Status (quick switch without opening the dialog).
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(
            self._on_context_menu)

        # --- Buttons
        self.btn_add = QPushButton(tr(self.ui, "btn.add"))
        self.btn_edit = QPushButton(tr(self.ui, "btn.edit"))
        self.btn_del = QPushButton(tr(self.ui, "btn.delete"))
        self.btn_check = QPushButton(tr(self.ui, "btn.check"))
        self.btn_import = QPushButton(tr(self.ui, "btn.import"))
        self.btn_export = QPushButton(tr(self.ui, "btn.export"))
        self.btn_more = QPushButton(tr(self.ui, "btn.more"))
        self.btn_more.clicked.connect(lambda: self._refresh_list(append=True))

        self.btn_add.clicked.connect(self._on_add)
        self.btn_edit.clicked.connect(self._on_edit)
        self.btn_del.clicked.connect(self._on_delete)
        self.btn_check.clicked.connect(self._on_check_selected)
        self.btn_import.clicked.connect(self._on_import)
        self.btn_export.clicked.connect(self._on_export)

        # --- Sync (both language pages; state is per language + server)
        if with_sync:
            self.btn_pull = QPushButton(tr(self.ui, "btn.pull"))
            self.btn_push = QPushButton(tr(self.ui, "btn.push"))
            self.btn_full = QPushButton(tr(self.ui, "btn.full"))
            self.btn_sync_cfg = QPushButton(tr(self.ui, "btn.sync"))
            self.btn_conflicts = QPushButton(tr(self.ui, "btn.conflicts"))
            self.btn_pull.clicked.connect(self._on_pull)
            self.btn_push.clicked.connect(self._on_push)
            self.btn_full.clicked.connect(self._on_full_upload)
            self.btn_sync_cfg.clicked.connect(self._on_sync_settings)
            self.btn_conflicts.clicked.connect(self._on_conflicts)
            self.btn_pull.setToolTip(tr(self.ui, "tip.pull"))
            self.btn_push.setToolTip(tr(self.ui, "tip.push"))
            self.btn_full.setToolTip(tr(self.ui, "tip.full"))
            self.btn_sync_cfg.setToolTip(tr(self.ui, "tip.sync"))
            self.btn_conflicts.setToolTip(tr(self.ui, "tip.conflicts"))
        else:
            self.btn_pull = self.btn_push = self.btn_full = None
            self.btn_sync_cfg = self.btn_conflicts = None

        # --- Layout
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(self.search, 1)
        top.addWidget(self.btn_check, 0)
        layout.addLayout(top)
        layout.addLayout(filter_row)
        layout.addWidget(self.list_widget, 1)
        more_row = QHBoxLayout()
        more_row.addWidget(self.btn_more)
        more_row.addStretch(1)
        self.btn_more.setVisible(False)
        layout.addLayout(more_row)
        # Keep action groups on separate rows. Putting every button into one
        # horizontal layout made its minimum size the sum of ten button
        # labels, forcing the desktop window to stay wider than 1700 px.
        actions = QHBoxLayout()
        actions.addWidget(self.btn_add)
        actions.addWidget(self.btn_edit)
        actions.addWidget(self.btn_del)
        actions.addStretch(1)
        layout.addLayout(actions)

        if with_sync:
            sync = QHBoxLayout()
            sync.addWidget(self.btn_pull)
            sync.addWidget(self.btn_push)
            sync.addWidget(self.btn_full)
            sync.addWidget(self.btn_conflicts)
            sync.addWidget(self.btn_sync_cfg)
            sync.addStretch(1)
            layout.addLayout(sync)

        data = QHBoxLayout()
        data.addWidget(self.btn_import)
        data.addWidget(self.btn_export)
        data.addStretch(1)
        layout.addLayout(data)

        # --- Debounced search
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(150)
        self._search_timer.timeout.connect(self._refresh_list)

        self._refresh_list()

    # ----- search / focus -----
    def _on_focus_search(self) -> None:
        self.search.setFocus()
        self.search.selectAll()

    def _on_search_changed(self, _text: str) -> None:
        self._search_timer.start()

    # ----- helpers -----
    def _format_word(self, w: Word) -> str:
        parts = [f"{status_marker(w.status)} {self.lang.emoji} {w.cs}"]
        if w.pos:
            parts.append(f"[{w.pos}]")
        if w.uk:
            parts.append(f"🇺🇦 {w.uk}")
        if w.ru:
            parts.append(f"🇷🇺 {w.ru}")
        if w.note:
            parts.append(f"— {w.note}")
        return "    ".join(parts)

    def _on_filter(self, status: Optional[str]) -> None:
        """Switch the status filter (``None`` = all statuses)."""
        self._status_filter = normalize_status(status) if status else None
        self._sync_filter_buttons()
        self._refresh_list()

    def _sync_filter_buttons(self) -> None:
        self.btn_filter_all.setChecked(self._status_filter is None)
        for code, btn in self.btn_filter.items():
            btn.setChecked(code == self._status_filter)

    def _update_filter_labels(self, counts: dict[str, int]) -> None:
        """Counts on the filter buttons (always the unfiltered numbers, so
        the buttons stay a map of the whole dictionary)."""
        self.btn_filter_all.setText(
            f"{all_label(self.ui)} ({sum(counts.values())})")
        for code, btn in self.btn_filter.items():
            btn.setText(f"{status_label(self.ui, code)} "
                        f"({counts.get(code, 0)})")

    def _refresh_list(self, append: bool = False,
                      select_id: Optional[int] = None) -> None:
        if not append:
            self.list_widget.clear()
            self._loaded = 0
        q = self.search.text().strip()
        status = self._status_filter
        if q:
            words = search_words(self.db_path, q, limit=self.LIST_PAGE,
                                 offset=self._loaded, lang=self.lang.code,
                                 status=status)
        else:
            words = list_words(self.db_path, limit=self.LIST_PAGE,
                               offset=self._loaded, lang=self.lang.code,
                               status=status)
        for w in words:
            item = QListWidgetItem(self._format_word(w))
            item.setData(Qt.UserRole, w.id)
            self.list_widget.addItem(item)
            if select_id is not None and w.id == select_id:
                self.list_widget.setCurrentItem(item)
        self._loaded += len(words)
        self._total = count_words(self.db_path, q, lang=self.lang.code,
                                  status=status)
        self.btn_more.setVisible(self._loaded < self._total)
        self._update_filter_labels(count_by_status(self.db_path,
                                                   self.lang.code))
        self._sync_filter_buttons()
        if self._status is not None:
            message = tr(self.ui, "bar.found", n=self._total)
            if self._loaded < self._total:
                message += tr(self.ui, "bar.shown", n=self._loaded)
            if self._status_filter is not None:
                message += tr(self.ui, "bar.filter",
                              label=status_label(self.ui, self._status_filter))
            self._status.showMessage(message)

    def _selected_id(self) -> Optional[int]:
        item = self.list_widget.currentItem()
        return int(item.data(Qt.UserRole)) if item else None

    # ----- knowledge status (marker / filter / quick switch) -----
    def _set_status(self, word_id: int, status: str) -> None:
        """Store a new status for one word (a normal local edit → syncs)."""
        status = normalize_status(status)
        update_word(self.db_path, word_id, lang=self.lang.code, status=status)
        self._refresh_list(select_id=word_id)
        if self._status is not None:
            self._status.showMessage(tr(self.ui, "bar.status_saved",
                                        label=status_label(self.ui, status)))

    def _set_status_selected(self, status: str) -> bool:
        """Ctrl+1/2/3 entry point. Returns False when nothing is selected."""
        wid = self._selected_id()
        if wid is None:
            if self._status is not None:
                self._status.showMessage(
                    tr(self.ui, "bar.select_for_status"))
            return False
        self._set_status(wid, status)
        return True

    def _status_menu(self, word_id: int, current: str) -> QMenu:
        """Right-click menu for one word (built separately from ``exec`` so
        it can be inspected without opening a modal popup)."""
        menu = QMenu(self)
        status_menu = menu.addMenu(tr(self.ui, "menu.status.item"))
        for code, label in status_choices(self.ui):
            action = status_menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(code == current)
            action.triggered.connect(
                lambda _checked=False, c=code: self._set_status(word_id, c))
        return menu

    def _on_context_menu(self, pos) -> None:
        item = self.list_widget.itemAt(pos)
        if item is None:
            return
        self.list_widget.setCurrentItem(item)
        wid = int(item.data(Qt.UserRole))
        word = get_word(self.db_path, wid, lang=self.lang.code)
        current = normalize_status(word.status if word else "unknown")
        self._status_menu(wid, current).exec(
            self.list_widget.viewport().mapToGlobal(pos))

    # ----- handlers -----
    def _on_add(self) -> None:
        from .word_dialog import WordDialog
        dlg = WordDialog(self, self.db_path, word_id=None,
                         lang=self.lang.code)
        if dlg.exec():
            self._refresh_list()

    def _on_edit(self) -> None:
        wid = self._selected_id()
        if wid is None:
            QMessageBox.information(self, "—",
                                    tr(self.ui, "msg.select_word_edit"))
            return
        from .word_dialog import WordDialog
        dlg = WordDialog(self, self.db_path, word_id=wid,
                         lang=self.lang.code)
        if dlg.exec():
            self._refresh_list()

    def _on_delete(self) -> None:
        wid = self._selected_id()
        if wid is None:
            return
        ans = QMessageBox.question(self, tr(self.ui, "msg.delete.title"),
                                   tr(self.ui, "msg.delete.body"))
        if ans == QMessageBox.Yes:
            delete_word(self.db_path, wid, lang=self.lang.code)
            self._refresh_list()

    def _on_check_selected(self) -> None:
        wid = self._selected_id()
        if wid is None:
            QMessageBox.information(self, "—",
                                    tr(self.ui, "msg.select_word_check"))
            return
        w = get_word(self.db_path, wid, lang=self.lang.code)
        if not w:
            return
        checker = spellchecker(self.lang.code)
        issues = analyzer(self.lang.code)(w.cs, checker)
        incomplete = ("" if getattr(checker, "loaded", True)
                      else tr(self.ui, "msg.incomplete_dict"))
        if not issues:
            QMessageBox.information(
                self, tr(self.ui, "msg.ok.title"),
                tr(self.ui, "msg.ok.body", word=w.cs, incomplete=incomplete))
            return
        from .check_report import CheckReportDialog
        dlg = CheckReportDialog(self, issues,
                                getter=lambda: w.cs,
                                setter=None, recheck=None,
                                lang=self.lang.code)
        if incomplete:
            dlg.setWindowTitle(dlg.windowTitle()
                               + tr(self.ui, "msg.incomplete_title_suffix"))
        dlg.exec()

    def _on_export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, tr(self.ui, "msg.export.title"),
            tr(self.ui, "msg.export.default"), tr(self.ui, "msg.csv_filter")
        )
        if path:
            n = export_csv(self.db_path, path, lang=self.lang.code)
            if self._status is not None:
                self._status.showMessage(tr(self.ui, "bar.exported", n=n))

    def _on_import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, tr(self.ui, "msg.import.title"), "",
            tr(self.ui, "msg.csv_filter")
        )
        if path:
            n = import_csv(self.db_path, path, lang=self.lang.code)
            if self._status is not None:
                self._status.showMessage(tr(self.ui, "bar.imported", n=n))
            self._refresh_list()

    # ----- sync (manual pull/push buttons; both language pages) -----
    def _on_sync_settings(self) -> bool:
        from .sync_dialog import SyncSettingsDialog
        dlg = SyncSettingsDialog(self, self._settings, lang=self.lang.code)
        return dlg.exec() == QDialog.Accepted

    def _on_pull(self) -> None:
        self._start_sync("pull")

    def _on_push(self) -> None:
        self._start_sync("push")

    def _on_full_upload(self) -> None:
        """Explicit full upload with a pre-flight count (plan Stage C)."""
        from ..db import count_dirty
        live = count_words(self.db_path, lang=self.lang.code)
        tombstones = sum(
            1 for w in iter_words(self.db_path, include_deleted=True,
                                  lang=self.lang.code) if w.deleted)
        pending = count_dirty(self.db_path, self.lang.code)
        ans = QMessageBox.question(
            self, tr(self.ui, "full.title"),
            tr(self.ui, "full.body", live=live, tombstones=tombstones,
               pending=pending),
        )
        if ans == QMessageBox.Yes:
            self._start_sync("full")

    def _on_conflicts(self) -> None:
        from .conflict_dialog import ConflictDialog
        dlg = ConflictDialog(self, self.db_path, lang=self.lang.code)
        if dlg.exec() == QDialog.Accepted:
            self._refresh_list()

    def _start_sync(self, mode: str) -> None:
        from ..credentials import CredentialStoreError, load_sync_token
        url = self._settings.value("sync/server_url", "", type=str)
        try:
            token = load_sync_token(self._settings)
        except CredentialStoreError as exc:
            QMessageBox.warning(self, "—", str(exc))
            return
        if not url or not token:
            if not self._on_sync_settings():
                return
            url = self._settings.value("sync/server_url", "", type=str)
            try:
                token = load_sync_token(self._settings)
            except CredentialStoreError as exc:
                QMessageBox.warning(self, "—", str(exc))
                return
            if not url or not token:
                return
        if self._sync_worker is not None and self._sync_worker.isRunning():
            return
        try:
            client = SyncClient(self.db_path, url, token,
                                lang=self.lang.code)
        except SyncError as exc:
            QMessageBox.warning(self, "—", str(exc))
            return
        self.btn_pull.setEnabled(False)
        self.btn_push.setEnabled(False)
        self.btn_full.setEnabled(False)
        if self._status is not None:
            self._status.showMessage(tr(self.ui, "bar.syncing"))
        self._sync_worker = _SyncWorker(client, mode, self,
                                        lang=self.lang.code)
        self._sync_worker.done.connect(self._on_sync_done)
        self._sync_worker.start()

    def _on_sync_done(self, ok: bool, message: str) -> None:
        self.btn_pull.setEnabled(True)
        self.btn_push.setEnabled(True)
        self.btn_full.setEnabled(True)
        self._refresh_list()
        # Show the result AFTER the refresh (the refresh prints its own
        # "found: N" status line that would otherwise mask it).
        if self._status is not None:
            self._status.showMessage(message, 10000)
