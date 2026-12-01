"""Leeroylink: Spielsitzungen übernehmen, dauerhaft speichern und robust lesen."""
from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path

from .config import config_dir
from .lua import (
    LINK_ADDON,
    LINK_DB,
    LuaParseError,
    OLD_LINK_ADDON,
    OLD_LINK_DB,
    SESSION_FORMAT,
    parse_lua_savedvariables,
)


# ----- Werte robust lesen ------------------------------------------------- #
def _num(v, default=0):
    if isinstance(v, bool):
        return default
    if isinstance(v, (int, float)):
        return v
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _int(v, default=0) -> int:
    return int(round(_num(v, default)))


def _text(v) -> str:
    return v if isinstance(v, str) else ("" if v is None else str(v))


def _map(v) -> dict:
    if isinstance(v, dict):
        return {str(k): x for k, x in v.items()}
    if isinstance(v, list):
        return {str(i + 1): x for i, x in enumerate(v)}
    return {}


def _list(v) -> list:
    if isinstance(v, list):
        return v
    if isinstance(v, dict):
        try:
            return [v[k] for k in sorted(v, key=lambda k: _num(k))]
        except TypeError:
            return list(v.values())
    return []


def _counts(v) -> dict:
    return {k: _num(x) for k, x in _map(v).items() if _num(x)}


def _items(v) -> dict:
    out = {}
    for k, e in _map(v).items():
        e = _map(e)
        if _int(e.get("n")) <= 0:
            continue
        out[k] = {"name": _text(e.get("name")) or f"#{k}", "q": _int(e.get("q"), 1), "n": _int(e.get("n")),
                  "v": _int(e.get("v")), "p": _int(e.get("p"))}
    return out


def _norm_quests(qu: dict) -> dict:
    """Angenommene, erledigte und abgebrochene Quests."""
    return {
        "accepted": [{"id": _int(_map(q).get("id")), "title": _text(_map(q).get("title")),
                      "lvl": _int(_map(q).get("lvl")), "t": _int(_map(q).get("t"))} for q in _list(qu.get("accepted"))],
        "done": [{"id": _int(_map(q).get("id")), "title": _text(_map(q).get("title")),
                  "xp": _int(_map(q).get("xp")), "money": _int(_map(q).get("money")),
                  "t": _int(_map(q).get("t")), "zone": _text(_map(q).get("zone"))} for q in _list(qu.get("done"))],
        "abandoned": [{"title": _text(_map(q).get("title")), "t": _int(_map(q).get("t"))}
                      for q in _list(qu.get("abandoned"))],
    }


def _norm_loot(lo: dict) -> dict:
    """Beute mit Qualitäten und besonderen Funden."""
    return {"n": _int(lo.get("n")), "value": _int(lo.get("value")),
        "q": {str(_int(k) if str(k).lstrip("-").isdigit() else k): _int(v) for k, v in _map(lo.get("q")).items()},
        "items": _items(lo.get("items")),
        "notable": [{"id": _int(_map(e).get("id")), "name": _text(_map(e).get("name")),
                     "q": _int(_map(e).get("q"), 2), "n": _int(_map(e).get("n"), 1),
                     "t": _int(_map(e).get("t")), "zone": _text(_map(e).get("zone")),
                     "src": _text(_map(e).get("src")), "boss": _text(_map(e).get("boss"))}
                    for e in _list(lo.get("notable"))]}


