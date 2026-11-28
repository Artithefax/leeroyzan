"""Testen: Ergebnisse der Tester speichern, zusammenführen und als Text/Tabelle ausgeben.

Ein Ergebnis = ein Testpunkt von einem Tester: {"s": Status, "note": Beschreibung, "t": Zeitpunkt, "v": Leeroyzan-Version,
"game": Spielversion}. Status: ok (funktioniert), part (teilweise), fail (funktioniert nicht), skip (nicht getestet).

Abgeglichen wird über ein Google-Formular mit verknüpfter Tabelle (testform.py, die Tester brauchen kein Konto) oder,
solange keins eingerichtet ist, über ein GitHub-Issue je Testrunde (testsync.py). Die eigenen Ergebnisse liegen außerdem
lokal in Leeroyzan-Data/testing/<Runde>.json, damit Testen auch offline geht.
"""
from __future__ import annotations

import csv
import io
import json
import re
import time
from datetime import datetime
from pathlib import Path

from .config import config_dir, write_text_atomic
from .constants import APP_VERSION
from .testcatalog import CASES, area_name, case_text, needs_text

STATUSES = ("ok", "part", "fail", "skip")
STATUS_NAMES = {"ok": ("funktioniert", "works"), "part": ("teilweise", "partly"), "fail": ("funktioniert nicht", "does not work"),
                "skip": ("nicht getestet", "not tested")}
STATUS_MARK = {"ok": "✓", "part": "~", "fail": "✗", "skip": "–"}
STATUS_EMOJI = {"ok": "✅", "part": "🟡", "fail": "❌", "skip": "⏭️"}
MARKER = "<!-- leeroyzan-test:v1 -->"
RESULT_KIND = "leeroyzan-test"
RESULT_FORMAT = 1
MAX_NOTE = 1500
MAX_COMMENT = 65000                        # GitHub nimmt Kommentare bis 65 536 Zeichen


def default_round(version: str = APP_VERSION) -> str:
    """Testrunde einer Version: Haupt- und Nebennummer („2.8.0“ und „2.8.3“ testen gemeinsam „2.8“)."""
    m = re.match(r"(\d+)\.(\d+)", version or "")
    return f"{m.group(1)}.{m.group(2)}" if m else (version or "?")


def issue_title(rnd: str) -> str:
    return f"Leeroyzan-Test {rnd}"


def status_name(s: str, lang: str) -> str:
    n = STATUS_NAMES.get(s, (s, s))
    return n[0] if lang == "de" else n[1]


# ----- Lokaler Speicher ------------------------------------------------------------------- #
def store_path(rnd: str) -> Path:
    return config_dir() / "testing" / (re.sub(r"[^\w.-]+", "_", rnd) + ".json")


def empty_store(rnd: str) -> dict:
    return {"round": rnd, "mine": {}, "others": {}, "issue": 0, "comment": 0, "login": "", "synced": 0, "pushed": "",
            "sent": {}, "form": {}}


