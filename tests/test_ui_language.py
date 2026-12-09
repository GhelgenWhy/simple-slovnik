"""The interface follows the tab's language: Czech tab → Czech, English tab → English.

Locks the behaviour of :mod:`slovnik.ui.i18n`: buttons, placeholders,
filter chips, dialogs, the window chrome and the analyzer findings must all
be written in the language of the dictionary the tab shows.
"""
from __future__ import annotations

import pytest

from slovnik.db import add_word, init_db, save_conflict
from slovnik.ui.check_report import CheckReportDialog
from slovnik.ui.conflict_dialog import ConflictDialog
from slovnik.ui.i18n import all_label, status_label, tr
from slovnik.ui.main_window import MainWindow
from slovnik.ui.sync_dialog import SyncSettingsDialog
from slovnik.ui.vocabulary_page import VocabularyPage
from slovnik.ui.word_dialog import WordDialog


@pytest.fixture
def db_path(tmp_path):
    path = str(tmp_path / "lang.db")
    init_db(path)
    add_word(path, "kočka", uk="кіт", status="known")
    add_word(path, "apple", uk="яблуко", lang="en", status="learning")
    return path


def _show(qtbot, win):
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    return win


# ---------------------------------------------------------------------------
# Page chrome
# ---------------------------------------------------------------------------

def test_czech_tab_is_written_in_czech(qtbot, db_path):
    win = _show(qtbot, MainWindow(db_path))
    page = win.page_cs

    assert page.btn_add.text().startswith("➕ Přidat")
    assert page.btn_edit.text().startswith("✏️ Upravit")
    assert page.btn_delete.text() if hasattr(page, "btn_delete") else \
        page.btn_del.text().startswith("🗑️ Smazat")
    assert page.btn_check.text() == "✅ Zkontrolovat"
    assert page.btn_more.text().startswith("⬇ Načíst další")
    assert page.btn_full.text().startswith("⬆⬆ Nahrát vše")
    assert page.btn_conflicts.text().startswith("📚 Konflikty")
    assert "Hledat" in page.search.placeholderText()
    assert page.btn_filter_all.text() == f"{all_label('cs')} (1)"
    assert page.btn_filter["known"].text() == f"{status_label('cs', 'known')} (1)"


def test_english_tab_is_written_in_english(qtbot, db_path):
    win = _show(qtbot, MainWindow(db_path))
    page = win.page_en

    assert page.btn_add.text().startswith("➕ Add")
    assert page.btn_edit.text().startswith("✏️ Edit")
    assert page.btn_del.text().startswith("🗑️ Delete")
    assert page.btn_check.text() == "✅ Check"
    assert page.btn_more.text().startswith("⬇ Show more")
    assert page.btn_full.text().startswith("⬆⬆ Upload all")
    assert page.btn_conflicts.text().startswith("📚 Conflicts")
    assert "Search" in page.search.placeholderText()
    assert page.btn_filter_all.text() == f"{all_label('en')} (1)"
    assert page.btn_filter["learning"].text() == \
        f"{status_label('en', 'learning')} (1)"


def test_no_page_uses_the_other_language(qtbot, db_path):
    """Sanity: a Czech label never shows up on the English page and back."""
    win = _show(qtbot, MainWindow(db_path))
    czech = " ".join([win.page_cs.btn_add.text(), win.page_cs.btn_check.text(),
                      win.page_cs.search.placeholderText()])
    english = " ".join([win.page_en.btn_add.text(),
                        win.page_en.btn_check.text(),
                        win.page_en.search.placeholderText()])
    assert "Přidat" in czech and "Add" not in czech
    assert "Add" in english and "Přidat" not in english


def test_status_markers_are_localized(qtbot, db_path):
    win = _show(qtbot, MainWindow(db_path))
    assert win.page_cs.btn_filter["known"].text().startswith("🟢 Umím")
    assert win.page_en.btn_filter["known"].text().startswith("🟢 Know it")
    assert win.page_cs.btn_filter["unknown"].text().startswith("🔴 Nevím")
    assert win.page_en.btn_filter["unknown"].text().startswith("🔴 Don't know")


# ---------------------------------------------------------------------------
# Window chrome follows the active tab
# ---------------------------------------------------------------------------

def test_switching_tabs_relabels_the_window(qtbot, db_path):
    win = _show(qtbot, MainWindow(db_path))
    assert win.ui == "cs"
    assert win.windowTitle() == tr("cs", "window.title")
    assert win.m_view.title() == tr("cs", "menu.view")
    assert win.m_status.title() == tr("cs", "menu.status")
    assert win.act_topmost.text() == tr("cs", "menu.topmost")

    win.tabs.setCurrentWidget(win.page_en)
    assert win.ui == "en"
    assert win.windowTitle() == tr("en", "window.title")
    assert "English" in win.windowTitle()
    assert win.m_view.title() == "&View"
    assert win.m_status.title() == "&Status"
    assert win.act_topmost.text() == "📌 Always on top"
    # Ctrl+1/2/3 menu entries follow too.
    assert [a.text() for a in win.m_status.actions()] == \
        [status_label("en", c) for c in ("unknown", "learning", "known")]

    win.tabs.setCurrentWidget(win.page_cs)
    assert win.ui == "cs"
    assert win.m_view.title() == "&Zobrazení"