def _norm_combat(cb: dict) -> dict:
    """Kampfwerte: Schaden, Heilung, Treffer, Zauber."""
    return {
        **{k: _int(cb.get(k)) for k in ("dmg", "dmgPet", "hits", "crits", "maxHit", "heal", "over", "maxHeal",
                                         "taken", "maxTaken", "healTaken", "castN", "buffN", "debuffN",
                                         "buffsGiven", "interrupts", "dispels")},
        **{k: _text(cb.get(k)) for k in ("maxHitSpell", "maxHealSpell", "maxTakenBy", "maxTakenSpell", "err")},
        "maxHitCrit": bool(cb.get("maxHitCrit")),
        "spells": {k: [_int(x) for x in (_list(v) + [0, 0, 0])[:3]] for k, v in _map(cb.get("spells")).items()},
        "heals": {k: [_int(x) for x in (_list(v) + [0, 0, 0])[:3]] for k, v in _map(cb.get("heals")).items()},
        "casts": _counts(cb.get("casts")), "buffs": _counts(cb.get("buffs")), "debuffs": _counts(cb.get("debuffs")),
        "takenBy": _counts(cb.get("takenBy")), "env": _counts(cb.get("env")),
        "swings": {k: _int(_map(cb.get("swings")).get(k))
                   for k in ("n", "hit", "crit", "miss", "dodge", "parry", "block", "glance")},
        "swingsTaken": {k: _int(_map(cb.get("swingsTaken")).get(k))
                        for k in ("n", "hit", "crit", "miss", "dodge", "parry", "block")},
    }


def _norm_kills(ki: dict) -> dict:
    """Kills nach Art und Gegner."""
    return {**{k: _int(ki.get(k)) for k in ("n", "normal", "elite", "rare", "rareelite", "boss", "players", "blows")},
        "mobs": {k: {"name": _text(_map(e).get("name")) or "?", "n": _int(_map(e).get("n")),
                     "c": _text(_map(e).get("c")) or "normal"} for k, e in _map(ki.get("mobs")).items()}}


def _norm_prof(pr: dict) -> dict:
    """Berufe: Fertigkeiten, Hergestelltes, Gesammeltes."""
    return {
        "skills": {k: {"h": _text(_map(e).get("h")), "a": _int(_map(e).get("a")), "b": _int(_map(e).get("b")),
                       "m": _int(_map(e).get("m"))} for k, e in _map(pr.get("skills")).items()},
        "ups": _int(pr.get("ups")),
        "crafted": _items(pr.get("crafted")),
        "gathered": {k: _items(v) for k, v in _map(pr.get("gathered")).items() if _items(v)},
        "learned": [_text(_map(e).get("name")) for e in _list(pr.get("learned")) if _map(e).get("name")],
    }


def _norm_explore(ex: dict) -> dict:
    """Entdeckte Orte und Zeit je Zone."""
    return {
        "found": [{"name": _text(_map(e).get("name")), "xp": _int(_map(e).get("xp")), "zone": _text(_map(e).get("zone")),
                   "t": _int(_map(e).get("t"))} for e in _list(ex.get("found"))],
        "zones": {k: {"sec": _int(_map(z).get("sec")), "subs": sorted(str(x) for x in _map(_map(z).get("subs"))),
                      "xp": _int(_map(z).get("xp")), "money": _int(_map(z).get("money")),
                      "lootValue": _int(_map(z).get("lootValue")), "kills": _int(_map(z).get("kills"))}
                  for k, z in _map(ex.get("zones")).items()},
    }


def _norm_runs(raw) -> list:
    """Dungeons, Schlachtzüge und Schlachtfelder."""
    return [{"name": _text(_map(x).get("name")), "kind": _text(_map(x).get("kind")), "diff": _text(_map(x).get("diff")),
         "size": _int(_map(x).get("size")), "start": _int(_map(x).get("start")), "stop": _int(_map(x).get("stop")),
         "kills": _int(_map(x).get("kills")), "bosses": [_text(b) for b in _list(_map(x).get("bosses"))],
         "wipes": _int(_map(x).get("wipes")), "deaths": _int(_map(x).get("deaths")), "xp": _int(_map(x).get("xp")),
         "money": _int(_map(x).get("money")), "loot": _int(_map(x).get("loot")), "group": _int(_map(x).get("group")),
         "drops": [{"id": _int(_map(d).get("id")), "name": _text(_map(d).get("name")), "q": _int(_map(d).get("q"), 2),
                    "n": _int(_map(d).get("n"), 1), "boss": _text(_map(d).get("boss"))}
                   for d in _list(_map(x).get("drops"))]}
        for x in _list(raw)]


_ROUTE_RX = re.compile(r"^\d+,\d+,\d+(?:;\d+,\d+,\d+)*$")
_PIN_TEXT = ("name", "by", "spell", "inst", "g", "c")
_PIN_INT = ("id", "lvl", "l", "q", "xp")


