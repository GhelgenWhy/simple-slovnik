"""Add/Edit vocabulary entry dialog (language-aware interface)."""
from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..analyzers import analyzer, hard_kinds, spellchecker
from ..db import add_word, get_word, update_word
from ..lang import get_language
from ..models import DEFAULT_STATUS, normalize_status
from .i18n import status_choices, tr

POS_OPTIONS = ["", "noun", "verb", "adj", "adv", "pron", "prep",
               "conj", "interj", "phrase", "num"]


class WordDialog(QDialog):
    def __init__(self, parent: Optional[QWidget], db_path: str,
                 word_id: Optional[int] = None, lang: str = "cs"):
        super().__init__(parent)
        self.db_path = db_path
        self.word_id = word_id
        self.lang = get_language(lang)
        self.language = self.lang.code
        self.ui = self.language          # interface language of this page
        self._checker: Optional[object] = None
        self.setWindowTitle(
            tr(self.ui, "dlg.edit_title" if word_id else "dlg.add_title")
        )
        self.resize(440, 340)

        # --- Form fields (headword field is `self.cs` for every language)
        self.cs = QLineEdit()
        self.uk = QLineEdit()
        self.ru = QLineEdit()
        self.pos = QComboBox()
        self.pos.addItems(POS_OPTIONS)
        self.pos.setEditable(True)
        self.note = QLineEdit()
        # Knowledge status: the item data is the stable code, the text is
        # only what the user reads.
        self.status = QComboBox()
        for code, label in status_choices(self.ui):
            self.status.addItem(label, code)
        self.status.setCurrentIndex(
            max(0, self.status.findData(DEFAULT_STATUS)))

        form = QFormLayout()
        form.addRow(f"{self.lang.emoji} {self.lang.headword_display} *:",
                    self.cs)
        form.addRow(tr(self.ui, "dlg.uk"), self.uk)
        form.addRow(tr(self.ui, "dlg.ru"), self.ru)
        form.addRow(tr(self.ui, "dlg.pos"), self.pos)
        form.addRow(tr(self.ui, "dlg.note"), self.note)
        form.addRow(tr(self.ui, "dlg.status"), self.status)

        # --- Check button (runs this language's analyzer)
        self.check_btn = QPushButton(
            tr(self.ui, "dlg.check",
               title=tr(self.ui, f"lang.acc.{self.language}")))
        self.check_btn.clicked.connect(self._on_check_cs)
        check_row = QHBoxLayout()
        check_row.addWidget(self.check_btn)
        check_row.addStretch(1)

        # --- OK/Cancel
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        self.buttons.accepted.connect(self._on_save)
        self.buttons.rejected.connect(self.reject)

        # --- Layout
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(check_row)
        layout.addWidget(self.buttons)

        # --- Prefill if editing
        if word_id is not None:
            w = get_word(db_path, word_id, lang=self.language)
            if w:
                self.cs.setText(w.cs)
                self.uk.setText(w.uk)
                self.ru.setText(w.ru)
                if w.pos:
                    idx = self.pos.findText(w.pos)
                    if idx >= 0:
                        self.pos.setCurrentIndex(idx)
                    else:
                        self.pos.setEditText(w.pos)
                self.note.setText(w.note)
                idx = self.status.findData(normalize_status(w.status))
                if idx >= 0:
                    self.status.setCurrentIndex(idx)

    # ----- check -----
    def _get_checker(self):
        if self._checker is None:
            self._checker = spellchecker(self.language)
        return self._checker

    def _analyze(self, text: str):
        return analyzer(self.language)(text, self._get_checker())

    def _on_check_cs(self) -> None:
        word = self.cs.text().strip()
        if not word:
            return
        issues = self._analyze(word)
        if not issues:
            QMessageBox.information(
                self, tr(self.ui, "msg.ok.title"),
                tr(self.ui, "dlg.ok_body", word=word))
            return
        from .check_report import CheckReportDialog
        dlg = CheckReportDialog(
            self, issues,
            getter=lambda: self.cs.text().strip(),
            setter=self.cs.setText,
            recheck=self._analyze,
            lang=self.language,
        )
        dlg.exec()

    # ----- save -----
    def _on_save(self) -> None:
        cs = self.cs.text().strip()
        if not cs:
            QMessageBox.warning(
                self, "—",
                tr(self.ui, "dlg.required",
                   title=tr(self.ui, f"lang.nom.{self.language}")))
            return
        hard = [i for i in self._analyze(cs) if i.kind in hard_kinds(self.language)]
        if hard:
            lines = "\n".join(f"• {i.message}" for i in hard)
            ans = QMessageBox.question(
                self, tr(self.ui, "dlg.warnings_title"),
                tr(self.ui, "dlg.warnings_body", lines=lines),
            )
            if ans != QMessageBox.Yes:
                return
        uk = self.uk.text().strip()
        ru = self.ru.text().strip()
        pos = self.pos.currentText().strip()
        note = self.note.text().strip()
        status = self.status.currentData() or DEFAULT_STATUS
        try:
            if self.word_id is not None:
                update_word(self.db_path, self.word_id, lang=self.language,
                            cs=cs, uk=uk, ru=ru, pos=pos, note=note,
                            status=status)
            else:
                self.word_id = add_word(
                    self.db_path, cs=cs, uk=uk, ru=ru, pos=pos, note=note,
                    status=status, lang=self.language,
                )
        except Exception as e:
            QMessageBox.critical(self, tr(self.ui, "dlg.save_error_title"),
                                 tr(self.ui, "dlg.save_error", error=e))
            return
        self.accept()
