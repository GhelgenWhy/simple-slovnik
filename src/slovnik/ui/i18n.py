"""Interface strings per dictionary language (desktop UI).

The window has one tab per dictionary and **each tab speaks its own
language**: the Czech tab is Czech, the English tab is English. Nothing
here is ever stored — the database, the CSV file and the sync wire only
carry the stable status codes from :mod:`slovnik.models`.

Usage::

    from .i18n import tr, status_label, status_choices, all_label
    self.btn_add.setText(tr(self.lang.code, "btn.add"))

``tr`` falls back to the Czech table (then to the key itself), so a missing
translation shows up as an obvious key instead of crashing.
"""
from __future__ import annotations

from ..models import STATUSES, STATUS_EMOJI, normalize_status

# ---------------------------------------------------------------------------
# Czech (🇨🇿 tab)
# ---------------------------------------------------------------------------
_CS: dict[str, str] = {
    # window / tabs / menus
    "window.title": "Slovník — Čeština ↔ uk/ru",
    "tab.cs": "🇨🇿 Čeština",
    "tab.en": "🇬🇧 English",
    "menu.view": "&Zobrazení",
    "menu.status": "&Stav",
    "menu.topmost": "📌 Vždy navrchu",
    "menu.topmost.tip": "Držet okno nad ostatními programy (Ctrl+T). "
                        "Nastavení se pamatuje.",
    "topmost.on": "📌 Vždy navrchu: zapnuto",
    "topmost.off": "📌 Vždy navrchu: vypnuto",
    "toolbar.topmost": "Navrchu",
    # page: search / buttons
    "search.placeholder": "🔍 Hledat: {title} / uk / ru…  (Ctrl+F)",
    "lang.nom.cs": "čeština",
    "lang.nom.en": "angličtina",
    "lang.acc.cs": "češtinu",
    "lang.acc.en": "angličtinu",
    "btn.add": "➕ Přidat (Ctrl+N)",
    "btn.edit": "✏️ Upravit (Enter)",
    "btn.delete": "🗑️ Smazat (Del)",
    "btn.check": "✅ Zkontrolovat",
    "btn.import": "📥 Import CSV",
    "btn.export": "📤 Export CSV",
    "btn.more": "⬇ Načíst další…",
    "btn.pull": "⬇ Pull",
    "btn.push": "⬆ Push",
    "btn.full": "⬆⬆ Nahrát vše…",
    "btn.sync": "🔗 Sync…",
    "btn.conflicts": "📚 Konflikty",
    "tip.pull": "Stáhnout změny ze serveru.\n"
                "Neodeslané místní úpravy tohoto zařízení mají přednost "
                "a zůstávají ve frontě (ochrana proti ztrátě).",
    "tip.push": "Odeslat změny na server.\n"
                "Konflikt řeší LWW (novější vyhrává); poražená verze se "
                "ukládá do archivu konfliktů.",
    "tip.full": "Plné nahrání: všechna slova a tombstoneny tohoto jazyka "
                "(pro nový nebo obnovený server).",
    "tip.sync": "URL serveru a synchronizační token",
    "tip.conflicts": "Prohlédnout archiv poražených verzí a obnovit vybranou.",
    # status filter
    "status.all": "Vše",
    "status.all.tip": "Zobrazit všechna slova (bez filtru)",
    "status.filter.tip": "Zobrazit jen slova se stavem «{label}»",
    "menu.status.item": "Stav",
    # status bar
    "bar.found": "Nalezeno: {n}",
    "bar.shown": " (zobrazeno {n})",
    "bar.filter": " — filtr: {label}",
    "bar.status_saved": "Stav «{label}» uložen",
    "bar.select_for_status": "Vyberte slovo v seznamu pro změnu stavu "
                             "(Ctrl+1/2/3).",
    "bar.exported": "Exportováno {n} slov",
    "bar.imported": "Importováno {n} slov",
    "bar.syncing": "⏳ Synchronizace…",
    # page messages
    "msg.select_word_edit": "Vyberte slovo k úpravě.",
    "msg.delete.title": "Smazat?",
    "msg.delete.body": "Opravdu smazat toto slovo?",
    "msg.select_word_check": "Vyberte slovo ke kontrole.",
    "msg.ok.title": "✅ V pořádku",
    "msg.ok.body": "«{word}» — v pořádku.{incomplete}",
    "msg.incomplete_dict": "\n\n⚠ Slovník pro kontrolu pravopisu není k "
                           "dispozici — kontrola proběhla jen podle pravidel.",
    "msg.incomplete_title_suffix": " — neúplná kontrola",
    "msg.export.title": "Export CSV",
    "msg.import.title": "Import CSV",
    "msg.csv_filter": "CSV (*.csv)",
    "msg.export.default": "slovnik.csv",
    # full upload
    "full.title": "Nahrát vše na server?",
    "full.body": "Bude odesláno:\n• {live} slov\n• {tombstones} tombstonenů\n"
                 "• {pending} změn ve frontě\n\n"
                 "Použijte pro nový nebo obnovený server. Novější verze na "
                 "serveru zůstanou (LWW) a konflikty se archivují.",
    # sync worker results
    "sync.pull.ok": "⬇ Pull: přijato {pulled}, aplikováno {applied}",
    "sync.full.ok": "⬆⬆ Nahráno vše: {pushed}",
    "sync.push.ok": "⬆ Push: odesláno {pushed}",
    "sync.push.conflicts": ", převzato ze serveru {n}",
    "sync.error": "❌ Synchronizace: {error}",
    "sync.pending": " (čeká ještě {n})",
    "sync.needs_full": " — nejdřív «Nahrát vše»",
    # dialog (word editor)
    "dlg.add_title": "Přidat slovo",
    "dlg.edit_title": "Upravit slovo",
    "dlg.uk": "🇺🇦 Ukrajinsky:",
    "dlg.ru": "🇷🇺 Rusky:",
    "dlg.pos": "Slovní druh:",
    "dlg.note": "Poznámka:",
    "dlg.status": "Stav:",
    "dlg.check": "🔍 Zkontrolovat {title}",
    "dlg.ok_body": "«{word}» — v pořádku.",
    "dlg.required": "Pole «{title}» je povinné.",
    "dlg.warnings_title": "Možné chyby",
    "dlg.warnings_body": "Nalezeny možné chyby:\n\n{lines}\n\nPřesto uložit?",
    "dlg.save_error_title": "Chyba",
    "dlg.save_error": "Uložení se nepovedlo: {error}",
    # check report
    "check.title": "Kontrola českého záznamu",
    "check.apply": "✔ Použít opravu",
    "check.close": "Zavřít",
    "check.checked": "Zkontrolováno: «{target}»",
    "check.result": "Výsledek kontroly:",
    "check.clean": "✅ Žádné problémy — záznam vypadá dobře.",
    "check.fix": "Oprava: «{suggestion}»",
    # conflict archive
    "conflict.title": "Archiv konfliktů",
    "conflict.restore": "↩ Obnovit vybrané",
    "conflict.note": "Obnovení vytvoří/aktualizuje aktivní slovo z vybrané "
                     "verze (jako nová místní úprava, takže se pošle při "
                     "dalším Push).",
    "conflict.empty": "Archiv je prázdný — žádné konflikty.",
    "conflict.reason": "Důvod:",
    "conflict.time": "Čas:",
    "conflict.status_missing": "stav: — (v záznamu není)",
    "conflict.no_headword": "Záznam nemá hlavní slovo.",
    "conflict.restore_title": "Obnovit verzi?",
    "conflict.restore_body": "Obnovit «{head}» z archivu?\n\n"
                             "Aktuální aktivní verze bude nahrazena touto "
                             "(jako nová místní úprava).",
    "conflict.error_title": "Chyba",
    "conflict.restore_failed": "Obnovení se nepovedlo: {error}",
    "conflict.done_title": "Hotovo",
    "conflict.restored": "«{head}» obnoveno. Nezapomeňte Push.",
    "conflict.reason.push_conflict": "Vyhrála verze ze serveru (LWW)",
    "conflict.reason.push_lost_local": "Vaše verze prohrála Push",
    "conflict.reason.push_conflict_pending_local":
        "Verze ze serveru, ale vaše úprava je novější (zůstala ve frontě)",
    "conflict.reason.pull_overwrite": "Vaše verze byla přepsána Pull",
    "conflict.reason.pull_kept_local":
        "Verze ze serveru přeskočena (Pull = vyhrává zařízení)",
    # sync settings dialog
    "sync.title": "Synchronizace — server",
    "sync.url": "URL serveru:",
    "sync.token": "Token:",
    "sync.token_hint": "Bearer token z /opt/slovnik-sync/.env",
    "sync.intro": "Kontrola ukáže, zda server odpovídá, zda je token přijat "
                  "a které jazyky synchronizuje.",
    "sync.test": "📡 Ověřit připojení",
    "sync.note": "⬇ Pull — neodeslané místní úpravy tohoto zařízení mají "
                 "přednost (a zůstávají ve frontě).\n"
                 "⬆ Push — konflikt řeší LWW: vyhrává novější verze, poražená "
                 "se ukládá do archivu «📚 Konflikty».\n"
                 "⬆⬆ Nahrát vše — pro nový/obnovený server.",
    "sync.fill_first": "⚠ Nejprve vyplňte URL a token.",
    "sync.testing": "⏳ Kontroluji…",
    "sync.legacy": "✅ Server odpovídá, ale je to starší verze (bez "
                   "/sync/info): anglická synchronizace není dostupná.",
    "sync.unsupported_lang": "⚠ Server nepodporuje jazyk «{lang}» — "
                             "aktualizujte server.",
    "sync.ok": "✅ Spojení OK — protokol {protocol}, na serveru {count} slov "
               "({lang}).",
    "sync.err.401": "❌ Server odpověděl 401 — neplatný token. Zkopírujte "
                    "SLOVNIK_TOKEN z /opt/slovnik-sync/.env bez «Bearer».",
    "sync.err.unreachable": "❌ Nepodařilo se připojit. Zkontrolujte: Tailscale "
                            "běží na tomto PC, URL a port jsou správné "
                            "(…ts.net:8445), server běží.",
    "sync.err.503": "❌ 503 — na serveru není nastaven SLOVNIK_TOKEN "
                    "(fail closed).",
    "sync.err.not_json": "❌ Odpověď nevypadá jako sync-server. Možná URL "
                         "ukazuje na jinou službu (proxy, captive portal).",
    # issue kinds (analyzer findings)
    "kind.spelling": "pravopis",
    "kind.reflexive": "se/si",
    "kind.preposition": "předložka",
    "kind.alphabet": "abeceda",
    "kind.status": "stav",
    "kind.duplicate": "duplikát",
    "kind.whitespace": "mezery",
    "kind.translation": "překlad",
}

