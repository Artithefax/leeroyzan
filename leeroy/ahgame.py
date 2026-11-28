"""Auktionshaus im Spiel: Prices.lua für das Load-on-Demand-Addon Leeroylink_Prices.

Leeroylink braucht dafür kein Auctionator im Spiel: Leeroyzan liest dessen SavedVariables (und die Preise, die
Freunde geteilt haben) und schreibt einen kompakten Auszug, den Leeroylink beim Login im Hintergrund lädt –
für Tooltips, das Auktionshaus-Fenster, die Hilfe am Auktionshaus und die Verkaufshilfe am Händler.

Inhalt (global LeeroylinkAH):
    v, at (Zeitpunkt), day0 (Zeitstempel von Auctionators Tag 0), locale, by = {Namen von Freunden},
    realms = {[Realm] = {[ID] = "Preis:Ø14:Trend%:Tag:Anzahl:von:t1,t2,…,t14"}}
        Trend leer, wenn es nichts zum Vergleichen gibt; von = Nummer in by, 0 = Auctionator;
        t1…t14 = Tiefstpreis der letzten 14 Tage bis „Tag“ (0 = nicht gesehen), nur bei Gegenständen der letzten 30 Tage
    items = {[ID] = "Name|Qualität|Klasse|Mindeststufe|Gegenstandsstufe|Händlerpreis"}
"""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

from .ahshare import load_shared, shared_path
from .auction import (AUC_DAY0, auction_row, auctionator_savedvariables, item_details, load_auctionator,
                      with_shared_prices)
from .config import write_text_atomic
from .linkaddon import installed_link_dir
from .linkdata import lua_string
from .lua import LINK_ADDON
from .questdb import QuestDBError, game_locale, load_questdb, load_reward_data, rewards_file
from .wow import parse_toc

AH_ADDON = "Leeroylink_Prices"
AH_FILE = "Prices.lua"
AH_FORMAT = 1
MAX_ITEMS = 12000          # je Realm, die zuletzt gesehenen zuerst
MAX_REALMS = 4             # die Realms mit den neuesten Preisen (Leeroylink nimmt ohnehin nur einen)
HIST_DAYS = 14
HIST_RECENT = 30           # Verlauf nur für Gegenstände, die in den letzten 30 Tagen im AH waren


def _clean(text) -> str:
    return str(text or "").replace("|", "/").replace("\n", " ").strip()


def ah_addon_toc(link_folder: Path) -> str:
    meta = parse_toc(link_folder / f"{LINK_ADDON}.toc")
    lines = [f"## Interface: {meta.get('interface') or '11507'}",
             "## Title: Leeroylink Prices",
             "## Notes: Auction house prices for Leeroylink (tooltips, auction house window, help at the auction house and at vendors), written by Leeroyzan from Auctionator and prices shared by friends. Loaded only when needed.",
             "## Notes-deDE: Auktionshaus-Preise fuer Leeroylink (Tooltips, Auktionshaus-Fenster, Hilfe am Auktionshaus und beim Haendler), von Leeroyzan aus Auctionator und geteilten Preisen geschrieben. Wird nur bei Bedarf geladen.",
             "## Author: Leeroyzan"]
    if meta.get("version"):
        lines.append(f"## Version: {meta['version']}")
    lines += ["## LoadOnDemand: 1", f"## Dependencies: {LINK_ADDON}", "## Category: Utility", "", AH_FILE, ""]
    return "\n".join(lines)


def _hist_text(r: dict, newest: int) -> str:
    last = r["last"]
    if not last or last < newest - HIST_RECENT:
        return ""
    lows = {d: lo for d, lo, _hi, _a in r["hist"]}
    vals = [int(lows.get(d, 0) or 0) for d in range(last - HIST_DAYS + 1, last + 1)]
    return ",".join(str(v) for v in vals) if any(vals[:-1]) else ""