def _norm_map(raw) -> dict:
    """Wege und Orte (Leeroylink 0.9): Abschnitte bleiben als kompakter Text „x,y,s;…“ (0–10000 je Achse,
    Sekunden seit dem Punkt davor) – die Karte zerlegt sie erst beim Zeichnen."""
    m = _map(raw)
    segs = []
    for sg in _list(m.get("segs")):
        sg = _map(sg)
        d = _text(sg.get("d"))
        if _int(sg.get("m")) > 0 and _int(sg.get("t")) > 0 and d and _ROUTE_RX.match(d):
            segs.append({"m": _int(sg.get("m")), "k": _text(sg.get("k")), "t": _int(sg.get("t")), "d": d})
    pins = []
    for e in _list(m.get("pins")):
        e = _map(e)
        k, mid, t = _text(e.get("k")), _int(e.get("m")), _int(e.get("t"))
        if not k or mid <= 0 or t <= 0:
            continue
        pin = {"k": k, "m": mid, "t": t}
        if e.get("x") is not None and e.get("y") is not None:
            pin["x"] = round(min(10000, max(0, _num(e.get("x")))) / 100, 2)
            pin["y"] = round(min(10000, max(0, _num(e.get("y")))) / 100, 2)
        for key in _PIN_TEXT:
            if _text(e.get(key)):
                pin[key] = _text(e.get(key))
        for key in _PIN_INT:
            if _int(e.get(key)):
                pin[key] = _int(e.get(key))
        pins.append(pin)
    return {"segs": segs, "pins": pins, "n": _int(m.get("n")), "trimmed": bool(m.get("trimmed"))}


def _session_fixups(s: dict) -> None:
    """Werte, die ältere Leeroylink-Versionen oder geschützte Chatzeilen nicht liefern, ergänzen."""
    # Kill-XP: Neuere Clients schützen die Chatzeile im Kampf – dann zählt die XP, die im Kampf kam (Link 0.3.1)
    x = s["xp"]
    if x["combat"] > x["kills"]:
        x["kills"] = x["combat"]
        x["other"] = max(0, x["total"] - x["kills"] - x["quests"] - x["explore"])
    # Ältere Sitzungen aus WoW Forever (kein Kampflog, Link ≤ 0.3.1): Kills aus den XP-Zeilen nehmen
    k = s["kills"]
    if k["n"] == 0 and x["killsN"] > 0:
        k["n"] = k["normal"] = x["killsN"]
    # Spielzeit fehlt (z. B. Absturz vor dem ersten Speichern): Zeitraum nehmen
    if s["played"] <= 0:
        s["played"] = max(0, s["stop"] - s["start"])


