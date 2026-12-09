"""Desktop UI for the knowledge status: markers, filter chips, quick switch,
hotkeys and the dialogs.

Runs headless (``QT_QPA_PLATFORM=offscreen`` set by ``tests/conftest.py``).
"""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QMessageBox

from slovnik.db import (add_word, get_word, init_db, list_conflicts,
                        list_words, save_conflict, search_words)
from slovnik.ui.conflict_dialog import ConflictDialog
from slovnik.ui.main_window import MainWindow
from slovnik.ui.i18n import all_label, status_choices, status_label, tr
from slovnik.ui.word_dialog import WordDialog


@pytest.fixture
def seeded_db(tmp_path):
    """3 Czech words (one per status) + 1 English word."""
    path = str(tmp_path / "ui.db")
    init_db(path)
    add_word(path, "kočka", uk="кіт", status="known")
    add_word(path, "pes", uk="собака", status="learning")
    add_word(path, "myš", uk="миша")                  # unknown
    add_word(path, "apple", uk="яблуко", lang="en", status="known")
    return path


def _show(qtbot, win):
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    return win


def _rows(page) -> list[str]:
    return [page.list_widget.item(i).text()
            for i in range(page.list_widget.count())]


def _select(page, headword: str) -> None:
    for i in range(page.list_widget.count()):
        if f" {headword}" in page.list_widget.item(i).text():
            page.list_widget.setCurrentRow(i)
            return
    raise AssertionError(f"{headword} not in the list")


# ---------------------------------------------------------------------------
# List rendering
# ---------------------------------------------------------------------------

def test_list_rows_show_the_status_marker(qtbot, seeded_db):
    win = _show(qtbot, MainWindow(seeded_db))
    # "🔴 🇨🇿 myš    🇺🇦 миша" → marker is token 0, headword token 2.
    rows = {text.split(" ")[2]: text.split(" ")[0] for text in _rows(win.page_cs)}
    assert rows["kočka"] == "🟢"
    assert rows["pes"] == "🟡"
    assert rows["myš"] == "🔴"


def test_english_tab_has_its_own_counts(qtbot, seeded_db):
    win = _show(qtbot, MainWindow(seeded_db))
    assert win.page_en.btn_filter["known"].text().endswith("(1)")
    assert win.page_en.btn_filter["unknown"].text().endswith("(0)")
    assert win.page_cs.btn_filter["unknown"].text().endswith("(1)")


# ---------------------------------------------------------------------------
# Filter chips
# ---------------------------------------------------------------------------

def test_filter_buttons_show_counts(qtbot, seeded_db):
    win = _show(qtbot, MainWindow(seeded_db))
    page = win.page_cs
    assert page.btn_filter_all.text() == f"{all_label('cs')} (3)"
    assert page.btn_filter["unknown"].text() == f"{status_label('cs', 'unknown')} (1)"
    assert page.btn_filter["learning"].text() == f"{status_label('cs', 'learning')} (1)"
    assert page.btn_filter["known"].text() == f"{status_label('cs', 'known')} (1)"
    assert page.btn_filter_all.isChecked()


def test_filter_narrows_the_list_and_can_be_cleared(qtbot, seeded_db):
    win = _show(qtbot, MainWindow(seeded_db))
    page = win.page_cs

    page._on_filter("known")
    assert [t.split(" ")[2] for t in _rows(page)] == ["kočka"]
    assert page.btn_filter["known"].isChecked()
    assert not page.btn_filter_all.isChecked()
    assert page._total == 1

    page._on_filter(None)
    assert len(_rows(page)) == 3
    assert page.btn_filter_all.isChecked()


def test_filter_combines_with_search(qtbot, seeded_db):
    win = _show(qtbot, MainWindow(seeded_db))
    page = win.page_cs

    page._on_filter("learning")
    page.search.setText("pes")
    qtbot.wait(300)
    assert [t.split(" ")[2] for t in _rows(page)] == ["pes"]

    # The same text with another filter finds nothing.
    page._on_filter("known")
    assert _rows(page) == []
    assert page._total == 0


def test_filter_combines_with_paging(qtbot, seeded_db):
    win = _show(qtbot, MainWindow(seeded_db))
    page = win.page_cs
    page.LIST_PAGE = 1
    page._on_filter("known")
    page._refresh_list()

    # Only one word is "known" in cs, so paging has nothing more to show.
    assert len(_rows(page)) == 1 and not page.btn_more.isVisible()

    page.LIST_PAGE = 1
    page._on_filter(None)
    page._refresh_list()
    assert len(_rows(page)) == 1
    assert page.btn_more.isVisible()
    page._refresh_list(append=True)
    assert len(_rows(page)) == 2


# ---------------------------------------------------------------------------
# Quick switch: context menu, Ctrl+1/2/3, selection preserved
# ---------------------------------------------------------------------------

def test_context_menu_sets_status(qtbot, seeded_db):
    """Right-click → Статус → 🟢 Знаю (the menu itself is not exec'd here:
    a modal popup would block a headless test, so the builder is used)."""
    win = _show(qtbot, MainWindow(seeded_db))
    page = win.page_cs
    _select(page, "myš")
    wid = page._selected_id()

    menu = page._status_menu(wid, "unknown")
    submenu = menu.actions()[0].menu()
    assert [a.text() for a in submenu.actions()] == [label for _, label in status_choices("cs")]
    assert [a.isChecked() for a in submenu.actions()] == [True, False, False]

    next(a for a in submenu.actions()
         if a.text() == status_label("cs", "known")).trigger()

    assert get_word(seeded_db, wid).status == "known"
    # The marker in the list was refreshed in place and the row is still
    # selected (no jump to the top of the list).
    assert "🟢" in page.list_widget.currentItem().text()
    assert page._selected_id() == wid


