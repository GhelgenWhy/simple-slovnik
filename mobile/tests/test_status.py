"""Mobile handlers for the knowledge status: chips, tappable marker, editor,
conflict restore.

The app module is loaded against the *mobile* copy of ``slovnik`` exactly
like ``test_main.py`` does (see its docstring for why the package has to be
swapped out).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("flet", reason="mobile tests need flet")

SRC = Path(__file__).resolve().parent.parent / "src"   # mobile/src
MAIN = SRC / "main.py"


class _FakePage:
    def __init__(self) -> None:
        self.title = None
        self.padding = None
        self.theme_mode = None
        self.navigation_bar = None
        self.appbar = None
        self.floating_action_button = None
        self.overlay: list = []
        self.dialogs: list = []
        self.services: list = []
        self.content = None
        self.updates = 0

    def add(self, *controls) -> None:
        self.content = controls

    def update(self) -> None:
        self.updates += 1

    def run_thread(self, target, *args) -> None:
        target(*args)

    def run_task(self, handler, *args, **kwargs):
        import asyncio
        return asyncio.run(handler(*args, **kwargs))

    def show_dialog(self, dialog) -> None:
        self.dialogs.append(dialog)

    def pop_dialog(self) -> None:
        if self.dialogs:
            self.dialogs.pop()


class _FakeSecureStorage:
    def __init__(self):
        self.values = {}

    async def get(self, key):
        return self.values.get(key)

    async def set(self, key, value):
        self.values[key] = value

    async def remove(self, key):
        self.values.pop(key, None)


def _load_mobile_main():
    saved = {name: mod for name, mod in sys.modules.items()
             if name == "slovnik" or name.startswith("slovnik.")}
    for name in saved:
        del sys.modules[name]
    pkg_dir = SRC / "slovnik"
    spec = importlib.util.spec_from_file_location(
        "slovnik", pkg_dir / "__init__.py",
        submodule_search_locations=[str(pkg_dir)])
    package = importlib.util.module_from_spec(spec)
    sys.modules["slovnik"] = package
    sys.path.insert(0, str(SRC))
    spec.loader.exec_module(package)
    main_spec = importlib.util.spec_from_file_location(
        "slovnik_mobile_main_status", MAIN)
    module = importlib.util.module_from_spec(main_spec)
    main_spec.loader.exec_module(module)
    return module, saved


def _restore_package(saved: dict) -> None:
    for name in [n for n in list(sys.modules)
                 if n == "slovnik" or n.startswith("slovnik.")]:
        del sys.modules[name]
    sys.modules.update(saved)
    if str(SRC) in sys.path:
        sys.path.remove(str(SRC))


@pytest.fixture(scope="module")
def mobile_main():
    module, saved = _load_mobile_main()
    try:
        yield module
    finally:
        _restore_package(saved)


@pytest.fixture
def app(mobile_main, tmp_path, monkeypatch):
    monkeypatch.setenv("SLOVNIK_DB", str(tmp_path / "mobile.db"))
    monkeypatch.setenv("SLOVNIK_DICTS", str(tmp_path / "no-such-dicts"))
    page = _FakePage()
    instance = mobile_main.SlovnikApp(page, secure_storage=_FakeSecureStorage())
    instance.page = page
    return instance


def _seed(app, rows) -> dict[str, int]:
    from slovnik.db import add_word
    return {cs: add_word(app.db_path, cs, uk="x", status=status)
            for cs, status in rows}


def _tiles(app) -> list:
    return [c for c in app.list_view.controls
            if type(c).__name__ == "ListTile"]


def _texts(control) -> list[str]:
    out: list[str] = []
    value = getattr(control, "value", None)
    if isinstance(value, str):
        out.append(value)
    if isinstance(getattr(control, "text", None), str):
        out.append(control.text)
    for attr in ("content", "controls", "actions", "title"):
        child = getattr(control, attr, None)
        if child is None:
            continue
        if isinstance(child, str):
            out.append(child)
            continue
        for item in (child if isinstance(child, list) else [child]):
            out.extend(_texts(item))
    return out


# ---------------------------------------------------------------------------
# Filter chips
# ---------------------------------------------------------------------------

def _label(chip) -> str:
    """TextButton label (Flet keeps it in ``content``, str or Text)."""
    content = chip.content
    return content if isinstance(content, str) else content.value


def test_chips_show_counts_for_both_languages(app, mobile_main):
    _seed(app, [("kočka", "known"), ("pes", "learning"), ("myš", "unknown")])
    app._reset_list()

    labels = [_label(chip) for chip in app.filter_row.controls]
    assert labels[0] == "Vše (3)"
    assert labels[1] == "🔴 Nevím (1)"
    assert labels[2] == "🟡 Tak nějak (1)"
    assert labels[3] == "🟢 Umím (1)"

    # The English dictionary has its own counts.
    app._switch_lang("en")
    assert _label(app.filter_row.controls[0]) == "Vše (0)"


def test_chip_filters_the_list(app):
    _seed(app, [("kočka", "known"), ("pes", "learning"), ("myš", "unknown")])
    app._reset_list()
    assert len(_tiles(app)) == 3

    app._set_status_filter("known")
    assert app._status_filter == "known"
    assert [t.title.value for t in _tiles(app)] == ["kočka"]
    assert app.count_label.value == "Zobrazeno 1 z 1"

    app._set_status_filter(None)
    assert len(_tiles(app)) == 3


def test_filter_combines_with_search_and_paging(app, monkeypatch, mobile_main):
    monkeypatch.setattr(mobile_main, "PAGE_SIZE", 1)
    _seed(app, [("kočka", "known"), ("kotě", "known"), ("pes", "learning")])
    app._reset_list()
    app._set_status_filter("known")
    assert len(_tiles(app)) == 1
    assert app.load_more_btn.visible

    app._load_more()
    assert len(_tiles(app)) == 2

    app.search.value = "pes"
    app._apply_search()
    assert _tiles(app) == []          # pes is learning, not known
    assert app.count_label.value == ""


def test_empty_state_mentions_the_filter(app):
    _seed(app, [("pes", "learning")])
    app._set_status_filter("known")
    texts = [t for c in app.list_view.controls for t in _texts(c)]
    assert any("zkus jiný filtr" in t for t in texts)


# ---------------------------------------------------------------------------
# Tappable marker on the card
# ---------------------------------------------------------------------------

def test_tile_has_a_tappable_status_marker(app, mobile_main):
    _seed(app, [("kočka", "known")])
    app._reset_list()
    tile = _tiles(app)[0]
    marker = tile.leading
    assert "🟢" in _texts(marker)
    assert marker.on_click is not None          # tap = change status
    assert tile.on_click is not None            # body tap = open editor


def test_marker_cycles_through_all_statuses(app):
    from slovnik.db import get_word
    ids = _seed(app, [("kočka", "unknown")])
    app._reset_list()
    wid = ids["kočka"]

    for expected in ("learning", "known", "unknown"):
        app._cycle_status(wid, get_word(app.db_path, wid).status)
        assert get_word(app.db_path, wid).status == expected
        assert get_word(app.db_path, wid).dirty == 1


# ---------------------------------------------------------------------------
# Editor
# ---------------------------------------------------------------------------

def test_editor_defaults_to_unknown(app):
    app._open_editor(None)
    assert app.f_status.value == "unknown"
    assert [o.key for o in app.f_status.options] == ["unknown", "learning",
                                                     "known"]


def test_editor_prefills_and_saves_status(app):
    from slovnik.db import get_word, list_words
    _seed(app, [("kočka", "known")])
    wid = list_words(app.db_path)[0].id

    app._open_editor(wid)
    assert app.f_status.value == "known"
    app.f_status.value = "learning"
    app._on_save()
    assert get_word(app.db_path, wid).status == "learning"


def test_editor_keeps_status_when_editing_other_fields(app):
    from slovnik.db import get_word, list_words
    _seed(app, [("pes", "learning")])
    wid = list_words(app.db_path)[0].id

    app._open_editor(wid)
    app.f_note.value = "přítel"
    app._on_save()
    word = get_word(app.db_path, wid)
    assert (word.note, word.status) == ("přítel", "learning")


def test_new_word_saves_the_chosen_status(app):
    from slovnik.db import list_words
    app._open_editor(None)
    app.f_cs.value = "nové"
    app.f_status.value = "known"
    app._on_save()
    assert list_words(app.db_path)[0].status == "known"


# ---------------------------------------------------------------------------
# Conflict archive
# ---------------------------------------------------------------------------

def test_conflict_restore_restores_status(app):
    from slovnik.db import list_words, save_conflict
    save_conflict(app.db_path,
                  {"cs": "pes", "uk": "відновлено", "status": "known"},
                  "pull_overwrite")
    app._restore_conflict({"cs": "pes", "uk": "відновлено", "status": "known"},
                          "pes")
    restored = list_words(app.db_path)[0]
    assert (restored.uk, restored.status) == ("відновлено", "known")


def test_conflict_restore_without_status_keeps_current(app):
    from slovnik.db import list_words, save_conflict
    _seed(app, [("pes", "learning")])
    save_conflict(app.db_path, {"cs": "pes", "uk": "відновлено"},
                  "pull_overwrite")
    app._restore_conflict({"cs": "pes", "uk": "відновлено"}, "pes")
    restored = list_words(app.db_path)[0]
    assert (restored.uk, restored.status) == ("відновлено", "learning")


def test_conflict_dialog_shows_the_status(app):
    from slovnik.db import save_conflict
    save_conflict(app.db_path, {"cs": "pes", "uk": "x", "status": "known"},
                  "pull_overwrite")
    app._conflicts_dialog()
    texts = _texts(app.page.dialogs[-1])
    assert any("stav: 🟢 Umím" in t for t in texts)