def normalize_session(raw, flavor: str = "", account: str = "") -> dict | None:
    """Bringt eine Sitzung aus dem Addon in eine feste Form (JSON-tauglich, alle Felder vorhanden)."""
    r = _map(raw)
    char = _text(r.get("char"))
    start = _int(r.get("start"))
    if not char or start <= 0:
        return None
    g = lambda key: _map(r.get(key))   # noqa: E731
    tm, lv, xp, mo, qu, lo, cb, ki, mv, pr, ex = (g(k) for k in (
        "time", "level", "xp", "money", "quests", "loot", "combat", "kills", "move", "prof", "explore"))
    name, _, realm = char.partition("-")
    s = {
        "format": SESSION_FORMAT,
        "id": _text(r.get("id")) or f"{char}:{start}",
        "char": char, "name": _text(r.get("name")) or name, "realm": _text(r.get("realm")) or realm,
        "class": _text(r.get("class")), "race": _text(r.get("race")), "faction": _text(r.get("faction")),
        "addon": _text(r.get("addon")), "interface": _int(r.get("interface")),
        "flavor": flavor, "account": account,
        "start": start, "stop": max(start, _int(r.get("stop"), start)), "saved": _int(r.get("saved")),
        "played": _int(r.get("played")), "resumes": _int(r.get("resumes")),
        "playedTotal": _int(r.get("playedTotal")),
        "time": {k: _int(tm.get(k)) for k in ("combat", "afk", "rest", "dead", "taxi", "instance")},
        "level": {"from": _int(lv.get("from")), "to": _int(lv.get("to")),
                  "ups": [{"l": _int(_map(u).get("l")), "t": _int(_map(u).get("t"))} for u in _list(lv.get("ups"))]},
        "xp": {k: _int(xp.get(k)) for k in ("total", "kills", "quests", "explore", "other", "killsN", "combat")},
        "money": {"v": _int(mo.get("v")), "start": _int(mo.get("start")), "stop": _int(mo.get("stop")),
                  "income": _int(mo.get("income")), "spent": _int(mo.get("spent")), "drift": _int(mo.get("drift")),
                  "gain": _counts(mo.get("gain")), "spend": _counts(mo.get("spend"))},
        "quests": _norm_quests(qu),
        "loot": _norm_loot(lo),
        "combat": _norm_combat(cb),
        "kills": _norm_kills(ki),
        "bosses": [{"name": _text(_map(b).get("name")), "t": _int(_map(b).get("t")), "inst": _text(_map(b).get("inst")),
                    "sec": _int(_map(b).get("sec"))} for b in _list(r.get("bosses"))],
        "wipes": _int(r.get("wipes")),
        "deaths": [{k: (_int(_map(d).get(k)) if k in ("t", "lvl") else _text(_map(d).get(k)))
                    for k in ("t", "zone", "sub", "by", "spell", "lvl", "inst")} for d in _list(r.get("deaths"))],
        "deathN": _int(r.get("deathN")),
        "move": {k: _num(mv.get(k)) for k in ("foot", "mount", "swim", "taxi", "ghost", "steps", "jumps")},
        "prof": _norm_prof(pr),
        "spellsLearned": [_text(_map(e).get("name")) for e in _list(r.get("spellsLearned")) if _map(e).get("name")],
        "explore": _norm_explore(ex),
        "runs": _norm_runs(r.get("runs")),
        "rep": _counts(r.get("rep")),
        "map": _norm_map(r.get("map")),
        "xpNow": _int(r.get("xpNow")), "xpMax": _int(r.get("xpMax")),
        "legacy": False,
    }
    _session_fixups(s)
    return s


def legacy_session(raw, flavor: str = "", account: str = "") -> dict | None:
    """Sitzungen aus Leeroylink 0.1 (nur Dauer, Gold, XP, Kills)."""
    r = _map(raw)
    s = normalize_session({"char": r.get("char"), "start": r.get("start"),
                           "stop": _int(r.get("start")) + _int(r.get("duration")),
                           "saved": _int(r.get("start")) + _int(r.get("duration")),
                           "played": r.get("duration"), "level": {"from": r.get("level"), "to": r.get("level")},
                           "xp": {"total": r.get("xp")}, "kills": {"n": r.get("kills"), "normal": r.get("kills")}},
                          flavor, account)
    if s:
        s["legacy"] = True
        s["money"]["stop"] = s["money"]["start"] + _int(r.get("money"))
        s["money"]["net"] = _int(r.get("money"))
    return s


def session_net_money(s: dict) -> int:
    """Kontostand am Ende minus Kontostand am Anfang (mit Überweisungen, Käufen …)."""
    m = s.get("money", {})
    if "net" in m:
        return _int(m["net"])
    return _int(m.get("stop")) - _int(m.get("start"))


# Gold-Quellen (Leeroylink 0.12, money.v = 2): was erfarmt ist, was nur zwischen Charakteren wandert
FARM_SOURCES = ("loot", "quest", "vendor", "auction")
FARM_SOURCES_OLD = ("loot", "quest", "vendor")        # bis 0.11: AH-Erlöse steckten ungeteilt in „Post“
TRANSFER_KINDS = ("twink", "mail", "trade")
MONEY_V = 2