# ---------------------------------------------------------------------------
# English (🇬🇧 tab)
# ---------------------------------------------------------------------------
_EN: dict[str, str] = {
    "window.title": "Slovník — English ↔ uk/ru",
    "tab.cs": "🇨🇿 Čeština",
    "tab.en": "🇬🇧 English",
    "menu.view": "&View",
    "menu.status": "&Status",
    "menu.topmost": "📌 Always on top",
    "menu.topmost.tip": "Keep the window above every other program (Ctrl+T). "
                        "The setting is remembered.",
    "topmost.on": "📌 Always on top: on",
    "topmost.off": "📌 Always on top: off",
    "toolbar.topmost": "On top",
    "search.placeholder": "🔍 Search: {title} / uk / ru…  (Ctrl+F)",
    "lang.nom.cs": "Czech",
    "lang.nom.en": "English",
    "lang.acc.cs": "Czech",
    "lang.acc.en": "English",
    "btn.add": "➕ Add (Ctrl+N)",
    "btn.edit": "✏️ Edit (Enter)",
    "btn.delete": "🗑️ Delete (Del)",
    "btn.check": "✅ Check",
    "btn.import": "📥 Import CSV",
    "btn.export": "📤 Export CSV",
    "btn.more": "⬇ Show more…",
    "btn.pull": "⬇ Pull",
    "btn.push": "⬆ Push",
    "btn.full": "⬆⬆ Upload all…",
    "btn.sync": "🔗 Sync…",
    "btn.conflicts": "📚 Conflicts",
    "tip.pull": "Fetch changes from the server.\n"
                "Unpushed local edits of this device win and stay queued "
                "(nothing is lost).",
    "tip.push": "Send changes to the server.\n"
                "Conflicts are resolved by LWW (newest wins); the losing "
                "version is kept in the conflict archive.",
    "tip.full": "Full upload: every word and tombstone of this language "
                "(for a new or restored server).",
    "tip.sync": "Server URL and sync token",
    "tip.conflicts": "Browse the archive of losing versions and restore one.",
    "status.all": "All",
    "status.all.tip": "Show all words (no filter)",
    "status.filter.tip": "Show only words with status “{label}”",
    "menu.status.item": "Status",
    "bar.found": "Found: {n}",
    "bar.shown": " (showing {n})",
    "bar.filter": " — filter: {label}",
    "bar.status_saved": "Status “{label}” saved",
    "bar.select_for_status": "Select a word in the list to change its status "
                             "(Ctrl+1/2/3).",
    "bar.exported": "Exported {n} words",
    "bar.imported": "Imported {n} words",
    "bar.syncing": "⏳ Syncing…",
    "msg.select_word_edit": "Select a word to edit.",
    "msg.delete.title": "Delete?",
    "msg.delete.body": "Really delete this word?",
    "msg.select_word_check": "Select a word to check.",
    "msg.ok.title": "✅ Looks good",
    "msg.ok.body": "“{word}” — looks good.{incomplete}",
    "msg.incomplete_dict": "\n\n⚠ The spelling dictionary is not available — "
                           "only the rules were checked.",
    "msg.incomplete_title_suffix": " — incomplete check",
    "msg.export.title": "Export CSV",
    "msg.import.title": "Import CSV",
    "msg.csv_filter": "CSV (*.csv)",
    "msg.export.default": "slovnik.csv",
    "full.title": "Upload everything to the server?",
    "full.body": "This will send:\n• {live} words\n• {tombstones} tombstones\n"
                 "• {pending} queued changes\n\n"
                 "Use it for a new or restored server. Newer versions on the "
                 "server are kept (LWW) and conflicts are archived.",
    "sync.pull.ok": "⬇ Pull: received {pulled}, applied {applied}",
    "sync.full.ok": "⬆⬆ Uploaded everything: {pushed}",
    "sync.push.ok": "⬆ Push: sent {pushed}",
    "sync.push.conflicts": ", took {n} from the server",
    "sync.error": "❌ Sync: {error}",
    "sync.pending": " ({n} still pending)",
    "sync.needs_full": " — run “Upload all” first",
    "dlg.add_title": "Add word",
    "dlg.edit_title": "Edit word",
    "dlg.uk": "🇺🇦 Ukrainian:",
    "dlg.ru": "🇷🇺 Russian:",
    "dlg.pos": "Part of speech:",
    "dlg.note": "Note:",
    "dlg.status": "Status:",
    "dlg.check": "🔍 Check {title}",
    "dlg.ok_body": "“{word}” — looks good.",
    "dlg.required": "The “{title}” field is required.",
    "dlg.warnings_title": "Possible errors",
    "dlg.warnings_body": "Possible errors found:\n\n{lines}\n\nSave anyway?",
    "dlg.save_error_title": "Error",
    "dlg.save_error": "Could not save: {error}",
    "check.title": "Check of the English entry",
    "check.apply": "✔ Apply fix",
    "check.close": "Close",
    "check.checked": "Checked: “{target}”",
    "check.result": "Check result:",
    "check.clean": "✅ No problems — the entry looks good.",
    "check.fix": "Fix: “{suggestion}”",
    "conflict.title": "Conflict archive",
    "conflict.restore": "↩ Restore selected",
    "conflict.note": "Restoring creates/updates the active word from the "
                     "selected version (as a new local edit, so it is sent by "
                     "the next Push).",
    "conflict.empty": "The archive is empty — no conflicts.",
    "conflict.reason": "Reason:",
    "conflict.time": "Time:",
    "conflict.status_missing": "status: — (not in the record)",
    "conflict.no_headword": "The record has no headword.",
    "conflict.restore_title": "Restore this version?",
    "conflict.restore_body": "Restore “{head}” from the archive?\n\n"
                             "The current active version will be replaced by "
                             "it (as a new local edit).",
    "conflict.error_title": "Error",
    "conflict.restore_failed": "Could not restore: {error}",
    "conflict.done_title": "Done",
    "conflict.restored": "“{head}” restored. Don't forget Push.",
    "conflict.reason.push_conflict": "Server version won (LWW)",
    "conflict.reason.push_lost_local": "Your version lost the Push",
    "conflict.reason.push_conflict_pending_local":
        "Server version, but your edit is newer (still queued)",
    "conflict.reason.pull_overwrite": "Your version was overwritten by Pull",
    "conflict.reason.pull_kept_local":
        "Server version skipped (Pull = the device wins)",
    "sync.title": "Sync — server",
    "sync.url": "Server URL:",
    "sync.token": "Token:",
    "sync.token_hint": "Bearer token from /opt/slovnik-sync/.env",
    "sync.intro": "The check shows whether the server answers, whether the "
                  "token is accepted and which languages it syncs.",
    "sync.test": "📡 Test connection",
    "sync.note": "⬇ Pull — unpushed local edits of this device win (and stay "
                 "queued).\n"
                 "⬆ Push — conflicts are resolved by LWW: the newer version "
                 "wins, the loser goes to the “📚 Conflicts” archive.\n"
                 "⬆⬆ Upload all — for a new/restored server.",
    "sync.fill_first": "⚠ Fill in the URL and the token first.",
    "sync.testing": "⏳ Checking…",
    "sync.legacy": "✅ The server answers, but it is an older version "
                   "(without /sync/info): English sync is unavailable.",
    "sync.unsupported_lang": "⚠ The server does not support the “{lang}” "
                             "language — update the server.",
    "sync.ok": "✅ Connection OK — protocol {protocol}, {count} words on the "
               "server ({lang}).",
    "sync.err.401": "❌ The server answered 401 — wrong token. Copy "
                    "SLOVNIK_TOKEN from /opt/slovnik-sync/.env without "
                    "“Bearer”.",
    "sync.err.unreachable": "❌ Could not connect. Check that Tailscale runs "
                            "on this PC, the URL and port are right "
                            "(…ts.net:8445) and the server is up.",
    "sync.err.503": "❌ 503 — SLOVNIK_TOKEN is not set on the server "
                    "(fail closed).",
    "sync.err.not_json": "❌ The answer does not look like a sync server. The "
                         "URL may point at another service (proxy, captive "
                         "portal).",
    "kind.spelling": "spelling",
    "kind.reflexive": "se/si",
    "kind.preposition": "preposition",
    "kind.alphabet": "alphabet",
    "kind.status": "status",
    "kind.duplicate": "duplicate",
    "kind.whitespace": "whitespace",
    "kind.translation": "translation",
}

