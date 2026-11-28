"""Testergebnisse über ein Google-Formular abgleichen – die Tester brauchen kein Konto.

Einmal einrichten (nur der Projektinhaber, mit Google-Konto):
  1. Ein Google-Formular mit diesen Fragen (Kurzantwort; „Beschreibung“ als Absatz): Tester, Testpunkt, Funktion,
     Ergebnis, Beschreibung, Daten. Nötig sind nur „Testpunkt“ und „Daten“; die anderen machen die Tabelle lesbar.
     In den Einstellungen: keine Anmeldung verlangen, keine E-Mail-Adressen sammeln.
  2. Antworten → „In Google Tabellen ansehen“ (verknüpfte Tabelle); dort Datei → Freigeben → Im Web veröffentlichen →
     das Antwortblatt als CSV (oder die Tabelle für „Jeder mit dem Link“ lesbar freigeben).
  3. Den Link zum Ausfüllen des Formulars („Senden“ → Link) und den Link der Tabelle in testing/config.json im Repo
     eintragen (oder in Leeroyzan auf der Seite Tests unter „Formular einrichten …“).

Leeroyzan liest die Felder des Formulars selbst aus der Seite (FB_PUBLIC_LOAD_DATA_) und schickt jedes neue oder
geänderte Ergebnis als eine Antwort. Gelesen wird die veröffentlichte Tabelle; je Tester und Testpunkt gilt die neueste
Zeile. Ein Tester ist sein Name (ohne Groß-/Kleinschreibung) – so passen auch zwei PCs desselben Testers zusammen.
Hinweis: Google aktualisiert eine im Web veröffentlichte Tabelle nur alle paar Minuten.
"""
from __future__ import annotations

import csv
import io
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from .constants import USER_AGENT
from .github import open_url
from .i18n import tr
from .testcatalog import CASES, case_text
from .testplan import STATUSES, clean_result, merge_newer, status_name

GOOGLE_HOSTS = {"docs.google.com", "forms.gle"}
FIELD_TITLES = {
    "tester": ("tester", "name"),
    "case": ("testpunkt", "test point", "testpoint", "test-id", "id"),
    "func": ("funktion", "function"),
    "result": ("ergebnis", "result"),
    "note": ("beschreibung", "description", "notiz", "note"),
    "data": ("daten", "data"),
}
REQUIRED = ("case", "data")
FORM_DAYS = 1                       # so lange gelten die gelesenen Felder, dann wird das Formular neu gelesen


class FormError(Exception):
    """Formular oder Tabelle passen nicht – die Meldung ist für den Tester gedacht."""


def google_url(url: str) -> bool:
    try:
        host = urllib.parse.urlparse(url.strip()).hostname or ""
    except ValueError:
        return False
    return host in GOOGLE_HOSTS and url.strip().startswith("https://")


def tester_key(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip()).casefold()


# ----- Formular ------------------------------------------------------------------------------- #
def _http_get(url: str) -> tuple[str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "de,en"})
    with open_url(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace"), r.geturl()


def _http_post(url: str, data: dict) -> int:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode("utf-8"), method="POST",
                                 headers={"User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded"})
    with open_url(req, timeout=20) as r:
        r.read()
        return r.status


def parse_form_page(html: str, url: str) -> dict:
    """Aus der Seite zum Ausfüllen: Ziel der Antworten und die Feld-IDs (entry.N) der bekannten Fragen."""
    if (urllib.parse.urlparse(url).hostname or "") == "accounts.google.com" or "ServiceLogin" in url:
        raise FormError(tr("Das Formular verlangt eine Google-Anmeldung – in den Einstellungen des Formulars ausschalten."))
    m = re.search(r"FB_PUBLIC_LOAD_DATA_\s*=\s*(\[.*?\]);\s*</script>", html, re.S)
    if not m:
        raise FormError(tr("Das ist keine Seite eines Google-Formulars (Link zum Ausfüllen nehmen: „Senden“ → Link)."))
    try:
        data = json.loads(m.group(1))
        items = data[1][1] or []
    except (ValueError, IndexError, TypeError):
        raise FormError(tr("Das Google-Formular ließ sich nicht lesen.")) from None
    entries: dict[str, int] = {}
    for it in items:
        if not (isinstance(it, list) and len(it) > 4 and isinstance(it[1], str) and isinstance(it[4], list) and it[4]):
            continue
        first = it[4][0]
        if not (isinstance(first, list) and first and isinstance(first[0], int)):
            continue
        title = re.sub(r"[\s*:]+$", "", it[1].strip()).casefold()
        for key, names in FIELD_TITLES.items():
            if key not in entries and title in names:
                entries[key] = first[0]
    missing = [k for k in REQUIRED if k not in entries]
    if missing:
        raise FormError(tr("Im Formular fehlen die Fragen „Testpunkt“ und „Daten“ (genau so benannt)."))
    m2 = re.search(r"/forms/d/e/([\w-]+)/", url)
    if not m2:
        raise FormError(tr("Das ist keine Seite eines Google-Formulars (Link zum Ausfüllen nehmen: „Senden“ → Link)."))
    return {"action": f"https://docs.google.com/forms/d/e/{m2.group(1)}/formResponse", "entries": entries, "at": int(time.time())}