def money_breakdown(s: dict) -> dict:
    """Gold einer Sitzung, aufgeteilt:
    farmed = Beute + Quests + Händlerverkäufe + AH-Erlöse, income = alle Einnahmen ohne Transfers und
    AH-Rückzahlungen, spent = Ausgaben ohne Transfers (AH-Rückzahlungen verrechnet), tin/tout = Transfers
    (Twinks, Post von und an Spieler, Handel), net = Kontostandsänderung, drift = nicht zugeordnet.
    gain/spend = Aufschlüsselung ohne Transfers; old = aufgezeichnet vor Leeroylink 0.12."""
    m = s.get("money", {}) or {}
    net = session_net_money(s)
    if s.get("legacy"):
        return {"farmed": max(0, net), "income": max(0, net), "spent": max(0, -net), "net": net, "tin": 0, "tout": 0,
                "transfers": {}, "gain": {}, "spend": {}, "drift": 0, "old": True}
    gain = {k: _int(v) for k, v in (m.get("gain") or {}).items() if _int(v)}
    spend = {k: _int(v) for k, v in (m.get("spend") or {}).items() if _int(v)}
    new = _int(m.get("v")) >= MONEY_V
    transfers: dict[str, tuple[int, int]] = {}
    refund = 0
    if new:
        transfers = {k: (gain.pop(k, 0), spend.pop(k, 0)) for k in TRANSFER_KINDS if gain.get(k) or spend.get(k)}
        refund = gain.pop("refund", 0)
        if refund and spend.get("auction"):
            back = min(refund, spend["auction"])
            spend["auction"] -= back
            if not spend["auction"]:
                del spend["auction"]
    farmed = sum(gain.get(k, 0) for k in (FARM_SOURCES if new else FARM_SOURCES_OLD))
    tin = sum(a for a, _ in transfers.values())
    tout = sum(b for _, b in transfers.values())
    return {"farmed": farmed, "income": sum(gain.values()), "spent": sum(spend.values()), "net": net,
            "tin": tin, "tout": tout, "transfers": transfers, "gain": gain, "spend": spend,
            "drift": _int(m.get("drift")) if new else 0, "old": not new}


def session_farmed(s: dict) -> int:
    """Erfarmtes Gold einer Sitzung (ohne Überweisungen und Käufe)."""
    return money_breakdown(s)["farmed"]


# ----- Dateien ------------------------------------------------------------ #
def link_savedvariables(root: str, flavor: str) -> list[Path]:
    """Alle SavedVariables-Dateien des Addons in dieser Spielversion (eine pro WoW-Account)."""
    base = Path(root) / flavor / "WTF" / "Account"
    if not root or not flavor or not base.is_dir():
        return []
    out = []
    for acc in sorted(p for p in base.iterdir() if p.is_dir()):
        for name in (LINK_ADDON, OLD_LINK_ADDON):      # noch nicht umgestellt: die alte Datei lesen
            f = acc / "SavedVariables" / f"{name}.lua"
            if f.is_file():
                out.append(f)
                break
    return out


def link_signature(root: str, flavor: str) -> tuple:
    out = []
    for p in link_savedvariables(root, flavor):
        try:
            st = p.stat()
            out.append((str(p), st.st_size, st.st_mtime_ns))
        except OSError:
            pass
    return tuple(out)


def sessions_dir(flavor: str) -> Path:
    name = re.sub(r"[^A-Za-z0-9]+", "", flavor) or "wow"
    return config_dir() / "sessions" / name


def _safe_name(text: str) -> str:
    return re.sub(r"[^\w.-]+", "_", text, flags=re.UNICODE).strip("_")[:60] or "char"


def session_path(flavor: str, s: dict) -> Path:
    stamp = datetime.fromtimestamp(s["start"]).strftime("%Y%m%d-%H%M%S")
    return sessions_dir(flavor) / f"{stamp}_{_safe_name(s['char'])}.json"


