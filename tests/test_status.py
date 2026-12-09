"""Knowledge status (🔴 / 🟡 / 🟢) — model, schema, migration, filters, CSV, audit.

The status is stored as a stable code (``unknown`` / ``learning`` / ``known``)
and never as interface text; every layer must survive rows written before
the field existed.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from slovnik.db import (
    add_word,
    apply_synced_row,
    count_by_status,
    count_words,
    dirty_rows,
    get_word,
    init_db,
    list_words,
    search_words,
    update_word,
)
from slovnik.import_export import export_csv, import_csv
from slovnik.models import (
    DEFAULT_STATUS,
    STATUSES,
    STATUS_EMOJI,
    Word,
    normalize_status,
)


@pytest.fixture
def db_path(tmp_path: Path) -> str:
    path = str(tmp_path / "status.db")
    init_db(path)
    return path


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

def test_word_defaults_to_unknown_status():
    assert Word().status == DEFAULT_STATUS == "unknown"


def test_status_codes_are_stable_and_have_markers():
    assert STATUSES == ("unknown", "learning", "known")
    assert set(STATUS_EMOJI) == set(STATUSES)


@pytest.mark.parametrize("raw", ["unknown", "learning", "known",
                                 " Known ", "LEARNING"])
def test_normalize_status_accepts_valid_codes(raw):
    assert normalize_status(raw) == raw.strip().lower()


@pytest.mark.parametrize("raw", [None, "", "   ", "nevím", "🔴", "umím",
                                 42, ["known"], "know"])
def test_normalize_status_degrades_to_unknown(raw):
    """Anything unrecognised must read as "not learned yet", never raise."""
    assert normalize_status(raw) == "unknown"


# ---------------------------------------------------------------------------
# Schema + migration
# ---------------------------------------------------------------------------

def test_fresh_schema_has_status_column_in_both_tables(db_path):
    with sqlite3.connect(db_path) as conn:
        for table in ("words", "words_en"):
            cols = {r[1]: r for r in conn.execute(
                f"PRAGMA table_info({table})")}
            assert "status" in cols, table
            # NOT NULL with the 'unknown' default: an INSERT that omits the
            # column can never produce an invalid row.
            assert cols["status"][3] == 1          # notnull
            assert cols["status"][4] == "'unknown'"


def test_existing_words_migrate_to_unknown(tmp_path):
    """A database created before the field existed must open unchanged."""
    path = str(tmp_path / "old.db")
    old_schema = """
    CREATE TABLE words (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cs TEXT NOT NULL,
        uk TEXT DEFAULT '', ru TEXT DEFAULT '', pos TEXT DEFAULT '',
        note TEXT DEFAULT '',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f','now')),
        deleted INTEGER NOT NULL DEFAULT 0,
        device_id TEXT NOT NULL DEFAULT '',
        dirty INTEGER NOT NULL DEFAULT 0,
        revision INTEGER NOT NULL DEFAULT 0
    )
    """
    with sqlite3.connect(path) as conn:
        conn.executescript(old_schema)
        conn.execute("INSERT INTO words (cs, uk) VALUES ('kočka', 'кіт')")
    init_db(path)                       # idempotent migration adds status
    init_db(path)
    words = list_words(path)
    assert [(w.cs, w.status) for w in words] == [("kočka", "unknown")]
    # …and the migrated row can be marked normally.
    update_word(path, words[0].id, status="known")
    assert get_word(path, words[0].id).status == "known"


def test_legacy_unique_schema_migrates_with_status(tmp_path):
    """The legacy UNIQUE(cs) rebuild must keep status (cs + en)."""
    from slovnik.db import LEGACY_SCHEMA
    path = str(tmp_path / "legacy.db")
    with sqlite3.connect(path) as conn:
        conn.executescript(LEGACY_SCHEMA)
        conn.execute("INSERT INTO words (cs) VALUES ('pes')")
    init_db(path)
    assert [(w.cs, w.status) for w in list_words(path)] == [("pes", "unknown")]
    update_word(path, list_words(path)[0].id, status="learning")
    assert list_words(path, status="learning")[0].cs == "pes"


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

def test_add_word_stores_and_normalises_status(db_path):
    known = add_word(db_path, "kočka", status="known")
    assert get_word(db_path, known).status == "known"
    default = add_word(db_path, "pes")
    assert get_word(db_path, default).status == "unknown"
    junk = add_word(db_path, "myš", status="umím")
    assert get_word(db_path, junk).status == "unknown"


def test_add_word_status_works_for_english_table(db_path):
    wid = add_word(db_path, "apple", lang="en", status="learning")
    assert get_word(db_path, wid, lang="en").status == "learning"
    assert count_by_status(db_path, "en")["learning"] == 1
    assert count_by_status(db_path) == {"unknown": 0, "learning": 0,
                                        "known": 0}


def test_status_change_is_a_local_edit(db_path):
    """A status change bumps revision/dirty/updated_at like any edit."""
    wid = add_word(db_path, "kočka")
    before = get_word(db_path, wid)
    update_word(db_path, wid, status="known")
    after = get_word(db_path, wid)
    assert after.status == "known"
    assert after.revision == before.revision + 1
    assert after.dirty == 1
    assert after.updated_at > before.updated_at


def test_update_word_normalises_status(db_path):
    wid = add_word(db_path, "kočka", status="known")
    update_word(db_path, wid, status="UMMM")
    assert get_word(db_path, wid).status == "unknown"
    update_word(db_path, wid, status=" Learning ")
    assert get_word(db_path, wid).status == "learning"


def test_dirty_rows_carry_status_for_the_push_payload(db_path):
    add_word(db_path, "kočka", status="known")
    rows = dirty_rows(db_path)
    assert rows[0]["status"] == "known"


# ---------------------------------------------------------------------------
# Filtering (list / search / count), paging, both languages
# ---------------------------------------------------------------------------

@pytest.fixture
def mixed(db_path) -> str:
    add_word(db_path, "kočka", uk="кіт", status="known")
    add_word(db_path, "pes", uk="собака", status="learning")
    add_word(db_path, "myš", uk="миша")                  # unknown
    add_word(db_path, "dům", uk="дім", status="known")
    add_word(db_path, "apple", uk="яблуко", lang="en", status="known")
    add_word(db_path, "dog", uk="собака", lang="en")     # unknown
    return db_path


def test_count_by_status_counts_live_words(mixed):
    assert count_by_status(mixed) == {"unknown": 1, "learning": 1,
                                      "known": 2}
    assert count_by_status(mixed, "en") == {"unknown": 1, "learning": 0,
                                            "known": 1}
    # Counts add up to the unfiltered total.
    assert sum(count_by_status(mixed).values()) == count_words(mixed)


def test_count_by_status_ignores_tombstones(mixed):
    from slovnik.db import delete_word
    wid = next(w.id for w in list_words(mixed, status="known")
               if w.cs == "kočka")
    delete_word(mixed, wid)
    assert count_by_status(mixed)["known"] == 1
    assert sum(count_by_status(mixed).values()) == count_words(mixed)


def test_list_words_filters_by_status(mixed):
    assert [w.cs for w in list_words(mixed, status="known")] == ["dům", "kočka"]
    assert [w.cs for w in list_words(mixed, status="learning")] == ["pes"]
    assert [w.cs for w in list_words(mixed, status="unknown")] == ["myš"]
    assert len(list_words(mixed)) == 4           # no filter → everything
    # An unrecognised filter value degrades to ``unknown`` — never to "all".
    assert [w.cs for w in list_words(mixed, status="nonsense")] == ["myš"]


def test_list_words_status_filter_combines_with_paging(mixed):
    first = list_words(mixed, limit=1, offset=0, status="known")
    second = list_words(mixed, limit=1, offset=1, status="known")
    assert [w.cs for w in first + second] == ["dům", "kočka"]


def test_search_words_filters_by_status(mixed):
    assert [w.cs for w in search_words(mixed, "pes", status="learning")] == ["pes"]
    assert search_words(mixed, "pes", status="known") == []
    # uk/ru search is filtered too
    assert [w.cs for w in search_words(mixed, "собака", status="learning")] == ["pes"]
    # empty query + filter goes through list_words
    assert [w.cs for w in search_words(mixed, "  ", status="learning")] == ["pes"]


def test_count_words_matches_the_filters(mixed):
    assert count_words(mixed, status="known") == 2
    assert count_words(mixed, "pes", status="learning") == 1
    assert count_words(mixed, "pes", status="known") == 0
    assert count_words(mixed, "", status="unknown") == 1
    # The page's "Показати ще…" arithmetic must hold with a status filter.
    total = count_words(mixed, status="known")
    paged = list_words(mixed, limit=1, offset=0, status="known")
    assert total == 2 and len(paged) == 1
    # …and a text query narrows the same filter.
    assert count_words(mixed, "koč", status="known") == 1
    assert count_words(mixed, "koč", status="learning") == 0


def test_english_status_filters_are_independent(mixed):
    assert [w.cs for w in list_words(mixed, lang="en", status="known")] == ["apple"]
    assert [w.cs for w in list_words(mixed, lang="en", status="unknown")] == ["dog"]
    assert count_words(mixed, lang="en", status="unknown") == 1


def test_invalid_stored_status_is_counted_as_unknown(tmp_path):
    """A row corrupted by hand still shows up in the totals (audit flags it)."""
    path = str(tmp_path / "corrupt.db")
    init_db(path)
    wid = add_word(path, "kočka")
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE words SET status = 'wat' WHERE id = ?", (wid,))
    assert count_by_status(path) == {"unknown": 1, "learning": 0, "known": 0}
    assert sum(count_by_status(path).values()) == count_words(path)


# ---------------------------------------------------------------------------
# Sync application (server row → local row)
# ---------------------------------------------------------------------------

def _row(headword: str, **extra) -> dict:
    row = {"cs": headword, "uk": "x", "updated_at": "2099-01-01 00:00:00.000",
           "device_id": "srv"}
    row.update(extra)
    return row


def test_apply_synced_row_inserts_remote_status(db_path):
    assert apply_synced_row(db_path, _row("kočka", status="known")) == "added"
    assert list_words(db_path)[0].status == "known"


def test_apply_synced_row_without_status_inserts_unknown(db_path):
    assert apply_synced_row(db_path, _row("kočka")) == "added"
    assert list_words(db_path)[0].status == "unknown"


def test_old_server_row_does_not_reset_local_status(db_path):
    """Backward compatibility: an old server sends no ``status`` key."""
    wid = add_word(db_path, "kočka", status="known")
    with sqlite3.connect(db_path) as conn:     # make the local row look pushed
        conn.execute("UPDATE words SET dirty = 0 WHERE id = ?", (wid,))
    assert apply_synced_row(db_path, _row("kočka", uk="кіт")) == "applied"
    word = list_words(db_path)[0]
    assert word.uk == "кіт"           # the remote field change was applied
    assert word.status == "known"     # …but the local status survived


def test_newer_remote_status_wins_and_archives_the_old(db_path):
    wid = add_word(db_path, "kočka", status="unknown")
    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE words SET dirty = 0 WHERE id = ?", (wid,))
    outcome = apply_synced_row(db_path, _row("kočka", status="known"))
    assert outcome == "applied"
    assert get_word(db_path, wid).status == "known"
    from slovnik.db import list_conflicts
    assert list_conflicts(db_path) == []          # nothing was dirty → no loss


def test_invalid_remote_status_degrades_to_unknown(db_path):
    apply_synced_row(db_path, _row("kočka", status="weird"))
    assert list_words(db_path)[0].status == "unknown"


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------

def test_csv_export_writes_status_codes(mixed, tmp_path):
    path = str(tmp_path / "out.csv")
    export_csv(mixed, path)
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    assert lines[0] == "cs,uk,ru,pos,note,status"
    assert "kočka,кіт,,,,known" in lines


def test_csv_roundtrip_preserves_status(mixed, tmp_path):
    path = str(tmp_path / "round.csv")
    export_csv(mixed, path)
    fresh = str(tmp_path / "fresh.db")
    init_db(fresh)
    assert import_csv(fresh, path) == 4
    assert count_by_status(fresh) == {"unknown": 1, "learning": 1, "known": 2}


def test_csv_without_status_column_imports_as_unknown(tmp_path):
    """An export from before the field existed must still import."""
    path = str(tmp_path / "old.csv")
    Path(path).write_text("cs,uk,ru,pos,note\npes,собака,,,\n",
                          encoding="utf-8")
    fresh = str(tmp_path / "old-import.db")
    assert import_csv(fresh, path) == 1
    assert list_words(fresh)[0].status == "unknown"


def test_csv_with_invalid_status_imports_as_unknown(tmp_path):
    path = str(tmp_path / "junk.csv")
    Path(path).write_text("cs,uk,ru,pos,note,status\npes,собака,,,,umím\n",
                          encoding="utf-8")
    fresh = str(tmp_path / "junk-import.db")
    assert import_csv(fresh, path) == 1
    assert list_words(fresh)[0].status == "unknown"


def test_csv_english_export_has_en_header_and_status(tmp_path):
    path = str(tmp_path / "en.db")
    init_db(path)
    add_word(path, "apple", lang="en", status="known")
    csv = str(tmp_path / "en.csv")
    export_csv(path, csv, lang="en")
    assert Path(csv).read_text(encoding="utf-8").splitlines()[0] == \
        "en,uk,ru,pos,note,status"


# ---------------------------------------------------------------------------
# Read-only audit
# ---------------------------------------------------------------------------

def test_db_check_reports_invalid_status(tmp_path):
    from slovnik.db_check import check_db
    path = str(tmp_path / "audit.db")
    init_db(path)
    wid = add_word(path, "kočka", status="known")
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE words SET status = 'hotovo' WHERE id = ?", (wid,))
    report = check_db(path, None)
    kinds = {i["kind"] for e in report["words"] for i in e["issues"]}
    assert "status" in kinds


def test_db_check_accepts_every_valid_status(tmp_path):
    from slovnik.db_check import check_db
    path = str(tmp_path / "clean.db")
    init_db(path)
    for i, code in enumerate(STATUSES):
        add_word(path, f"slovo{i}", uk="слово", status=code)
    report = check_db(path, None)
    assert not [i for e in report["words"] for i in e["issues"]
                if i["kind"] == "status"]