def load_store(rnd: str) -> dict:
    try:
        d = json.loads(store_path(rnd).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty_store(rnd)
    if not isinstance(d, dict):
        return empty_store(rnd)
    out = empty_store(rnd)
    out.update({k: d[k] for k in out if k in d})
    out["mine"] = clean_results(d.get("mine"))
    out["others"] = {str(k): v for k, v in (d.get("others") or {}).items() if isinstance(v, dict)}
    out["sent"] = {str(k): int(v) for k, v in (d.get("sent") or {}).items() if isinstance(v, (int, float))} \
        if isinstance(d.get("sent"), dict) else {}
    out["form"] = d["form"] if isinstance(d.get("form"), dict) else {}
    return out


def save_store(store: dict) -> None:
    p = store_path(store["round"])
    p.parent.mkdir(parents=True, exist_ok=True)
    write_text_atomic(p, json.dumps(store, ensure_ascii=False, indent=1))


def clean_result(r) -> dict | None:
    if not isinstance(r, dict) or r.get("s") not in STATUSES:
        return None
    try:
        t = int(r.get("t") or 0)
    except (TypeError, ValueError):
        return None
    if t <= 0:
        return None
    return {"s": r["s"], "note": str(r.get("note") or "")[:MAX_NOTE], "t": min(t, int(time.time()) + 300),
            "v": str(r.get("v") or "")[:20], "game": str(r.get("game") or "")[:30]}


def clean_results(raw) -> dict[str, dict]:
    known = {c["id"] for c in CASES}
    out = {}
    for cid, r in (raw or {}).items() if isinstance(raw, dict) else []:
        cid = str(cid)[:40]
        r = clean_result(r)
        if r and (cid in known or re.fullmatch(r"[a-z]+-\d+", cid)):
            out[cid] = r
    return out


def set_result(store: dict, cid: str, status: str, note: str, game: str = "", now: float | None = None) -> dict:
    r = {"s": status, "note": (note or "").strip()[:MAX_NOTE], "t": int(now or time.time()), "v": APP_VERSION, "game": game}
    store["mine"][cid] = r
    return r


def merge_newer(a: dict[str, dict], b: dict[str, dict]) -> dict[str, dict]:
    """Je Testpunkt das neuere Ergebnis (für denselben Tester auf zwei PCs)."""
    out = dict(a)
    for cid, r in b.items():
        if cid not in out or r["t"] > out[cid]["t"]:
            out[cid] = r
    return out


# ----- Übersicht ------------------------------------------------------------------------- #
def all_results(store: dict, me: str) -> dict[str, list[dict]]:
    """Je Testpunkt alle Ergebnisse: [{"who", "login", "mine", **Ergebnis}], neueste zuerst."""
    out: dict[str, list[dict]] = {}
    for cid, r in store["mine"].items():
        out.setdefault(cid, []).append({**r, "who": me or "?", "login": store.get("login", ""), "mine": True})
    for login, o in store["others"].items():
        if login == store.get("login"):
            continue
        for cid, r in clean_results(o.get("results")).items():
            out.setdefault(cid, []).append({**r, "who": o.get("name") or login, "login": login, "mine": False})
    for lst in out.values():
        lst.sort(key=lambda r: -r["t"])
    return out


def summary(store: dict, me: str) -> dict:
    res = all_results(store, me)
    testers = {store.get("login") or "me"} if store["mine"] else set()
    testers |= {k for k, o in store["others"].items() if clean_results(o.get("results")) and k != store.get("login")}
    fails = sum(1 for lst in res.values() if any(r["s"] == "fail" for r in lst))
    mine = sum(1 for r in store["mine"].values() if r["s"] != "skip")
    covered = sum(1 for c in CASES if any(r["s"] != "skip" for r in res.get(c["id"], [])))
    return {"total": len(CASES), "mine": mine, "covered": covered, "testers": len(testers), "fails": fails}


def case_state(results: list[dict]) -> str:
    """Gesamtstand eines Testpunkts: fail vor part vor ok; offen, wenn niemand getestet hat."""
    tested = [r["s"] for r in results if r["s"] != "skip"]
    if not tested:
        return "open"
    for s in ("fail", "part", "ok"):
        if s in tested:
            return s
    return "open"


# ----- GitHub: Kommentar und Issue -------------------------------------------------------- #
def _cell(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\r", "").replace("\n", "<br>")


def results_payload(store: dict, name: str) -> dict:
    return {"kind": RESULT_KIND, "v": RESULT_FORMAT, "round": store["round"], "name": name[:60], "app": APP_VERSION,
            "results": store["mine"]}


def comment_body(store: dict, name: str, login: str, lang: str = "de") -> str:
    """Kommentar eines Testers: lesbare Tabelle (für alle auf GitHub) und die Daten für Leeroyzan."""
    payload = json.dumps(results_payload(store, name), ensure_ascii=False, separators=(",", ":"))
    de = lang == "de"
    head = (f"{MARKER}\n### {'Ergebnisse von' if de else 'Results of'} **{_cell(name) or login}** (@{login})\n"
            f"Leeroyzan {APP_VERSION} · {datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n")
    tail = (f"\n<details><summary>{'Daten für Leeroyzan – nicht von Hand ändern' if de else 'Data for Leeroyzan – do not edit by hand'}"
            f"</summary>\n\n```json\n{payload}\n```\n</details>\n")
    rows = []
    by_id = {c["id"]: c for c in CASES}
    for cid, r in sorted(store["mine"].items(), key=lambda kv: (kv[0] not in by_id, kv[0])):
        c = by_id.get(cid)
        func = case_text(c, lang)[0] if c else cid
        area = area_name(c["area"], lang) if c else ""
        rows.append(f"| {STATUS_EMOJI.get(r['s'], '')} | {cid} | {_cell(area)} | {_cell(func)} | {status_name(r['s'], lang)} | "
                    f"{_cell(r['note'])} | {datetime.fromtimestamp(r['t']).strftime('%d.%m.%Y')} |")
    table = ("| | ID | " + ("Bereich | Funktion | Ergebnis | Beschreibung | Datum" if de else "Area | Function | Result | Description | Date")
             + " |\n|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n") if rows else ""
    body = head + table + tail
    if len(body) > MAX_COMMENT:                       # zu lang: nur die Daten
        body = head + ("_Tabelle zu lang – siehe Leeroyzan._\n" if de else "_Table too long – see Leeroyzan._\n") + tail
    return body


_JSON_BLOCK = re.compile(r"```json\s*(\{.*?\})\s*```", re.S)


def parse_comment(body: str) -> dict | None:
    """Die Daten aus einem Tester-Kommentar – None, wenn es keiner ist."""
    if not body or MARKER not in body:
        return None
    m = _JSON_BLOCK.search(body)
    if not m:
        return None
    try:
        d = json.loads(m.group(1))
    except ValueError:
        return None
    if not isinstance(d, dict) or d.get("kind") != RESULT_KIND or int(d.get("v") or 0) > RESULT_FORMAT:
        return None
    return {"name": str(d.get("name") or "")[:60], "round": str(d.get("round") or ""), "app": str(d.get("app") or "")[:20],
            "results": clean_results(d.get("results"))}


def issue_body(rnd: str, lang: str = "de") -> str:
    """Text des Issues einer Testrunde: worum es geht und alle Testpunkte als Tabelle."""
    de = lang == "de"
    intro = (f"Testrunde **{rnd}** von Leeroyzan. Getestet wird in Leeroyzan auf der Seite **Testen** – dort stehen alle "
             "Testpunkte, und jeder Tester trägt ein, ob die Funktion tut, was sie soll. Leeroyzan schreibt die Ergebnisse "
             "jedes Testers als eigenen Kommentar hierher und liest die der anderen.\n\n"
             if de else
             f"Test round **{rnd}** of Leeroyzan. Testing happens in Leeroyzan on the **Testing** page – it lists every test "
             "point, and every tester notes whether the function does what it should. Leeroyzan writes each tester's results "
             "as a comment of their own here and reads the others'.\n\n")
    head = ("| ID | Bereich | Funktion | Test | Erwartet | Voraussetzung |\n" if de else
            "| ID | Area | Function | Test | Expected | Needs |\n") + "|---|---|---|---|---|---|\n"
    rows = []
    for c in CASES:
        func, test, expect = case_text(c, lang)
        rows.append(f"| {c['id']} | {_cell(area_name(c['area'], lang))} | {_cell(func)} | {_cell(test)} | {_cell(expect)} | "
                    f"{_cell(needs_text(c['needs'], lang))} |")
    return intro + head + "\n".join(rows) + "\n"


# ----- Tabelle zum Verteilen -------------------------------------------------------------- #
def csv_table(store: dict, me: str, lang: str = "de") -> str:
    """Alle Testpunkte als Tabelle (Excel: Semikolon): je Ergebnis eine Zeile, ungetestete Punkte mit leeren Feldern."""
    de = lang == "de"
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["ID", "Bereich" if de else "Area", "Funktion" if de else "Function", "Test", "Erwartet" if de else "Expected",
                "Voraussetzung" if de else "Needs", "Tester", "Datum" if de else "Date", "Ergebnis" if de else "Result",
                "Tut die Funktion, was sie soll? (Beschreibung)" if de else "Does the function do what it should? (description)",
                "Leeroyzan"])
    res = all_results(store, me)
    for c in CASES:
        func, test, expect = case_text(c, lang)
        base = [c["id"], area_name(c["area"], lang), func, test, expect, needs_text(c["needs"], lang)]
        lst = res.get(c["id"]) or []
        if not lst:
            w.writerow(base + ["", "", "", "", ""])
        for r in lst:
            w.writerow(base + [r["who"], datetime.fromtimestamp(r["t"]).strftime("%d.%m.%Y"), status_name(r["s"], lang),
                               r["note"], r.get("v", "")])
    return buf.getvalue()
