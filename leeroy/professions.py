"""Berufe-Wiki: alle Rezepte eines Berufs von Wowhead – Materialien, ab welcher Fertigkeit, woher.

Quelle ist die Fertigkeitsseite (www.wowhead.com/forever/de/skill=197). Sie enthält alles in einem Abruf (Stand
11/2026, WoW Forever): die Liste „recipes“ (Zauber mit learnedat, colors = orange/gelb/grün/grau, creates,
reagents, source, trainingcost), „recipe-items“ (Muster/Pläne/Rezepte mit benötigter Fertigkeit, source und
sourcemore = Händler/Gegner/Quest mit Zone), „trainers“ und die Namen aller Gegenstände und Zauber
(WH.Gatherer.addData). Rezept und Rezeptgegenstand verbindet Wowhead dort nicht – das geschieht über den Namen
(„Muster: Rote Leinenrobe“ ↔ „Rote Leinenrobe“), sonst über den hergestellten Gegenstand; die genaue Zuordnung und
alle Quellen liefert beim Anklicken die Seite des Rezepts (taught-by-npc, taught-by-item) und die des
Rezeptgegenstands (sold-by, dropped-by, reward-from-q …).

Wowhead fragt nach zu vielen Abrufen kurz, ob ein Mensch da ist (HTTP 403/405/429) – deshalb: je Beruf ein Abruf,
eine Woche aufgehoben, Einzelheiten erst beim Anklicken, und nach so einer Antwort eine Pause.

Seit 12/2026 lässt Wowhead Programme gar nicht mehr an die Seiten (Schutzprüfung von AWS, HTTP 202 ohne Inhalt,
nur Browser kommen durch). Leeroyzan umgeht das nicht: Die Seite wird im Browser geöffnet und gespeichert
(Strg+S), Leeroyzan liest die Datei (import_saved_page) – von Hand gewählt oder von selbst aus dem Download-Ordner.
Was einmal da ist, bleibt, bis eine neuere Seite kommt.
"""
from __future__ import annotations

import html
import json
import re
import time
import urllib.error
from pathlib import Path

from .config import config_dir, write_text_atomic
from .wowhead import _js_end, _js_to_json, parse_wowhead_page, wowhead_base, wowhead_text

CACHE_VERSION = 3                # 2: Händlerpreise je Gegenstand; 3: Art/Platz der Gegenstände (Kategorien)
MAX_AGE = 7 * 86400              # Berufsliste: eine Woche
DETAIL_MAX_AGE = 14 * 86400      # Quellen eines Rezepts: zwei Wochen
BLOCK_PAUSE = 10 * 60            # nach „Bist du ein Mensch?“ von Wowhead so lange nichts abrufen

# (Fertigkeit, deutsch, englisch, ab Ausgabe) – Reihenfolge = Auswahl
PROFESSIONS = [
    (171, "Alchimie", "Alchemy", ""), (164, "Schmiedekunst", "Blacksmithing", ""),
    (333, "Verzauberkunst", "Enchanting", ""), (202, "Ingenieurskunst", "Engineering", ""),
    (165, "Lederverarbeitung", "Leatherworking", ""), (197, "Schneiderei", "Tailoring", ""),
    (755, "Juwelierskunst", "Jewelcrafting", "tbc"), (773, "Inschriftenkunde", "Inscription", "wotlk"),
    (185, "Kochkunst", "Cooking", ""), (129, "Erste Hilfe", "First Aid", ""), (186, "Bergbau", "Mining", ""),
    (182, "Kräuterkunde", "Herbalism", ""), (356, "Angeln", "Fishing", ""),
]
# Wowhead-Ausgaben, für die es das Wiki gibt (Retail hat andere Seiten) – Reihenfolge der Spielzeit
EDITIONS = ["forever", "classic", "tbc", "wotlk", "cata", "mop-classic"]
# Quellen-Nummern von Wowhead (Spalte „Quelle“ auf der Seite)
SOURCES = {1: "Hergestellt", 2: "Drop", 3: "PvP", 4: "Quest", 5: "Händler", 6: "Lehrer", 7: "Entdeckung",
           8: "Einlösung", 10: "Startfähigkeit", 11: "Ereignis", 12: "Erfolg", 16: "Geangelt", 17: "Gesammelt",
           21: "Taschendiebstahl", 23: "Gekürschnert"}
# Filter in der Seite: Schlüssel -> Quellen-Nummern (leer = ohne Angabe)
SOURCE_FILTERS = {"trainer": {6}, "vendor": {5}, "drop": {2, 16, 21}, "quest": {4}, "none": set()}
# sourcemore-Typen -> Wowhead-Adressteil
SM_KINDS = {1: "npc", 2: "object", 3: "item", 5: "quest", 6: "spell", 7: "zone"}
DIFFICULTY = ("orange", "yellow", "green", "grey")