def form_info(url: str, get=_http_get) -> dict:
    if not google_url(url):
        raise FormError(tr("Der Formular-Link muss zu docs.google.com oder forms.gle gehen."))
    try:
        html, final = get(url.strip())
    except urllib.error.HTTPError as e:
        raise FormError(tr("Google antwortet mit HTTP {0} – ist das Formular veröffentlicht und nimmt Antworten an?", e.code)) from None
    except (urllib.error.URLError, OSError) as e:
        raise FormError(tr("Google ist nicht erreichbar: {0}", getattr(e, "reason", e))) from None
    return parse_form_page(html, final)


def result_fields(info: dict, cid: str, r: dict, name: str, rnd: str, lang: str = "de") -> dict:
    """Eine Antwort fürs Formular: die bekannten Fragen, die Daten als JSON."""
    case = next((c for c in CASES if c["id"] == cid), None)
    values = {
        "tester": name,
        "case": cid,
        "func": case_text(case, lang)[0] if case else "",
        "result": status_name(r["s"], lang),
        "note": r["note"],
        "data": json.dumps({"r": rnd, "s": r["s"], "t": r["t"], "v": r.get("v", ""), "game": r.get("game", ""), "n": name},
                           ensure_ascii=False, separators=(",", ":")),
    }
    return {f"entry.{eid}": values[key] for key, eid in info["entries"].items()}


def send_result(info: dict, fields: dict, post=_http_post) -> None:
    try:
        status = post(info["action"], fields)
    except urllib.error.HTTPError as e:
        raise FormError(tr("Google hat die Antwort abgelehnt (HTTP {0}). Sind alle Fragen Kurzantwort/Absatz und keine Pflichtfragen "
                           "außer Testpunkt und Daten?", e.code)) from None
    except (urllib.error.URLError, OSError) as e:
        raise FormError(tr("Google ist nicht erreichbar: {0}", getattr(e, "reason", e))) from None
    if status and status >= 400:
        raise FormError(tr("Google hat die Antwort abgelehnt (HTTP {0}). Sind alle Fragen Kurzantwort/Absatz und keine Pflichtfragen "
                           "außer Testpunkt und Daten?", status))


# ----- Tabelle -------------------------------------------------------------------------------- #
def sheet_csv_url(url: str) -> str:
    """Link der Tabelle -> CSV: veröffentlichte Tabelle (…/d/e/…/pub…) oder freigegebene (…/d/<ID>/edit#gid=N)."""
    url = url.strip()
    if not google_url(url):
        raise FormError(tr("Der Tabellen-Link muss zu docs.google.com gehen."))
    if "/spreadsheets/d/e/" in url:
        base = re.sub(r"/pubhtml", "/pub", url.split("#")[0])
        parts = urllib.parse.urlsplit(base)
        q = dict(urllib.parse.parse_qsl(parts.query))
        q["output"] = "csv"
        return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(q)))
    m = re.search(r"/spreadsheets/d/([\w-]+)", url)
    if not m:
        raise FormError(tr("Das ist kein Link auf eine Google-Tabelle."))
    gid = re.search(r"[#&?]gid=(\d+)", url)
    return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv" + (f"&gid={gid.group(1)}" if gid else "")


def _col(header: list[str], key: str) -> int:
    names = FIELD_TITLES[key]
    for i, h in enumerate(header):
        if re.sub(r"[\s*:]+$", "", h.strip()).casefold() in names:
            return i
    return -1