def test_status_bar_message_follows_the_tab(qtbot, db_path, tmp_path):
    from PySide6.QtCore import QSettings
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    win = _show(qtbot, MainWindow(db_path, settings=settings))
    assert "Nalezeno" in win.status.currentMessage()
    win.tabs.setCurrentWidget(win.page_en)
    assert "Found" in win.status.currentMessage()


# ---------------------------------------------------------------------------
# Dialogs
# ---------------------------------------------------------------------------

def test_word_dialog_is_localized(qtbot, db_path):
    cs = WordDialog(None, db_path, word_id=None, lang="cs")
    en = WordDialog(None, db_path, word_id=None, lang="en")
    qtbot.addWidget(cs)
    qtbot.addWidget(en)
    assert cs.windowTitle() == "Přidat slovo"
    assert en.windowTitle() == "Add word"
    assert cs.status.itemText(0).startswith("🔴 Nevím")
    assert en.status.itemText(0).startswith("🔴 Don't know")
    assert cs.check_btn.text() == "🔍 Zkontrolovat češtinu"
    assert en.check_btn.text() == "🔍 Check English"


def test_check_report_is_localized(qtbot):
    cs = CheckReportDialog(None, [], lang="cs")
    en = CheckReportDialog(None, [], lang="en")
    qtbot.addWidget(cs)
    qtbot.addWidget(en)
    assert cs.windowTitle() == "Kontrola českého záznamu"
    assert en.windowTitle() == "Check of the English entry"
    assert "Žádné problémy" in cs.hint.text()
    assert "No problems" in en.hint.text()
    assert en.apply_btn.text() == "✔ Apply fix"


def test_conflict_dialog_is_localized(qtbot, db_path):
    save_conflict(db_path, {"cs": "kočka", "uk": "x", "status": "known"},
                  "pull_overwrite")
    cs = ConflictDialog(None, db_path, lang="cs")
    en = ConflictDialog(None, db_path, lang="en")
    qtbot.addWidget(cs)
    qtbot.addWidget(en)
    assert cs.windowTitle() == "Archiv konfliktů"
    assert en.windowTitle() == "Conflict archive"
    assert "Vyhrála" not in en.list.item(0).text()
    assert "overwritten by Pull" in en.list.item(0).text()
    cs.list.setCurrentRow(0)
    en.list.setCurrentRow(0)
    assert "Důvod:" in cs.detail.toPlainText()
    assert "Reason:" in en.detail.toPlainText()


def test_sync_dialog_is_localized(qtbot, tmp_path):
    from PySide6.QtCore import QSettings
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    cs = SyncSettingsDialog(None, settings, lang="cs")
    en = SyncSettingsDialog(None, settings, lang="en")
    qtbot.addWidget(cs)
    qtbot.addWidget(en)
    assert cs.windowTitle() == "Synchronizace — server"
    assert en.windowTitle() == "Sync — server"
    assert cs.btn_test.text() == "📡 Ověřit připojení"
    assert en.btn_test.text() == "📡 Test connection"
    # Connection hints follow the language too.
    assert "neplatný token" in cs._explain("Server odmietol prístup — token.")
    assert "wrong token" in en._explain("Server odmietol prístup — token.",
                                        "en")
    assert "Could not connect" in en._explain(
        "Nepodarilo sa pripojiť k serveru.", "en")


# ---------------------------------------------------------------------------
# Analyzer findings speak the tab's language
# ---------------------------------------------------------------------------

def test_czech_analyzer_messages_are_czech():
    from slovnik.czech import analyze_cs
    issues = analyze_cs("ptát si")
    assert issues and issues[0].kind == "reflexive"
    assert "Správně" in issues[0].message

    alphabet = analyze_cs("стіл")
    assert "cyrilice" in alphabet[0].message


def test_english_analyzer_messages_are_english():
    from slovnik.english import analyze_en
    issues = analyze_en("стіл")
    assert issues and "Cyrillic" in issues[0].message


def test_page_passes_its_language_to_the_dialogs(qtbot, db_path, monkeypatch):
    """The page must open dialogs in its own language, not a global one."""
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "information",
                        lambda *a, **kw: QMessageBox.Ok)
    monkeypatch.setattr(QMessageBox, "warning",
                        lambda *a, **kw: QMessageBox.Ok)
    captured = {}

    class FakeReport:
        def __init__(self, parent, issues, getter=None, setter=None,
                     recheck=None, lang=None):
            captured["lang"] = lang

        def exec(self):
            return 0

    monkeypatch.setattr("slovnik.ui.check_report.CheckReportDialog",
                        FakeReport)
    # Words that actually produce findings (a valid word would show the
    # "looks good" message box instead of the report dialog).
    add_word(db_path, "ptát si", uk="запитати")
    add_word(db_path, "стіл", uk="стіл", lang="en")
    win = _show(qtbot, MainWindow(db_path))

    for i in range(win.page_en.list_widget.count()):
        if "стіл" in win.page_en.list_widget.item(i).text():
            win.page_en.list_widget.setCurrentRow(i)
            break
    win.page_en._on_check_selected()
    assert captured["lang"] == "en"

    for i in range(win.page_cs.list_widget.count()):
        if "ptát si" in win.page_cs.list_widget.item(i).text():
            win.page_cs.list_widget.setCurrentRow(i)
            break
    win.page_cs._on_check_selected()
    assert captured["lang"] == "cs"
