"""Levelrennen aus Leeroylink (LeeroylinkDB.global.races): zusammenführen und als Bericht zeigen.

Ein Rennen: {"id", "name", "target", "deadline", "created", "creator", "chars": {charKey: True},
             "members": {name_lower: {"name", "class", "lvl", "pct", "gained", "played", "joined", "done", "seen"}}}
Jeder Client kennt die Teilnehmer so, wie er zuletzt von ihnen gehört hat; beim Zusammenführen (mehrere
WoW-Accounts, zwei PCs) gewinnt je Teilnehmer die neuere Meldung ("seen").
"""
from __future__ import annotations

import copy
import time

from .i18n import tr
from .reports import fmt_clock, fmt_day, fmt_dur, fmt_int

MEMBER_NUM = ("lvl", "pct", "gained", "played", "joined", "done", "seen")


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _map(v) -> dict:
    if isinstance(v, dict):
        return v
    if isinstance(v, list):                      # Lua-Tabelle mit 1..n
        return {i + 1: x for i, x in enumerate(v)}
    return {}


def _chars(v) -> list[str]:
    if isinstance(v, list):
        return sorted({str(k) for k in v})
    return sorted(str(k) for k, on in _map(v).items() if on)


def norm_races(raw) -> dict:
    """Rohdaten aus den SavedVariables -> {id: Rennen} mit sauberen Typen."""
    out = {}
    for rid, r in _map(raw).items():
        r = _map(r)
        rid = str(r.get("id") or rid)
        if not rid or not r.get("name"):
            continue
        members = {}
        for key, m in _map(r.get("members")).items():
            m = _map(m)
            e = {"name": str(m.get("name") or key), "class": str(m.get("class") or "")}
            for k in MEMBER_NUM:
                e[k] = _num(m.get(k))
            members[str(key).lower()] = e
        out[rid] = {"id": rid, "name": str(r.get("name")), "target": int(_num(r.get("target"))),
                    "deadline": int(_num(r.get("deadline"))), "created": int(_num(r.get("created"))),
                    "creator": str(r.get("creator") or ""),
                    "chars": _chars(r.get("chars")),
                    "members": members}
    return out


def merge_races(a: dict, b: dict) -> dict:
    """Zwei Stände vereinen (beide roh oder normalisiert): Rennen vereint, je Teilnehmer die neuere Meldung,
    die eigenen Charaktere zusammen."""
    out = copy.deepcopy(_map(a))
    for rid, rb in _map(b).items():
        rb = _map(rb)
        ra = out.get(rid)
        if not isinstance(ra, dict):
            out[rid] = copy.deepcopy(rb)
            continue
        ma, mb = _map(ra.get("members")), _map(rb.get("members"))
        members = dict(copy.deepcopy(ma))
        for k, m in mb.items():
            if k not in members or _num(_map(m).get("seen")) > _num(_map(members[k]).get("seen")):
                members[k] = copy.deepcopy(m)
        ra["members"] = members
        ca, cb = ra.get("chars"), rb.get("chars")
        if isinstance(ca, dict) or isinstance(cb, dict):
            chars = dict(_map(ca)) if isinstance(ca, dict) else {k: True for k in (ca or [])}
            chars.update(_map(cb) if isinstance(cb, dict) else {k: True for k in (cb or [])})
            ra["chars"] = chars
        elif isinstance(ca, list) or isinstance(cb, list):
            ra["chars"] = sorted(set(ca or []) | set(cb or []))
        for k in ("heard", "endNews"):
            if k in rb and k not in ra:
                ra[k] = copy.deepcopy(rb[k])
    return out


def standings(race: dict) -> list[dict]:
    """Teilnehmer nach Platz: wer im Ziel ist (früher zuerst), dann Stufe, Fortschritt, EP."""
    ms = list(race["members"].items())

    def key(kv):
        k, m = kv
        done = m["done"] > 0
        return (0 if done else 1, m["done"] if done else 0, -m["lvl"], -m["pct"], -m["gained"], k)
    out = []
    for place, (k, m) in enumerate(sorted(ms, key=key), 1):
        rate = m["gained"] * 3600 / m["played"] if m["played"] >= 600 else 0
        out.append(dict(m, key=k, place=place, rate=rate))
    return out


def race_state(race: dict, now: float | None = None) -> str:
    now = now or time.time()
    if race["deadline"] and now > race["deadline"]:
        return "ended"
    if race["members"] and all(m["done"] > 0 for m in race["members"].values()):
        return "done"
    return "running"


def races_report(races: dict, now: float | None = None) -> list[tuple[str, str]]:
    """Text-Teile (Text, Tag) für das Textfeld der App."""
    now = now or time.time()
    parts = [(tr("Levelrennen") + "\n", "title")]
    if not races:
        parts += [(tr("Noch kein Rennen. Im Spiel: /lz rennen – ein Rennen anlegen, mit einem Code beitreten oder die "
                      "Gilde fragen. Nach dem Ausloggen erscheint es hier mit Rangliste und Statistik.") + "\n", "dim")]
        return parts
    order = sorted(races.values(), key=lambda r: (race_state(r, now) != "running", -r["created"]))
    for r in order:
        st = race_state(r, now)
        parts.append(("\n" + r["name"] + "\n", "head"))
        bits = [tr("Ziel: Stufe {0}", r["target"])]
        if r["deadline"]:
            left = r["deadline"] - now
            bits.append(tr("Frist {0} {1}", fmt_day(r["deadline"]), fmt_clock(r["deadline"]))
                        + (f" ({tr('noch {0}', fmt_dur(left))})" if left > 0 else ""))
        if r["creator"]:
            bits.append(tr("angelegt von {0}", r["creator"]))
        if st == "ended":
            bits.append(tr("beendet"))
        elif st == "done":
            bits.append(tr("alle im Ziel"))
        if not r["chars"]:
            bits.append(tr("nur gehört, nicht beigetreten"))
        parts.append((" · ".join(bits) + "\n", "dim"))
        rows = standings(r)
        for e in rows:
            tag = "hl" if e["place"] == 1 else ""
            line = tr("{0}. {1} – Stufe {2} ({3} %) · +{4} EP seit dem Beitritt", e["place"], e["name"], int(e["lvl"]),
                      f"{e['pct']:.1f}", fmt_int(e["gained"]))
            if e["rate"] > 0:
                line += " · " + tr("{0} EP/h", fmt_int(e["rate"]))
            if e["played"] > 0:
                line += " · " + tr("{0} gespielt", fmt_dur(e["played"]))
            if e["done"] > 0:
                line += " · " + tr("im Ziel {0} {1}", fmt_day(e["done"]), fmt_clock(e["done"]))
            elif e["seen"] > 0:
                line += " · " + tr("zuletzt {0} {1}", fmt_day(e["seen"]), fmt_clock(e["seen"]))
            parts.append((line + "\n", tag))
        if rows:
            total = sum(e["gained"] for e in rows)
            fastest = max(rows, key=lambda e: e["rate"])
            parts.append((tr("Zusammen +{0} EP", fmt_int(total)), "dim"))
            if fastest["rate"] > 0:
                parts.append((" · " + tr("schnellste: {0} mit {1} EP/h", fastest["name"], fmt_int(fastest["rate"])), "dim"))
            parts.append(("\n", ""))
    return parts
