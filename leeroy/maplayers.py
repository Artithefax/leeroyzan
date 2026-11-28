"""Zusatz-Ebenen der Karte: Heatmap (wo verbringe ich Zeit, wo kommen XP und Gold her) und Erkundungsnebel
(welche Teile einer Zone ein Charakter schon entdeckt hat).

Heatmap: in der Kontinentübersicht je Zone aus den Sitzungen (Zeit, XP, erfarmtes Gold je Zone), in einer Zone als
Raster aus dem aufgezeichneten Weg (wie lange du an jeder Stelle warst).
Nebel: Leeroylink 0.13 liest beim Ausloggen, welche Teile jeder Zone entdeckt sind – die gleichen Stücke, die die
Weltkarte im Spiel über den Nebel legt.
"""
from __future__ import annotations

from .mapdata import ZONE_TYPE, parse_route

HEAT_METRICS = {"time": "Zeit", "xp": "Erfahrung", "gold": "Gold"}
HEAT_CELLS = (36, 24)          # Raster in einer Zone (3 : 2 wie die Karte)
FOG_CELLS = (60, 40)
MAX_GAP = 120                  # längere Pausen zwischen zwei Wegpunkten zählen nicht (Ladebild, AFK)


def _zone_ids_by_name(idx) -> dict[str, int]:
    out = {}
    for ui, e in idx.maps.items():
        if e.get("type") == ZONE_TYPE and e.get("name"):
            out.setdefault(str(e["name"]).casefold(), ui)
    return out


def zone_heat(sessions: list[dict], idx, metric: str = "time") -> dict[int, float]:
    """Je Zone (UiMapID): Sekunden, Erfahrung oder erfarmtes Gold (Beute, Quests, Händlerwert der Beute).
    Die Sitzungen führen Zonen unter ihrem Namen im Spiel; Zonen mit Weg, aber ohne Eintrag, zählen die Zeit des Wegs."""
    by_name = _zone_ids_by_name(idx)
    out: dict[int, float] = {}
    for s in sessions:
        named = set()
        for name, z in ((s.get("explore") or {}).get("zones") or {}).items():
            ui = by_name.get(str(name).casefold())
            if not ui:
                continue
            named.add(ui)
            v = {"time": z.get("sec", 0), "xp": z.get("xp", 0), "gold": z.get("money", 0) + z.get("lootValue", 0)}.get(metric, 0)
            if v:
                out[ui] = out.get(ui, 0) + v
        if metric == "time":
            for sg in (s.get("map") or {}).get("segs") or []:
                if sg["m"] in named:
                    continue
                pts = parse_route(sg.get("d", ""), sg.get("t", 0))
                sec = sum(min(MAX_GAP, b[2] - a[2]) for a, b in zip(pts, pts[1:]))
                if sec:
                    out[sg["m"]] = out.get(sg["m"], 0) + sec
    return out


def route_heat(routes: list[dict], cells: tuple[int, int] = HEAT_CELLS) -> dict[tuple[int, int], float]:
    """Raster einer Zone: Sekunden je Zelle aus den Wegen (jeder Punkt bekommt die Zeit bis zum nächsten)."""
    cw, ch = cells
    out: dict[tuple[int, int], float] = {}
    for r in routes:
        pts = r["pts"]
        for a, b in zip(pts, pts[1:]):
            dt = min(MAX_GAP, max(0, b[2] - a[2]))
            if not dt:
                continue
            cell = (min(cw - 1, max(0, int(a[0] / 100 * cw))), min(ch - 1, max(0, int(a[1] / 100 * ch))))
            out[cell] = out.get(cell, 0) + dt
    return out


def heat_color(v: float, top: float) -> str:
    """Farbe für einen Wert: dunkles Blaugrün → Gold → Rot (wie Wärmebilder, passend zum dunklen Thema)."""
    if top <= 0 or v <= 0:
        return ""
    f = max(0.0, min(1.0, (v / top) ** 0.5))          # Wurzel: auch kleine Werte sieht man
    stops = [(0.0, (30, 90, 90)), (0.45, (230, 187, 112)), (0.75, (255, 140, 40)), (1.0, (230, 50, 40))]
    for (f0, c0), (f1, c1) in zip(stops, stops[1:]):
        if f <= f1:
            k = (f - f0) / (f1 - f0) if f1 > f0 else 0
            r, g, b = (round(c0[i] + (c1[i] - c0[i]) * k) for i in range(3))
            return f"#{r:02x}{g:02x}{b:02x}"
    return "#e63228"


def fog_cells(rects: list[tuple[float, float, float, float]], cells: tuple[int, int] = FOG_CELLS) -> list[tuple[int, int]]:
    """Zellen einer Zone, deren Mitte in keinem entdeckten Stück liegt (Nebel)."""
    cw, ch = cells
    out = []
    for j in range(ch):
        cy = (j + 0.5) / ch * 100
        for i in range(cw):
            cx = (i + 0.5) / cw * 100
            if not any(x1 <= cx <= x2 and y1 <= cy <= y2 for x1, y1, x2, y2 in rects):
                out.append((i, j))
    return out


def explored_share(rects: list[tuple[float, float, float, float]], cells: tuple[int, int] = FOG_CELLS) -> float:
    """Anteil der Karte, den die entdeckten Stücke bedecken (0–1)."""
    total = cells[0] * cells[1]
    return 1 - len(fog_cells(rects, cells)) / total if total else 0.0


def visited_subzones(sessions: list[dict], char: str, zone_name: str) -> list[str]:
    """Orte einer Zone, an denen ein Charakter war (aus den Sitzungen), alphabetisch."""
    out = set()
    want = str(zone_name or "").casefold()
    for s in sessions:
        if char and s.get("char") != char:
            continue
        for name, z in ((s.get("explore") or {}).get("zones") or {}).items():
            if str(name).casefold() == want:
                out.update(x for x in z.get("subs", []) if x)
    return sorted(out, key=str.casefold)
