"""Farm-Planer: Wo lohnt sich Kräutersammeln oder Bergbau? Vorkommen je Zone (QuestieDB) mal AH-Preis, gerechnet
mit deinem eigenen Tempo aus den Sitzungen – oder einer Schätzung, solange du dort noch nicht gesammelt hast.

Gold pro Stunde = Vorkommen pro Stunde × Wert je Vorkommen
  Vorkommen pro Stunde: aus deinen Sitzungen in dieser Zone (Sammelorte ÷ Zeit dort), sonst dein Schnitt über alle
                        Zonen, sonst 25.
  Wert je Vorkommen:    Ertrag × AH-Preis der Gegenstände, die dort wachsen bzw. die du dort gesammelt hast.
"""
from __future__ import annotations

from .maplayers import zone_heat

# Englischer Objektname in QuestieDB -> (Beruf, nötige Fertigkeit, Hauptertrag, Nebenertrag)
HERB, MINING = "herb", "mining"
NODES = {
    "Peacebloom": (HERB, 1, 2447, None), "Silverleaf": (HERB, 1, 765, None), "Earthroot": (HERB, 15, 2449, None),
    "Mageroyal": (HERB, 50, 785, None), "Briarthorn": (HERB, 70, 2450, None), "Stranglekelp": (HERB, 85, 3820, None),
    "Bruiseweed": (HERB, 100, 2453, None), "Wild Steelbloom": (HERB, 115, 3355, None), "Grave Moss": (HERB, 120, 3369, None),
    "Kingsblood": (HERB, 125, 3356, None), "Liferoot": (HERB, 150, 3357, None), "Fadeleaf": (HERB, 160, 3818, None),
    "Goldthorn": (HERB, 170, 3821, None), "Khadgar's Whisker": (HERB, 185, 3358, None), "Wintersbite": (HERB, 195, 3819, None),
    "Firebloom": (HERB, 205, 4625, None), "Purple Lotus": (HERB, 210, 8831, None), "Arthas' Tears": (HERB, 220, 8836, None),
    "Sungrass": (HERB, 230, 8838, None), "Blindweed": (HERB, 235, 8839, None), "Ghost Mushroom": (HERB, 245, 8845, None),
    "Gromsblood": (HERB, 250, 8846, None), "Golden Sansam": (HERB, 260, 13464, None), "Dreamfoil": (HERB, 270, 13463, None),
    "Mountain Silversage": (HERB, 280, 13465, None), "Plaguebloom": (HERB, 285, 13466, None), "Icecap": (HERB, 290, 13467, None),
    "Black Lotus": (HERB, 300, 13468, None),
    "Copper Vein": (MINING, 1, 2770, 2835), "Tin Vein": (MINING, 65, 2771, 2836), "Incendicite Mineral Vein": (MINING, 65, 3340, None),
    "Silver Vein": (MINING, 75, 2775, None), "Lesser Bloodstone Deposit": (MINING, 75, 4278, None),
    "Iron Deposit": (MINING, 125, 2772, 2838), "Indurium Mineral Vein": (MINING, 150, 5833, None), "Gold Vein": (MINING, 155, 2776, None),
    "Mithril Deposit": (MINING, 175, 3858, 7912), "Ooze Covered Silver Vein": (MINING, 75, 2775, None),
    "Ooze Covered Gold Vein": (MINING, 155, 2776, None), "Ooze Covered Mithril Deposit": (MINING, 175, 3858, 7912),
    "Truesilver Deposit": (MINING, 230, 7911, None), "Ooze Covered Truesilver Deposit": (MINING, 230, 7911, None),
    "Dark Iron Deposit": (MINING, 230, 11370, None), "Small Thorium Vein": (MINING, 230, 10620, 12365),
    "Ooze Covered Thorium Vein": (MINING, 245, 10620, 12365), "Rich Thorium Vein": (MINING, 255, 10620, 12365),
    "Ooze Covered Rich Thorium Vein": (MINING, 255, 10620, 12365),
}
YIELD = {HERB: 1.6, MINING: 1.7}            # Gegenstände je Vorkommen, solange du keine eigenen Zahlen hast
SIDE_SHARE = 0.6                             # Stein beim Bergbau: so oft je Vorkommen
DEFAULT_RATE = 25.0                          # Vorkommen pro Stunde ohne eigene Zahlen
MIN_HOURS, MIN_NODES = 0.25, 5               # ab hier zählt dein Tempo in einer Zone
PROF_NAMES = {HERB: "Kräuterkunde", MINING: "Bergbau", "skinning": "Kürschnerei", "fishing": "Angeln"}
SKILL_WORDS = {HERB: ("kräuterkunde", "herbalism"), MINING: ("bergbau", "mining"), "skinning": ("kürschnerei", "skinning"),
               "fishing": ("angeln", "fishing")}