class WowheadBlocked(OSError):
    """Wowhead will gerade eine Bestätigung, dass ein Mensch da ist."""


def professions_for(edition: str) -> list[tuple]:
    order = EDITIONS
    pos = order.index(edition) if edition in order else 0
    return [p for p in PROFESSIONS if not p[3] or (p[3] in order and order.index(p[3]) <= pos)]


def prof_name(skill: int, lang: str) -> str:
    p = next((p for p in PROFESSIONS if p[0] == skill), None)
    return (p[1] if lang == "de" else p[2]) if p else str(skill)


def skill_for_name(name: str) -> int | None:
    """Beruf aus dem Namen, wie ihn das Spiel nennt (deutsch oder englisch)."""
    n = (name or "").strip().casefold()
    aliases = {"alchemie": 171, "ingenieur": 202}
    return next((p[0] for p in PROFESSIONS if n in (p[1].casefold(), p[2].casefold())), aliases.get(n))


def skill_url(edition: str, lang: str, skill: int) -> str:
    return f"{wowhead_base(edition, lang)}/skill={skill}"


def entity_url(edition: str, lang: str, kind: str, wid) -> str:
    return f"{wowhead_base(edition, lang)}/{kind}={wid}"


# ----- Seite zerlegen ---------------------------------------------------------------------------- #
def listviews(page: str) -> dict[str, dict]:
    """Alle Listen der Seite: {id: {"template", "rows"}} – die id darf vor oder nach den Daten stehen und in ' oder "."""
    out: dict[str, dict] = {}
    starts = [m.end() - 1 for m in re.finditer(r"new Listview\(\{", page or "")]
    for n, start in enumerate(starts):
        stop = starts[n + 1] if n + 1 < len(starts) else len(page)
        dm = re.search(r"\bdata:\s*\[", page[start:min(stop, start + 6000)])
        if not dm:
            continue
        a = start + dm.end() - 1
        b = _js_end(page, a)
        if b < 0 or b > stop:
            continue
        before, after = page[start:a], page[b + 1:min(stop, b + 3000)]
        lid = re.search(r"""\bid:\s*["']([\w-]+)["']""", before) or re.search(r"""\bid:\s*["']([\w-]+)["']""", after)
        if not lid or lid.group(1) in out:
            continue
        try:
            rows = json.loads(_js_to_json(page[a:b + 1]))
        except ValueError:
            continue
        tpl = re.search(r"""\btemplate:\s*["'](\w+)["']""", before + after)
        out[lid.group(1)] = {"template": tpl.group(1) if tpl else "", "rows": [r for r in rows if isinstance(r, dict)]}
    return out


def gatherer(page: str, lang: str) -> dict[int, dict]:
    """Namen aus WH.Gatherer.addData: {Typ: {id: {"n", "q", "icon"}}}. Der Name in der Sprache der Seite gewinnt
    (die Seite hat auch englische Namen – für Gegenstände, die in Kommentaren vorkommen)."""
    want = "name_dede" if lang == "de" else "name_enus"
    out: dict[int, dict] = {}
    dec = json.JSONDecoder(strict=False)
    for m in re.finditer(r"WH\.Gatherer\.addData\(\s*(\d+)\s*,\s*\d+\s*,\s*", page or ""):
        try:
            data, _ = dec.raw_decode(page, m.end())
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        bucket = out.setdefault(int(m.group(1)), {})
        for wid, e in data.items():
            if not isinstance(e, dict) or not str(wid).lstrip("-").isdigit():
                continue
            names = {k: v for k, v in e.items() if k.startswith("name") and isinstance(v, str) and v}
            name = names.get(want) or next(iter(names.values()), "")
            prev = bucket.get(int(wid))
            if prev and prev.get("loc") and want not in names:
                continue                        # schon ein Name in der richtigen Sprache da
            entry = {"n": html.unescape(name), "loc": want in names}
            if isinstance(e.get("quality"), int):
                entry["q"] = e["quality"]
            if isinstance(e.get("icon"), str) and e["icon"]:
                entry["icon"] = e["icon"]
            je = e.get("jsonequip") if isinstance(e.get("jsonequip"), dict) else {}
            # buyprice nennt Wowhead nur, wenn ein Händler den Gegenstand verkauft (Faden, Farbstoff, Phiolen …)
            if isinstance(je.get("buyprice"), int) and je["buyprice"] > 0:
                entry["buy"] = je["buyprice"]
            if isinstance(je.get("sellprice"), int) and je["sellprice"] > 0:
                entry["sell"] = je["sellprice"]
            if prev and not entry.get("buy") and prev.get("buy"):
                entry["buy"] = prev["buy"]
            if prev and not entry.get("sell") and prev.get("sell"):
                entry["sell"] = prev["sell"]
            bucket[int(wid)] = entry
    for bucket in out.values():
        for e in bucket.values():
            e.pop("loc", None)
    return out


