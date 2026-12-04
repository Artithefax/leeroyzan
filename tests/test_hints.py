"""Leeroylink 0.15: was das Maskottchen unterwegs sagt (Modules/Hints.lua).

Jede Instanz läuft wie in test_layerhop.py in einer eigenen Lua-Umgebung; Wachposten- und Questdaten
werden als kleine Tabellen vorgegeben, alles, was das Maskottchen sagt, landet in STUB.said.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("APPDATA", tempfile.mkdtemp(prefix="lz-hints-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_layerhop import Client, lua51  # noqa: E402
from test_mascot import EXTRA, first  # noqa: E402

DATA = """
ITEM_SPELL_KNOWN = "Bereits bekannt"
STUB.items[999] = { "Graues Zeug", 0, 30 }
STUB.items[4000] = { "Rezept: Test", 1, 100 }
LeeroylinkGuide = {
    groups = { { "Klassenlehrer", { { "class:WARRIOR", "Krieger", "Warrior" } } },
               { "Händler", { { "vendor:repair", "Reparatur", "Repair" } } },
               { "Dienste", { { "service:inn", "Gasthaus", "Inn" } } },
               { "Berufslehrer", { { "prof:alchemy", "Alchemie", "Alchemy" } } } },
    p = { ["class:WARRIOR"] = { "Ghrawt|Kriegerlehrer|1433|30|50|A" },
          ["vendor:repair"] = { "Karen Taylor|Schmiedin|1433|31|51|A" },
          ["service:inn"] = { "Gastwirtin Kimberly|Gastwirtin|1433|27|45|A" },
          ["prof:alchemy"] = { "Alchemist Mallory|Alchemielehrerin|1433|29|49|A" } },
}
LeeroylinkQuests = {
    q = {
        [100] = { "Teil Eins", 20, 18, 44, nil, 101, nil, { "Gryan", 44, 30, 40 }, { "Gryan", 44, 30, 40 } },
        [101] = { "Teil Zwei", 21, 19, 44, nil, 102, nil, { "Magistrat Solomon", 44, 29, 44 }, { "Magistrat Solomon", 44, 29, 44 } },
        [102] = { "Teil Drei", 22, 20, 44, nil, nil, nil, { "Magistrat Solomon", 44, 29, 44 }, { "Wache Parker", 44, 15, 70 } },
        [200] = { "Ein Auftrag", 25, 20, 44 }, [201] = { "Noch einer", 26, 20, 44 }, [202] = { "Woanders", 24, 20, 40 },
    },
    zones = { [44] = "Rotkammgebirge", [40] = "Westfall" },
}
STUB.merchant = {}
function GetMerchantNumItems() return #STUB.merchant end
function GetMerchantItemLink(i) return STUB.merchant[i] and STUB.link(STUB.merchant[i].id) end
function GetMerchantItemInfo(i) local m = STUB.merchant[i]; return m and STUB.items[m.id][1], "icon", m.price or 0 end
function GetItemInfoInstant(x)
    local id = tonumber(tostring(x):match("item:(%d+)"))
    if id == 4000 then return id, "Rezept", "Alchemie", "", "icon", 9, 6 end
    return id, "Misc", "Misc", "", "icon", 15, 0
