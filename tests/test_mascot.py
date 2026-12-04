"""Leeroylink 0.14: Maskottchen (Levelwerte, Sprechblasen, Figur) und Levelrennen zwischen mehreren Spielern.

Wie test_layerhop.py: jede Leeroylink-Instanz läuft in ihrer eigenen Lua-Umgebung (tests/wow_stub.lua +
tests/layer_stub.lua), der Test trägt die Addon-Nachrichten hin und her wie der Server.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("APPDATA", tempfile.mkdtemp(prefix="lz-mascot-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_layerhop import Client, lua51  # noqa: E402


def first(x):
    """Erster Rückgabewert einer Lua-Funktion (bei einem einzigen Wert kommt kein Tupel)."""
    return x[0] if isinstance(x, tuple) else x


def frames(c, count: int, dt: float = 0.1) -> None:
    """Lässt das OnUpdate des Maskottchens laufen (Überblenden, Bewegung, Sprechblase)."""
    for _ in range(count):
        c.advance(dt)
        c.run(f"local f = LeeroylinkMascot; if f and f.shown and f:GetScript('OnUpdate') then f:GetScript('OnUpdate')(f, {dt}) end")


def deliver(src: Client, *dsts: Client) -> list:
    """Bringt die Nachrichten von src zu den Empfängern: Gilde an Gildenmitglieder, Flüstern an den genannten."""
    msgs = src.take_outbox()
    for m in msgs:
        for dst in dsts:
            guild = m["chatType"] == "GUILD" and src.stub.inGuild and dst.stub.inGuild
            if guild or (m.get("target") or "").split("-")[0] == dst.name:
                dst.fire("CHAT_MSG_ADDON", m["prefix"], m["msg"], m["chatType"], src.name + "-CAMWOWEU5Realm2PvP")
    return msgs


EXTRA = """
STUB.rested = 0
function GetXPExhaustion() return STUB.rested > 0 and STUB.rested or nil end
STUB.questXP = {}
function GetQuestLogRewardXP(id)
    if not id then local q = STUB.questLog[STUB.logSelection]; id = q and q.id end
    return STUB.questXP[id]
end
function GetMaxPlayerLevel() return 60 end
STUB.modelOK = true
local origCreate = CreateFrame
function CreateFrame(kind, ...)
    local f = origCreate(kind, ...)
    f.SetAlpha = function(self, a) rawset(self, "a", a) end
    f.GetAlpha = function(self) return rawget(self, "a") or 1 end
    if kind == "PlayerModel" then
        f.SetCreature = function(self, id) self.creature = id; self.unit = nil end
        f.SetUnit = function(self, u) self.unit = u; self.creature = nil end
        f.ClearModel = function(self) self.creature, self.unit = nil, nil end
        f.GetModelFileID = function(self)
            if rawget(self, "unit") then return 1 end
            if rawget(self, "creature") and STUB.modelOK then return 123 end
        end
        f.SetAnimation = function(self, a) self.anim = a end
        STUB.model = f
    end
    return f
