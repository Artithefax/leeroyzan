"""Wegpunkte fürs Spiel und die Questroute.

Wegpunkte setzt man auf der Karte in Leeroyzan (Rechtsklick, Auswahl, Wachposten, Questroute). Leeroyzan schreibt
sie in Data.lua; Leeroylink zeigt sie nach /reload als Pins auf der Weltkarte und mit einem Pfeil, der zum nächsten
zeigt. Koordinaten in Prozent der Zonenkarte (0–100), Karte als UiMapID – wie überall auf der Karte.

Die Questroute ordnet die offenen Ziele und Abgaben einer Zone zu einem kurzen Weg: nächster Nachbar und danach
2-opt, wobei eine Abgabe erst nach dem Ziel ihrer Quest kommen darf.
"""
from __future__ import annotations

import math
import time

from .i18n import tr

MAX_WAYPOINTS = 100
ASPECT = 1.5                  # Zonenkarten sind 3 : 2 – ein Prozent nach rechts ist 1,5-mal so weit wie nach unten
MERGE_DIST = 1.5              # Stopps, die näher beieinander liegen (in Prozent der Kartenhöhe), werden einer
CLUSTER_DIST = 6.0            # Fundorte eines Ziels in diesem Umkreis zählen zur selben Stelle


# ----- Wegpunkte ------------------------------------------------------------------------- #
def ways(cfg: dict, flavor: str) -> dict:
    """{"at": Zeitstempel, "name": Titel der Liste, "list": [{"m", "x", "y", "n"}]} einer Spielversion."""
    store = cfg.setdefault("waypoints", {})
    w = store.get(flavor)
    if not isinstance(w, dict) or not isinstance(w.get("list"), list):
        w = store[flavor] = {"at": 0, "name": "", "list": []}
    return w


def _way(m: int, x: float, y: float, n: str) -> dict | None:
    try:
        m, x, y = int(m), float(x), float(y)
    except (TypeError, ValueError):
        return None
    if m <= 0 or not (0 <= x <= 100 and 0 <= y <= 100):
        return None
    return {"m": m, "x": round(x, 2), "y": round(y, 2), "n": str(n or f"{x:.1f}, {y:.1f}")[:80]}


def set_ways(cfg: dict, flavor: str, points: list[dict], name: str = "") -> dict:
    """Ersetzt die Liste (Questroute, Wachposten). Neuer Zeitstempel: im Spiel beginnt sie von vorn."""
    w = ways(cfg, flavor)
    w["list"] = [e for e in (_way(p.get("m"), p.get("x"), p.get("y"), p.get("n", "")) for p in points) if e][:MAX_WAYPOINTS]
    w["name"], w["at"] = str(name or "")[:80], int(time.time())
    return w


def add_way(cfg: dict, flavor: str, m: int, x: float, y: float, n: str = "") -> dict | None:
    w = ways(cfg, flavor)
    e = _way(m, x, y, n)
    if e is None or len(w["list"]) >= MAX_WAYPOINTS:
        return None
    w["list"].append(e)
    w["at"] = int(time.time())
    return e


def remove_way(cfg: dict, flavor: str, i: int) -> None:
    w = ways(cfg, flavor)
    if 0 <= i < len(w["list"]):
        del w["list"][i]
        w["at"] = int(time.time())


def clear_ways(cfg: dict, flavor: str) -> None:
    w = ways(cfg, flavor)
    w["list"], w["name"], w["at"] = [], "", int(time.time())


def ways_payload(cfg: dict, flavor: str) -> dict:
    """Für Data.lua – leer, wenn es keine Wegpunkte gibt."""
    w = ways(cfg, flavor)
    if not w["list"]:
        return {}
    return {"at": int(w["at"]), "name": w["name"], "list": [dict(e) for e in w["list"]]}


# ----- Questroute ------------------------------------------------------------------------ #
def _dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot((a[0] - b[0]) * ASPECT, a[1] - b[1])


def _best_spot(spots: list[tuple[float, float, str]], start: tuple[float, float] | None) -> tuple[float, float, str, int]:
    """Die Stelle mit den meisten Fundorten im Umkreis (bei Gleichstand die nähere) – dort lohnt sich das Ziel."""
    best, best_key = None, None
    for x, y, name in spots:
        n = sum(1 for a, b, _ in spots if _dist((x, y), (a, b)) <= CLUSTER_DIST)
        key = (n, -(_dist((x, y), start) if start else 0))
        if best_key is None or key > best_key:
            best, best_key = (x, y, name, n), key
    return best


