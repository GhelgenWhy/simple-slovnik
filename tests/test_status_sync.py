"""End-to-end sync of the knowledge status through the real HTTP server.

Covers the protocol guarantee from the plan: a client (or server) that
predates the field must never wipe a status set elsewhere, while status
changes themselves travel as ordinary LWW edits.
"""
from __future__ import annotations

import json
import sqlite3
import urllib.request

import pytest

from slovnik import db
from slovnik.db import (
    add_word,
    get_word,
    init_db,
    list_words,
    update_word,
)
from slovnik.sync import SyncClient

TOKEN = "test-token-123"        # must match conftest.SYNC_TOKEN


@pytest.fixture
def client_a(tmp_path, server_url):
    path = str(tmp_path / "a.db")
    init_db(path)
    db.set_sync_state(path, "bootstrap_done", "1")
    return path, SyncClient(path, server_url, TOKEN, device_id="device-aaa")


@pytest.fixture
def client_b(tmp_path, server_url):
    path = str(tmp_path / "b.db")
    init_db(path)
    db.set_sync_state(path, "bootstrap_done", "1")
    return path, SyncClient(path, server_url, TOKEN, device_id="device-bbb")


def _raw_push(server_url: str, rows: list[dict], lang: str = "cs",
              device_id: str = "old-apk") -> dict:
    """Push exactly like a client built before the status field existed.

    The rows carry no ``status`` key at all — that is the whole point.
    """
    body = json.dumps({"lang": lang, "device_id": device_id,
                       "rows": rows}).encode("utf-8")
    request = urllib.request.Request(
        server_url + "/sync/v2/push", data=body, method="POST",
        headers={"Authorization": f"Bearer {TOKEN}",
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def _set_updated_at(db_path: str, word_id: int, ts: str,
                    lang: str = "cs") -> None:
    table = "words" if lang == "cs" else "words_en"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            f"UPDATE {table} SET updated_at = ?, dirty = 1 WHERE id = ?",
            (ts, word_id))


# ---------------------------------------------------------------------------
# Round-trip
# ---------------------------------------------------------------------------

def test_status_travels_between_devices(client_a, client_b):
    path_a, sync_a = client_a
    path_b, sync_b = client_b

    add_word(path_a, "kočka", uk="кіт", status="known")
    add_word(path_a, "pes", uk="собака", status="learning")
    add_word(path_a, "myš", uk="миша")                 # unknown
    assert sync_a.push().ok

    result = sync_b.sync()
    assert result.ok and result.pulled_applied == 3
    assert {w.cs: w.status for w in list_words(path_b)} == {
        "kočka": "known", "pes": "learning", "myš": "unknown"}


def test_status_change_after_sync_propagates(client_a, client_b):
    path_a, sync_a = client_a
    path_b, sync_b = client_b

    add_word(path_a, "kočka", uk="кіт")
    assert sync_a.push().ok
    assert sync_b.sync().ok

    wid_b = list_words(path_b)[0].id
    update_word(path_b, wid_b, status="known")
    assert sync_b.push().ok

    result = sync_a.sync()
    assert result.ok and result.pulled_applied == 1
    assert list_words(path_a)[0].status == "known"


def test_english_status_syncs_on_its_own_table(client_a, client_b):
    path_a, sync_a = client_a
    path_b, sync_b = client_b

    add_word(path_a, "apple", uk="яблуко", lang="en", status="known")
    en_a = SyncClient(path_a, sync_a.server_url, TOKEN,
                      device_id="device-aaa", lang="en")
    en_b = SyncClient(path_b, sync_b.server_url, TOKEN,
                      device_id="device-bbb", lang="en")
    assert en_a.push().ok
    result = en_b.sync()
    assert result.ok and result.pulled_applied == 1
    assert list_words(path_b, lang="en")[0].status == "known"
    # The Czech dictionary is untouched.
    assert list_words(path_b) == []


# ---------------------------------------------------------------------------
# Backward compatibility: old clients and old servers
# ---------------------------------------------------------------------------

def test_old_client_edit_does_not_wipe_server_status(client_a, client_b,
                                                     server_url):
    """An APK without the field pushes a translation change: status survives."""
    path_a, sync_a = client_a
    path_b, sync_b = client_b

    add_word(path_a, "kočka", uk="кіт", status="known")
    assert sync_a.push().ok

    # A pre-status client edits the same word (newer timestamp, no status).
    result = _raw_push(server_url, [{
        "cs": "kočka", "uk": "кіт-оновлено",
        "updated_at": "2099-01-01 00:00:00.000", "device_id": "old-apk"}])
    assert result["applied"] == 1

    assert sync_b.sync().ok
    word = list_words(path_b)[0]
    assert word.uk == "кіт-оновлено"     # the old client's edit landed
    assert word.status == "known"        # …without erasing the status


def test_old_client_insert_defaults_to_unknown(server_url, tmp_path):
    path = str(tmp_path / "fresh.db")
    init_db(path)
    db.set_sync_state(path, "bootstrap_done", "1")
    client = SyncClient(path, server_url, TOKEN, device_id="device-new")

    _raw_push(server_url, [{
        "cs": "nové-slovo", "uk": "нове", "updated_at": "2099-01-01 00:00:00.000",
        "device_id": "old-apk"}])
    assert client.pull().ok
    assert list_words(path)[0].status == "unknown"


def test_pull_from_old_server_keeps_local_status(client_a, client_b,
                                                monkeypatch):
    """A server that predates the field sends no key: keep what we have."""
    path_a, sync_a = client_a
    path_b, sync_b = client_b

    add_word(path_b, "kočka", uk="кіт", status="known")
    assert sync_b.push().ok
    assert sync_a.sync().ok                     # A gets the word + status

    update_word(path_a, list_words(path_a)[0].id, uk="кіт-новіший")
    assert sync_a.push().ok

    # Simulate the old server: strip ``status`` from every pulled row.
    real_request = sync_b._request

    def old_server(method, path, payload=None, params=None):
        data = real_request(method, path, payload, params)
        if path == "/sync/v2/pull":
            for row in data.get("rows", []):
                row.pop("status", None)
        return data

    monkeypatch.setattr(sync_b, "_request", old_server)
    assert sync_b.sync().ok

    word = list_words(path_b)[0]
    assert word.uk == "кіт-новіший"      # the remote edit was applied
    assert word.status == "known"        # the local status was not reset


# ---------------------------------------------------------------------------
# LWW on the status itself
# ---------------------------------------------------------------------------

def test_newer_status_wins_on_both_devices(client_a, client_b):
    path_a, sync_a = client_a
    path_b, sync_b = client_b

    add_word(path_a, "kočka", uk="кіт", status="unknown")
    assert sync_a.push().ok
    assert sync_b.sync().ok

    # B marks the word later → B's status is the newest version.
    update_word(path_b, list_words(path_b)[0].id, status="known")
    assert sync_b.push().ok

    assert sync_a.sync().ok
    assert list_words(path_a)[0].status == "known"


def test_losing_status_is_returned_as_a_conflict(client_a, client_b):
    """An older status push loses and the server version comes back."""
    path_a, sync_a = client_a
    path_b, sync_b = client_b

    wid_a = add_word(path_a, "kočka", uk="кіт", status="known")
    _set_updated_at(path_a, wid_a, "2030-01-01 00:00:00.000")
    assert sync_a.push().ok
    assert sync_b.sync().ok
    assert list_words(path_b)[0].status == "known"

    # B writes an *older* version with a different status.
    wid_b = list_words(path_b)[0].id
    update_word(path_b, wid_b, status="unknown")
    _set_updated_at(path_b, wid_b, "2029-01-01 00:00:00.000")

    result = sync_b.push()
    assert result.ok
    assert result.conflicts, "the server version must come back as a conflict"
    assert result.conflicts[0]["status"] == "known"
    # Default push: the local row keeps its content, the archive holds both.
    assert get_word(path_b, wid_b).status == "unknown"
    reasons = {c["reason"] for c in db.list_conflicts(path_b)}
    assert {"push_lost_local", "push_conflict"} <= reasons

    # Server-wins push applies the winning status locally. The losing
    # version must be pending again for the server to re-answer with it.
    update_word(path_b, wid_b, note="lokální poznámka")
    _set_updated_at(path_b, wid_b, "2029-01-01 00:00:00.000")
    result = sync_b.push(accept_server_conflicts=True)
    assert result.ok and result.conflicts
    assert get_word(path_b, wid_b).status == "known"
