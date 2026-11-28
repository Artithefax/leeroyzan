"""Karte, Zusätze (2.8.0): Wegpunkte fürs Spiel, Questroute, Heatmap und Nebel, Farm-Planer, Instanzen, Kartenbild für
Discord, Wachposten-Daten fürs Spiel, eigene Leeroylink-Preise beim Teilen.

    python3 -m unittest tests.test_mapplus
"""
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="lz-mapplus-"))
os.environ.setdefault("APPDATA", str(TMP / "appdata"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from leeroy import farming, instances, maplayers, routeimage, waypoints as wp  # noqa: E402
from leeroy.mapdata import DUNGEON_TYPE, ZoneIndex  # noqa: E402
from test_worldmap import FakeDB  # noqa: E402

try:
    from lupa import lua51
except ImportError:
    lua51 = None


def session(char="Rosa-Realm", **kw):
    s = {"id": f"{char}:1", "char": char, "name": char.split("-")[0], "start": 1000, "stop": 5000,
         "explore": {"zones": {}}, "map": {"segs": [], "pins": []}, "prof": {"gathered": {}}, "runs": [], "bosses": []}
    s.update(kw)
    return s


class WaypointTests(unittest.TestCase):
    def test_list_and_payload(self):
        cfg = {}
        self.assertEqual(wp.ways_payload(cfg, "_f_"), {})
        self.assertIsNotNone(wp.add_way(cfg, "_f_", 1433, 40, 50, "A"))
        self.assertIsNone(wp.add_way(cfg, "_f_", 1433, 140, 50, "kaputt"), "outside the map")
        self.assertIsNone(wp.add_way(cfg, "_f_", 0, 40, 50), "no map")
        wp.add_way(cfg, "_f_", 1433, 41.234, 52, "")
        p = wp.ways_payload(cfg, "_f_")
        self.assertEqual([e["n"] for e in p["list"]], ["A", "41.2, 52.0"])
        self.assertEqual(p["list"][1]["x"], 41.23)
        wp.remove_way(cfg, "_f_", 0)
        self.assertEqual(len(wp.ways(cfg, "_f_")["list"]), 1)
        wp.set_ways(cfg, "_f_", [{"m": 1, "x": 1, "y": 2, "n": "x"}] * 150, "Viele")
        self.assertEqual(len(wp.ways(cfg, "_f_")["list"]), wp.MAX_WAYPOINTS)
        wp.clear_ways(cfg, "_f_")
        self.assertEqual(wp.ways_payload(cfg, "_f_"), {})
        self.assertEqual(wp.ways(cfg, "_other_")["list"], [], "per game version")

    def test_route_keeps_turn_in_after_objective(self):
        active = [
            {"qid": 1, "title": "Wölfe", "done": False, "spots": [(80, 80, "Wolf"), (81, 81, "Wolf"), (82, 80, "Wolf"), (10, 10, "Wolf")],
             "end": [(12, 12, "Marshal")]},
            {"qid": 2, "title": "Brief", "done": True, "spots": [], "end": [(12.5, 12.4, "Marshal")]},
            {"qid": 3, "title": "Pilze", "done": False, "spots": [(50, 50, "Pilz")], "end": [(52, 55, "Koch")]},
        ]
        r = wp.quest_route(active, start=(11, 11))
        stops = r["stops"]
        order = [(s["kind"], s["qids"]) for s in stops]
        pos = {q: i for i, (_, qs) in enumerate(order) for q in qs if _ == "obj"}
        for i, (kind, qs) in enumerate(order):
            for q in qs:
                if kind == "end" and q in pos:
                    self.assertLess(pos[q], i, f"quest {q}: turn-in after its objective")
        first = stops[0]
        self.assertEqual(first["kind"], "end", "the finished quest's turn-in right next to the start comes first")
        self.assertIn(2, first["qids"])
        wolf = next(s for s in stops if s["kind"] == "obj" and 1 in s["qids"])
        self.assertGreater(wolf["x"], 70, "the objective goes to the dense spot, not the lone wolf")
        self.assertEqual([s["nr"] for s in stops], list(range(1, len(stops) + 1)))
        ways = wp.route_waypoints(r, 1433)
        self.assertTrue(all(w["m"] == 1433 for w in ways))
        self.assertTrue(ways[0]["n"].startswith("1. "))
        self.assertEqual(wp.quest_route([])["stops"], [])

    def test_two_opt_untangles(self):
        stops = [{"x": x, "y": y, "kind": "obj", "qid": i, "label": str(i), "after": None}
                 for i, (x, y) in enumerate([(0, 0), (10, 10), (0, 10), (10, 0)])]
        order = wp.order_stops(stops, (0, -1))
        length = wp._length(order, [(s["x"], s["y"]) for s in stops], (0, -1))
        self.assertLess(length, 46, order)


class LayerTests(unittest.TestCase):
    def test_zone_heat_and_route_heat(self):
        idx = ZoneIndex({"maps": {1433: {"name": "Rotkammgebirge", "type": 3, "parent": 1415, "on": 1415, "rect": None}}})
        s1 = session(explore={"zones": {"Rotkammgebirge": {"sec": 600, "xp": 900, "money": 50, "lootValue": 25, "subs": ["Seenhain"]}}})
        s2 = session(map={"segs": [{"m": 1429, "t": 100, "d": "1000,1000,0;1100,1000,30;1200,1000,500"}], "pins": []})
        self.assertEqual(maplayers.zone_heat([s1, s2], idx, "time"), {1433: 600, 1429: 30 + maplayers.MAX_GAP})
        self.assertEqual(maplayers.zone_heat([s1], idx, "xp"), {1433: 900})
        self.assertEqual(maplayers.zone_heat([s1], idx, "gold"), {1433: 75})
        routes = [{"pts": [(10.0, 10.0, 0), (50.0, 50.0, 60), (90.0, 90.0, 70)]}]
        cells = maplayers.route_heat(routes)
        self.assertEqual(cells, {(3, 2): 60, (18, 12): 10}, "each point gets the time until the next one")
        self.assertEqual(maplayers.heat_color(0, 10), "")
        self.assertTrue(maplayers.heat_color(10, 10).startswith("#"))
        self.assertEqual(maplayers.visited_subzones([s1], "Rosa-Realm", "rotkammgebirge"), ["Seenhain"])

    def test_fog(self):
        self.assertEqual(len(maplayers.fog_cells([], (10, 10))), 100)
        self.assertEqual(maplayers.fog_cells([(0, 0, 100, 100)], (10, 10)), [])
        half = maplayers.fog_cells([(0, 0, 50, 100)], (10, 10))
        self.assertEqual(len(half), 50)
        self.assertTrue(all(i >= 5 for i, _ in half))
        self.assertAlmostEqual(maplayers.explored_share([(0, 0, 50, 100)], (10, 10)), 0.5)


class FarmDB(FakeDB):
    def __init__(self):
        super().__init__()
        self.objects.update({2000: ("Peacebloom", {12: [[40, 40], [41, 41], [42, 42]]}), 2001: ("Silverleaf", {12: [[60, 60]]}),
                             2002: ("Iron Deposit", {40: [[20, 20], [21, 21]]})})


class FarmTests(unittest.TestCase):
    def setUp(self):
        self.db, self.idx = FarmDB(), ZoneIndex()

    def test_spawns_and_estimate(self):
        sp = farming.node_spawns(self.db, self.idx)
        self.assertEqual(sp[1429], {"Copper Vein": 2, "Peacebloom": 3, "Silverleaf": 1})
        self.assertEqual(sp[1436], {"Copper Vein": 1, "Iron Deposit": 2})
        prices = {2447: 100, 765: 40, 2770: 200, 2835: 50, 2772: 900, 2838: 30}
        rows = farming.farm_rows(self.db, self.idx, [], prices)
        herb = next(r for r in rows if r["ui"] == 1429 and r["prof"] == "herb")
        self.assertEqual((herb["nodes"], herb["basis"], herb["need"]), (4, "estimate", 1))
        self.assertAlmostEqual(herb["value"], (3 * 100 + 40) / 4 * farming.YIELD["herb"])
        self.assertAlmostEqual(herb["gold_h"], herb["value"] * farming.DEFAULT_RATE)
        iron = next(r for r in rows if r["ui"] == 1436 and r["prof"] == "mining")
        self.assertEqual(iron["need"], 1, "copper is there too")
        self.assertEqual(rows[0]["ui"], 1436, "iron is worth most")

    def test_own_pace_and_skill(self):
        pins = [{"k": "gather", "g": "herb", "m": 1429, "t": 10 + i, "x": 40, "y": 40, "id": 2447} for i in range(10)]
        s = session(explore={"zones": {"Elwynn Forest": {"sec": 1800}}}, map={"segs": [], "pins": pins},
                    prof={"gathered": {"herb": {"2447": {"name": "Friedensblume", "n": 20}}}})
        rows = farming.farm_rows(self.db, self.idx, [s], {2447: 100}, char={"skills": [{"name": "Kräuterkunde", "rank": 0}]})
        herb = next(r for r in rows if r["ui"] == 1429 and r["prof"] == "herb")
        self.assertEqual((herb["basis"], herb["gathered"]), ("own", 10))
        self.assertAlmostEqual(herb["rate"], 20.0)
        self.assertAlmostEqual(herb["value"], 200.0, msg="2 herbs per node from the sessions")
        self.assertEqual(herb["skill"], 0)
        self.assertIsNone(farming.char_skill({"skills": []}, "mining"))
        self.assertEqual(farming.price_table({"realms": {}}), {})
        self.assertEqual(len(farming.node_points(self.db, self.idx, 1429, "herb")), 4)

    def test_without_questie(self):
        pins = [{"k": "gather", "g": "mining", "m": 1433, "t": 5, "x": 1, "y": 1, "id": 2770}] * 6
        rows = farming.farm_rows(None, self.idx, [session(map={"segs": [], "pins": pins})], {2770: 50})
        self.assertEqual([(r["ui"], r["prof"], r["gathered"]) for r in rows], [(1433, "mining", 6)])


class BossDB(FakeDB):
    def __init__(self):
        super().__init__()
        self.npcs.update({639: ("Edwin VanCleef", {1581: [[50, 80]]}), 640: ("Defias Pirate", {1581: [[30, 30], [31, 31]]}),
                          641: ("Mr. Smite", {1581: [[60, 40]]}), 642: ("Ghost", {1581: [[10, 10]]})})
        self.ranks = {639: 1, 640: 1, 641: 1, 642: 0}

    def row(self, kind, eid, fields):
        r = super().row(kind, eid, fields)
        if kind == "Npc" and r is not None and eid in self.ranks:
            r = {**r, 6: self.ranks[eid], 5: 21}
        return r


class InstanceTests(unittest.TestCase):
    def test_register_bosses_history(self):
        idx = ZoneIndex()
        lst = instances.register_instances(idx, "de")
        dm = next(i for i in lst if i["area"] == 1581)
        self.assertEqual(dm["name"], "Die Todesminen")
        self.assertEqual(idx.get(dm["ui"])["type"], DUNGEON_TYPE)
        self.assertEqual(idx.area(dm["ui"]), 1581)
        self.assertNotIn(dm["ui"], [z["id"] for c in idx.continents() for z in idx.zones_on(c["id"])])
        self.assertEqual(lst[0]["kind"], "dungeon")
        self.assertEqual(lst[-1]["kind"], "raid")
        db = BossDB()
        bosses = instances.instance_bosses(db, 1581, killed={"Ghost"})
        self.assertEqual({b["name"] for b in bosses}, {"Edwin VanCleef", "Mr. Smite", "Ghost"}, "unique elites and what you killed")
        s = session(runs=[{"name": "Die Todesminen", "start": 100, "stop": 1900, "bosses": ["Edwin VanCleef"]},
                          {"name": "Burg Schattenfang", "start": 5, "stop": 9, "bosses": []}],
                    bosses=[{"name": "Edwin VanCleef", "t": 1800, "inst": "Die Todesminen", "sec": 95},
                            {"name": "Edwin VanCleef", "t": 9800, "inst": "The Deadmines", "sec": 80}])
        h = instances.kill_history([s], dm)
        self.assertEqual(len(h["runs"]), 1)
        self.assertEqual(h["best"], 1800)
        e = h["bosses"]["edwin vancleef"]
        self.assertEqual((e["n"], e["first"], e["last"], e["best"]), (2, 1800, 9800, 80))
        self.assertEqual(instances.kill_history([s], dm, char="Other-X")["runs"], [])


class RouteImageTests(unittest.TestCase):
    @staticmethod
    def png_with_filters(w, h, ctype=2):
        """Ein PNG mit allen fünf Filtern (Zeile y benutzt Filter y % 5)."""
        bpp = {2: 3, 6: 4, 0: 1}[ctype]
        rows = [bytes(((x * 7 + y * 13 + c * 31) % 256) for x in range(w) for c in range(bpp)) for y in range(h)]
        raw, prev = b"", bytes(w * bpp)
        for y, line in enumerate(rows):
            f = y % 5
            out = bytearray()
            for i, v in enumerate(line):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                if f == 0:
                    p = 0
                elif f == 1:
                    p = a
                elif f == 2:
                    p = b
                elif f == 3:
                    p = (a + b) >> 1
                else:
                    pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                    p = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                out.append((v - p) & 255)
            raw += bytes([f]) + bytes(out)
            prev = line

        def chunk(kind, body):
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
        data = routeimage.PNG_SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
        return data, rows

    def test_png_roundtrip(self):
        for ctype in (2, 6, 0):
            data, rows = self.png_with_filters(9, 10, ctype)
            w, h, rgb = routeimage.decode_png(data)
            self.assertEqual((w, h), (9, 10))
            bpp = {2: 3, 6: 4, 0: 1}[ctype]
            for y in (0, 3, 4, 9):
                for x in (0, 5, 8):
                    want = rows[y][x * bpp:x * bpp + 3] if bpp >= 3 else bytes([rows[y][x]]) * 3
                    self.assertEqual(bytes(rgb[(y * w + x) * 3:(y * w + x) * 3 + 3]), want, (ctype, x, y))
        back = routeimage.decode_png(routeimage.encode_png(2, 1, bytearray(b"\x01\x02\x03\x04\x05\x06")))
        self.assertEqual(bytes(back[2]), b"\x01\x02\x03\x04\x05\x06")
        with self.assertRaises(routeimage.PngError):
            routeimage.decode_png(b"GIF89a")

    def test_route_picture(self):
        s = session(map={"segs": [{"m": 1433, "t": 100, "k": "", "d": "1000,1000,0;5000,5000,10"},
                                  {"m": 1433, "t": 200, "k": "t", "d": "5000,5000,0;9000,1000,10"},
                                  {"m": 1429, "t": 300, "k": "", "d": "1,1,0"}],
                         "pins": [{"k": "death", "m": 1433, "t": 150, "x": 50.0, "y": 50.0}]})
        self.assertEqual(routeimage.best_zone(s), 1433)
        res = routeimage.route_image(s, "_forever_", lambda ui: 0, size=(200, 133))
        png, ui = res
        self.assertEqual(ui, 1433)
        w, h, rgb = routeimage.decode_png(png)
        self.assertEqual((w, h), (200, 133))
        mid = (66 * 200 + 100) * 3
        self.assertEqual(tuple(rgb[mid:mid + 3]), routeimage.PIN_COLORS["death"], "the death in the middle")
        bg = (40, 40, bytearray(b"\x80" * 40 * 40 * 3))
        self.assertTrue(routeimage.draw_route(s, 1433, bg, (80, 60)).startswith(routeimage.PNG_SIG))
        self.assertIsNone(routeimage.route_image(session(), "_forever_", None))
        msg = routeimage.with_image({"embeds": [{"title": "A"}, {"title": "B"}]})
        self.assertEqual(msg["embeds"][0]["image"]["url"], "attachment://route.png")
        self.assertNotIn("image", msg["embeds"][1])
        self.assertEqual(routeimage.with_image({"content": "x"}), {"content": "x"})


class GuideDataTests(unittest.TestCase):
    @unittest.skipUnless(lua51, "needs lupa")
    def test_guide_lua(self):
        from leeroy.guidedata import guide_data_text
        text = guide_data_text(FakeDB(), ZoneIndex(), "deDE")
        lua = lua51.LuaRuntime()
        lua.execute(text)
        g = lua.globals().LeeroylinkGuide
        groups = [g.groups[i][1] for i in range(1, len(g.groups) + 1)]
        self.assertEqual(groups[:2], ["Klassenlehrer", "Berufslehrer"])
        tailors = [g.p["prof:tailoring"][i] for i in range(1, len(g.p["prof:tailoring"]) + 1)]
        self.assertEqual(sorted(tailors), ["Lawrence|Journeyman Tailor|1453|53.5|81.5|A", "Snang|Expert Tailor|1454|63.0|50.0|H"])
        mail = [g.p["service:mailbox"][i] for i in range(1, len(g.p["service:mailbox"]) + 1)]
        self.assertTrue(all(m.startswith("Briefkasten|") for m in mail))
        en = guide_data_text(FakeDB(), ZoneIndex(), "enUS")
        self.assertIn('"Class trainers"', en)


class SharePricesTests(unittest.TestCase):
    def test_realm_matching_and_merge(self):
        from leeroy import ahshare as ah
        self.assertTrue(ah.realm_matches("Everlook Alliance", "Everlook", "Alliance"))
        self.assertTrue(ah.realm_matches("Everlook-Allianz", "Everlook", "Alliance"))
        self.assertFalse(ah.realm_matches("Everlook Horde", "Everlook", "Alliance"))
        self.assertTrue(ah.realm_matches("Everlook", "Everlook", "Horde"), "keys without a faction")
        self.assertFalse(ah.realm_matches("Venoxis Alliance", "Everlook", "Alliance"))
        lp = {1: (100, 2000, "Everlook", "Alliance"), 2: (50, 3000, "Everlook", "Alliance"), 3: (7, 9000, "Venoxis", "Horde"),
              4: (9, 9000, "", "")}
        self.assertEqual(ah.link_realm_keys(lp, ["Everlook Alliance"]), ["Venoxis Horde"])
        d = {"p": {"1": [120, 2500], "2": [60, 1000]}, "n": 2}
        ah.add_link_prices(d, lp, "Everlook Alliance")
        self.assertEqual(d["p"]["1"], [120, 2500], "the newer Auctionator price stays")
        self.assertEqual(d["p"]["2"], [50, 3000], "the newer Leeroylink price wins")
        self.assertNotIn("3", d["p"])
        self.assertNotIn("4", d["p"], "prices without a realm only when there is just one realm")
        self.assertEqual((d["n"], d["own"]), (2, 1))
        d2 = ah.add_link_prices({"p": {}, "n": 0}, lp, "Venoxis Horde", only_realm=True)
        self.assertEqual(sorted(d2["p"]), ["3", "4"])


if __name__ == "__main__":
    unittest.main()