end
"""


@unittest.skipIf(lua51 is None, "lupa not installed")
class MascotTests(unittest.TestCase):
    def client(self, name, setup=""):
        c = Client(name, EXTRA + setup)
        c.mascot = c.lz.modules.Mascot
        c.race = c.lz.modules.Race
        return c

    def test_numbers_and_bubbles(self):
        c = self.client("Rosenbert", 'STUB.questLog = { { title = "Die Kobolde", level = 20, complete = 1, id = 77 },'
                                     ' { title = "Offen", level = 20, complete = nil, id = 78 } }; STUB.questXP[77] = 1500; STUB.rested = 2000')
        m = c.mascot
        self.assertTrue(m.enabled)
        st = m.Stats(m)
        self.assertEqual((st.level, st.need, st.questN, st.questXP, st.rested), (21, 9000, 1, 1500, 2000))
        self.assertAlmostEqual(st.pct, 10.0)
        self.assertEqual(c.stub.logSelection, 0, "the selection in the quest log is put back")
        lines = "\n".join(str(x.text) for x in Client.items(m.Lines(m, st)))
        self.assertIn("Stufe 21 · 10,0 %", lines)
        self.assertIn("noch 9.000 EP", lines)
        self.assertIn("+1.500 EP aus 1 Quests", lines)
        self.assertIn("+2.000 erholt", lines)
        self.assertIn("EP/h ab 5 Min", lines, "no silly rate at the start")
        self.assertIn("Sitzung: gerade begonnen", lines)
        # 10 Minuten spielen, 3000 EP: Rate und Zeit bis zum Level
        c.run("STUB.xp = 4000; STUB.fire('PLAYER_XP_UPDATE', 'player')")
        c.advance(600)
        st = m.Stats(m)
        self.assertGreater(st.rate, 0)
        self.assertIsNotNone(st.eta)
        self.assertIn("Level in ~", "\n".join(str(x.text) for x in Client.items(m.Lines(m, st))))
        # Begrüßung kam als Sprechblase, Klick-Bemerkung nennt die Quest-EP
        self.assertIn("Willkommen zurück", str(m.lastSaid) + c.chat() or "")
        self.assertIn("warten beim Questgeber", m.Remark(m, st))
        # eine Quest wird fertig: Sprechblase
        c.run('STUB.questLog[2].complete = 1; STUB.questXP[78] = 6000; STUB.fire("QUEST_LOG_UPDATE")')
        c.advance(1)
        self.assertIn("„Offen“ ist fertig", str(m.lastSaid))
        c.advance(7)
        self.assertIn("reichen für die nächste Stufe", str(m.lastSaid))
        self.assertEqual(c.stub.model.anim, 64, "exclaims while the bubble shows")
        c.advance(15)
        frames(c, 20)
        self.assertEqual(c.stub.model.anim, 0, "back to standing")

    def test_look_and_hiding(self):
        c = self.client("Rosenbert")
        m = c.mascot
        frames(c, 30)
        self.assertGreater(c.lua.eval("LeeroylinkMascot:GetAlpha()"), 0.9, "faded in")
        # Kampf: blendet aus, danach wieder ein
        c.run("STUB.combat = true; function InCombatLockdown() return STUB.combat end; LZ.modules.Mascot:Refresh()")
        self.assertEqual(m.hiddenBy, "combat")
        frames(c, 30)
        self.assertFalse(c.lua.eval("LeeroylinkMascot.shown"))
        c.run("STUB.combat = false; LZ.modules.Mascot:Refresh()")
        self.assertIsNone(m.hiddenBy)
        frames(c, 30)
        self.assertTrue(c.lua.eval("LeeroylinkMascot.shown"))
        # alle Darstellungen, beide Seiten, Werte an/aus, Größe per Strg+Mausrad
        for style in ("compact", "big", "normal"):
            for side in ("right", "left"):
                c.run(f'LZ.modules.Mascot.opt.style = "{style}"; LZ.modules.Mascot.opt.side = "{side}"; LZ.modules.Mascot:Refresh()')
                frames(c, 3)
        c.run('LZ.modules.Mascot.opt.lRate = false; LZ.modules.Mascot.opt.lKills = true')
        keys = [str(x.key) for x in Client.items(m.Lines(m))]
        self.assertNotIn("lRate", keys)
        c.run('function IsControlKeyDown() return true end; LeeroylinkMascot:GetScript("OnMouseWheel")(LeeroylinkMascot, 1)')
        self.assertAlmostEqual(m.opt.scale, 1.1)
        # Menü: alle Gruppen und Untermenüs vorhanden, ein Eintrag schaltet um
        tree = Client.items(m.MenuTree(m))
        labels = [str(e.text) for e in tree if e.text]
        for want in ("Figur", "Werte", "Darstellung", "Größe", "Ein- und Ausblenden", "Bewegung und Sprache"):
            self.assertIn(want, labels)
        by = {str(e.text): e for e in tree if e.text}
        figs = Client.items(by["Figur"].children)
        groups = [str(e.text) for e in figs if e.children]
        self.assertEqual(groups, ["Anführer", "Bösewichte", "Klassiker", "Tiere"])
        self.assertGreaterEqual(sum(len(Client.items(e.children)) for e in figs if e.children), 25)
        hide = {str(e.text): e for e in Client.items(by["Ein- und Ausblenden"].children) if e.text}
        hide["In Dungeons und Schlachtzügen ausblenden"].fn()
        self.assertTrue(m.opt.hideInstance)
        shown = [str(e.text) for e in Client.items(by["Werte"].children) if e.text]
        self.assertEqual(shown[:5], ["Neben der Figur: immer", "Neben der Figur: beim Drüberfahren", "Nicht neben der Figur",
                                     "Als Sprechblase beim Drüberfahren", "Als Sprechblase beim Klick"])
        c.run('LZ.modules.Mascot:SetFigure("ragnaros")')
        self.assertEqual(c.lua.eval("rawget(STUB.model, 'creature')"), 11502)
        c.run('LZ.modules.Mascot:SetFigure("random")')
        self.assertIsNotNone(c.lua.eval("rawget(STUB.model, 'creature')"))
        self.assertNotIn("ERROR", c.chat())

    def test_figures(self):
        c = self.client("Rosenbert")
        m = c.mascot
        self.assertEqual(c.lua.eval("rawget(STUB.model, 'creature')"), 2784, "Alliance: Magni")
        c.run('LZ:HandleSlash("maskottchen figur murloc")')
        self.assertEqual(c.lua.eval("rawget(STUB.model, 'creature')"), 46)
        self.assertEqual(m.opt.figure, "murloc")
        # unbekanntes Modell: nach ein paar Versuchen der eigene Charakter
        c.run('STUB.modelOK = false; LZ:HandleSlash("maskottchen figur 99999")')
        c.advance(6)
        self.assertEqual(c.lua.eval("rawget(STUB.model, 'unit')"), "player")
        self.assertTrue(m.modelFallback)
        c.run('LZ:HandleSlash("maskottchen größe 1,4"); LZ:HandleSlash("maskottchen aus")')
        self.assertAlmostEqual(m.opt.scale, 1.4)
        self.assertFalse(m.opt.window)
        self.assertEqual(m.hiddenBy, "off", "fades out")

    def test_race_between_three(self):
        a = self.client("Rosenbert", 'STUB.inGuild = true; STUB.guild = { { name = "Kaelith-CAMWOWEU5Realm2PvP" } }')
        b = self.client("Kaelith", 'STUB.inGuild = true; STUB.guild = { { name = "Rosenbert-CAMWOWEU5Realm2PvP" } }')
        c = self.client("Thorgar", 'STUB.level = 19')
        for x in (a, b, c):
            x.take_outbox()
        r = first(a.race.Create(a.race, "Auf nach 30", 30, 7))
        self.assertIsNotNone(r)
        code = a.race.Code(a.race, r)
        self.assertTrue(code.startswith("LZR:") and code.endswith(":Auf nach 30"))
        deliver(a, b, c)                       # guild: only Kaelith hears it
        found = Client.items(b.race.Discovered(b.race))
        self.assertEqual([x.name for x in found], ["Auf nach 30"], "guild discovery")
        self.assertEqual(len(list(c.lz.gdb.races.keys())), 0, "Thorgar is not in the guild")
        # Kaelith tritt über den Namen bei, Thorgar mit dem Code (flüstert den Ersteller an)
        self.assertIsNotNone(first(b.race.Join(b.race, "auf nach")))
        self.assertIsNotNone(first(c.race.Join(c.race, code)))
        deliver(b, a, c)
        out = deliver(c, a, b)
        self.assertTrue(any(m["chatType"] == "WHISPER" and m["target"] == "Rosenbert" for m in out))
        a.advance(2)
        deliver(a, b, c)                       # Rosenbert passes the others on to Thorgar
        c.advance(2)
        deliver(c, a, b)
        for x in (a, b, c):
            rid = r.id
            members = sorted(str(k) for k in x.lz.gdb.races[rid].members.keys())
            self.assertEqual(members, ["kaelith", "rosenbert", "thorgar"], x.name)
        # Rangliste: alle Stufe 21 außer Thorgar (19)
        names = [e.m.name for e in Client.items(a.race.Standings(a.race, a.lz.gdb.races[r.id]))]
        self.assertEqual(names[-1], "Thorgar")
        # Thorgar levelt zweimal und überholt
        c.run("STUB.level = 22; STUB.xp = 500; STUB.fire('PLAYER_LEVEL_UP', 22); STUB.fire('PLAYER_XP_UPDATE', 'player')")
        c.advance(1)
        deliver(c, a, b)
        self.assertEqual(a.race.PlaceOf(a.race, a.lz.gdb.races[r.id], "thorgar")[0], 1)
        self.assertIn("Thorgar hat dich überholt", str(a.mascot.lastSaid) + a.chat())
        st = a.mascot.Stats(a.mascot)
        self.assertEqual(st.race.place, 3, "Kaelith and I tie, the name decides")
        self.assertIn("Auf nach 30: Platz 3/3", "\n".join(str(x.text) for x in Client.items(a.mascot.Lines(a.mascot, st))))
        self.assertIn("Thorgar", a.race.Report(a.race))
        # Ziel erreicht
        c.run("STUB.level = 30; STUB.fire('PLAYER_XP_UPDATE', 'player')")
        c.advance(1)
        deliver(c, a, b)
        m = a.lz.gdb.races[r.id].members["thorgar"]
        self.assertGreater(m.done, 0)
        self.assertIn("Thorgar hat Stufe 30 erreicht", str(a.mascot.lastSaid) + a.chat())
        # Kaelith verlässt das Rennen
        b.race.Leave(b.race, b.lz.gdb.races[r.id])
        deliver(b, a, c)
        self.assertIsNone(a.lz.gdb.races[r.id].members["kaelith"])

    def test_race_checks(self):
        a = self.client("Rosenbert")
        self.assertIsNone(first(a.race.Create(a.race, "", 30)))
        self.assertIsNone(first(a.race.Create(a.race, "Zu tief", 20)), "below my level")
        self.assertIsNone(first(a.race.Create(a.race, "Zu hoch", 61)))
        r = first(a.race.Create(a.race, "Kurz;|cffEvil", 25, 1))
        self.assertEqual(r.name, "Kurz cffEvil")
        self.assertIsNone(first(a.race.Join(a.race, "LZR:kaputt")))
        a.run(f'LZ.gdb.races["{r.id}"].deadline = time() - 1')
        a.advance(61)
        self.assertIn("ist vorbei", str(a.mascot.lastSaid) + a.chat())
        self.assertIsNone(a.mascot.Stats(a.mascot).race, "an ended race is not shown")
        # Fenster, Formulare, Menü und Seiten laufen ohne Fehler
        a.run('LZ:HandleSlash("rennen"); LZ.modules.Race:Form("new"); LZ.modules.Race:Form("join")'
              '; LZ.modules.Race:Form("code", LZ.modules.Race:MyRaces()[1] or next(LZ.gdb.races) and select(2, next(LZ.gdb.races)))'
              '; LZ.modules.Mascot:OpenMenu(); LZ:HandleSlash("maskottchen hilfe"); LeeroylinkMascot:GetScript("OnClick")(LeeroylinkMascot, "LeftButton")')
        a.run('LZ.modules.Race.form.name:SetText("Neu"); LZ.modules.Race:Form("new"); LZ.modules.Race.form.submit()')
        self.assertNotIn("ERROR", a.chat())
        self.assertIn("Magni Bronzebart", a.mascot.Report(a.mascot))

    def test_races_in_leeroyzan(self):
        """Was das Spiel speichert, liest Leeroyzan als Rangliste; zwei PCs werden je Teilnehmer vereint."""
        import copy
        import leeroy.api as lz
        from leeroy.races import merge_races, races_report, standings
        from leeroy.sync import merge_link_db
        from run_addon_test import serialize
        a = self.client("Rosenbert", 'STUB.inGuild = true; STUB.guild = { { name = "Kaelith-CAMWOWEU5Realm2PvP" } }')
        b = self.client("Kaelith", 'STUB.inGuild = true; STUB.guild = { { name = "Rosenbert-CAMWOWEU5Realm2PvP" } }')
        a.take_outbox(); b.take_outbox()
        r = first(a.race.Create(a.race, "Gilde nach 25", 25))
        deliver(a, b)
        first(b.race.Join(b.race, "gilde"))
        deliver(b, a)
        b.run("STUB.xp = 6000; STUB.fire('PLAYER_XP_UPDATE', 'player')")
        b.advance(31)
        b.run("STUB.xp = 7000; STUB.fire('PLAYER_XP_UPDATE', 'player')")
        b.advance(61)                          # held back at most a minute, then sent
        deliver(b, a)
        a.run('STUB.fire("PLAYER_LOGOUT")')
        db = lz.parse_lua_savedvariables(serialize(a.lua, "LeeroylinkDB"))["LeeroylinkDB"]
        st = lz.link_state_from_dbs([("1#1", db)])
        race = st["races"][r.id]
        self.assertEqual(race["chars"], ["Rosenbert-CAMWOWEU5Realm2PvP"])
        rows = standings(race)
        self.assertEqual([e["name"] for e in rows], ["Kaelith", "Rosenbert"])
        self.assertEqual(rows[0]["gained"], 6000)
        text = "".join(t for t, _ in races_report(st["races"]))
        self.assertIn("Gilde nach 25", text)
        self.assertRegex(text, r"1\. Kaelith – \w+ 21 \(70\.0 %\) · \+6[.,]000 ", "any UI language")
        # zweiter PC mit älterem Stand von Kaelith und einem eigenen Twink im Rennen
        other = copy.deepcopy(db)
        race2 = other["global"]["races"][r.id]
        race2["members"]["kaelith"].update(seen=1, gained=10)
        race2["chars"] = {"Twink-CAMWOWEU5Realm2PvP": True}
        merged = merge_link_db(db, other, a_newer=False)["global"]["races"][r.id]
        self.assertEqual(merged["members"]["kaelith"]["gained"], 6000, "the newer report wins")
        self.assertEqual(sorted(merged["chars"]), ["Rosenbert-CAMWOWEU5Realm2PvP", "Twink-CAMWOWEU5Realm2PvP"])
        self.assertEqual(merge_races({}, {}), {})
        self.assertIn("/lz", "".join(t for t, _ in races_report({})))

    def test_calm_and_info_bubbles(self):
        """Die Figur springt nicht mit den Zahlen, dreht sich nur in echten Schritten; Werte als Sprechblase."""
        c = self.client("Rosenbert", 'STUB.questLog = { { title = "Die Kobolde", level = 20, complete = 1, id = 77 } }; STUB.questXP[77] = 1500')
        m = c.mascot
        c.run("""
            STUB.rot = 0
            local f = STUB.model
            f.SetRotation = function(self, r) STUB.rot = STUB.rot + 1; self.r = r end
            function GetCursorPosition() return STUB.cx or 0, 0 end
            LeeroylinkMascot.GetCenter = function() return 500, 300 end
        """)
        frames(c, 40)
        c.run("STUB.sized = 0; LeeroylinkMascot.SetSize = function() STUB.sized = STUB.sized + 1 end"
              "; STUB.model.ClearAllPoints = function() STUB.sized = STUB.sized + 1 end")
        c.run("STUB.xp = 9999; STUB.fire('PLAYER_XP_UPDATE', 'player')")
        c.advance(600)
        c.run("LZ.modules.Mascot:Refresh(); LZ.modules.Mascot:Refresh()")
        self.assertEqual(c.lua.eval("STUB.sized"), 0, "longer numbers never resize or re-anchor the figure")
        # still standing: no rotation writes at all
        c.run("STUB.rot = 0")
        frames(c, 30)
        self.assertEqual(c.lua.eval("STUB.rot"), 0, "no sway by default, no tiny rotation steps")
        # the mouse: turns, eased, within limits
        c.run("STUB.cx = 700; LeeroylinkMascot:GetScript('OnEnter')(LeeroylinkMascot)")
        frames(c, 30)
        r = c.lua.eval("STUB.model.r")
        self.assertGreater(r, 0.35)
        self.assertLessEqual(r, 0.35 + 0.7 + 1e-9)
        c.run("LeeroylinkMascot:GetScript('OnLeave')(LeeroylinkMascot)")
        # info bubble on mouse-over: appears, shows the numbers, goes when the mouse leaves
        c.run("LZ.modules.Mascot.opt.bubbleHover = true; LeeroylinkMascot:GetScript('OnEnter')(LeeroylinkMascot)")
        self.assertIn("aus 1 Quests", str(m.infoText))
        self.assertIn("- Die Kobolde", str(m.infoText))
        frames(c, 3)
        self.assertEqual(m.BubbleKind(m), "info")
        c.run("LeeroylinkMascot:GetScript('OnLeave')(LeeroylinkMascot)")
        frames(c, 10)
        self.assertIsNone(m.BubbleKind(m), "gone with the mouse")
        # click: shows, second click hides; the remark comes when click bubbles are off
        c.run("LZ.modules.Mascot.opt.bubbleHover = false; LZ.modules.Mascot.opt.bubbleClick = true")
        self.assertTrue(m.ToggleInfo(m, "click"))
        frames(c, 3)
        self.assertEqual(m.BubbleKind(m), "info")
        self.assertFalse(m.ToggleInfo(m, "click"))
        frames(c, 10)
        self.assertIsNone(m.BubbleKind(m))
        c.run("LZ.modules.Mascot.opt.bubbleClick = false; LeeroylinkMascot:GetScript('OnClick')(LeeroylinkMascot, 'LeftButton')")
        self.assertIn("Quests", str(m.lastSaid), "a click without click bubbles still gives the remark")
        # numbers only on mouse-over, and not beside the figure
        for mode in ("hover", "never", "always"):
            c.run(f'LZ.modules.Mascot.opt.textMode = "{mode}"; LZ.modules.Mascot:Refresh()')
            frames(c, 5)
        self.assertNotIn("ERROR", c.chat())

    def test_old_settings_move_over(self):
        c = self.client("Rosenbert", 'LeeroylinkDB = { settings = { opts = { Mascot = { hover = true, style = "figure" } } } }')
        m = c.mascot
        self.assertEqual((str(m.opt.style), str(m.opt.textMode)), ("normal", "never"))
        self.assertIsNone(m.opt.hover)


if __name__ == "__main__":
    unittest.main()
