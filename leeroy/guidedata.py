"""Wachposten im Spiel: Guide.lua für das Load-on-Demand-Addon Leeroylink_Guide.

Leeroylink lädt die Datei erst, wenn man das Wachposten-Menü öffnet. Inhalt: die Kategorien (in der Sprache des
Spiels, die andere Sprache als Suchwort) und je Kategorie die Fundorte als kompakter Text
„Name|Titel|UiMapID|x|y|Seite“ (x, y in Prozent, Seite A, H, AH oder leer).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .config import write_text_atomic
from .i18n import TRANSLATIONS
from .linkaddon import installed_link_dir
from .linkdata import lua_string
from .lua import LINK_ADDON
from .mapdata import GUIDE_GROUPS, ZoneIndex, guide_index, npc_spawns, object_spawns, read_questie_zone_maps
from .questdb import QuestDBError, find_questie_toc, game_locale, load_questdb
from .wow import parse_toc

GUIDE_ADDON = "Leeroylink_Guide"
GUIDE_FILE = "Guide.lua"
GUIDE_FORMAT = 1


def _lua(text: str) -> str:
    return lua_string(text)


def _clean(text: str) -> str:
    return str(text or "").replace("|", "/").replace("\n", " ").strip()


def guide_addon_toc(link_folder: Path) -> str:
    meta = parse_toc(link_folder / f"{LINK_ADDON}.toc")
    lines = [f"## Interface: {meta.get('interface') or '11507'}",
             "## Title: Leeroylink Guide",
             "## Notes: Trainers, vendors and services on every map for the guards menu of Leeroylink, written by Leeroyzan from QuestieDB. Loaded only when needed.",
             "## Notes-deDE: Lehrer, Haendler und Dienste auf jeder Karte fuer das Wachposten-Menue von Leeroylink, von Leeroyzan aus QuestieDB geschrieben. Wird nur bei Bedarf geladen.",
             "## Author: Leeroyzan"]
    if meta.get("version"):
        lines.append(f"## Version: {meta['version']}")
    lines += ["## LoadOnDemand: 1", f"## Dependencies: {LINK_ADDON}", "## Category: Utility", "", GUIDE_FILE, ""]
    return "\n".join(lines)


def guide_entries(db, idx: ZoneIndex, locale: str) -> dict[str, list[str]]:
    """Je Kategorie die Fundorte als Text (beide Fraktionen; Leeroylink nimmt nur die eigene)."""
    out: dict[str, list[str]] = {}
    for key, refs in guide_index(db).items():
        rows: list[str] = []
        seen = set()
        for kind, eid in refs:
            if kind == "npc":
                r = db.row("Npc", eid, 20) or {}
                side = r.get(13) if isinstance(r.get(13), str) else ""
                n = db.npc(eid, locale) or {}
                name, sub, spawns = n.get("name") or f"NPC {eid}", n.get("sub") or "", npc_spawns(db, eid)
            else:
                side, sub, spawns = "", "", object_spawns(db, eid)
                name = ("Briefkasten" if locale == "deDE" else "Mailbox") if key == "service:mailbox" else db.obj_name(eid, locale)
            side = "".join(c for c in side.upper() if c in "AH")
            for area, pts in spawns.items():
                ui = idx.ui_for_area(area)
                if not ui:
                    continue
                for x, y in (pts[:1] if kind == "npc" else pts):
                    row = f"{_clean(name)}|{_clean(sub)}|{ui}|{x:.1f}|{y:.1f}|{side}"
                    if row not in seen:
                        seen.add(row)
                        rows.append(row)
        if rows:
            out[key] = rows
    return out


def guide_data_text(db, idx: ZoneIndex, locale: str) -> str:
    en = TRANSLATIONS.get("en", {})
    de = locale == "deDE"
    entries = guide_entries(db, idx, locale)
    groups = []
    for group, items in GUIDE_GROUPS:
        cells = []
        for key, name in items:
            if key in entries:
                label, other = (name, en.get(name, name)) if de else (en.get(name, name), name)
                cells.append("{%s,%s,%s}" % (_lua(key), _lua(label), _lua(other)))
        if cells:
            groups.append("{%s,{%s}}" % (_lua(group if de else en.get(group, group)), ",".join(cells)))
    rows = []
    for key in sorted(entries):
        rows.append("[%s]={%s}," % (_lua(key), ",".join(_lua(r) for r in entries[key])))
    return ("-- Guide.lua: geschrieben von Leeroyzan aus QuestieDB " + str(getattr(db, "version", "")) + " (" + locale + ").\n"
            "-- Nicht von Hand ändern – Leeroyzan schreibt die Datei neu, wenn sich QuestieDB ändert.\n"
            f"LeeroylinkGuide = {{\nv={GUIDE_FORMAT},src={_lua('QuestieDB ' + str(getattr(db, 'version', '')))},locale={_lua(locale)},\n"
            f"groups={{{','.join(groups)}}},\np={{\n" + "\n".join(rows) + "\n},\n}\n")


def guide_target(link_folder: Path) -> Path:
    folder = link_folder.parent / GUIDE_ADDON
    folder.mkdir(parents=True, exist_ok=True)
    toc, text = folder / f"{GUIDE_ADDON}.toc", guide_addon_toc(link_folder)
    try:
        same = toc.read_text(encoding="utf-8") == text
    except OSError:
        same = False
    if not same:
        write_text_atomic(toc, text, newline="\n")
    return folder / GUIDE_FILE


def write_guide_data(root: str, flavor: str, link_index: dict | None = None, zone_names: dict | None = None) -> str:
    """Schreibt Guide.lua. Ergebnis: written | unchanged | missing (kein Leeroylink) | noqdb (keine QuestieDB)."""
    folder = installed_link_dir(root, flavor)
    if not folder:
        return "missing"
    toc = find_questie_toc(root, flavor)
    if not toc:
        return "noqdb"
    target = guide_target(folder)
    st = toc.stat()
    locale = game_locale(root, flavor)
    names_key = hashlib.sha1(json.dumps(sorted((zone_names or {}).items()), ensure_ascii=False).encode("utf-8")).hexdigest()[:10]
    sig = f"-- sig: {toc.name}:{st.st_size}:{int(st.st_mtime)}|{locale}|{GUIDE_FORMAT}|{names_key}"
    try:
        with target.open(encoding="utf-8", errors="replace") as f:
            if f.readline().strip() == sig:
                return "unchanged"
    except OSError:
        pass
    try:
        db = load_questdb(root, flavor)
    except QuestDBError:
        return "noqdb"
    idx = ZoneIndex(link_index, read_questie_zone_maps(db.folder, db.flavor_name), zone_names)
    write_text_atomic(target, sig + "\n" + guide_data_text(db, idx, locale), newline="\n")
    return "written"