def _ints(v) -> list[int]:
    return [x for x in v if isinstance(x, int)] if isinstance(v, list) else []


def _recipe_key(name: str, item: bool = False) -> str:
    """Vergleichsschlüssel ohne Groß/klein. item: Rezeptgegenstand – „Muster: Rote Leinenrobe“ → „rote leinenrobe“."""
    n = html.unescape(name or "")
    if item and ": " in n:
        n = n.split(": ", 1)[1]
    return re.sub(r"\s+", " ", n.replace("’", "'")).strip().casefold()


def _sourcemore(v) -> list[dict]:
    out = []
    for s in v if isinstance(v, list) else []:
        if isinstance(s, dict) and s.get("n") and isinstance(s.get("ti"), int):
            e = {"n": html.unescape(str(s["n"])), "t": s.get("t") if isinstance(s.get("t"), int) else 0, "id": s["ti"]}
            if isinstance(s.get("z"), int) and s["z"] > 0:
                e["z"] = s["z"]
            out.append(e)
    return out


def parse_skill_page(page: str, lang: str) -> dict:
    """Fertigkeitsseite → {"title", "recipes": [...], "items": {id: {n, q, icon}}, "spells": {id: name},
    "recipe_items": {id: {...}}, "trainers": [...], "zones": {id: name}}. ValueError ohne Rezeptliste."""
    lv = listviews(page)
    if "recipes" not in lv:
        raise ValueError("Auf der Wowhead-Seite steht keine Rezeptliste.")
    names = gatherer(page, lang)
    items = {wid: e for wid, e in names.get(3, {}).items()}
    spells = {wid: e["n"] for wid, e in names.get(6, {}).items()}
    zones = {wid: e["n"] for wid, e in names.get(7, {}).items()}
    recipes = []
    for r in lv["recipes"]["rows"]:
        if not isinstance(r.get("id"), int) or not r.get("name"):
            continue
        colors = _ints(r.get("colors"))
        cr = _ints(r.get("creates"))
        rec = {"id": r["id"], "name": html.unescape(str(r["name"])),
               "learnedat": r["learnedat"] if isinstance(r.get("learnedat"), int) and 0 < r["learnedat"] < 9000 else None,
               "colors": colors if len(colors) == 4 else None,
               "creates": cr[:3] if len(cr) >= 1 else None,
               "quality": r.get("quality") if isinstance(r.get("quality"), int) else None,
               "reagents": [[x[0], x[1] if len(x) > 1 else 1] for x in (r.get("reagents") or [])
                            if isinstance(x, list) and x and isinstance(x[0], int)],
               "source": _ints(r.get("source")),
               "cost": r.get("trainingcost") if isinstance(r.get("trainingcost"), int) else None,
               "rank": html.unescape(str(r["rank"])) if r.get("rank") else "", "item": None}
        if rec["learnedat"] is None and rec["colors"]:
            rec["learnedat"] = rec["colors"][0] or None
        recipes.append(rec)
    recipe_items = {}
    for it in (lv.get("recipe-items") or {}).get("rows", []):
        if isinstance(it.get("id"), int) and it.get("name"):
            recipe_items[it["id"]] = {"id": it["id"], "name": html.unescape(str(it["name"])),
                                      "quality": it.get("quality") if isinstance(it.get("quality"), int) else None,
                                      "skill": it.get("skill") if isinstance(it.get("skill"), int) else None,
                                      "source": _ints(it.get("source")), "sm": _sourcemore(it.get("sourcemore"))}
            items.setdefault(it["id"], {"n": recipe_items[it["id"]]["name"], "q": recipe_items[it["id"]]["quality"]})
    for it in (lv.get("crafted-items") or {}).get("rows", []):       # Art des Hergestellten: für die Kategorien
        if isinstance(it.get("id"), int):
            e = items.setdefault(it["id"], {"n": html.unescape(str(it.get("name") or f"#{it['id']}")),
                                            "q": it.get("quality") if isinstance(it.get("quality"), int) else None})
            for src, dst in (("classs", "c"), ("subclass", "sc"), ("slot", "sl")):
                if isinstance(it.get(src), int):
                    e[dst] = it[src]
    _link_recipe_items(recipes, recipe_items, items)
    trainers = []
    for t in (lv.get("trainers") or {}).get("rows", []):
        if isinstance(t.get("id"), int) and t.get("name"):
            trainers.append({"id": t["id"], "name": html.unescape(str(t["name"])), "tag": html.unescape(str(t.get("tag") or "")),
                             "zones": _ints(t.get("location")), "level": t.get("maxlevel") if isinstance(t.get("maxlevel"), int) else None})
    title = re.search(r"<title>([^<]*)</title>", page or "")
    return {"title": html.unescape(title.group(1).split(" - ")[0]).strip() if title else "", "recipes": recipes,
            "items": {str(k): v for k, v in items.items()}, "spells": {str(k): v for k, v in spells.items()},
            "recipe_items": {str(k): v for k, v in recipe_items.items()}, "trainers": trainers,
            "zones": {str(k): v for k, v in zones.items()}}