def route_stops(active: list[dict], start: tuple[float, float] | None = None) -> list[dict]:
    """Stopps einer Zone: je offener Quest die beste Stelle ihrer Ziele, dann ihre Abgabe; fertige Quests nur
    die Abgabe. [{"x", "y", "kind": "obj"|"end", "qid", "label", "after": Index der Voraussetzung oder None}]"""
    stops: list[dict] = []
    for q in active:
        title = q.get("title") or f"#{q.get('qid')}"
        need = None
        if not q.get("done") and q.get("spots"):
            x, y, name, n = _best_spot(q["spots"], start)
            stops.append({"x": x, "y": y, "kind": "obj", "qid": q["qid"], "label": f"{title}: {name}", "after": None, "n": n})
            need = len(stops) - 1
        if q.get("end"):
            x, y, name = min(q["end"], key=lambda e: _dist((e[0], e[1]), (stops[need]["x"], stops[need]["y"])) if need is not None else 0)
            stops.append({"x": x, "y": y, "kind": "end", "qid": q["qid"], "label": tr("{0} abgeben bei {1}", title, name),
                          "after": need})
    return stops


def _valid(order: list[int], stops: list[dict]) -> bool:
    pos = {s: i for i, s in enumerate(order)}
    return all(stops[s]["after"] is None or pos[stops[s]["after"]] < pos[s] for s in order)


def _length(order: list[int], pts: list[tuple[float, float]], start: tuple[float, float] | None) -> float:
    total = _dist(start, pts[order[0]]) if start and order else 0.0
    return total + sum(_dist(pts[a], pts[b]) for a, b in zip(order, order[1:]))


def order_stops(stops: list[dict], start: tuple[float, float] | None = None) -> list[int]:
    """Reihenfolge der Stopps: nächster erlaubter Nachbar, danach 2-opt (nur Umkehrungen, die die Reihenfolge
    Ziel → Abgabe nicht verletzen)."""
    n = len(stops)
    if n == 0:
        return []
    pts = [(s["x"], s["y"]) for s in stops]
    left, order = set(range(n)), []
    here = start
    while left:
        ok = [i for i in left if stops[i]["after"] is None or stops[i]["after"] in order]
        nxt = min(ok, key=lambda i: (_dist(here, pts[i]) if here else (pts[i][0], pts[i][1]), i))
        order.append(nxt)
        left.discard(nxt)
        here = pts[nxt]
    best = _length(order, pts, start)
    improved, rounds = True, 0
    while improved and rounds < 50:
        improved, rounds = False, rounds + 1
        for i in range(n - 1):
            for k in range(i + 1, n):
                cand = order[:i] + order[i:k + 1][::-1] + order[k + 1:]
                if not _valid(cand, stops):
                    continue
                length = _length(cand, pts, start)
                if length < best - 1e-9:
                    order, best, improved = cand, length, True
    return order


def quest_route(active: list[dict], start: tuple[float, float] | None = None) -> dict:
    """Die Questroute einer Zone: {"stops": [geordnet, mit "nr" und "labels"], "length": Weg in Kartenprozent}.
    Stopps an fast derselben Stelle (z. B. zwei Abgaben beim selben NPC) werden einer."""
    stops = route_stops(active, start)
    order = order_stops(stops, start)
    out: list[dict] = []
    for i in order:
        s = stops[i]
        if out and _dist((out[-1]["x"], out[-1]["y"]), (s["x"], s["y"])) <= MERGE_DIST:
            out[-1]["labels"].append(s["label"])
            out[-1]["qids"].append(s["qid"])
            continue
        out.append({"x": s["x"], "y": s["y"], "kind": s["kind"], "labels": [s["label"]], "qids": [s["qid"]]})
    for k, s in enumerate(out, 1):
        s["nr"] = k
    pts = [(s["x"], s["y"]) for s in out]
    length = (_dist(start, pts[0]) if start and pts else 0.0) + sum(_dist(a, b) for a, b in zip(pts, pts[1:]))
    return {"stops": out, "length": length}


def route_waypoints(route: dict, ui: int) -> list[dict]:
    """Die Stopps einer Questroute als Wegpunkte (Name = erstes Ziel, „+n“ bei mehreren)."""
    out = []
    for s in route.get("stops", []):
        label = s["labels"][0] + (f" (+{len(s['labels']) - 1})" if len(s["labels"]) > 1 else "")
        out.append({"m": ui, "x": s["x"], "y": s["y"], "n": f"{s['nr']}. {label}"})
    return out