_NODE_LOCK_ATTR = "_lz_nodes"


def node_spawns(db, idx) -> dict[int, dict[str, int]]:
    """Je Zone (UiMapID): {Objektname: Anzahl Vorkommen} – einmal je Datenbank und Zonenverzeichnis."""
    cached = getattr(db, _NODE_LOCK_ATTR, None)
    if cached is not None and cached[0] is idx:
        return cached[1]
    from .mapdata import object_spawns
    out: dict[int, dict[str, int]] = {}
    for oid in db.all_ids("Object"):
        r = db.row("Object", oid, 10) or {}
        name = r.get(1)
        if name not in NODES:
            continue
        for area, pts in object_spawns(db, oid).items():
            ui = idx.ui_for_area(area)
            if ui:
                z = out.setdefault(ui, {})
                z[name] = z.get(name, 0) + len(pts)
    try:
        setattr(db, _NODE_LOCK_ATTR, (idx, out))
    except AttributeError:
        pass
    return out


def char_skill(char: dict | None, prof: str) -> int | None:
    """Fertigkeit eines Charakters in einem Sammelberuf (None = unbekannt oder nicht gelernt)."""
    words = SKILL_WORDS.get(prof, ())
    for sk in (char or {}).get("skills") or []:
        if str(sk.get("name", "")).casefold() in words:
            return int(sk.get("rank") or 0)
    return None


def own_gathering(sessions: list[dict], char: str = "") -> dict:
    """Was du gesammelt hast: je (Zone, Beruf) Vorkommen und Gegenstände, dazu Gegenstände je Vorkommen je Beruf."""
    nodes: dict[tuple[int, str], int] = {}
    items: dict[tuple[int, str], dict[int, int]] = {}
    total_nodes: dict[str, int] = {}
    total_items: dict[str, int] = {}
    for s in sessions:
        if char and s.get("char") != char:
            continue
        pins = [p for p in (s.get("map") or {}).get("pins") or [] if p.get("k") == "gather" and p.get("g")]
        for p in pins:
            key = (p["m"], p["g"])
            nodes[key] = nodes.get(key, 0) + 1
            if p.get("id"):
                d = items.setdefault(key, {})
                d[p["id"]] = d.get(p["id"], 0) + 1
            total_nodes[p["g"]] = total_nodes.get(p["g"], 0) + 1
        for prof, got in ((s.get("prof") or {}).get("gathered") or {}).items():
            if any(p["g"] == prof for p in pins):
                total_items[prof] = total_items.get(prof, 0) + sum(
                    int(e.get("n", 0)) if isinstance(e, dict) else int(e or 0) for e in got.values())
    per_node = {prof: total_items[prof] / n for prof, n in total_nodes.items() if n and total_items.get(prof)}
    return {"nodes": nodes, "items": items, "per_node": per_node}