end
STUB.dur = {}
function GetInventoryItemDurability(slot) local d = STUB.dur[slot]; if d then return d[1], d[2] end end
STUB.free = 4
function GetContainerNumFreeSlots(bag) if bag == 0 then return STUB.free, 0 end return 0, 0 end
STUB.counts = {}
function GetItemCount(id) return STUB.counts[id] or 0 end
STUB.fps = 60
function GetFramerate() return STUB.fps end
STUB.shots = 0
function Screenshot() STUB.shots = STUB.shots + 1 end
STUB.level, STUB.xp, STUB.xpMax = 20, 1000, 10000
"""

SPY = """
STUB.said = {}
local M = LZ.modules.Mascot
local orig = M.Say
M.Say = function(self, text, ...) table.insert(STUB.said, text); return orig(self, text, ...) end
"""


@unittest.skipIf(lua51 is None, "lupa not installed")
class HintTests(unittest.TestCase):
    def setUp(self):
        self.c = Client("Rosenbert", EXTRA + DATA)
        self.c.run(SPY)
        self.h = self.c.lz.modules.Hints
        self.c.advance(15)                       # greeting, login hints

    def tearDown(self):
        self.assertNotIn("Fehler in", self.c.chat(), "a Lua error on the way")
        errors = self.c.lua.eval("LZ.gdb.errors")
        self.assertEqual(len(list(errors.keys())) if errors else 0, 0, "Lua errors recorded")

    def said(self) -> str:
        return "\n".join(str(x) for x in Client.items(self.c.stub.said))

    def clear(self):
        self.c.run("STUB.said = {}")

    def test_quests_way_levelup(self):
        c, h = self.c, self.h
        self.assertTrue(h.enabled)
        self.clear()
        c.fire("QUEST_TURNED_IN", 100)
        c.advance(2)
        self.assertIn("Weiter geht's: „Teil Zwei“ bei Magistrat Solomon – Rotkammgebirge 29, 44.", self.said())
        c.fire("QUEST_TURNED_IN", 101)
        c.advance(2)
        self.assertIn("Gleich hier geht's weiter: „Teil Drei“ (Teil 3 von 3).", self.said())
        c.fire("QUEST_TURNED_IN", 102)
        c.advance(2)
        self.assertIn("Questreihe geschafft!", self.said())
        # Wegpunkte und Wachposten
        c.run('LZ.Emit("WaypointReached", { n = "Seenhain" }, { n = "Brücke" })')
        self.assertIn("Angekommen: Seenhain. Weiter zu Brücke.", self.said())
        c.run('LZ.modules.Guide:Go(LZ.modules.Guide:Nearest("vendor:repair", 1)[1], "vendor:repair")')
        self.assertIn("Hier lang zu Karen Taylor (", self.said())
        # neue Stufe: Klassenlehrer (nächster), passende Gebiete
        self.clear()
        c.run("STUB.level = 22")
        c.fire("PLAYER_LEVEL_UP", 22)
        c.advance(4)
        text = self.said()
        self.assertIn("Neue Fähigkeiten warten beim Klassenlehrer – nächster: Ghrawt", text)
        self.assertIn("Gebiete für deine Stufe: Rotkammgebirge (2 Quests), Westfall (1 Quests).", text)
        # the mascot says it one after the other
        self.assertGreaterEqual(c.lz.modules.Mascot.QueueLength(c.lz.modules.Mascot), 0)
        # the questions in the mascot's menu
        tree = Client.items(c.lz.modules.Mascot.MenuTree(c.lz.modules.Mascot))
        labels = [str(e.text) for e in tree if e.text]
        for want in ("Wo ist …?", "Was kann ich herstellen?", "Tagesrückblick", "Hinweise"):
            self.assertIn(want, labels)
        self.assertTrue(any(lbl.startswith("Wunsch-Gegenstände") for lbl in labels))

    def test_wishes_loot_gear(self):
        c, h = self.c, self.h
        c.run('LZ:HandleSlash("gesucht " .. STUB.link(10000))')
        self.assertIn("Auf der Wunschliste: Klinge der Tests", c.chat())
        self.assertEqual(len(Client.items(h.WishList(h))), 1)
        self.clear()
        c.run('LZ.Emit("PriceRecorded", 10000, 25000)')
        self.assertIn("Klinge der Tests ist im Auktionshaus – ab 2g 50s 00c.", self.said())
        # vendor: the wanted item and a recipe for alchemy, gray items, repair cost
        c.run("STUB.merchant = { { id = 10000, price = 50000 }, { id = 4000 } }; STUB.bag = { { id = 999, n = 3 } }"
              "; function CanMerchantRepair() return true end; function GetRepairAllCost() return 1234 end")
        c.fire("MERCHANT_SHOW")
        c.advance(1)
        text = self.said()
        self.assertIn("Dieser Händler hat etwas von deiner Wunschliste:", text)
        self.assertIn("Rezepte für dich hier:", text)
        self.assertIn("Du hast 1 graue Gegenstände für 90c dabei", text)
        self.assertIn("Reparieren kostet hier 12s 34c.", text)
        # looted: struck off
        c.run('LZ.Emit("LootSelf", 10000, STUB.link(10000), 1, 3)')
        self.assertIn("Da ist er:", self.said())
        self.assertEqual(len(Client.items(h.WishList(h))), 0)
        # valuable loot with an auction price
        c.run("LZ.modules.Prices:Record(4306, 3000)")
        c.run('LZ.Emit("LootSelf", 4306, STUB.link(4306), 5, 1)')
        self.assertIn("bringt etwa 1g 50s 00c im Auktionshaus.", self.said())
        # durability and full bags
        c.run("STUB.dur[5] = { 20, 100 }")
        c.fire("UPDATE_INVENTORY_DURABILITY")
        self.assertIn("Ausrüstung bei 20 % – bald reparieren. Nächster Reparatur-Händler: Karen Taylor", self.said())
        c.run("STUB.dur[5] = { 5, 100 }")
        c.fire("UPDATE_INVENTORY_DURABILITY")
        self.assertIn("fast kaputt (5 %)", self.said())
        c.run("STUB.free = 3")
        c.fire("BAG_UPDATE_DELAYED")
        c.advance(2)
        c.run("STUB.free = 0")
        c.fire("BAG_UPDATE_DELAYED")
        c.advance(2)
        self.assertIn("Deine Taschen sind voll!", self.said())
        # important ones go to the chat when the mascot is away
        c.run('LZ.modules.Mascot.opt.window = false; LZ.modules.Mascot:Refresh(); LZ:HandleSlash("gesucht " .. STUB.link(1210))'
              '; LZ.Emit("PriceRecorded", 1210, 777)')
        self.assertIn("Schattenedelstein ist im Auktionshaus", c.chat())

    def test_professions_notes_alts(self):
        c, h = self.c, self.h
        self.clear()
        c.run("STUB.skills[3] = { 'Alchemie', false, 0, 74, 0, 0, 75 }")
        h.CheckSkills(h)
        self.assertIn("Alchemie steht bei 74/75 – beim Lehrer die nächste Stufe lernen. Nächster: Alchemist Mallory", self.said())
        c.run("""LZ.char.recipes = { Alchemie = { list = {
            ["Schwacher Heiltrank"] = { d = "optimal", r = { { id = 765, n = 1 }, { id = 2449, n = 1 } } },
            ["Alter Trank"] = { d = "trivial", r = { { id = 765, n = 1 } } } } } }
            STUB.counts = { [765] = 3, [2449] = 2 }""")
        h.CheckCraftable(h)
        self.assertIn("Du kannst jetzt herstellen: Schwacher Heiltrank (2x)", self.said())
        self.assertIn("Schwacher Heiltrank  2x", h.CraftReport(h))
        # reminders: a level, this zone, the next login
        c.run('LZ:HandleSlash("erinnern stufe 21 Zum Schmied")')
        c.run('LZ:HandleSlash("erinnern hier Truhe am See")')
        self.assertEqual(len(Client.items(c.lz.char.reminders)), 2)
        c.run("STUB.level = 21")
        c.fire("PLAYER_LEVEL_UP", 21)
        c.advance(6)
        self.assertIn("Erinnerung: Zum Schmied", self.said())
        c.fire("ZONE_CHANGED_NEW_AREA")
        c.advance(3)
        self.assertIn("Erinnerung: Truhe am See", self.said())
        c.run('LZ.gdb.notes.zones["Rotkammgebirge"] = { text = "Murlocs am Ufer" }')
        c.fire("ZONE_CHANGED_NEW_AREA")
        c.advance(3)
        self.assertIn("Rotkammgebirge: Murlocs am Ufer", self.said())
        # an alt that rested long enough at an inn
        c.run('LZ.db.chars["Kaelith-Forever"] = { info = { level = 20, xpMax = 10000, rested = 14000, resting = true, updated = time() - 24 * 3600 } }'
              '; LZ.db.chars["Thorgar-Forever"] = { info = { level = 30, xpMax = 20000, rested = 0, resting = false, updated = time() - 3600 } }')
        h.CheckAlts(h)
        self.assertIn("Voll erholt: Kaelith (20).", self.said())
        self.clear()
        h.CheckAlts(h)
        self.assertNotIn("Voll erholt", self.said(), "once")
        # open tasks at login
        c.run('LZ.char.tasks = { { text = "Kochen", done = false }, { text = "Post", done = true } }')
        h.LoginHints(h)
        self.assertIn("Heute noch offen: Kochen.", self.said())

    def test_race_layer_events_records_day(self):
        c, h = self.c, self.h
        r = first(c.lz.modules.Race.Create(c.lz.modules.Race, "Bis 30", 30))
        c.run(f'LZ.gdb.races["{r.id}"].members["kaelith"] = {{ name = "Kaelith", lvl = 23, pct = 10, gained = 9000, got = time(), seen = time() }}')
        h.CheckRace(h)
        self.assertIn("Kaelith spielt gerade – Stufe 23, 3 Stufen vor dir.", self.said())
        c.run(f'LZ.char.raceWeekAt = {{ ["{r.id}"] = {{ week = "2000-01", gained = 0 }} }}; LZ.gdb.races["{r.id}"].members["rosenbert"].gained = 4200')
        h.RaceWeek(h)
        self.assertIn("Wochenrückblick „Bis 30“: +4.200 EP, Platz 2 von 2 – vorne: Kaelith.", self.said())
        c.run('LZ.Emit("LayerState", "done", "Bob")')
        self.assertIn("Geschafft – du bist jetzt auf dem Layer von Bob.", self.said())
        c.run('LZ.Emit("PlayerDied", true, 3)')
        self.assertIn("Leeroy-Moment. (Tod Nr. 3)", self.said())
        c.run('LZ.Emit("Kill", "Mor\'Ladim", "rare")')
        self.assertIn("Seltener Gegner besiegt: Mor'Ladim!", self.said())
        c.run('STUB.units.target = { name = "Verteidiger", class = "elite", level = 25 }')
        c.fire("PLAYER_TARGET_CHANGED")
        self.assertIn("Vorsicht: Verteidiger ist Elite und Stufe 25.", self.said())
        # milestones and records
        c.run("LZ.char.records = { quests = 9, kills = 99, bestRate = 100, longest = 0 }")
        h.CountQuest(h)
        h.CountKill(h)
        self.assertIn("Das war deine 10. Quest mit diesem Charakter!", self.said())
        self.assertIn("100 Gegner besiegt mit diesem Charakter!", self.said())
        c.run("STUB.xp = 9000; STUB.fire('PLAYER_XP_UPDATE', 'player')")
        c.advance(1900)
        h.CheckRecords(h)
        self.assertIn("Neuer Rekord:", self.said())
        # review of the day when logging out, the inn hint
        self.clear()
        c.fire("PLAYER_CAMPING")
        text = self.said()
        self.assertIn("Heute: ", text)
        self.assertIn("gespielt", text)
        self.assertIn("Im Gasthaus auszuloggen gibt mehr Erholung – nächstes: Gastwirtin Kimberly", text)

    def test_shot_rest_updates_tech(self):
        c, h = self.c, self.h
        c.run("LZ.modules.Screenshots.opt.level = false; STUB.level = 21")
        c.fire("PLAYER_LEVEL_UP", 21)
        c.advance(2)
        self.assertEqual(c.lua.eval("STUB.shots"), 1, "a screenshot with the cheering mascot")
        c.run("STUB.rested = 15000")
        h.CheckRested(h)
        self.assertIn("Deine Erholung ist voll (150 %)", self.said())
        c.run("LZ.import = { updates = { {}, {} }, whatsnew = {} }")
        h.CheckUpdates(h)
        self.assertIn("2 Addon-Updates warten", self.said())
        c.run('LZ.Emit("AddonError", "Questie")')
        self.assertIn("Hoppla, Questie hat einen Fehler geworfen", self.said())
        c.run("STUB.fps = 9")
        c.advance(35)
        self.assertIn("Die FPS sind niedrig (9).", self.said())
        # every topic can be switched off
        c.run("LZ.modules.Hints.opt.tech = false")
        self.clear()
        c.run('LZ.Emit("AddonError", "Bagnon")')
        self.assertEqual(self.said(), "")
        self.assertIn("Themen an", h.Summary(h))
        self.assertIn("Rekorde", h.Report(h))
        self.assertNotIn("ERROR", c.chat())
        self.assertNotIn("Fehler in", c.chat(), "no Lua errors on the way")


if __name__ == "__main__":
    unittest.main()
