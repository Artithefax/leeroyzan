"""Leeroylink 0.13 im Spiel: Wegpunkte aus Leeroyzan mit Pfeil und Pins, Wachposten-Menü, Erkundung, Selbsttest
und AH-Preise mit Realm – und dass Leeroyzan liest, was dabei in den SavedVariables landet.

Läuft in einer Lua-Umgebung (tests/wow_stub.lua + tests/travel_stub.lua); Data.lua und Guide.lua schreibt der
echte Python-Code von Leeroyzan.
"""
import math
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="lz-travel-"))
os.environ.setdefault("APPDATA", str(TMP / "appdata"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

try:
    from lupa import lua51
except ImportError:                                    # lupa fehlt
    lua51 = None


def lua_items(t) -> list:
    return [t[i] for i in range(1, len(t) + 1)] if t is not None else []


@unittest.skipUnless(lua51, "needs lupa")
class TravelTests(unittest.TestCase):
    def setUp(self):
        from leeroy.guidedata import guide_addon_toc, guide_data_text
        from leeroy.linkdata import link_data_text
        from leeroy.mapdata import ZoneIndex
        from leeroy.waypoints import set_ways, ways_payload
        from test_worldmap import FakeDB
        self.dir = Path(tempfile.mkdtemp(dir=TMP))
        cfg = {}
        set_ways(cfg, "_forever_", [{"m": 1433, "x": 40, "y": 50, "n": "Erster"}, {"m": 1433, "x": 60, "y": 50, "n": "Zweiter"},
                                    {"m": 1429, "x": 50, "y": 50, "n": "Drüben"}], "Testroute")
        payload = {"schema": 1, "generated": 1, "updates": [], "managed": [], "installed": [], "profiles": [], "whatsnew": [],
                   "knownIssues": [], "waypoints": ways_payload(cfg, "_forever_")}
        (self.dir / "Data.lua").write_text(link_data_text(payload), encoding="utf-8")
        g = self.dir / "Leeroylink_Guide"
        g.mkdir()
        (g / "Leeroylink_Guide.toc").write_text(guide_addon_toc(ROOT / "Leeroylink"), encoding="utf-8")
        (g / "Guide.lua").write_text(guide_data_text(FakeDB(), ZoneIndex(), "deDE"), encoding="utf-8")
        self.lua = lua51.LuaRuntime(unpack_returned_tuples=True)
        g = self.lua.globals()
        g.ADDON_DIR, g.TESTS_DIR, g.DATA, g.ROOTDIR = str(ROOT / "Leeroylink"), str(HERE), str(self.dir / "Data.lua"), str(self.dir)
        self.lua.execute('dofile(TESTS_DIR .. "/wow_stub.lua"); dofile(TESTS_DIR .. "/travel_stub.lua")'
                         '; STUB.addonsRoot = ROOTDIR; STUB.loadAddon(ADDON_DIR); dofile(DATA); LZ = _G.Leeroylink'
                         '; STUB.fire("ADDON_LOADED", "Leeroylink"); STUB.fire("PLAYER_LOGIN")'
                         '; STUB.fire("PLAYER_ENTERING_WORLD", true, false); STUB.advance(3)')
        self.g = g
        self.lz = g.LZ
        self.way = self.lz.modules.Waypoints
        self.guide = self.lz.modules.Guide

    def run_lua(self, code: str):
        return self.lua.execute(code)

    def chat(self) -> str:
        return "\n".join(str(x) for x in lua_items(self.g.STUB.chat))

    def test_waypoints_from_leeroyzan(self):
        way = self.way
        self.assertTrue(way.enabled)
        lst, name = way.List(way)
        items = lua_items(lst)
        self.assertEqual((len(items), name), (3, "Testroute"))
        self.assertAlmostEqual(items[0].x, 0.40)
        active = way.Active(way)
        self.assertEqual(active.n, "Erster")
        # Pfeil: Ziel liegt östlich (gleiche Höhe) – Winkel -90°, Entfernung 0,1 der Zonenbreite
        d, angle, reached, why, world = way.Vector(way, active)
        self.assertIsNone(why)
        self.assertTrue(world)
        self.assertAlmostEqual(angle, -math.pi / 2, places=3)
        self.assertAlmostEqual(d, 0.1 * 0.08 * 30000, places=0)
        self.assertFalse(reached)
        way.UpdateArrow(way, True)
        arrow = self.g.LeeroylinkArrow
        self.assertTrue(arrow.shown)
        # ohne Weltkoordinaten: Richtung aus der Karte, keine Entfernung
        self.run_lua("STUB.noWorld = true")
        d2, angle2, _, why2, world2 = way.Vector(way, active)
        self.assertIsNone(d2)
        self.assertFalse(world2)
        self.assertAlmostEqual(angle2, -math.pi / 2, places=3)
        self.run_lua("STUB.noWorld = false")
        # hinlaufen: abgehakt, der nächste ist dran
        self.run_lua("STUB.pos = { x = 0.3999, y = 0.5 }")
        way.UpdateArrow(way)
        self.assertEqual(way.Active(way).n, "Zweiter")
        self.assertIn("Wegpunkt erreicht: Erster", self.chat())
        # der dritte liegt auf einer anderen Karte desselben Kontinents: trotzdem eine Richtung
        way.Skip(way)
        d3, angle3, _, why3, _ = way.Vector(way, way.Active(way))
        self.assertIsNone(why3)
        self.assertGreater(d3, 0)
        # Pins auf der Weltkarte: nur der dritte ist noch offen, und der liegt im Wald von Elwynn
        self.run_lua("STUB.worldMap = 1433; WorldMapFrame:Show()")
        self.assertEqual(way.shownPins, 0)
        self.run_lua("STUB.worldMap = 1429; WorldMapFrame:Hide(); WorldMapFrame:Show()")
        self.assertEqual(way.shownPins, 1)
        # der Fortschritt bleibt über /reload (in den SavedVariables)
        done = self.lz.gdb.ways.done
        self.assertEqual(len([k for k in done.keys()]), 2)

    def test_own_waypoints_and_commands(self):
        self.run_lua('LZ:HandleSlash("weg aus")')
        self.assertIsNone(self.way.Active(self.way))
        self.run_lua('LZ:HandleSlash("weg 42,5 63 Hogger")')
        a = self.way.Active(self.way)
        self.assertEqual((a.n, a.m, round(a.x, 3), round(a.y, 2)), ("Hogger", 1433, 0.425, 0.63))
        self.run_lua('LZ:HandleSlash("weg")')
        self.assertIn("Hogger", self.chat())
        self.run_lua('LZ:HandleSlash("weg weiter")')
        self.assertIsNone(self.way.Active(self.way))
        self.run_lua('LZ:HandleSlash("weg pfeil aus")')
        self.assertFalse(self.way.opt.arrow)
        rep = self.way.Report(self.way)
        self.assertIn("Hogger", rep)
        self.assertTrue(self.run_lua("return LZ.UI and (pcall(LZ.UI.Show, LZ.UI, 'Waypoints'))"))

    def test_guards_menu(self):
        g = self.guide
        self.assertTrue(g.enabled)
        self.run_lua("STUB.map = 1453; STUB.pos = { x = 0.50, y = 0.80 }")
        places = lua_items(g.Places(g, "prof:tailoring"))
        self.assertEqual([p.n for p in places], ["Lawrence"], "only trainers friendly to the Alliance")
        near = lua_items(g.Nearest(g, "class:MAGE")[0])
        self.assertEqual(near[0].n, "Jennea")
        self.run_lua('LZ:HandleSlash("wache schneider")')
        a = self.way.Active(self.way)
        self.assertTrue(a.n.startswith("Lawrence"), a.n)
        self.assertEqual(a.m, 1453)
        names = [e.n for e in lua_items(self.way.List(self.way)[0])]
        self.assertEqual(names[1:], ["Erster", "Zweiter", "Drüben"], "the route from Leeroyzan waits behind the detour")
        self.run_lua('LZ:HandleSlash("wache")')
        labels = [str(e.info.text) for e in lua_items(self.g.STUB.menu)]
        self.assertIn("Wachposten", labels[0])
        self.assertIn("Berufslehrer", labels)
        # Knopf: als Seitenreiter links an der Karte, bei großer Karte unten links in der Karte
        self.run_lua("WorldMapFrame.GetLeft = function() return 300 end; WorldMapFrame:Hide(); WorldMapFrame:Show()")
        self.assertEqual(g.ButtonPlace(g), "side")
        self.run_lua("WorldMapFrame.IsMaximized = function() return true end; WorldMapFrame:Hide(); WorldMapFrame:Show()")
        self.assertEqual(g.ButtonPlace(g), "inside")
        self.run_lua("WorldMapFrame.IsMaximized = function() return false end; WorldMapFrame.GetLeft = function() return 10 end;"
                     " WorldMapFrame:Hide(); WorldMapFrame:Show()")
        self.assertEqual(g.ButtonPlace(g), "inside", "map at the screen edge: no room outside")
        g.ShowAll(g, "service:inn")
        self.run_lua("STUB.worldMap = 1429; WorldMapFrame:Hide(); WorldMapFrame:Show()")
        self.assertEqual(self.way.shownMarks, 1, "the inn of Elwynn as a dot")
        # „Alle zeigen“: Stadt (Sturmwind) auf dem Kontinent – über die Elternkarten
        self.run_lua("STUB.worldMap = 1415")
        self.assertEqual(g.ShowAll(g, "prof:tailoring", "Schneiderei"), 1, "Lawrence in Stormwind on Eastern Kingdoms")
        self.assertEqual(self.g.STUB.worldMap, 1415, "the map stays")
        self.assertIn("Schneiderei: 1 auf der Weltkarte markiert", self.chat())
        # auf einer Karte ohne Punkte: die Karte springt zum nächsten
        self.run_lua("STUB.worldMap = 1411")
        self.assertEqual(g.ShowAll(g, "prof:tailoring", "Schneiderei"), 1)
        self.assertEqual(self.g.STUB.worldMap, 1453)
        # Untermenü neben der Liste statt über den Pfeilen
        self.run_lua("""
            local l1, l2, btn = CreateFrame("Frame", "DropDownList1"), CreateFrame("Frame", "DropDownList2"), CreateFrame("Button")
            l1.GetRight = function() return 215 end
            btn.GetRight = function() return 200 end
            UIDROPDOWNMENU_OPEN_MENU = LeeroylinkGuideMenu
            l2:SetPoint("TOPLEFT", btn, "TOPRIGHT", 0, 14)
            ToggleDropDownMenu(2, nil, nil)""")
        pt = self.lua.eval("{ DropDownList2:GetPoint(1) }")
        self.assertEqual((pt[3], pt[4], pt[5]), ("TOPRIGHT", 17, 14))
        self.assertIn("Berufslehrer", g.Report(g))

    def test_saved_variables_for_leeroyzan(self):
        import leeroy.api as lz
        from leeroy.linkdata import selfcheck_rows
        from run_addon_test import serialize
        # AH-Post: einmal nicht erkannt, einmal über die Rechnung
        self.run_lua('STUB.fire("MAIL_SHOW"); STUB.inbox = { { sender = "Auktionshaus von Sturmwind", subject = "Etwas", money = 500 },'
                     ' { sender = "Auktionshaus", subject = "X", money = 900, invoice = "seller" } }'
                     '; TakeInboxMoney(1); TakeInboxMoney(2); STUB.advance(2)')
        sc = self.lz.gdb.selfcheck
        self.assertEqual((sc.mail.missed, sc.mail.invoice), (1, 1))
        self.assertEqual(sc.mail.lastSender, "Auktionshaus von Sturmwind")
        self.assertGreater(sc.map.pos, 0)
        # erkundete Teile von Rotkammgebirge, eigener AH-Preis mit Realm
        self.run_lua("STUB.explored[1433] = { { 100, 67, 501, 334 } }; LZ.modules.Prices:Record(2589, 120)")
        self.run_lua('STUB.fire("PLAYER_LOGOUT")')
        db = lz.parse_lua_savedvariables(serialize(self.lua, "LeeroylinkDB"))["LeeroylinkDB"]
        st = lz.link_state_from_dbs([("1#1", db)])
        ch = next(iter(st["chars"].values()))
        rects = ch["explored"]["maps"][1433]
        self.assertEqual(len(rects), 1)
        self.assertAlmostEqual(rects[0][0], 9.98, places=1)
        self.assertAlmostEqual(rects[0][2], 59.98, places=1)
        self.assertEqual(ch["explored"]["maps"].get(1429), [], "known, but nothing discovered")
        price, _t, realm, faction = st["linkPrices"][2589]
        self.assertEqual((price, faction), (120, "Alliance"))
        self.assertTrue(realm)
        rows = {r["key"]: r for r in selfcheck_rows(st)}
        self.assertEqual(rows["mail"]["status"], "warn")
        self.assertIn("Auktionshaus von Sturmwind", " ".join(rows["mail"]["lines"]))
        self.assertEqual(rows["map"]["status"], "ok")
        self.assertEqual(rows["explore"]["status"], "ok")
        # /lz selbsttest im Chat
        self.run_lua('LZ:HandleSlash("selbsttest")')
        self.assertIn("1 nicht erkannt", self.chat())

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
