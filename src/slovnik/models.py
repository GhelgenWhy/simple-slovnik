"""Dataclass representing a vocabulary entry, plus the knowledge-status codes.

Knowledge status is stored as a *stable code*, never as the interface text:
the desktop UI is Ukrainian, the APK is Czech, and the server must not care
which one wrote the row. Only the three codes below ever reach the database,
the CSV file or the wire.

- ``unknown``  — default for every new and every pre-existing word
  (🔴 Не знаю / Nevím);
- ``learning`` — in progress (🟡 Так собі / Tak nějak);
- ``known``    — confident (🟢 Знаю / Umím).
"""
from __future__ import annotations
from dataclasses import dataclass

STATUS_UNKNOWN = "unknown"
STATUS_LEARNING = "learning"
STATUS_KNOWN = "known"

#: Every valid status code, weakest first (the order the UIs cycle through).
STATUSES: tuple[str, ...] = (STATUS_UNKNOWN, STATUS_LEARNING, STATUS_KNOWN)

DEFAULT_STATUS = STATUS_UNKNOWN

#: Colour marker shown before a word in both clients.
STATUS_EMOJI: dict[str, str] = {
    STATUS_UNKNOWN: "🔴",
    STATUS_LEARNING: "🟡",
    STATUS_KNOWN: "🟢",
}


def normalize_status(value: object) -> str:
    """Map any stored/imported value onto a valid status code.

    Missing, empty or unrecognised input becomes ``unknown``: a row that was
    written before the field existed (or by a client that never sends it)
    must read as "not learned yet", never as an error.
    """
    if isinstance(value, str):
        code = value.strip().lower()
        if code in STATUSES:
            return code
    return DEFAULT_STATUS


@dataclass
class Word:
    """A single Czech ↔ uk/ru vocabulary entry.

    All fields are optional except ``cs`` (the headword).

    Sync fields (used by :mod:`slovnik.sync`, see docs/MOBILE_PLAN.md):

    - ``deleted`` — tombstone flag: 1 means the row was deleted on this or
      another device and is kept only for one-way-sync bookkeeping.
    - ``device_id`` — id of the device that last wrote the row.
    - ``dirty`` — 1 while the local change has not been pushed to the
      sync server yet (local clock-skew-proof change tracking).
    - ``revision`` — local edit counter, bumped on every local change
      (including delete/rename). A push records ``(id, revision)`` and
      only confirms rows whose revision is unchanged afterwards, so an
      edit made during the network request is never silently marked as
      pushed.

    ``status`` is one of :data:`STATUSES` (see the module docstring); it
    takes part in sync like any other field.
    """
    id: int | None = None
    cs: str = ""
    uk: str = ""
    ru: str = ""
    pos: str = ""
    note: str = ""
    status: str = DEFAULT_STATUS
    created_at: str = ""
    updated_at: str = ""
    deleted: int = 0
    device_id: str = ""
    dirty: int = 0
    revision: int = 0