def test_context_menu_on_empty_area_does_nothing(qtbot, seeded_db):
    win = _show(qtbot, MainWindow(seeded_db))
    page = win.page_cs
    before = [w.status for w in
              list_words(seeded_db)]
    page._on_context_menu(page.list_widget.viewport().rect().bottomRight())
    after = [w.status for w in
             list_words(seeded_db)]
    assert before == after


def test_hotkey_handler_changes_the_selected_word(qtbot, seeded_db):
    win = _show(qtbot, MainWindow(seeded_db))
    page = win.page_cs
    _select(page, "kočka")
    wid = page._selected_id()
    assert get_word(seeded_db, wid).status == "known"

    assert page._set_status_selected("learning") is True
    assert get_word(seeded_db, wid).status == "learning"
    assert "🟡" in page.list_widget.currentItem().text()


def test_hotkey_without_selection_is_a_noop(qtbot, seeded_db):
    win = _show(qtbot, MainWindow(seeded_db))
    win.page_cs.list_widget.setCurrentRow(-1)
    assert win.page_cs._set_status_selected("known") is False


def test_main_window_binds_ctrl_1_2_3_to_the_active_tab(qtbot, seeded_db):
    win = _show(qtbot, MainWindow(seeded_db))
    win.tabs.setCurrentWidget(win.page_en)
    for i in range(win.page_en.list_widget.count()):
        if "apple" in win.page_en.list_widget.item(i).text():
            win.page_en.list_widget.setCurrentRow(i)
    wid = win.page_en._selected_id()

    win.act_status["learning"].trigger()
    assert get_word(seeded_db, wid, lang="en").status == "learning"
    # The Czech tab was not touched.
    assert {w.cs: w.status for w in list_words(seeded_db)} == {
        "kočka": "known", "myš": "unknown", "pes": "learning"}

    shortcuts = {code: act.shortcut().toString()
                 for code, act in win.act_status.items()}
    assert shortcuts == {"unknown": "Ctrl+1", "learning": "Ctrl+2",
                         "known": "Ctrl+3"}


# ---------------------------------------------------------------------------
# Word dialog
# ---------------------------------------------------------------------------

def test_word_dialog_defaults_to_unknown_for_new_words(qtbot, seeded_db):
    dlg = WordDialog(None, seeded_db, word_id=None)
    qtbot.addWidget(dlg)
    assert dlg.status.currentData() == "unknown"
    assert dlg.status.currentText() == status_label("cs", "unknown")


def test_word_dialog_prefills_and_saves_the_status(qtbot, seeded_db):
    from slovnik.db import search_words
    wid = search_words(seeded_db, "kočka")[0].id

    dlg = WordDialog(None, seeded_db, word_id=wid)
    qtbot.addWidget(dlg)
    assert dlg.status.currentData() == "known"

    dlg.status.setCurrentIndex(dlg.status.findData("learning"))
    qtbot.mouseClick(dlg.buttons.button(QDialogButtonBox.Save),
                     Qt.LeftButton)
    assert dlg.result() == QDialog.Accepted
    assert get_word(seeded_db, wid).status == "learning"


def test_word_dialog_keeps_status_when_editing_other_fields(qtbot, seeded_db):
    from slovnik.db import search_words
    wid = search_words(seeded_db, "pes")[0].id
    dlg = WordDialog(None, seeded_db, word_id=wid)
    qtbot.addWidget(dlg)
    dlg.note.setText("přítel")
    qtbot.mouseClick(dlg.buttons.button(QDialogButtonBox.Save),
                     Qt.LeftButton)
    word = get_word(seeded_db, wid)
    assert (word.note, word.status) == ("přítel", "learning")


# ---------------------------------------------------------------------------
# Conflict dialog
# ---------------------------------------------------------------------------

def test_conflict_dialog_shows_and_restores_status(qtbot, seeded_db,
                                                   monkeypatch):
    save_conflict(seeded_db, {"cs": "myš", "uk": "мишка", "status": "known"},
                  "pull_overwrite")
    dlg = ConflictDialog(None, seeded_db)
    qtbot.addWidget(dlg)
    dlg.list.setCurrentRow(0)
    assert "status" in dlg.detail.toPlainText()
    assert status_label("cs", "known") in dlg.detail.toPlainText()

    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **kw: QMessageBox.Yes)
    monkeypatch.setattr(QMessageBox, "information",
                        lambda *a, **kw: QMessageBox.Ok)
    dlg._on_restore()
    from slovnik.db import search_words
    restored = search_words(seeded_db, "myš")[0]
    assert (restored.uk, restored.status) == ("мишка", "known")


def test_conflict_dialog_restore_without_status_keeps_current_one(
        qtbot, seeded_db, monkeypatch):
    """An archive entry from before the field existed must not reset it."""
    save_conflict(seeded_db, {"cs": "myš", "uk": "мишка"}, "pull_overwrite")
    dlg = ConflictDialog(None, seeded_db)
    qtbot.addWidget(dlg)
    dlg.list.setCurrentRow(0)
    assert tr("cs", "conflict.status_missing") in dlg.detail.toPlainText()

    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **kw: QMessageBox.Yes)
    monkeypatch.setattr(QMessageBox, "information",
                        lambda *a, **kw: QMessageBox.Ok)
    dlg._on_restore()
    from slovnik.db import search_words
    assert search_words(seeded_db, "myš")[0].status == "unknown"
    assert list_conflicts(seeded_db)          # archive untouched by the restore