def _link_recipe_items(recipes: list[dict], recipe_items: dict, items: dict) -> None:
    """Rezept ↔ Rezeptgegenstand: erst über den Namen des Rezepts, dann über den hergestellten Gegenstand.
    Gleichnamige Rezepte (Ränge) entscheidet die benötigte Fertigkeit."""
    by_name: dict[str, list[dict]] = {}
    by_item: dict[str, list[dict]] = {}
    for r in recipes:
        by_name.setdefault(_recipe_key(r["name"]), []).append(r)
        made = items.get(r["creates"][0]) if r["creates"] else None
        if made and made.get("n"):
            by_item.setdefault(_recipe_key(made["n"]), []).append(r)
    for it in recipe_items.values():
        key = _recipe_key(it["name"], item=True)
        cands = [r for r in by_name.get(key, []) if not r["item"]] or [r for r in by_item.get(key, []) if not r["item"]]
        if not cands:
            continue
        if len(cands) > 1 and it["skill"]:
            cands.sort(key=lambda r: abs((r["learnedat"] or 0) - it["skill"]))
        cands[0]["item"] = it["id"]


# ----- Laden und aufheben -------------------------------------------------------------------------- #
def _fetch(url: str, fetch=None) -> str:
    try:
        page = (fetch or wowhead_text)(url)
    except urllib.error.HTTPError as e:
        if e.code in (403, 405, 429):
            raise WowheadBlocked(f"Wowhead {e.code}") from e
        raise
    if "<title>Human Verification</title>" in (page or "")[:3000]:
        raise WowheadBlocked("Wowhead Human Verification")
    return page


def fetch_profession(edition: str, lang: str, skill: int, fetch=None) -> dict:
    rec = parse_skill_page(_fetch(skill_url(edition, lang, skill), fetch), lang)
    rec.update({"skill": skill, "edition": edition, "lang": lang, "fetched": time.time(), "v": CACHE_VERSION})
    return rec


def cache_path(edition: str, lang: str, skill: int) -> Path:
    return config_dir() / "professions" / f"{edition or 'retail'}-{lang}-{skill}.json"


def save_cached(rec: dict) -> None:
    p = cache_path(rec["edition"], rec["lang"], rec["skill"])
    p.parent.mkdir(parents=True, exist_ok=True)
    write_text_atomic(p, json.dumps(rec, ensure_ascii=False, separators=(",", ":")))


