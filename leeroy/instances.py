"""Instanzkarten: Dungeons und Schlachtzüge mit ihren Bossen (aus QuestieDB) und deiner Kill-Historie (aus den
Sitzungen von Leeroylink). Im Spiel gibt es in Instanzen keine Position für Addons – die Karte zeigt daher, wo die
Bosse stehen und wann du sie besiegt hast, nicht, wo du gerade bist.
"""
from __future__ import annotations

from .mapdata import npc_spawns

# Gebiets-ID -> (englischer Name, deutscher Name, Art, Stufen, Kontinent: "K" Kalimdor / "O" Östliche Königreiche)
INSTANCES = {
    2437: ("Ragefire Chasm", "Der Flammenschlund", "dungeon", (13, 18), "K"),
    718: ("Wailing Caverns", "Die Höhlen des Wehklagens", "dungeon", (17, 24), "K"),
    1581: ("The Deadmines", "Die Todesminen", "dungeon", (17, 26), "O"),
    209: ("Shadowfang Keep", "Burg Schattenfang", "dungeon", (22, 30), "O"),
    719: ("Blackfathom Deeps", "Die Tiefschwarze Grotte", "dungeon", (24, 32), "K"),
    717: ("The Stockade", "Das Verlies", "dungeon", (24, 32), "O"),
    721: ("Gnomeregan", "Gnomeregan", "dungeon", (29, 38), "O"),
    491: ("Razorfen Kraul", "Der Kral von Razorfen", "dungeon", (29, 38), "K"),
    796: ("Scarlet Monastery", "Das Scharlachrote Kloster", "dungeon", (34, 45), "O"),
    722: ("Razorfen Downs", "Die Hügel von Razorfen", "dungeon", (37, 46), "K"),
    1337: ("Uldaman", "Uldaman", "dungeon", (41, 51), "O"),
    1176: ("Zul'Farrak", "Zul'Farrak", "dungeon", (42, 52), "K"),
    2100: ("Maraudon", "Maraudon", "dungeon", (46, 55), "K"),
    1477: ("The Temple of Atal'Hakkar", "Der Tempel von Atal'Hakkar", "dungeon", (50, 60), "O"),
    1584: ("Blackrock Depths", "Die Schwarzfelstiefen", "dungeon", (52, 60), "O"),
    1583: ("Blackrock Spire", "Schwarzfelsspitze", "dungeon", (55, 60), "O"),
    2557: ("Dire Maul", "Düsterbruch", "dungeon", (55, 60), "K"),
    2017: ("Stratholme", "Stratholme", "dungeon", (58, 60), "O"),
    2057: ("Scholomance", "Scholomance", "dungeon", (58, 60), "O"),
    1977: ("Zul'Gurub", "Zul'Gurub", "raid", (60, 60), "O"),
    2717: ("Molten Core", "Geschmolzener Kern", "raid", (60, 60), "O"),
    2159: ("Onyxia's Lair", "Onyxias Hort", "raid", (60, 60), "K"),
    2677: ("Blackwing Lair", "Pechschwingenhort", "raid", (60, 60), "O"),
    3429: ("Ruins of Ahn'Qiraj", "Ruinen von Ahn'Qiraj", "raid", (60, 60), "K"),
    3428: ("Ahn'Qiraj", "Tempel von Ahn'Qiraj", "raid", (60, 60), "K"),
    3456: ("Naxxramas", "Naxxramas", "raid", (60, 60), "O"),
}
INSTANCE_UI_BASE = 900000            # eigene Karten-IDs für Instanzen ohne UiMapID im Verzeichnis
RANK_ELITE, RANK_RARE_ELITE, RANK_BOSS = 1, 2, 3


def instance_name(area: int, lang: str = "de") -> str:
    e = INSTANCES.get(area)
    return (e[1] if lang == "de" else e[0]) if e else str(area)


def instance_ui(idx, area: int) -> int:
    """Karten-ID einer Instanz: die echte, wenn das Verzeichnis sie kennt, sonst eine eigene."""
    return idx.ui_for_area(area) or (INSTANCE_UI_BASE + area)