def read_link_db(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    values = parse_lua_savedvariables(text)
    db = values.get(LINK_DB)
    if not isinstance(db, dict):
        db = values.get(OLD_LINK_DB)
    return db if isinstance(db, dict) else {}


def sessions_in_db(db: dict, flavor: str = "", account: str = "") -> list[dict]:
    g = _map(db.get("global"))
    out = []
    for raw in _list(g.get("sessionLog")):
        if _int(_map(raw).get("v")) >= SESSION_FORMAT:
            s = normalize_session(raw, flavor, account)
            if s:
                out.append(s)
    for raw in _list(g.get("sessions")):          # alte Version 0.1
        s = legacy_session(raw, flavor, account)
        if s:
            out.append(s)
    return out


_SESSION_CACHE: dict[str, tuple[int, dict]] = {}     # Pfad -> (Änderungszeit, Sitzung)


def load_sessions(flavor: str) -> list[dict]:
    """Alle gespeicherten Sitzungen dieser Spielversion, neueste zuerst (unveränderte Dateien aus dem Cache)."""
    out = []
    d = sessions_dir(flavor)
    if not d.is_dir():
        return out
    for p in d.glob("*.json"):
        key = str(p)
        try:
            mtime = p.stat().st_mtime_ns
            cached = _SESSION_CACHE.get(key)
            if cached and cached[0] == mtime:
                s = cached[1]
            else:
                s = json.loads(p.read_text(encoding="utf-8"))
                _SESSION_CACHE[key] = (mtime, s)
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(s, dict) and s.get("char") and s.get("start"):
            s["_file"] = key
            k, x = s.get("kills"), s.get("xp")       # schon archivierte Forever-Sitzungen ohne Kills
            if isinstance(k, dict) and isinstance(x, dict) and not k.get("n") and x.get("killsN"):
                k["n"] = k["normal"] = x["killsN"]
            out.append(s)
    out.sort(key=lambda s: s.get("start", 0), reverse=True)
    return out


def save_session(flavor: str, s: dict) -> Path:
    p = session_path(flavor, s)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    data = {k: v for k, v in s.items() if not k.startswith("_")}
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)
    return p


def _deleted_file(flavor: str) -> Path:
    return sessions_dir(flavor) / "deleted.txt"


def deleted_session_ids(flavor: str) -> set[str]:
    try:
        return {l.strip() for l in _deleted_file(flavor).read_text(encoding="utf-8").splitlines() if l.strip()}
    except OSError:
        return set()


def delete_session(flavor: str, s: dict) -> None:
    """Entfernt eine Sitzung aus dem Archiv und merkt sich die ID, damit sie nicht wieder importiert wird."""
    p = Path(s.get("_file") or session_path(flavor, s))
    p.unlink(missing_ok=True)
    f = _deleted_file(flavor)
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "a", encoding="utf-8") as fh:
        fh.write(s["id"] + "\n")


def char_aliases(dbs: list[tuple[str, dict]]) -> dict[str, str]:
    """Charaktere, die Leeroylink umbenannt hat: {"Name-Forever": "Name-Realm"} (WoW Forever verbirgt seit dem
    20.11.2026 den Realm; Leeroylink 0.10 hat solange unter dem Platzhalter gespeichert)."""
    out = {}
    for _account, db in dbs:
        for old, new in _map(_map(db.get("global")).get("charAliases")).items():
            if isinstance(old, str) and isinstance(new, str) and old and new and old != new and "-" in new:
                out[old] = new
    return out


PLACEHOLDER_REALM = "Forever"     # Leeroylink: Realm unbekannt (WoW Forever verbirgt ihn vor Addons), LZ.NO_REALM