def farm_rows(db, idx, sessions: list[dict], prices: dict[int, int], char: dict | None = None, char_key: str = "",
              item_name=lambda iid: f"#{iid}") -> list[dict]:
    """Zonen zum Farmen, beste zuerst: [{"ui", "zone", "prof", "nodes" (Vorkommen laut QuestieDB), "kinds",
    "value" (Kupfer je Vorkommen), "rate" (Vorkommen/h), "gold_h", "basis": own|mixed|estimate, "skill",
    "need" (nötige Fertigkeit), "top" (Name des wertvollsten Ertrags), "gathered" (deine Vorkommen dort)}]"""
    spawns = node_spawns(db, idx) if db is not None else {}
    mine = [s for s in sessions if not char_key or s.get("char") == char_key]
    own = own_gathering(mine)
    hours = {ui: sec / 3600 for ui, sec in zone_heat(mine, idx, "time").items()}
    keys = {(ui, NODES[name][0]) for ui, z in spawns.items() for name in z}
    keys |= set(own["nodes"])
    rates_all: dict[str, tuple[int, float]] = {}
    for (ui, prof), n in own["nodes"].items():
        if hours.get(ui):
            c, h = rates_all.get(prof, (0, 0.0))
            rates_all[prof] = (c + n, h + hours[ui])
    rows = []
    for ui, prof in keys:
        zone = idx.get(ui)
        if not zone:
            continue
        kinds = {name: n for name, n in spawns.get(ui, {}).items() if NODES[name][0] == prof}
        per_node = own["per_node"].get(prof, YIELD.get(prof, 1.0))
        value, top, top_v = 0.0, "", 0.0
        mine_items = own["items"].get((ui, prof), {})
        if mine_items:                                   # was du dort wirklich gesammelt hast
            total = sum(mine_items.values())
            for iid, n in mine_items.items():
                v = prices.get(iid, 0) * per_node
                value += v * n / total
                if v > top_v:
                    top, top_v = item_name(iid), v
        elif kinds:
            total = sum(kinds.values())
            for name, n in kinds.items():
                _, _, main, side = NODES[name]
                v = prices.get(main, 0) * per_node + (prices.get(side, 0) * SIDE_SHARE if side else 0)
                value += v * n / total
                if v > top_v:
                    top, top_v = item_name(main), v
        gathered = own["nodes"].get((ui, prof), 0)
        h = hours.get(ui, 0.0)
        if gathered >= MIN_NODES and h >= MIN_HOURS:
            rate, rate_own = gathered / h, True
        else:
            c, hh = rates_all.get(prof, (0, 0.0))
            rate, rate_own = (c / hh, False) if c >= MIN_NODES and hh >= MIN_HOURS else (DEFAULT_RATE, False)
        basis = "own" if rate_own and mine_items else ("mixed" if mine_items or prof in rates_all else "estimate")
        need = min((NODES[name][1] for name in kinds), default=0)
        rows.append({"ui": ui, "zone": zone.get("name", str(ui)), "prof": prof, "nodes": sum(kinds.values()),
                     "kinds": dict(sorted(kinds.items(), key=lambda kv: -kv[1])), "value": value, "rate": rate,
                     "gold_h": value * rate, "basis": basis, "skill": char_skill(char, prof), "need": need, "top": top,
                     "gathered": gathered, "priced": value > 0})
    rows.sort(key=lambda r: (-r["gold_h"], -r["nodes"], r["zone"]))
    return rows


def node_points(db, idx, ui: int, prof: str) -> list[tuple[float, float, str]]:
    """Alle Vorkommen eines Berufs auf einer Karte – zum Anzeigen."""
    from .mapdata import object_spawns
    out = []
    for oid in db.all_ids("Object"):
        r = db.row("Object", oid, 10) or {}
        name = r.get(1)
        if name in NODES and NODES[name][0] == prof:
            for area, pts in object_spawns(db, oid).items():
                if idx.ui_for_area(area) == ui:
                    out += [(x, y, name) for x, y in pts]
    return out


def price_table(data: dict, realm: str = "") -> dict[int, int]:
    """Aktuelle AH-Preise (Kupfer) je Gegenstand aus den Auctionator-Daten (mit geteilten Preisen gemischt).
    Ohne Realm der Realm mit den meisten Einträgen."""
    from .auction import auction_row
    realms = data.get("realms") or {}
    if not realms:
        return {}
    if realm not in realms:
        realm = max(realms, key=lambda r: len(realms[r]))
    out = {}
    for key, e in realms[realm].items():
        r = auction_row(key, e, {})
        if r["id"] > 0 and r["price"] > 0:
            out[r["id"]] = r["price"]
    return out