def ah_digest(data: dict, qdb, cm: dict | None, state: dict, locale: str) -> dict:
    """{"by": [Namen], "realms": {Realm: {ID: Zeile}}, "items": {ID: Zeile}} – je Realm höchstens MAX_ITEMS."""
    by: list[str] = []
    realms: dict[str, dict[int, str]] = {}
    items: dict[int, str] = {}
    vendor = data.get("vendor") or {}
    picked: list[tuple[int, str, dict]] = []
    for realm in sorted(data.get("realms") or {}):
        best: dict[int, tuple[dict, str]] = {}
        for key, e in data["realms"][realm].items():
            if not isinstance(e, dict):
                continue
            r = auction_row(key, e, vendor)
            if r["id"] <= 0 or r["price"] <= 0:
                continue
            cur = best.get(r["id"])
            if cur is None or (r["last"], -r["price"]) > (cur[0]["last"], -cur[0]["price"]):
                best[r["id"]] = (r, key)
        if best:
            picked.append((max(r["last"] for r, _ in best.values()), realm, best))
    picked.sort(key=lambda x: (-x[0], x[1]))
    for newest, realm, best in sorted(picked[:MAX_REALMS], key=lambda x: x[1]):
        origin = (data.get("shared") or {}).get(realm) or {}
        out: dict[int, str] = {}
        for iid, (r, key) in sorted(best.items(), key=lambda kv: (-kv[1][0]["last"], kv[0]))[:MAX_ITEMS]:
            who = 0
            o = origin.get(key)
            if o and o.get("current") and o.get("by"):
                if o["by"] not in by:
                    by.append(o["by"])
                who = by.index(o["by"]) + 1
            chg = "" if r["change"] is None else str(int(round(r["change"] * 100)))
            out[iid] = f"{r['price']}:{int(round(r['avg']))}:{chg}:{r['last']}:{r['avail']}:{who}:{_hist_text(r, newest)}"
            if iid not in items:
                d = item_details(iid, qdb, cm, state, locale)
                sell = r["vendor"] or int(d.get("sell") or 0)
                items[iid] = "|".join([_clean(d["name"]), str(d["q"]), str(d["cls"]), str(int(d["req"] or 0)),
                                       str(int(d["ilvl"] or 0)), str(int(sell))])
        realms[realm] = out
    return {"by": by, "realms": realms, "items": items}


def ah_data_text(digest: dict, locale: str, src: str = "", now: float | None = None) -> str:
    at = int(now if now is not None else time.time())
    rows = []
    for realm, items in digest["realms"].items():
        rows.append("[%s]={" % lua_string(realm))
        rows += [f"[{iid}]={lua_string(text)}," for iid, text in items.items()]
        rows.append("},")
    meta = [f"[{iid}]={lua_string(text)}," for iid, text in digest["items"].items()]
    by = ",".join(lua_string(n) for n in digest["by"])
    return ("-- Prices.lua: geschrieben von Leeroyzan (" + _clean(src) + ", " + locale + ").\n"
            "-- Nicht von Hand ändern – Leeroyzan schreibt die Datei neu, wenn sich die Preise ändern.\n"
            f"LeeroylinkAH = {{\nv={AH_FORMAT},at={at},day0={int(AUC_DAY0.timestamp())},locale={lua_string(locale)},"
            f"src={lua_string(_clean(src))},by={{{by}}},\nrealms={{\n" + "\n".join(rows) + "\n},\nitems={\n"
            + "\n".join(meta) + "\n},\n}\n")


def ah_target(link_folder: Path) -> Path:
    folder = link_folder.parent / AH_ADDON
    folder.mkdir(parents=True, exist_ok=True)
    toc, text = folder / f"{AH_ADDON}.toc", ah_addon_toc(link_folder)
    try:
        same = toc.read_text(encoding="utf-8") == text
    except OSError:
        same = False
    if not same:
        write_text_atomic(toc, text, newline="\n")
    return folder / AH_FILE


def _stamp(path: Path | None) -> str:
    try:
        st = path.stat() if path else None
    except OSError:
        st = None
    return f"{st.st_size}:{int(st.st_mtime)}" if st else "-"


def write_ah_data(root: str, flavor: str, state: dict | None = None, days: int = 7, now: float | None = None) -> str:
    """Schreibt Prices.lua. Ergebnis: written | unchanged | missing (kein Leeroylink) | nodata (keine Preise)."""
    folder = installed_link_dir(root, flavor)
    if not folder:
        return "missing"
    files = auctionator_savedvariables(root, flavor)
    shared = shared_path(flavor)
    if not files and not shared.is_file():
        return "nodata"
    locale = game_locale(root, flavor)
    now = time.time() if now is None else now
    parts = [f"{p.parent.parent.name}={_stamp(p)}" for p in files]
    parts += [f"shared={_stamp(shared)}", f"rewards={_stamp(rewards_file(flavor))}", f"days={days}",
              f"day={int(now // 86400)}", locale, str(AH_FORMAT)]
    sig = "-- sig: " + hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:16]
    target = folder.parent / AH_ADDON / AH_FILE
    try:
        with target.open(encoding="utf-8", errors="replace") as f:
            if f.readline().strip() == sig:
                return "unchanged"
    except OSError:
        pass
    data = with_shared_prices(load_auctionator(root, flavor), load_shared(flavor), days, now)
    if not data.get("realms"):
        return "nodata"
    try:
        qdb = load_questdb(root, flavor)
    except (QuestDBError, OSError):
        qdb = None
    digest = ah_digest(data, qdb, load_reward_data(flavor), state or {}, locale)
    src = "Auctionator" + (f" + {len(digest['by'])} " + ("Freunde" if locale == "deDE" else "friends") if digest["by"] else "")
    write_text_atomic(ah_target(folder), sig + "\n" + ah_data_text(digest, locale, src, now), newline="\n")
    return "written"