def parse_sheet(text: str, rnd: str) -> dict[str, dict]:
    """Antworten aus der Tabelle: je Tester (Schlüssel = Name klein) {"name", "results": {Testpunkt: Ergebnis}}.
    Je Tester und Testpunkt gilt das neueste Ergebnis; Zeilen anderer Runden zählen nicht."""
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    if not rows:
        return {}
    header = rows[0]
    c_case, c_data, c_note, c_name = (_col(header, k) for k in ("case", "data", "note", "tester"))
    if c_case < 0 or c_data < 0:
        raise FormError(tr("In der Tabelle fehlen die Spalten „Testpunkt“ und „Daten“ – ist es das Antwortblatt des Formulars?"))
    out: dict[str, dict] = {}
    for row in rows[1:]:
        if len(row) <= max(c_case, c_data):
            continue
        try:
            d = json.loads(row[c_data])
        except ValueError:
            continue
        if not isinstance(d, dict) or (d.get("r") and str(d["r"]) != rnd) or d.get("s") not in STATUSES:
            continue
        name = (row[c_name] if 0 <= c_name < len(row) else "") or str(d.get("n") or "")
        key = tester_key(name)
        if not key:
            continue
        note = row[c_note] if 0 <= c_note < len(row) else str(d.get("note") or "")
        r = clean_result({"s": d["s"], "t": d.get("t"), "note": note, "v": d.get("v"), "game": d.get("game")})
        cid = row[c_case].strip()
        if not r or not re.fullmatch(r"[a-z]+-\d+", cid):
            continue
        e = out.setdefault(key, {"name": name.strip(), "results": {}})
        if cid not in e["results"] or r["t"] >= e["results"][cid]["t"]:
            e["results"][cid] = r
            e["name"] = name.strip() or e["name"]
    return out


def read_sheet(url: str, rnd: str, get=_http_get) -> dict[str, dict]:
    try:
        text, _ = get(sheet_csv_url(url))
    except urllib.error.HTTPError as e:
        raise FormError(tr("Die Tabelle ließ sich nicht lesen (HTTP {0}) – ist sie im Web veröffentlicht oder für jeden mit "
                           "dem Link lesbar?", e.code)) from None
    except (urllib.error.URLError, OSError) as e:
        raise FormError(tr("Google ist nicht erreichbar: {0}", getattr(e, "reason", e))) from None
    if text.lstrip().startswith("<"):
        raise FormError(tr("Die Tabelle ließ sich nicht lesen – ist sie im Web veröffentlicht oder für jeden mit dem Link lesbar?"))
    return parse_sheet(text, rnd)


# ----- Abgleich ------------------------------------------------------------------------------- #
def sync_form(store: dict, name: str, form_url: str, sheet_url: str, lang: str = "de", get=_http_get, post=_http_post) -> dict:
    """Neue und geänderte eigene Ergebnisse ans Formular schicken, dann alle aus der Tabelle lesen.
    Ändert store; Ergebnis: {"testers", "sent", "noname": bool}."""
    me = tester_key(name)
    sent_at = store.setdefault("sent", {})
    sent = 0
    if me and store["mine"]:
        todo = [(cid, r) for cid, r in sorted(store["mine"].items()) if r["t"] > int(sent_at.get(cid) or 0)]
        if todo:
            info = store.get("form") or {}
            if info.get("url") != form_url or time.time() - int(info.get("at") or 0) > FORM_DAYS * 86400:
                info = dict(form_info(form_url, get), url=form_url)
                store["form"] = info
            for cid, r in todo:
                send_result(info, result_fields(info, cid, r, name.strip(), store["round"], lang), post)
                sent_at[cid] = r["t"]
                sent += 1
    testers = read_sheet(sheet_url, store["round"], get)
    if me and me in testers:                                       # eigene Zeilen (anderer PC): der neuere Stand gewinnt
        mine = testers.pop(me)["results"]
        store["mine"] = merge_newer(store["mine"], mine)
        for cid, r in mine.items():
            sent_at[cid] = max(int(sent_at.get(cid) or 0), r["t"])
    store["others"] = {f"form:{k}": {"name": v["name"], "results": v["results"]} for k, v in testers.items()}
    store["synced"] = int(time.time())
    return {"testers": len(testers) + (1 if store["mine"] else 0), "sent": sent, "noname": not me}