STRINGS: dict[str, dict[str, str]] = {"cs": _CS, "en": _EN}

#: Colour marker + label of each status code, per interface language.
STATUS_LABELS: dict[str, dict[str, str]] = {
    "cs": {"unknown": "🔴 Nevím", "learning": "🟡 Tak nějak",
           "known": "🟢 Umím"},
    "en": {"unknown": "🔴 Don't know", "learning": "🟡 Getting there",
           "known": "🟢 Know it"},
}


def _table(lang: str) -> dict[str, str]:
    return STRINGS.get(lang) or STRINGS["cs"]


def tr(lang: str, key: str, **kwargs) -> str:
    """Text ``key`` in ``lang`` (Czech when the key/language is unknown)."""
    text = _table(lang).get(key)
    if text is None:
        text = _CS.get(key, key)
    return text.format(**kwargs) if kwargs else text


def status_label(lang: str, code: str) -> str:
    """Human label of a status code in the interface language."""
    labels = STATUS_LABELS.get(lang) or STATUS_LABELS["cs"]
    return labels[normalize_status(code)]


def status_marker(code: str) -> str:
    """Colour marker shown before a word (🔴 / 🟡 / 🟢)."""
    return STATUS_EMOJI[normalize_status(code)]


def status_choices(lang: str) -> list[tuple[str, str]]:
    """``(code, label)`` pairs in cycle order — for combos and menus."""
    return [(code, status_label(lang, code)) for code in STATUSES]


def all_label(lang: str) -> str:
    """Label of the "no status filter" button."""
    return tr(lang, "status.all")


def kind_label(lang: str, kind: str) -> str:
    """Human name of an analyzer finding kind."""
    return tr(lang, f"kind.{kind}")


__all__ = [
    "STATUS_LABELS",
    "STRINGS",
    "all_label",
    "kind_label",
    "status_choices",
    "status_label",
    "status_marker",
    "tr",
]
