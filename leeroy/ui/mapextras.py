"""Karte, Zusätze: Wegpunkte fürs Spiel, Questroute, Heatmap und Erkundungsnebel, Farm-Planer, Instanzkarten.
(Mixin, wird in App eingemischt – baut auf MapPage auf.)"""
from __future__ import annotations

from datetime import datetime

from tkinter import ttk
import tkinter as tk

from ..config import log, save_config
from ..farming import PROF_NAMES, farm_rows, node_points, price_table
from ..i18n import tr
from ..instances import INSTANCES, instance_bosses, kill_history
from ..maplayers import HEAT_CELLS, HEAT_METRICS, FOG_CELLS, explored_share, fog_cells, heat_color, route_heat, visited_subzones, zone_heat
from ..mapdata import ZONE_TYPE, DUNGEON_TYPE, ZoneIndex, quest_layer, way_command
from ..reports import fmt_dur, fmt_money
from ..routeimage import route_image
from ..waypoints import add_way, clear_ways, quest_route, remove_way, route_waypoints, set_ways, ways
from .theme import THEME

ROUTE_COLOR = "#4fc3d9"
WAY_COLOR = "#ffd100"


class MapExtrasMixin:
    """Teil des Hauptfensters (wird in App eingemischt)."""

    # ----- Aufbau (aus MapPage._page_map) ----------------------------------------------------- #
    def _map_extras_bar(self, bar):
        t = THEME
        style = {"tearoff": False, "bg": t["panel"], "fg": t["text"], "activebackground": t["gold_deep"],
                 "activeforeground": t["text"], "bd": 0, "font": self.fonts["base"]}
        self._map_route = None
        self._map_inst = None
        self._map_instances: list[dict] = []
        self._map_extra_note = ""
        ib = ttk.Menubutton(bar, text=tr("Instanzen"), width=12)
        ib.pack(side="left", padx=(8, 0))
        self.map_inst_menu = tk.Menu(ib, **style)
        ib["menu"] = self.map_inst_menu
        self.map_inst_btn = ib
        pb = ttk.Menubutton(bar, text=tr("Planen"), width=10)
        pb.pack(side="left", padx=(8, 0))
        pm = tk.Menu(pb, **style)
        pm.add_command(label=tr("Questroute für diese Zone"), command=self.map_route_make)
        pm.add_command(label=tr("Farm-Planer …"), command=self.map_farm_open)
        pm.add_separator()
        pm.add_command(label=tr("Wegpunkte fürs Spiel zeigen"), command=self.map_ways_show)
        pm.add_command(label=tr("Wegpunkte fürs Spiel löschen"), command=self.map_ways_clear)
        pb["menu"] = pm

    def _map_extras_layers(self, lbox):
        row = ttk.Frame(lbox, style="Panel.TFrame")
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text=tr("Heatmap zeigt:"), style="Panel.TLabel").pack(side="left")
        self.map_heat_var = tk.StringVar(value=self.cfg.get("map_heat", "time"))
        for key, name in HEAT_METRICS.items():
            ttk.Radiobutton(row, text=tr(name), value=key, variable=self.map_heat_var,
                            command=self._map_heat_changed).pack(side="left", padx=(6, 0))

    def _map_extras_side(self, side):
        box = self._card_box(side, pady=(10, 0), title=tr("Wegpunkte fürs Spiel"))
        self.map_ways_var = tk.StringVar()
        ttk.Label(box, textvariable=self.map_ways_var, style="Panel.TLabel", wraplength=300, justify="left").pack(anchor="w")
        row = ttk.Frame(box, style="Panel.TFrame")
        row.pack(fill="x", pady=(6, 0))
        ttk.Button(row, text=tr("Liste"), command=self.map_ways_show).pack(side="left")
        ttk.Button(row, text=tr("Leeren"), command=self.map_ways_clear).pack(side="left", padx=(6, 0))
        self._map_ways_label()

    def _map_heat_changed(self):
        self.cfg["map_heat"] = self.map_heat_var.get()
        if not self.map_layer_vars["heat"].get():
            self.map_layer_vars["heat"].set(True)
            self.cfg["map_layers"] = {k: v.get() for k, v in self.map_layer_vars.items()}
        self.map_redraw()

    def _map_extras_loaded(self, instances: list[dict]):
        """Nach dem Laden der Kartendaten: das Instanzen-Menü füllen."""
        self._map_instances = instances
        m = self.map_inst_menu
        m.delete(0, "end")
        for kind, label in (("dungeon", "Dungeons"), ("raid", "Schlachtzüge")):
            t = THEME
            sub = tk.Menu(m, tearoff=False, bg=t["panel"], fg=t["text"], activebackground=t["gold_deep"],
                          activeforeground=t["text"], bd=0, font=self.fonts["base"])
            for inst in instances:
                if inst["kind"] == kind:
                    lv = inst["levels"]
                    text = f"{inst['name']}  ({lv[0]}–{lv[1]})" if lv[0] != lv[1] else f"{inst['name']}  ({lv[0]})"
                    sub.add_command(label=text, command=lambda u=inst["ui"]: self.map_show(u, fit=True))
            m.add_cascade(label=tr(label), menu=sub)

    # ----- Wegpunkte fürs Spiel ------------------------------------------------------------ #
    def _map_ways_label(self):
        if not hasattr(self, "map_ways_var"):
            return
        w = ways(self.cfg, self.flavor) if self.flavor else {"list": []}
        n = len(w["list"])
        if not n:
            self.map_ways_var.set(tr("Keine. Rechtsklick auf die Karte oder „Wegpunkt fürs Spiel“ bei einer Auswahl."))
        else:
            name = f"„{w['name']}“ · " if w.get("name") else ""
            self.map_ways_var.set(name + (tr("1 Wegpunkt") if n == 1 else tr("{0} Wegpunkte", n))
                                  + " · " + tr("im Spiel nach /reload"))

    def _map_ways_changed(self, text: str = ""):
        save_config(self.cfg)
        self.schedule_link_write()
        self._map_ways_label()
        self.map_redraw()
        if text:
            self.set_status(text)

    def _map_can_way(self) -> bool:
        e = self.map_idx.get(self.map_ui) if self.map_idx and self.map_ui else None
        return bool(e and e.get("type") == ZONE_TYPE and self.flavor)

    def map_way_add(self, x: float, y: float, name: str = ""):
        if not self._map_can_way():
            return
        e = add_way(self.cfg, self.flavor, self.map_ui, x, y, name or f"{self.map_idx.name(self.map_ui)} {x:.1f}, {y:.1f}")
        if e is None:
            self.set_status(tr("Mehr Wegpunkte gehen nicht – erst welche löschen."))
            return
        self._map_ways_changed(tr("Wegpunkt gesetzt: {0} – im Spiel nach /reload.", e["n"]))

    def map_ways_clear(self):
        if not self.flavor:
            return
        clear_ways(self.cfg, self.flavor)
        self._map_ways_changed(tr("Wegpunkte fürs Spiel gelöscht."))
        if getattr(self, "_map_showing_ways", False):
            self.map_ways_show()

    def map_ways_show(self):
        if not self.flavor or self.map_idx is None:
            return
        w = ways(self.cfg, self.flavor)
        self._map_showing_ways = True
        parts = [(tr("Wegpunkte fürs Spiel") + "\n", "title")]
        if w.get("name"):
            parts.append((w["name"] + "\n", ""))
        parts.append((tr("Leeroylink zeigt sie nach /reload als Pins auf der Weltkarte und mit einem Pfeil, der zum "
                         "nächsten zeigt. Erreichte hakt es selbst ab.") + "\n\n", "dim"))
        if not w["list"]:
            parts.append((tr("Noch keine. Rechtsklick auf die Karte → „Wegpunkt fürs Spiel setzen“.") + "\n", "dim"))
        self._map_detail(parts, [(tr("Alle löschen"), self.map_ways_clear)] if w["list"] else [])
        txt = self.map_text
        txt.configure(state="normal")
        for i, e in enumerate(w["list"]):
            txt.insert("end", f"{i + 1}. ", "dim")
            tag, rm = f"way{i}", f"wayrm{i}"
            txt.insert("end", e["n"], ("link", tag))
            txt.insert("end", f"  {self.map_idx.name(e['m'])} {e['x']:.1f}, {e['y']:.1f}  ", "dim")
            txt.insert("end", "✕\n", ("link", rm))
            txt.tag_bind(tag, "<Button-1>", lambda ev, m=e["m"]: self.map_show(m, fit=True))
            txt.tag_bind(rm, "<Button-1>", lambda ev, k=i: self._map_way_remove(k))
        txt.configure(state="disabled")

    def _map_way_remove(self, i: int):
        remove_way(self.cfg, self.flavor, i)
        self._map_ways_changed()
        self.map_ways_show()

    def _map_way_action(self, hit, acts: list):
        """„Wegpunkt fürs Spiel“ als Knopf bei allem, was eine Stelle auf dieser Zone hat."""
        self._map_showing_ways = False
        if not self._map_can_way():
            return
        kind = hit[0]
        where = None
        if kind in ("pin", "guide"):
            p = hit[1]
            name = p.get("name") or (hit[1].get("sub") if kind == "guide" else "") or ""
            if kind == "pin":
                from ..mapdata import pin_title
                name = pin_title(p)
            where = (p["x"], p["y"], name)
        elif kind in ("qspot", "qend", "qavail"):
            q, name, (x, y) = hit[1], hit[2], hit[3]
            where = (x, y, f"{q['title']}: {name}")
        elif kind == "coord":
            x, y = hit[1]
            where = (x, y, "")
        elif kind == "player":
            pos = hit[1].get("pos") or {}
            if pos.get("x") is not None:
                where = (pos["x"], pos["y"], tr("Letzte Position von {0}", hit[1].get("name", "?")))
        if where:
            x, y, name = where
            acts.append((tr("Wegpunkt fürs Spiel"), lambda: self.map_way_add(x, y, name)))

    def _map_draw_ways(self):
        if not self.flavor:
            return
        cv = self.map_cv
        here = [(i, e) for i, e in enumerate(ways(self.cfg, self.flavor)["list"]) if e["m"] == self.map_ui]
        if len(here) > 1:
            coords = [c for _, e in here for c in self._xy(e["x"], e["y"])]
            cv.create_line(*coords, fill=WAY_COLOR, width=1.5, dash=(4, 4))
        for i, e in here:
            x, y = self._xy(e["x"], e["y"])
            pole = cv.create_line(x, y, x, y - 22, fill="#101615", width=2)
            flag = cv.create_polygon(x, y - 22, x + 15, y - 17, x, y - 12, fill=WAY_COLOR, outline="#101615")
            num = cv.create_text(x + 5, y - 17, text=str(i + 1), fill="#101615", font=self.fonts["small"])
            for item in (pole, flag, num):
                self._map_hit[item] = ("way", (i, e))

    # ----- Questroute -------------------------------------------------------------------------- #
    def map_route_make(self):
        idx, ui = self.map_idx, self.map_ui
        if idx is None or not ui:
            return
        e = idx.get(ui) or {}
        if e.get("type") != ZONE_TYPE:
            self._map_detail([(tr("Questroute") + "\n", "title"), (tr("Wähle zuerst eine Zone (nicht die Übersicht)."), "dim")])
            return
        if self.map_db is None:
            self._map_detail([(tr("Questroute") + "\n", "title"),
                              (getattr(self, "_map_db_note", "") or tr("Dafür braucht Leeroyzan QuestieDB (unter „Entdecken“ installieren)."), "dim")])
            return
        char = self._map_char()
        if not char:
            self._map_detail([(tr("Questroute") + "\n", "title"), (tr("Für die Questroute oben einen Charakter wählen."), "dim")])
            return
        pos = char.get("pos") or {}
        start = (pos["x"], pos["y"]) if pos.get("m") == ui and pos.get("x") is not None else None
        db, locale, seq = self.map_db, self._map_locale(), self._map_seq
        self.map_status_var.set(tr("Berechne die Questroute …"))

        def work():
            layer = quest_layer(db, idx, ui, char, locale, available=False)
            return layer, quest_route(layer["active"], start)

        def done(res, err):
            if seq != self._map_seq or self.map_ui != ui:
                return
            self._map_status()
            if err:
                log.warning("Questroute: %s", err)
                return
            layer, route = res
            self._map_route = {"ui": ui, "char": char.get("key", ""), "start": start, **route, "note": layer.get("note", "")}
            self._map_route_panel()
            self.map_redraw()
        self.run_quiet(work, done)

    def map_route_clear(self):
        self._map_route = None
        self._map_intro()
        self.map_redraw()

    def _map_route_panel(self):
        r = self._map_route
        if not r:
            return
        parts = [(tr("Questroute: {0}", self.map_idx.name(r["ui"])) + "\n", "title")]
        if not r["stops"]:
            parts.append(((r.get("note") or tr("Keine offenen Quests mit Zielen oder Abgabe in dieser Zone.")) + "\n", "dim"))
            self._map_detail(parts, [(tr("Ausblenden"), self.map_route_clear)])
            return
        parts.append((tr("{0} Stopps in dieser Reihenfolge – erst die Ziele, dann die Abgabe jeder Quest.", len(r["stops"])) + "\n", "dim"))
        if r["start"]:
            parts.append((tr("Start: wo dein Charakter zuletzt war.") + "\n", "dim"))
        parts.append(("\n", ""))
        for s in r["stops"]:
            parts.append((f"{s['nr']}. ", "hl"))
            parts.append(("\n   ".join(s["labels"]) + "\n", "ok" if s["kind"] == "end" else ""))
        acts = [(tr("Als Wegpunkte ins Spiel"), self.map_route_to_game), (tr("Ausblenden"), self.map_route_clear)]
        self._map_detail(parts, acts)

    def map_route_to_game(self):
        r = self._map_route
        if not r or not r["stops"] or not self.flavor:
            return
        set_ways(self.cfg, self.flavor, route_waypoints(r, r["ui"]), tr("Questroute {0}", self.map_idx.name(r["ui"])))
        self._map_ways_changed(tr("Questroute mit {0} Stopps fürs Spiel gespeichert – im Spiel /reload.", len(r["stops"])))

    def _map_draw_route(self):
        r = self._map_route
        if not r or r["ui"] != self.map_ui or not r["stops"]:
            return
        cv = self.map_cv
        pts = [self._xy(s["x"], s["y"]) for s in r["stops"]]
        if r["start"]:
            pts = [self._xy(*r["start"])] + pts
        if len(pts) > 1:
            cv.create_line(*[c for p in pts for c in p], fill=ROUTE_COLOR, width=3, arrow="last", arrowshape=(10, 12, 4),
                           capstyle="round", joinstyle="round")
        for s in r["stops"]:
            x, y = self._xy(s["x"], s["y"])
            ring = cv.create_oval(x - 10, y - 10, x + 10, y + 10, fill="#101615", outline=ROUTE_COLOR if s["kind"] == "obj" else "#40c040", width=2)
            num = cv.create_text(x, y, text=str(s["nr"]), fill="#ffffff", font=self.fonts["small"])
            self._map_hit[ring] = self._map_hit[num] = ("rstop", s)

    # ----- Heatmap und Erkundungsnebel ------------------------------------------------------- #
    def _map_draw_under(self):
        """Unter Wegen und Orten: Heatmap und Nebel einer Zone."""
        self._map_extra_note = ""
        on = {k: v.get() for k, v in self.map_layer_vars.items()}
        cv = self.map_cv
        if on.get("heat"):
            cells = route_heat(self._map_layer["routes"])
            top = max(cells.values(), default=0)
            cw, ch = HEAT_CELLS
            for (i, j), v in cells.items():
                color = heat_color(v, top)
                if not color:
                    continue
                x1, y1 = self._xy(i * 100 / cw, j * 100 / ch)
                x2, y2 = self._xy((i + 1) * 100 / cw, (j + 1) * 100 / ch)
                cv.create_rectangle(x1, y1, x2, y2, fill=color, outline="", stipple="gray50")
            if not cells:
                self._map_extra_note = tr("Heatmap: hier noch kein Weg aufgezeichnet.")
            elif self.map_heat_var.get() != "time":
                self._map_extra_note = tr("Heatmap in einer Zone: Zeit an jeder Stelle (XP und Gold je Zone zeigt die Übersicht).")
        if on.get("fog"):
            char = self._map_char()
            ex = (char or {}).get("explored")
            rects = (ex or {}).get("maps", {}).get(self.map_ui)
            if not char:
                self._map_extra_note = tr("Erkundungsnebel: oben einen Charakter wählen.")
            elif ex is None:
                self._map_extra_note = tr("Erkundungsnebel: Leeroylink 0.13 liest die Erkundung beim nächsten Ausloggen.")
            elif rects is None:
                self._map_extra_note = tr("Erkundungsnebel: für diese Zone hat das Spiel nichts verraten.")
            else:
                cw, ch = FOG_CELLS
                fog = set(fog_cells(rects))
                for j in range(ch):
                    i = 0
                    while i < cw:
                        if (i, j) not in fog:
                            i += 1
                            continue
                        k = i
                        while k + 1 < cw and (k + 1, j) in fog:
                            k += 1
                        x1, y1 = self._xy(i * 100 / cw, j * 100 / ch)
                        x2, y2 = self._xy((k + 1) * 100 / cw, (j + 1) * 100 / ch)
                        cv.create_rectangle(x1, y1, x2, y2, fill="#050808", outline="", stipple="gray75")
                        i = k + 1
                share = explored_share(rects)
                subs = visited_subzones(self.map_sessions, char.get("key", ""), self.map_idx.name(self.map_ui))
                self._map_extra_note = (tr("Erkundet: {0} % der Karte", round(share * 100))
                                        + (tr(" · besucht: {0}", ", ".join(subs[:8])) if subs else ""))

    def _map_draw_continent_over(self):
        """Übersicht: Zonen nach Heatmap gefärbt, unerkundete Zonen im Nebel."""
        on = {k: v.get() for k, v in self.map_layer_vars.items()}
        if not (on.get("heat") or on.get("fog")):
            self._map_extra_note = ""
            return
        cv, idx = self.map_cv, self.map_idx
        zones = [z for z in idx.zones_on(self.map_ui) if z.get("rect")]
        notes = []
        if on.get("heat"):
            metric = self.map_heat_var.get()
            heat = zone_heat(self._map_layer.get("sessions", []), idx, metric)
            top = max((heat.get(z["id"], 0) for z in zones), default=0)
            best = max(zones, key=lambda z: heat.get(z["id"], 0), default=None)
            for z in zones:
                color = heat_color(heat.get(z["id"], 0), top)
                if color:
                    r = z["rect"]
                    a1, b1 = self._xy(r[0] * 100, r[2] * 100)
                    a2, b2 = self._xy(r[1] * 100, r[3] * 100)
                    item = cv.create_rectangle(a1, b1, a2, b2, fill=color, outline="", stipple="gray50")
                    self._map_hit[item] = ("zone", z)
            if best and heat.get(best["id"]):
                v = heat[best["id"]]
                val = fmt_dur(v) if metric == "time" else (fmt_money(v) if metric == "gold" else f"{int(v):,}".replace(",", "."))
                notes.append(tr("Heatmap ({0}): am meisten in {1} – {2}", tr(HEAT_METRICS[metric]), best["name"], val))
        if on.get("fog"):
            char = self._map_char()
            ex = (char or {}).get("explored")
            if ex:
                n_fog = 0
                for z in zones:
                    rects = ex["maps"].get(z["id"])
                    if rects is None or rects:
                        continue
                    n_fog += 1
                    r = z["rect"]
                    a1, b1 = self._xy(r[0] * 100, r[2] * 100)
                    a2, b2 = self._xy(r[1] * 100, r[3] * 100)
                    item = cv.create_rectangle(a1, b1, a2, b2, fill="#050808", outline="", stipple="gray75")
                    self._map_hit[item] = ("zone", z)
                notes.append(tr("{0} Zonen noch nicht betreten", n_fog) if n_fog != 1 else tr("1 Zone noch nicht betreten"))
            elif char:
                notes.append(tr("Erkundungsnebel: Leeroylink 0.13 liest die Erkundung beim nächsten Ausloggen."))
        self._map_extra_note = "  ·  ".join(notes)

    def _map_draw_over(self):
        """Über allem: Questroute, Instanz-Bosse, Wegpunkte fürs Spiel."""
        self._map_draw_route()
        self._map_draw_bosses()
        self._map_draw_ways()

    # ----- Instanzkarten -------------------------------------------------------------------- #
    def _map_is_instance(self, ui: int) -> bool:
        e = self.map_idx.get(ui) if self.map_idx else None
        return bool(e and e.get("type") == DUNGEON_TYPE and e.get("instance"))

    def _map_extras_show(self, ui: int):
        """Kartenwechsel: Questroute einer anderen Zone ausblenden, bei Instanzen Bosse und Läufe laden."""
        if self._map_route and self._map_route["ui"] != ui:
            self._map_route = None
        self._map_inst = None
        if not self._map_is_instance(ui):
            return
        area = self.map_idx.get(ui)["instance"]
        inst = next((i for i in self._map_instances if i["ui"] == ui), {"ui": ui, "area": area, "name": self.map_idx.name(ui)})
        db, locale, seq = self.map_db, self._map_locale(), self._map_seq
        sessions, key = list(self.map_sessions), self._map_char_key()

        def work():
            hist = kill_history(sessions, inst, key)
            bosses = instance_bosses(db, area, locale, {b["name"] for b in hist["bosses"].values()}) if db is not None else []
            return hist, bosses

        def done(res, err):
            if seq != self._map_seq or self.map_ui != ui:
                return
            if err:
                log.warning("Instanzkarte: %s", err)
                return
            hist, bosses = res
            self._map_inst = {"inst": inst, "hist": hist, "bosses": bosses}
            self._map_inst_panel()
            self.map_redraw()
        self.run_quiet(work, done)

    def _map_inst_panel(self):
        m = self._map_inst
        if not m:
            return
        inst, hist = m["inst"], m["hist"]
        e = INSTANCES.get(inst["area"])
        when = lambda ts: datetime.fromtimestamp(ts).strftime(tr("%d.%m.%Y"))   # noqa: E731
        parts = [(inst["name"] + "\n", "title")]
        if e:
            lv = e[3]
            parts.append(((tr("Schlachtzug") if e[2] == "raid" else tr("Dungeon")) + f" · {tr('Stufe')} {lv[0]}"
                          + (f"–{lv[1]}" if lv[1] != lv[0] else "") + "\n", "dim"))
        runs = hist["runs"]
        if runs:
            parts.append((tr("{0} Läufe, zuletzt am {1}", len(runs), when(runs[-1].get("start", 0))) + "\n", ""))
            if hist["best"]:
                parts.append((tr("Schnellster Lauf mit Bossen: {0}", fmt_dur(hist["best"])) + "\n", ""))
        else:
            parts.append((tr("Hier warst du laut deinen Sitzungen noch nicht.") + "\n", "dim"))
        parts.append(("\n" + tr("Bosse") + "\n", "hl"))
        killed = hist["bosses"]
        shown = set()
        for b in m["bosses"]:
            k = killed.get(b["name"].casefold())
            shown.add(b["name"].casefold())
            line = f"☠ {b['name']}" + (f"  ({b['level']})" if b["level"] else "")
            if k:
                parts.append((line + "  " + tr("{0}× besiegt, zuletzt {1}", k["n"], when(k["last"])) + "\n", "ok"))
            else:
                parts.append((line + "  " + tr("noch nicht besiegt") + "\n", "dim"))
        for key, k in killed.items():
            if key not in shown:
                parts.append((f"☠ {k['name']}  " + tr("{0}× besiegt, zuletzt {1}", k["n"], when(k["last"])) + "\n", "ok"))
        if not m["bosses"] and not killed:
            parts.append(((getattr(self, "_map_db_note", "") or tr("Keine Bosse bekannt.")) + "\n", "dim"))
        parts.append(("\n" + tr("In Instanzen verrät das Spiel Addons deine Position nicht – die Karte zeigt die Bosse, "
                                "nicht dich.") + "\n", "dim"))
        self._map_detail(parts)

    def _map_draw_bosses(self):
        m = self._map_inst
        if not m or m["inst"]["ui"] != self.map_ui:
            return
        cv = self.map_cv
        killed = m["hist"]["bosses"]
        for b in m["bosses"]:
            x, y = self._xy(b["x"], b["y"])
            done = b["name"].casefold() in killed
            color = "#ffd100" if done else "#9aa3a1"
            ring = cv.create_oval(x - 10, y - 10, x + 10, y + 10, fill="#101615", outline=color, width=2)
            skull = cv.create_text(x, y, text="☠", fill=color, font=self.fonts["small"])
            self._map_hit[ring] = self._map_hit[skull] = ("boss", b)

    # ----- Treffer: Titel und Auswahl --------------------------------------------------------- #
    def _hit_title_extra(self, hit) -> str | None:
        kind = hit[0]
        if kind == "way":
            i, e = hit[1]
            return tr("Wegpunkt {0}: {1}", i + 1, e["n"])
        if kind == "rstop":
            return f"{hit[1]['nr']}. " + " · ".join(hit[1]["labels"])
        if kind == "boss":
            k = (self._map_inst or {}).get("hist", {}).get("bosses", {}).get(hit[1]["name"].casefold())
            return hit[1]["name"] + ("  ✓" if k else "")
        return None

    def _map_select_extra(self, hit) -> bool:
        kind = hit[0]
        if kind == "way":
            i, e = hit[1]
            self._map_sel = hit
            self._map_detail([(tr("Wegpunkt {0}", i + 1) + "\n", "title"), (e["n"] + "\n", ""),
                              (f"{self.map_idx.name(e['m'])}  {e['x']:.1f}, {e['y']:.1f}\n", "dim")],
                             [(tr("Entfernen"), lambda: (remove_way(self.cfg, self.flavor, i), self._map_ways_changed())),
                              (tr("Alle zeigen"), self.map_ways_show),
                              (tr("/way kopieren"), lambda: self._map_copy(way_command(e["x"], e["y"])))])
            return True
        if kind == "rstop":
            self._map_sel = hit
            self._map_route_panel()
            return True
        if kind == "boss":
            b = hit[1]
            self._map_sel = hit
            k = (self._map_inst or {}).get("hist", {}).get("bosses", {}).get(b["name"].casefold())
            parts = [(b["name"] + "\n", "title")]
            if b["level"]:
                parts.append((tr("Stufe {0}", b["level"]) + "\n", "dim"))
            if k:
                when = lambda ts: datetime.fromtimestamp(ts).strftime(tr("%d.%m.%Y  %H:%M"))   # noqa: E731
                parts.append((tr("{0}× besiegt", k["n"]) + "\n", "ok"))
                if k["first"]:
                    parts.append((tr("Zum ersten Mal: {0}", when(k["first"])) + "\n", ""))
                parts.append((tr("Zuletzt: {0}", when(k["last"])) + "\n", ""))
                if k["best"]:
                    parts.append((tr("Schnellster Kampf: {0}", fmt_dur(k["best"])) + "\n", ""))
            else:
                parts.append((tr("Noch nicht besiegt.") + "\n", "dim"))
            self._map_detail(parts, [(tr("Wowhead ↗"), lambda: self._map_wowhead("npc", b["id"])),
                                     (tr("Zur Instanz"), self._map_inst_panel)])
            self.map_redraw()
            return True
        return False

    # ----- Farm-Planer ---------------------------------------------------------------------- #
    def map_farm_open(self):
        if self.map_idx is None or not self.flavor:
            return
        win = getattr(self, "_farm_win", None)
        if win is not None and win.winfo_exists():
            win.lift()
            self._farm_compute()
            return
        t = THEME
        win = tk.Toplevel(self)
        win.title(tr("Farm-Planer"))
        win.configure(bg=t["bg"])
        win.geometry("820x480")
        self._farm_win = win
        top = ttk.Frame(win, padding=(14, 12))
        top.pack(fill="x")
        ttk.Label(top, text=tr("Wo lohnt sich das Sammeln? Vorkommen × AH-Preis × dein Tempo."), style="Body.TLabel").pack(side="left")
        self.farm_prof_var = tk.StringVar(value="all")
        for key, name in (("all", "Alle"), ("herb", "Kräuterkunde"), ("mining", "Bergbau")):
            ttk.Radiobutton(top, text=tr(name), value=key, variable=self.farm_prof_var,
                            command=self._farm_fill).pack(side="right", padx=(8, 0))
        self.farm_skill_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(win, text=tr("Nur was mein Charakter schon sammeln kann"), variable=self.farm_skill_var,
                        command=self._farm_fill).pack(anchor="w", padx=14)
        cols = (("zone", tr("Gebiet")), ("prof", tr("Beruf")), ("nodes", tr("Vorkommen")), ("value", tr("Wert je Vorkommen")),
                ("goldh", tr("Gold/h")), ("basis", tr("Grundlage")))
        frame, tv = self._list(win, cols, (170, 110, 90, 130, 100, 170), stretch=("zone",), height=12)
        frame.pack(fill="both", expand=True, padx=14, pady=(8, 0))
        tv.bind("<Double-1>", lambda e: self._farm_show())
        self.farm_tv = tv
        self.farm_note_var = tk.StringVar(value=tr("Rechne …"))
        ttk.Label(win, textvariable=self.farm_note_var, style="Hint.TLabel", wraplength=780, justify="left").pack(fill="x", padx=14, pady=(6, 0))
        bot = ttk.Frame(win, padding=(14, 10))
        bot.pack(fill="x")
        ttk.Button(bot, text=tr("Auf der Karte zeigen"), command=self._farm_show).pack(side="left")
        ttk.Button(bot, text=tr("Schließen"), command=win.destroy).pack(side="right")
        self._farm_rows: list[dict] = []
        self._farm_compute()

    def _farm_compute(self):
        from ..ahshare import load_shared
        from ..auction import load_auctionator, with_shared_prices
        idx, db, root, flavor = self.map_idx, self.map_db, self.root_path, self.flavor
        sessions, char, key = list(self.map_sessions), self._map_char(), self._map_char_key()
        days, locale = self.ah_shared_days(), self._map_locale()
        items = dict((self.link_state or {}).get("items", {}))
        link_prices = dict((self.link_state or {}).get("linkPrices", {}))

        def name(iid):
            it = items.get(str(iid))
            if it:
                return it["name"]
            return db.item_name(iid, locale) if db is not None else f"#{iid}"

        def work():
            data = with_shared_prices(load_auctionator(root, flavor), load_shared(flavor), days)
            prices = price_table(data)
            for iid, (p, _ts, _r, _f) in link_prices.items():         # eigene Leeroylink-Preise, wo Auctionator fehlt
                prices.setdefault(iid, p)
            return farm_rows(db, idx, sessions, prices, char, key, name), len(prices)

        def done(res, err):
            if getattr(self, "_farm_win", None) is None or not self._farm_win.winfo_exists():
                return
            if err:
                log.warning("Farm-Planer: %s", err)
                self.farm_note_var.set(tr("Der Farm-Planer konnte nicht rechnen: {0}", err))
                return
            self._farm_rows, n_prices = res
            notes = []
            if db is None:
                notes.append(tr("Ohne QuestieDB kennt der Planer nur Zonen, in denen du schon gesammelt hast."))
            if not n_prices:
                notes.append(tr("Noch keine AH-Preise – im Spiel das Auktionshaus scannen (Auctionator) oder Preise von Freunden übernehmen."))
            notes.append(tr("Grundlage „eigene“: dein Tempo und deine Beute dort · „gemischt“: deine Zahlen von anderswo · "
                            "„Schätzung“: 25 Vorkommen pro Stunde."))
            self.farm_note_var.set("  ".join(notes))
            self._farm_fill()
        self.run_quiet(work, done)

    def _farm_fill(self):
        tv = self.farm_tv
        tv.delete(*tv.get_children())
        prof = self.farm_prof_var.get()
        only = self.farm_skill_var.get()
        basis = {"own": tr("eigene"), "mixed": tr("gemischt"), "estimate": tr("Schätzung")}
        self._farm_shown = []
        for r in self._farm_rows:
            if prof != "all" and r["prof"] != prof:
                continue
            if only and (r["skill"] is None or r["skill"] < r["need"]):
                continue
            i = len(self._farm_shown)
            self._farm_shown.append(r)
            low = r["skill"] is not None and r["skill"] < r["need"]
            tags = (("odd",) if i % 2 else ()) + (("dim",) if low or not r["priced"] else ())
            nodes = str(r["nodes"]) if r["nodes"] else "–"
            if r["gathered"]:
                nodes += " " + tr("({0} gesammelt)", r["gathered"])
            tv.insert("", "end", iid=f"f{i}", tags=tags, values=(
                r["zone"], tr(PROF_NAMES.get(r["prof"], r["prof"])), nodes,
                fmt_money(int(r["value"])) if r["priced"] else "–",
                fmt_money(int(r["gold_h"])) if r["priced"] else "–",
                basis.get(r["basis"], r["basis"]) + (f" · {r['top']}" if r["top"] else "")))

    def _farm_show(self):
        sel = self.farm_tv.selection()
        if not sel:
            return
        r = self._farm_shown[int(sel[0][1:])]
        pts = node_points(self.map_db, self.map_idx, r["ui"], r["prof"]) if self.map_db is not None else []
        self.map_show(r["ui"], fit=True)
        self._map_hl = [(x, y) for x, y, _ in pts]
        own = [p for s in self._map_filtered() for p in (s.get("map") or {}).get("pins") or []
               if p.get("k") == "gather" and p.get("g") == r["prof"] and p.get("m") == r["ui"] and p.get("x") is not None]
        self._map_hl += [(p["x"], p["y"]) for p in own]
        self.map_redraw()
        self._map_detail([(tr("{0} in {1}", tr(PROF_NAMES.get(r["prof"], r["prof"])), r["zone"]) + "\n", "title"),
                          (tr("{0} Vorkommen laut QuestieDB, {1} von dir gesammelt", r["nodes"], r["gathered"]) + "\n", ""),
                          (", ".join(f"{k} ({v})" for k, v in list(r["kinds"].items())[:6]) + "\n", "dim"),
                          ((tr("etwa {0} pro Stunde", fmt_money(int(r["gold_h"]))) if r["priced"] else tr("Ohne AH-Preise kein Wert.")) + "\n", "hl")])
        self.lift()

    # ----- Kartenbild für Discord ------------------------------------------------------------ #
    def route_image_maker(self):
        """Funktion für den Hintergrund: Sitzung -> ("route.png", PNG) oder None. None, wenn ausgeschaltet."""
        if not self.cfg.get("discord_route_image", True) or not self.flavor:
            return None
        st = self.link_state or {}
        idx = self.map_idx or ZoneIndex(st.get("mapIndex"), None, st.get("zoneNames"))
        flavor = self.flavor

        def make(s):
            try:
                res = route_image(s, flavor, idx.area)
            except Exception as e:  # noqa: BLE001 – das Bild ist ein Zusatz, die Nachricht geht trotzdem
                log.info("Kartenbild für Discord: %s", e)
                return None
            return ("route.png", res[0]) if res else None
        return make