def register_instances(idx, lang: str = "de") -> list[dict]:
    """Trägt die Instanzen ins Zonenverzeichnis ein (Art 4 = Dungeon) und gibt sie geordnet zurück."""
    from .mapdata import DUNGEON_TYPE
    out = []
    for area, (en, de, kind, lv, cont) in INSTANCES.items():
        ui = instance_ui(idx, area)
        e = idx.maps.get(ui) or {}
        name = de if lang == "de" else en
        idx.maps[ui] = {**e, "id": ui, "name": e.get("name") or name, "type": DUNGEON_TYPE,
                        "parent": e.get("parent", 0), "on": 0, "rect": None, "instance": area}
        idx.ui_to_area[ui] = area
        idx.area_to_ui.setdefault(area, ui)
        out.append({"ui": ui, "area": area, "name": idx.maps[ui]["name"], "kind": kind, "levels": lv, "cont": cont})
    out.sort(key=lambda i: (i["kind"] != "dungeon", i["levels"][0], i["name"]))
    return out


def _names(inst: dict) -> set[str]:
    e = INSTANCES.get(inst["area"], ("", "", "", (0, 0), ""))
    return {n.casefold() for n in (inst["name"], e[0], e[1]) if n}


def instance_bosses(db, area: int, locale: str = "enUS", killed: set[str] | None = None) -> list[dict]:
    """Bosse einer Instanz aus QuestieDB: Rang „Boss“ oder ein Elite, den es dort nur einmal gibt – dazu jeder,
    den du dort als Boss besiegt hast. [{"id", "name", "x", "y", "level", "rank"}], nach Stufe."""
    killed = {k.casefold() for k in (killed or set())}
    out = []
    for nid in db.all_ids("Npc"):
        r = db.row("Npc", nid, 20) or {}
        pts = npc_spawns(db, nid).get(area)
        if not pts:
            continue
        rank = r.get(6) if isinstance(r.get(6), int) else 0
        n = db.npc(nid, locale) or {}
        name = n.get("name") or (r.get(1) if isinstance(r.get(1), str) else f"NPC {nid}")
        unique = sum(len(v) for v in npc_spawns(db, nid).values()) == 1
        if not (rank == RANK_BOSS or (rank in (RANK_ELITE, RANK_RARE_ELITE) and unique) or name.casefold() in killed):
            continue
        lvl = r.get(5) if isinstance(r.get(5), int) else (r.get(4) if isinstance(r.get(4), int) else 0)
        out.append({"id": nid, "name": name, "x": pts[0][0], "y": pts[0][1], "level": lvl, "rank": rank})
    out.sort(key=lambda b: (b["level"], b["name"]))
    return out


def kill_history(sessions: list[dict], inst: dict, char: str = "") -> dict:
    """Deine Läufe in einer Instanz: {"runs": [...], "bosses": {Name (klein): {"name", "n", "first", "last", "best"}},
    "best": schnellster Lauf in Sekunden, "last": letzter Lauf}."""
    names = _names(inst)
    runs, bosses = [], {}
    for s in sessions:
        if char and s.get("char") != char:
            continue
        for r in s.get("runs") or []:
            if str(r.get("name", "")).casefold() not in names:
                continue
            runs.append({**r, "char": s.get("char", ""), "who": s.get("name", "")})
        for b in s.get("bosses") or []:
            if str(b.get("inst", "")).casefold() not in names or not b.get("name"):
                continue
            e = bosses.setdefault(b["name"].casefold(), {"name": b["name"], "n": 0, "first": 0, "last": 0, "best": 0})
            e["n"] += 1
            t = int(b.get("t") or 0)
            e["first"] = min(e["first"] or t, t) if t else e["first"]
            e["last"] = max(e["last"], t)
            sec = int(b.get("sec") or 0)
            if sec and (not e["best"] or sec < e["best"]):
                e["best"] = sec
    runs.sort(key=lambda r: r.get("start", 0))
    full = [r["stop"] - r["start"] for r in runs if r.get("stop", 0) > r.get("start", 0) and r.get("bosses")]
    return {"runs": runs, "bosses": bosses, "best": min(full) if full else 0, "last": runs[-1] if runs else None}