def placeholder_aliases(flavor: str, dbs: list[tuple[str, dict]]) -> dict[str, str]:
    """„Name-Forever“ → „Name-Realm“, wenn der richtige Realm eindeutig ist: Leeroylink hat eine Sitzung unter dem
    Platzhalter gespeichert, ohne die Umbenennung zu merken – z. B. auf einem zweiten PC vor dem ersten Abgleich.
    Bekannt sind Realms aus den Charakteren und Sitzungen von Leeroylink und aus den archivierten Sitzungen."""
    realms: dict[str, set[str]] = {}

    def add(key) -> None:
        if not isinstance(key, str):
            return
        name, _, realm = key.partition("-")
        if name and realm and realm != PLACEHOLDER_REALM:
            realms.setdefault(name.casefold(), set()).add(f"{name}-{realm}")
    for _account, db in dbs:
        for key in _map(db.get("chars")):
            add(key)
        for raw in _list(_map(db.get("global")).get("sessionLog")):
            add(_map(raw).get("char"))
    d = sessions_dir(flavor)
    placeholders = set()
    for f in d.glob("*.json") if d.is_dir() else []:
        stem = f.stem.partition("_")[2]
        if stem.endswith("-" + PLACEHOLDER_REALM):
            placeholders.add(stem)
        else:
            try:
                add(json.loads(f.read_text(encoding="utf-8")).get("char"))
            except (OSError, ValueError, AttributeError):
                continue
    for _account, db in dbs:
        placeholders |= {k for k in _map(db.get("chars")) if isinstance(k, str) and k.endswith("-" + PLACEHOLDER_REALM)}
        placeholders |= {_map(r).get("char") for r in _list(_map(db.get("global")).get("sessionLog"))
                         if str(_map(r).get("char") or "").endswith("-" + PLACEHOLDER_REALM)}
    out = {}
    for key in placeholders:
        name = key[:-len(PLACEHOLDER_REALM) - 1]
        found = realms.get(name.casefold(), set())
        if len(found) == 1:
            out[key] = next(iter(found))
    return out


def _apply_alias(s: dict, aliases: dict[str, str]) -> bool:
    new = aliases.get(s.get("char"))
    if not new:
        return False
    name, _, realm = new.partition("-")
    s["char"], s["realm"] = new, realm
    s["name"] = s.get("name") or name
    return True


def migrate_char_aliases(flavor: str, aliases: dict[str, str]) -> int:
    """Ordnet archivierte Sitzungen dem richtigen Charakter zu (Datei und Feld „char“); die ID bleibt gleich."""
    d = sessions_dir(flavor)
    if not aliases or not d.is_dir():
        return 0
    n = 0
    for p in sorted(d.glob("*.json")):
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(s, dict) or not s.get("start") or not _apply_alias(s, aliases):
            continue
        target = session_path(flavor, s)
        if target != p and target.is_file():
            try:
                other = json.loads(target.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                other = None
            if isinstance(other, dict) and (_int(other.get("saved")), _int(other.get("played"))) >= \
                    (_int(s.get("saved")), _int(s.get("played"))):
                p.unlink(missing_ok=True)          # die neuere Fassung liegt schon unter dem richtigen Namen
                n += 1
                continue
        save_session(flavor, s)
        if target != p:
            p.unlink(missing_ok=True)
        n += 1
    return n


def import_link_sessions(root: str, flavor: str) -> dict:
    """Übernimmt neue und fortgesetzte Sitzungen aus allen Accounts. Schreibt nie in WoW-Dateien."""
    from .linkdata import link_state_from_dbs
    result = {"new": [], "updated": [], "errors": [], "files": 0, "renamed": 0}
    deleted = deleted_session_ids(flavor)
    dbs = []
    for path in link_savedvariables(root, flavor):
        account = path.parent.parent.name
        try:
            db = read_link_db(path)
        except (OSError, LuaParseError) as e:
            result["errors"].append(f"{path.name} ({account}): {e}")
            continue
        result["files"] += 1
        dbs.append((account, db))
    aliases = {**placeholder_aliases(flavor, dbs), **char_aliases(dbs)}   # was Leeroylink selbst gemerkt hat, gilt
    result["renamed"] = migrate_char_aliases(flavor, aliases)
    for account, db in dbs:
        for s in sessions_in_db(db, flavor, account):
            if s["id"] in deleted:
                continue
            _apply_alias(s, aliases)
            target = session_path(flavor, s)
            old = None
            if target.is_file():
                try:
                    old = json.loads(target.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    old = None
            if old is not None:
                if s["legacy"] and not old.get("legacy"):
                    continue                      # nie eine volle Sitzung durch die alte Kurzform ersetzen
                if (s["saved"], s["played"]) <= (_int(old.get("saved")), _int(old.get("played"))):
                    continue
            s["imported"] = int(time.time())
            if old is not None and old.get("imported_first"):
                s["imported_first"] = old["imported_first"]
            else:
                s["imported_first"] = s["imported"]
            save_session(flavor, s)
            (result["updated"] if old is not None else result["new"]).append(s)
    result["state"] = link_state_from_dbs(dbs)
    return result