def load_cached(edition: str, lang: str, skill: int) -> dict | None:
    try:
        rec = json.loads(cache_path(edition, lang, skill).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(rec, dict) or not isinstance(rec.get("v"), int) or rec["v"] < 2 or rec["v"] > CACHE_VERSION \
            or not isinstance(rec.get("recipes"), list):
        return None
    return rec                      # auch ein älterer Stand ist besser als keiner (Wowhead lässt nicht immer abrufen)


def is_fresh(rec: dict | None, max_age: float = MAX_AGE) -> bool:
    return bool(rec) and rec.get("v") == CACHE_VERSION and time.time() - float(rec.get("fetched") or 0) < max_age


# ----- Gespeicherte Wowhead-Seiten einlesen (Wowhead lässt nur Browser durch) ---------------------- #
PAGE_URL_RE = re.compile(r"wowhead\.com/(?:((?:[a-z]+-)?[a-z]+)/)?(?:(de|es|fr|it|pt|ru|ko|cn|mx)/)?skill=(\d+)")
PAGE_EDITIONS = {"forever", "classic", "tbc", "wotlk", "cata", "mop-classic"}


def page_identity(text: str) -> tuple[str, str, int] | None:
    """(Ausgabe, Sprache, Beruf) einer gespeicherten Fertigkeitsseite – aus der Adresse im Kopf der Seite
    (canonical, og:url) oder, wenn der Browser sie umgeschrieben hat, der ersten Adresse mit skill=."""
    head = text[:300000]
    for pat in (r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"', r'<meta[^>]+property="og:url"[^>]+content="([^"]+)"',
                r'<link[^>]+href="([^"]+)"[^>]+rel="canonical"'):
        m = re.search(pat, head)
        if m and PAGE_URL_RE.search(m.group(1)):
            head = m.group(1)
            break
    m = PAGE_URL_RE.search(head)
    if not m:
        return None
    edition, lang = m.group(1) or "", m.group(2) or ""
    if edition in ("de", "es", "fr", "it", "pt", "ru", "ko", "cn", "mx") and not lang:
        edition, lang = "", edition                     # wowhead.com/de/skill=… (ohne Ausgabe)
    if edition not in PAGE_EDITIONS:
        edition = ""
    lang = "de" if lang == "de" else "en"
    return edition, lang, int(m.group(3))


def import_saved_page(path: Path) -> dict:
    """Eine im Browser gespeicherte Fertigkeitsseite von Wowhead lesen → wie fetch_profession. ValueError, wenn es
    keine ist oder die Rezeptliste fehlt."""
    raw = Path(path).read_bytes()
    text = raw.decode("utf-8", "replace")
    ident = page_identity(text)
    if not ident:
        raise ValueError("Das ist keine Fertigkeitsseite von Wowhead.")
    edition, lang, skill = ident
    rec = parse_skill_page(text, lang)
    rec.update({"skill": skill, "edition": edition, "lang": lang, "fetched": Path(path).stat().st_mtime,
                "v": CACHE_VERSION, "file": Path(path).name})
    return rec


def downloads_dir() -> Path:
    """Der Download-Ordner (Windows: auch wenn er verlegt wurde)."""
    import os
    if os.name == "nt":
        try:
            import ctypes
            import uuid
            guid = uuid.UUID("{374DE290-123F-4565-9164-39C4925E467B}")
            buf = ctypes.c_wchar_p()
            gid = (ctypes.c_byte * 16).from_buffer_copy(guid.bytes_le)
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(gid), 0, None, ctypes.byref(buf)) == 0:
                path = Path(buf.value)
                ctypes.windll.ole32.CoTaskMemFree(buf)
                return path
        except (OSError, AttributeError, ValueError):
            pass
    return Path.home() / "Downloads"


def find_saved_pages(folder: Path, since: float = 0.0) -> list[Path]:
    """Gespeicherte Wowhead-Fertigkeitsseiten in einem Ordner (z. B. Downloads), neuer als since."""
    out = []
    try:
        files = [f for f in Path(folder).iterdir() if f.suffix.lower() in (".html", ".htm") and f.is_file()]
    except OSError:
        return []
    for f in files:
        try:
            if f.stat().st_mtime <= since or f.stat().st_size < 20000:
                continue
            with open(f, "rb") as fh:
                head = fh.read(300000).decode("utf-8", "replace")
        except OSError:
            continue
        if "wowhead" in head.lower() and page_identity(head) and "Listview" in head:
            out.append(f)
    return sorted(out, key=lambda f: f.stat().st_mtime)


# ----- Einzelheiten eines Rezepts (beim Anklicken) ------------------------------------------------- #
DETAIL_LISTS = ("taught-by-npc", "taught-by-item", "sold-by", "dropped-by", "reward-from-q", "contained-in-item",
                "contained-in-object", "fished-in", "pick-pocketed-from")


def fetch_detail(edition: str, lang: str, recipe: dict, fetch=None) -> dict:
    """Quellen eines Rezepts: Seite des Rezepts (Lehrer, Rezeptgegenstand) und – wenn es einen gibt – die des
    Rezeptgegenstands (Händler, Drops, Quests …). → {"lists": [{"id", "template", "rows", "total"}], "item": id}"""
    spell = parse_wowhead_page(_fetch(entity_url(edition, lang, "spell", recipe["id"]), fetch))
    lists = [x for x in spell["lists"] if x["id"] in ("taught-by-npc", "taught-by-item")]
    item = recipe.get("item")
    taught = next((x for x in lists if x["id"] == "taught-by-item"), None)
    if taught and taught["rows"] and isinstance(taught["rows"][0].get("id"), int):
        item = taught["rows"][0]["id"]
    if item:
        page = parse_wowhead_page(_fetch(entity_url(edition, lang, "item", item), fetch))
        lists += [x for x in page["lists"] if x["id"] in DETAIL_LISTS and x["id"] != "taught-by-item"]
    order = list(DETAIL_LISTS)
    lists.sort(key=lambda x: order.index(x["id"]))
    return {"lists": lists, "item": item, "fetched": time.time(), "v": CACHE_VERSION}


def detail_path(edition: str, lang: str, spell: int) -> Path:
    return config_dir() / "professions" / "detail" / f"{edition or 'retail'}-{lang}-{spell}.json"


def save_detail(edition: str, lang: str, spell: int, det: dict) -> None:
    p = detail_path(edition, lang, spell)
    p.parent.mkdir(parents=True, exist_ok=True)
    write_text_atomic(p, json.dumps(det, ensure_ascii=False, separators=(",", ":")))


def load_detail(edition: str, lang: str, spell: int) -> dict | None:
    try:
        det = json.loads(detail_path(edition, lang, spell).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return det if isinstance(det, dict) and det.get("v") == CACHE_VERSION and is_fresh(det, DETAIL_MAX_AGE) else None


# ----- Anzeigen, suchen, filtern ------------------------------------------------------------------- #
def item_name(rec: dict, wid) -> str:
    e = rec.get("items", {}).get(str(wid))
    return e["n"] if e and e.get("n") else f"#{wid}"


def item_quality(rec: dict, wid):
    e = rec.get("items", {}).get(str(wid))
    return e.get("q") if e else None


def difficulty(recipe: dict, skill: int | None) -> str:
    """Farbe des Rezepts bei dieser Fertigkeit: "" (zu niedrig), orange, yellow, green, grey."""
    if skill is None:
        return ""
    if recipe["learnedat"] and skill < recipe["learnedat"]:
        return ""
    c = recipe.get("colors")
    if not c:
        return "orange"
    for name, start in reversed(list(zip(DIFFICULTY, c))):
        if skill >= start:
            return name
    return "orange"


def source_codes(recipe: dict, rec: dict) -> list[int]:
    codes = list(recipe.get("source") or [])
    it = rec.get("recipe_items", {}).get(str(recipe.get("item"))) if recipe.get("item") else None
    for c in (it or {}).get("source") or []:
        if c not in codes:
            codes.append(c)
    return codes


def matches_filter(recipe: dict, rec: dict, flt: str) -> bool:
    if not flt or flt == "all":
        return True
    codes = set(source_codes(recipe, rec))
    if flt == "none":
        return not codes
    return bool(codes & SOURCE_FILTERS.get(flt, set()))


def search_text(recipe: dict, rec: dict) -> str:
    """Alles, wonach man ein Rezept findet: Name, Gegenstand, Materialien, Rezeptgegenstand, Händler/Gegner/Quest."""
    parts = [recipe["name"]]
    if recipe.get("creates"):
        parts.append(item_name(rec, recipe["creates"][0]))
    parts += [item_name(rec, r[0]) for r in recipe.get("reagents") or []]
    it = rec.get("recipe_items", {}).get(str(recipe.get("item"))) if recipe.get("item") else None
    if it:
        parts.append(it["name"])
        parts += [s["n"] for s in it.get("sm") or []]
    return " ".join(parts).casefold()


def filter_recipes(rec: dict, query: str = "", flt: str = "all", skill: int | None = None,
                   only_makeable: bool = False) -> list[dict]:
    """Rezepte nach Fertigkeit (aufsteigend) und Name – gefiltert nach Suche (alle Wörter), Quelle und Fertigkeit."""
    words = [w for w in re.sub(r"\s+", " ", query or "").casefold().strip().split(" ") if w]
    out = []
    for r in rec.get("recipes") or []:
        if not matches_filter(r, rec, flt):
            continue
        if only_makeable and skill is not None and r["learnedat"] and r["learnedat"] > skill:
            continue
        if words:
            hay = search_text(r, rec)
            if not all(w in hay for w in words):
                continue
        out.append(r)
    out.sort(key=lambda r: (r["learnedat"] if r["learnedat"] is not None else 9999, r["name"].casefold()))
    return out


def known_recipes(chars: dict, skill: int) -> dict[str, list[str]]:
    """Rezepte, die Charaktere laut Leeroylink kennen: {Rezeptname (klein): [Charaktere]}."""
    out: dict[str, list[str]] = {}
    for c in (chars or {}).values():
        for prof, book in (c.get("recipes") or {}).items():
            if skill_for_name(prof) != skill:
                continue
            for rname in (book.get("list") or {}):
                who = out.setdefault(_recipe_key(rname), [])
                if c.get("name") and c["name"] not in who:
                    who.append(c["name"])
    return out


def is_known(recipe: dict, known: dict) -> list[str]:
    return known.get(_recipe_key(recipe["name"]), [])


# ----- Kategorien: was ein Rezept herstellt ----------------------------------------------------------- #
# Spielweite Nummern (Gegenstandsklasse, Unterklasse, Platz) → Schlüssel; die Namen setzt die Oberfläche ein.
WEAPON_KIND = {0: "axe", 1: "axe", 2: "bow", 3: "gun", 4: "mace", 5: "mace", 6: "polearm", 7: "sword", 8: "sword",
               10: "staff", 13: "fist", 14: "misc", 15: "dagger", 16: "thrown", 18: "crossbow", 19: "wand",
               20: "fishing"}
WEAPON_HAND = {13: "1h", 21: "1h", 22: "1h", 17: "2h", 15: "ranged", 25: "ranged", 26: "ranged", 28: "ranged"}
ARMOR_SLOT = {1: "head", 2: "neck", 3: "shoulder", 4: "shirt", 5: "chest", 20: "chest", 6: "waist", 7: "legs",
              8: "feet", 9: "wrist", 10: "hands", 11: "finger", 12: "trinket", 14: "shield", 16: "back", 19: "tabard",
              23: "offhand"}
ARMOR_MATERIAL = {1: "cloth", 2: "leather", 3: "mail", 4: "plate"}
CONSUMABLE = {1: "potion", 2: "elixir", 3: "flask", 4: "scroll", 5: "food", 6: "enhancement", -3: "enhancement",
              7: "bandage"}
TRADE = {1: "parts", 2: "explosives", 3: "devices", 4: "jewelcrafting", 5: "cloth", 6: "leather", 7: "metal",
         8: "meat", 9: "herb", 10: "elemental", 12: "enchanting"}
ENCHANT_RE = (re.compile(r"^(.+?) verzaubern\b", re.I), re.compile(r"^Enchant (.+?)(?: - |$)", re.I))


def category_path(recipe: dict, rec: dict) -> tuple[str, ...]:
    """Wohin ein Rezept in der Baumansicht gehört, z. B. ("weapon", "2h", "sword"), ("armor", "chest", "plate"),
    ("consumable", "potion"), ("enchant", "t:Stiefel") – Verzauberungen nach dem, was sie verzaubern."""
    made = recipe.get("creates")
    if not made:
        for rx in ENCHANT_RE:
            m = rx.match(recipe.get("name") or "")
            if m:
                return ("enchant", "t:" + m.group(1).strip())
        return ("other",)
    e = (rec.get("items") or {}).get(str(made[0])) or {}
    c, sc, sl = e.get("c"), e.get("sc"), e.get("sl")
    if c is None:
        return ("unknown",)
    if c == 2:
        hand = WEAPON_HAND.get(sl) or ("ranged" if sc in (2, 3, 16, 18, 19) else "2h" if sc in (1, 5, 6, 8, 10, 20)
                                       else "1h")
        return ("weapon", hand, WEAPON_KIND.get(sc, "misc"))
    if c == 4:
        if sc == 6 or sl == 14:
            return ("armor", "shield")
        slot = ARMOR_SLOT.get(sl, "misc")
        mat = ARMOR_MATERIAL.get(sc)
        return ("armor", slot, mat) if mat and slot not in ("neck", "finger", "trinket", "back", "shirt", "tabard") \
            else ("armor", slot)
    if c == 0:
        return ("consumable", CONSUMABLE.get(sc, "other"))
    if c == 7:
        return ("reagent", TRADE.get(sc, "other"))
    if c in (1, 11):
        return ("bag",)
    if c == 6:
        return ("ammo",)
    if c == 3:
        return ("gem",)
    if c == 16:
        return ("glyph",)
    return ("misc",)


def in_category(path: tuple, want: tuple) -> bool:
    return tuple(path[:len(want)]) == tuple(want)


# ----- Charaktere: was einer kann und was noch kommt ------------------------------------------------- #
def chars_with(chars: dict, skill: int) -> list[dict]:
    """Charaktere mit diesem Beruf (Leeroylink): [{"key", "name", "rank", "max", "known": {Rezeptschlüssel}, "book"}].
    book = False, wenn das Berufsfenster im Spiel noch nie offen war (dann ist unbekannt, was er kennt)."""
    out = []
    for key, c in (chars or {}).items():
        rank, mx, known, book = None, None, set(), False
        for prof, b in (c.get("recipes") or {}).items():
            if skill_for_name(prof) == skill and isinstance(b, dict):
                rank, mx, book = b.get("rank"), b.get("max"), True
                known = {_recipe_key(n) for n in (b.get("list") or {})}
        for sk in c.get("skills") or []:
            if isinstance(sk, dict) and skill_for_name(sk.get("name")) == skill:
                rank = sk.get("rank") if sk.get("rank") is not None else rank
                mx = sk.get("max") if sk.get("max") is not None else mx
        if rank is None and not book:
            continue
        out.append({"key": key, "name": c.get("name") or str(key).split("-")[0], "rank": rank or 0, "max": mx,
                    "known": known, "book": book})
    return sorted(out, key=lambda x: (-(x["rank"] or 0), x["name"].casefold()))


def char_status(recipe: dict, char: dict | None) -> str:
    """known (kennt er), learnable (jetzt lernbar), later (Fertigkeit noch zu niedrig), "" ohne Charakter."""
    if not char:
        return ""
    if _recipe_key(recipe["name"]) in char["known"]:
        return "known"
    need = recipe.get("learnedat") or 0
    return "learnable" if (char.get("rank") or 0) >= need else "later"


SHOW_FILTERS = ("all", "known", "learnable", "later", "missing")


def matches_show(status: str, show: str) -> bool:
    if show == "all" or not status:
        return True
    if show == "missing":
        return status in ("learnable", "later")
    return status == show


# ----- Woher die Materialien kommen ------------------------------------------------------------------ #
def reagent_origin(wid, rec: dict) -> dict:
    """Was Leeroyzan über ein Material weiß: {"made_by": [Rezepte dieses Berufs, die es herstellen],
    "vendor": Kaufpreis beim Händler oder None}."""
    made_by = [r for r in rec.get("recipes") or [] if r.get("creates") and r["creates"][0] == int(wid)]
    e = (rec.get("items") or {}).get(str(wid)) or {}
    return {"made_by": made_by, "vendor": e.get("buy") if isinstance(e.get("buy"), int) and e["buy"] > 0 else None}


# ----- Materialkosten und Gewinn (Preise aus Auctionator und von Freunden) ----------------------- #
AH_CUT = 0.05                    # Gebühr des Auktionshauses bei Verkauf


def load_prices(root: str | None, flavor: str | None, shared_days: int) -> dict:
    """Auctionator-Preise aller Accounts, ergänzt um geteilte Preise von Freunden (wie die Seite Auktionshaus)."""
    if not root or not flavor:
        return {"realms": {}, "vendor": {}, "files": 0}
    from .ahshare import load_shared
    from .auction import load_auctionator, with_shared_prices
    return with_shared_prices(load_auctionator(root, flavor), load_shared(flavor), shared_days)


def newest_realm(data: dict) -> str:
    from .auction import auction_row
    best, day = "", -1
    for realm, entries in (data.get("realms") or {}).items():
        last = max((auction_row(k, e, {})["last"] for k, e in entries.items()), default=0)
        if last > day:
            best, day = realm, last
    return best


def price_map(data: dict, realm: str) -> dict[int, dict]:
    """AH-Preise eines Realms je Gegenstand: {ID: {"ah": aktueller Mindestpreis, "day": Auctionator-Tag,
    "by": Freund, wenn der Preis von dort kommt}} – bei mehreren Varianten eines Gegenstands der günstigste."""
    from .auction import auction_row
    shared = (data.get("shared") or {}).get(realm) or {}
    out: dict[int, dict] = {}
    for key, e in ((data.get("realms") or {}).get(realm) or {}).items():
        r = auction_row(key, e, {})
        if not r["id"] or r["price"] <= 0:
            continue
        cur = out.get(r["id"])
        if cur is None or r["price"] < cur["ah"]:
            origin = shared.get(key) or {}
            out[r["id"]] = {"ah": r["price"], "day": r["last"], "by": origin.get("by", "") if origin.get("current") else ""}
    return out


def unit_price(rec: dict, wid, prices: dict | None) -> tuple[int | None, str]:
    """Günstigster Preis für ein Stück: AH (Auctionator/Freunde) oder Händler (laut Wowhead). → (Kupfer, "ah"|"vendor")"""
    ah = ((prices or {}).get(int(wid)) or {}).get("ah")
    buy = (rec.get("items", {}).get(str(wid)) or {}).get("buy")
    cands = [(p, src) for p, src in ((ah, "ah"), (buy, "vendor")) if isinstance(p, int) and p > 0]
    if not cands:
        return None, ""
    return min(cands, key=lambda x: (x[0], x[1] != "vendor"))


def recipe_cost(recipe: dict, rec: dict, prices: dict | None) -> dict:
    """Materialkosten: {"total": Kupfer der Materialien mit Preis, "parts": [(ID, Anzahl, Stückpreis|None, Quelle)],
    "missing": Anzahl Materialien ohne Preis}."""
    parts, total, missing = [], 0, 0
    for wid, n in recipe.get("reagents") or []:
        p, src = unit_price(rec, wid, prices)
        parts.append((wid, n, p, src))
        if p is None:
            missing += 1
        else:
            total += p * n
    return {"total": total, "parts": parts, "missing": missing}


def recipe_value(recipe: dict, rec: dict, prices: dict | None, cost: dict | None = None) -> dict:
    """Was das Hergestellte wert ist: {"ah": im AH (je Herstellung), "vendor": beim Händler, "profit": AH nach Gebühr
    minus Materialkosten – nur, wenn alle Materialien einen Preis haben}."""
    out = {"ah": None, "vendor": None, "profit": None}
    if not recipe.get("creates"):
        return out
    wid = recipe["creates"][0]
    n = recipe["creates"][1] if len(recipe["creates"]) > 1 and recipe["creates"][1] else 1
    ah = ((prices or {}).get(int(wid)) or {}).get("ah")
    sell = (rec.get("items", {}).get(str(wid)) or {}).get("sell")
    if ah:
        out["ah"] = ah * n
    if sell:
        out["vendor"] = sell * n
    cost = cost or recipe_cost(recipe, rec, prices)
    if out["ah"] and not cost["missing"] and recipe.get("reagents"):
        out["profit"] = int(out["ah"] * (1 - AH_CUT)) - cost["total"]
    return out
