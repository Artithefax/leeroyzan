"""Auktionshaus im Spiel (Leeroylink 0.14): Leeroyzan schreibt Prices.lua für Leeroylink_Prices, Leeroylink zeigt
die Preise im Tooltip, in der Preisliste, am Auktionshaus und beim Händler – ohne Auctionator im Spiel.

Der Python-Teil schreibt die Datei wie im echten Betrieb; der Lua-Teil läuft in tests/wow_stub.lua.
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="lz-ahgame-"))
os.environ.setdefault("APPDATA", str(TMP / "appdata"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from leeroy.ahgame import AH_ADDON, AH_FILE, ah_addon_toc, ah_data_text, ah_digest, write_ah_data  # noqa: E402
from leeroy.auction import AUC_DAY0  # noqa: E402

try:
    from lupa import lua51
except ImportError:                                    # lupa fehlt
    lua51 = None

NOW = 1794265109                                       # STUB.now in tests/wow_stub.lua
TODAY = (datetime.fromtimestamp(NOW) - AUC_DAY0).days


def days(values: dict[int, int]) -> dict[str, int]:
    """{Tage vor heute: Preis} → Auctionators {Tag: Preis}."""
    return {str(TODAY - ago): p for ago, p in values.items()}


def entry(price: int, lows: dict[int, int], count: int = 5) -> dict:
    d = days(lows)
    return {"m": price, "l": d, "h": dict(d), "a": {k: count for k in d}}


def fake_data() -> dict:
    linen = {ago: 60 for ago in range(1, 11)}
    linen[0] = 30
    return {
        "realms": {
            "Testrealm Alliance": {
                "2589": entry(30, linen, 12),                                    # 50 % unter dem Ø: Schnäppchen
                "4306": entry(100, {ago: 100 for ago in range(6)}),              # unter dem Händlerpreis (150)
                "765": entry(500, {ago: 500 for ago in range(4)}),               # von Anna geteilt
                "10000": entry(90000, {0: 90000}, 1),
                "g:10000:1": entry(95000, {3: 95000}, 1),                         # dieselbe ID, älter: zählt nicht
            },
            "Testrealm Horde": {"2589": entry(1, {0: 1})},
        },
        "vendor": {"4306": 150.0},
        "shared": {"Testrealm Alliance": {"765": {"by": "Anna", "ts": NOW - 3600, "current": True}}},
    }


STATE = {"items": {"2589": {"name": "Leinenstoff", "q": 1}, "4306": {"name": "Seidenstoff", "q": 1},
                   "765": {"name": "Friedensblume", "q": 1}}}
CM = {"all_items": {"10000": ["Klinge der Tests", 3, 2, 0, 30, 40, 5000]}}


class DigestTests(unittest.TestCase):
    def test_rows_and_items(self):
        d = ah_digest(fake_data(), None, CM, STATE, "deDE")
        self.assertEqual(d["by"], ["Anna"])
        rows = d["realms"]["Testrealm Alliance"]
        self.assertEqual(set(rows), {2589, 4306, 765, 10000})
        price, avg, chg, day, count, who, hist = rows[2589].split(":")
        self.assertEqual((price, chg, int(day), count, who), ("30", "-50", TODAY, "12", "0"))
        self.assertEqual(int(avg), round((60 * 10 + 30) / 11))
        lows = [int(x) for x in hist.split(",")]
        self.assertEqual(len(lows), 14)
        self.assertEqual((lows[-1], lows[-2], lows[0]), (30, 60, 0))
        self.assertEqual(rows[765].split(":")[5], "1")                              # Anna
        self.assertTrue(rows[10000].startswith("90000:90000::"))                    # neuer Eintrag zählt, kein Trend
        self.assertEqual(rows[10000].split(":")[6], "")                              # ein Tag: kein Verlauf
        self.assertEqual(d["items"][10000], "Klinge der Tests|3|2|40|30|5000")
        self.assertEqual(d["items"][4306], "Seidenstoff|1|-1|0|0|150")
        text = ah_data_text(d, "deDE", "Auctionator + 1 Freunde", NOW)
        self.assertIn(f"at={NOW},day0={int(AUC_DAY0.timestamp())}", text)
        self.assertIn('["Testrealm Horde"]={', text)

    def test_limit_keeps_newest(self):
        import leeroy.ahgame as ag
        data = {"realms": {"R": {str(i): entry(10 + i, {i % 5: 10 + i}) for i in range(1, 21)}}, "vendor": {}}
        orig = ag.MAX_ITEMS
        ag.MAX_ITEMS = 4
        try:
            rows = ah_digest(data, None, None, {}, "enUS")["realms"]["R"]
        finally:
            ag.MAX_ITEMS = orig
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(i % 5 == 0 for i in rows))                              # die von heute
        many = {"realms": {f"R{n}": {"1": entry(5, {n: 5})} for n in range(6)}, "vendor": {}}
        self.assertEqual(sorted(ah_digest(many, None, None, {}, "enUS")["realms"]), ["R0", "R1", "R2", "R3"])  # die neuesten

    def test_write_into_wow_folder(self):
        wow = TMP / "World of Warcraft"
        flavor = "_forever_"
        link = wow / flavor / "Interface" / "AddOns" / "Leeroylink"
        self.assertEqual(write_ah_data(str(wow), flavor, now=NOW), "missing")
        link.mkdir(parents=True)
        (link / "Leeroylink.toc").write_text("## Interface: 16001\n## Version: 0.14.0\nCore\\Core.lua\n", encoding="utf-8")
        self.assertEqual(write_ah_data(str(wow), flavor, now=NOW), "nodata")
        sv = wow / flavor / "WTF" / "Account" / "1#1" / "SavedVariables"
        sv.mkdir(parents=True)
        (sv / "Auctionator.lua").write_text(
            'AUCTIONATOR_PRICE_DATABASE = {\n["__dbversion"] = 6,\n["Realm Alliance"] = {\n'
            f'["2589"] = {{ ["m"] = 34, ["h"] = {{ ["{TODAY}"] = 50 }}, ["l"] = {{ ["{TODAY}"] = 34 }}, ["a"] = {{ ["{TODAY}"] = 7 }} }},\n'
            '},\n}\nAUCTIONATOR_VENDOR_PRICE_CACHE = {\n["2589"] = 10,\n}\n', encoding="utf-8")
        self.assertEqual(write_ah_data(str(wow), flavor, STATE, now=NOW), "written")
        self.assertEqual(write_ah_data(str(wow), flavor, STATE, now=NOW + 60), "unchanged")
        folder = link.parent / AH_ADDON
        toc = (folder / f"{AH_ADDON}.toc").read_text(encoding="utf-8")
        self.assertEqual(toc, ah_addon_toc(link))
        self.assertIn("## LoadOnDemand: 1", toc)
        self.assertIn("## Interface: 16001", toc)
        text = (folder / AH_FILE).read_text(encoding="utf-8")
        self.assertTrue(text.startswith("-- sig: "))
        self.assertIn(f'[2589]="34:34::{TODAY}:7:0:"', text)
        self.assertIn('[2589]="Leinenstoff|1|-1|0|0|10"', text)
        self.assertEqual(write_ah_data(str(wow), flavor, STATE, now=NOW + 86400), "written")    # neuer Tag

        if lua51:                                     # die Datei ist gültiges Lua
            lua = lua51.LuaRuntime(unpack_returned_tuples=True)
            lua.execute(text)
            self.assertEqual(lua.globals().LeeroylinkAH.realms["Realm Alliance"][2589], f"34:34::{TODAY}:7:0:")


AH_STUB = r'''
local Frame = getmetatable(UIParent)
function Frame:SetText(t) rawset(self, "_text", t) end
function Frame:GetText() return rawget(self, "_text") end
function Frame:Enable() rawset(self, "_off", false) end
function Frame:Disable() rawset(self, "_off", true) end
STUB.ah = { list = {}, money = {}, used = {} }
function GetNumAuctionItems() return #STUB.ah.list, #STUB.ah.list end
function GetAuctionItemInfo(kind, i)
	local e = STUB.ah.list[i]
	if not e then return nil end
	local it = STUB.items[e.id]
	return it[1], "tex", e.count, it[2], true, 1, nil, 1, 0, e.buyout, 0, false, nil, "x", nil, 0, e.id
end
function GetAuctionSellItemInfo()
	local s = STUB.ah.sell
	if not s then return nil end
	return STUB.items[s.id][1], "tex", s.count, 1, true, 0, 0, s.count, s.count, s.id
end
function MoneyInputFrame_SetCopper(frame, c) STUB.ah.money[frame.lzName] = c end
StartPrice = CreateFrame("Frame"); StartPrice.lzName = "start"
BuyoutPrice = CreateFrame("Frame"); BuyoutPrice.lzName = "buyout"
AuctionFrameAuctions = { priceType = 1 }
NUM_BROWSE_TO_DISPLAY = 2
CreateFrame("Button", "BrowseButton1"); CreateFrame("Button", "BrowseButton2")
function FauxScrollFrame_GetOffset() return 0 end
function UseContainerItem(bag, slot) table.insert(STUB.ah.used, { bag, slot }) end
CreateFrame("Frame", "AuctionFrame"):Hide()
CreateFrame("Frame", "MerchantFrame"):Hide()
STUB.tip = {}
function GameTooltip:AddLine(text) table.insert(STUB.tip, text) end
function GameTooltip:GetItem() return "x", STUB.tipLink end
'''


@unittest.skipUnless(lua51, "needs lupa")
class GameTests(unittest.TestCase):
    def setUp(self):
        from leeroy.linkdata import link_data_text
        self.dir = Path(tempfile.mkdtemp(dir=TMP))
        payload = {"schema": 1, "generated": 1, "updates": [], "managed": [], "installed": [], "profiles": [],
                   "whatsnew": [], "knownIssues": []}
        (self.dir / "Data.lua").write_text(link_data_text(payload), encoding="utf-8")
        folder = self.dir / AH_ADDON
        folder.mkdir()
        (folder / f"{AH_ADDON}.toc").write_text(ah_addon_toc(ROOT / "Leeroylink"), encoding="utf-8")
        digest = ah_digest(fake_data(), None, CM, STATE, "deDE")
        (folder / AH_FILE).write_text(ah_data_text(digest, "deDE", "Auctionator + 1 Freunde", NOW), encoding="utf-8")
        self.lua = lua51.LuaRuntime(unpack_returned_tuples=True)
        g = self.lua.globals()
        g.ADDON_DIR, g.TESTS_DIR, g.DATA, g.ROOTDIR = str(ROOT / "Leeroylink"), str(HERE), str(self.dir / "Data.lua"), str(self.dir)
        self.lua.execute('dofile(TESTS_DIR .. "/wow_stub.lua")')
        self.lua.execute(AH_STUB)
        self.lua.execute('STUB.addonsRoot = ROOTDIR; STUB.loadAddon(ADDON_DIR); dofile(DATA); LZ = _G.Leeroylink'
                         '; STUB.fire("ADDON_LOADED", "Leeroylink"); STUB.fire("PLAYER_LOGIN")'
                         '; STUB.fire("PLAYER_ENTERING_WORLD", true, false); STUB.advance(8)')
        self.g = g
        self.lz = g.LZ
        self.ah = self.lz.AH
        self.mod = self.lz.modules.Auction

    def run_lua(self, code: str):
        return self.lua.execute(code)

    def info(self, iid):
        return self.ah.Info(self.ah, iid)

    def test_prices_from_leeroyzan(self):
        self.assertTrue(self.mod.enabled)
        self.assertTrue(self.g.STUB.loadedAddons[AH_ADDON])               # nach dem Login im Hintergrund geladen
        key, _rows = self.ah.Realm(self.ah)
        self.assertEqual(key, "Testrealm Alliance")                        # eigene Fraktion, nicht die größte Tabelle
        linen = self.info(2589)
        self.assertEqual((linen.price, linen.trend, linen.src, linen.vendor), (30, -50, "Auctionator", 13))
        self.assertTrue(self.ah.IsBargain(self.ah, linen))
        self.assertFalse(self.ah.BelowVendor(self.ah, linen))
        silk = self.info(4306)
        self.assertTrue(self.ah.BelowVendor(self.ah, silk))
        flower = self.info(765)
        self.assertEqual((flower.src, flower.shared), ("Anna", True))
        # ein eigener Scan, neuer als Leeroyzans Stand: der zählt, Ø bleibt der aus Auctionator
        self.run_lua("LZ.modules.Prices:Record(765, 400)")
        flower = self.info(765)
        self.assertEqual((flower.price, flower.own, flower.avg, flower.trend), (400, True, 500, -20))
        self.assertIsNone(flower.src)
        # nichts bekannt: nil; nur der Händlerpreis: nur der
        self.assertIsNone(self.info(999999))
        vial = self.info(3371)
        self.assertEqual((vial.price, vial.vendor), (None, 1))
        self.assertEqual(self.ah.FindByName(self.ah, "Klinge der Tests"), 10000)

    def test_query_filters_and_views(self):
        def ids(q):
            rows, _ = self.ah.Query(self.ah, self.lua.table_from(q))
            return [r.id for r in (rows[i] for i in range(1, len(rows) + 1))]
        self.assertEqual(sorted(ids({})), [765, 2589, 4306, 10000])
        self.assertEqual(ids({"view": "bargain"}), [2589])
        self.assertEqual(ids({"view": "vendor"}), [4306])
        self.assertEqual(ids({"text": "STOFF"}), [2589, 4306])                    # Leinenstoff, Seidenstoff
        self.assertEqual(ids({"minQ": 3}), [10000])
        self.assertEqual(ids({"cls": 2}), [10000])
        self.assertNotIn(10000, ids({"maxReq": 21}))
        self.assertEqual(ids({"sort": "price"})[0], 10000)
        # Besitz aller Charaktere mit Wert
        self.run_lua('LeeroylinkDB.chars["Alt-Testrealm"] = { bags = { [4306] = 10 }, bank = { [2589] = 20 } }')
        rows, total = self.ah.Query(self.ah, self.lua.table_from({"view": "owned"}))
        got = {rows[i].id: (rows[i].own, rows[i].value) for i in range(1, len(rows) + 1)}
        self.assertEqual(got[4306], (10, 1000))
        self.assertEqual(got[2589], (20, 600))
        self.assertEqual(ids({"view": "owned"})[0], 4306)                          # nach Wert
        self.assertEqual((total.ahValue, total.vendorValue), (1600, 10 * 150 + 20 * 13))
        classes = self.ah.Classes(self.ah)
        self.assertEqual([classes[i] for i in range(1, len(classes) + 1)], [2])

    def test_tooltip_and_stack(self):
        self.run_lua('STUB.tipLink = STUB.link(2589); GameTooltip.scripts.OnTooltipSetItem(GameTooltip)')
        tip = [str(self.g.STUB.tip[i]) for i in range(1, len(self.g.STUB.tip) + 1)]
        self.assertEqual(len(tip), 2)
        self.assertIn("AH: 30c", tip[0])
        self.assertIn("Auctionator", tip[0])
        self.assertIn("Ø14: 57c", tip[0])
        self.assertIn("-50 %", tip[0])
        self.assertIn("Händler: 13c", tip[1])
        # am Händler zeigt das Spiel den Verkaufspreis selbst
        self.run_lua('STUB.tip = {}; MerchantFrame.shown = true; GameTooltip.scripts.OnTooltipSetItem(GameTooltip); MerchantFrame.shown = false')
        self.assertEqual(len(self.g.STUB.tip), 1)
        # Taschen: Wert des ganzen Stapels
        self.run_lua('STUB.tip = {}; STUB.bag = { { id = 2589, n = 20 } }; GameTooltip:SetBagItem(0, 1)')
        self.assertEqual(str(self.g.STUB.tip[1]), "Stapel ×20: AH 6s, Händler 2s 60c")
        # ohne das Modul: der alte Tooltip mit dem eigenen Preis
        self.run_lua('LZ:SetModuleEnabled(LZ.modules.Auction, false); LZ.modules.Prices:Record(2589, 44)'
                     '; STUB.tip = {}; GameTooltip.scripts.OnTooltipSetItem(GameTooltip)')
        self.assertIn("AH: 44c", str(self.g.STUB.tip[1]))

    def test_auction_house_help(self):
        self.run_lua('AuctionFrame:Show(); STUB.fire("AUCTION_HOUSE_SHOW")')
        panel = self.g.LeeroylinkAuctionHelp
        self.assertTrue(panel.shown)
        self.assertIn("Lege einen Gegenstand", str(panel.sell._text))
        # eine Suche: Leinenstoff weit unter dem Ø, Seidenstoff unter dem Händlerpreis, Friedensblume normal
        self.run_lua('STUB.ah.list = { { id = 765, count = 1, buyout = 520 }, { id = 2589, count = 10, buyout = 250 },'
                     ' { id = 4306, count = 2, buyout = 240 } }; STUB.fire("AUCTION_ITEM_LIST_UPDATE")')
        deals = self.mod.deals
        got = [(deals[i].id, deals[i].vendor, deals[i].pct) for i in range(1, len(deals) + 1)]
        self.assertEqual(got, [(4306, 150, 20), (2589, None, -56)])               # unter Händlerpreis zuerst
        rawget = self.lua.eval("rawget")
        self.assertTrue(rawget(self.g.BrowseButton2, "lzMark").shown)              # Zeile 2 = Leinenstoff
        self.assertIsNone(rawget(self.g.BrowseButton1, "lzMark"))                  # Friedensblume: normaler Preis
        self.assertIn("56 %", str(rawget(self.g.BrowseButton2, "lzText")._text))
        # verkaufen: Seidenstoff ins Feld – eigener Scan von eben (120) minus 1c, Händler zahlt mehr
        self.run_lua('STUB.ah.sell = { id = 4306, count = 5 }; STUB.fire("NEW_AUCTION_UPDATE")')
        text = str(panel.sell._text)
        self.assertIn("Vorschlag: |cffffffff1s 19c|r pro Stück (1c unter dem günstigsten Angebot)", text)
        self.assertIn("Ganzer Stapel: 5s 95c", text)
        self.assertIn("Der Händler zahlt 1s 50c", text)
        self.assertFalse(panel.apply._off)
        self.assertTrue(self.mod.ApplySuggestion(self.mod))
        self.assertEqual((self.g.STUB.ah.money.buyout, self.g.STUB.ah.money.start), (119, 113))
        self.run_lua('AuctionFrameAuctions.priceType = 2; LZ.modules.Auction:ApplySuggestion()')
        self.assertEqual(self.g.STUB.ah.money.buyout, 119 * 5)                     # Preis pro Stapel
        # ohne Preis: nichts einzutragen
        self.run_lua('STUB.ah.sell = { id = 3371, count = 1 }; STUB.fire("NEW_AUCTION_UPDATE")')
        self.assertTrue(panel.apply._off)
        self.assertIn("Kein Preis bekannt", str(panel.sell._text))
        self.run_lua('STUB.fire("AUCTION_HOUSE_CLOSED")')
        self.assertFalse(panel.shown)
        sc = self.lz.gdb.selfcheck.ah
        self.assertEqual((sc.legacy, sc.applied, sc.loaded, sc["items"], sc.realm), (1, 2, 1, 4, "Testrealm Alliance"))
        # Leeroyzans Diagnose-Seite und /lz selbsttest
        import leeroy.api as lz
        from leeroy.linkdata import selfcheck_rows
        from run_addon_test import serialize
        db = lz.parse_lua_savedvariables(serialize(self.lua, "LeeroylinkDB"))["LeeroylinkDB"]
        row = {r["key"]: r for r in selfcheck_rows(lz.link_state_from_dbs([("1#1", db)]))}["ah"]
        self.assertEqual((row["status"], row["verdict"]), ("ok", "4 Preise aus Leeroyzan"))
        self.assertIn("Auktionshaus-Fenster: klassisch 1×", row["lines"])
        self.run_lua('LZ:HandleSlash("selbsttest")')
        chat = "\n".join(str(self.g.STUB.chat[i]) for i in range(1, len(self.g.STUB.chat) + 1))
        self.assertIn("Auktionshaus: 4 Preise aus Leeroyzan geladen.", chat)
        self.assertIn("Fenster: klassisch 1×, modern 0×, unbekannt 0× – 1 Suchen, 2× Preis eingetragen.", chat)

    def test_merchant_help(self):
        self.run_lua('STUB.bag = { { id = 10000, n = 1 }, { id = 4306, n = 5 }, { id = 2589, n = 3 }, { id = 3371, n = 4 } }'
                     '; MerchantFrame:Show(); STUB.fire("MERCHANT_SHOW")')
        f = self.g.LeeroylinkMerchantHelp
        self.assertTrue(f.shown)
        rows = self.mod.merchantRows
        kinds = [(rows[i].head and "head") or (rows[i].group, rows[i].id) for i in range(1, len(rows) + 1)]
        self.assertEqual(kinds, ["head", ("ah", 10000), "head", ("vendor", 4306)])
        self.assertIn("Im AH 8g 5s mehr, beim Händler 7s 50c.", str(f.summary._text))  # Klinge: 95 % von 9g – 50s
        self.assertIn("1 ohne AH-Preis", str(f.summary._text))            # die Phiole (Leinenstoff: Gewinn zu klein)
        # Klick auf die Händler-Zeile verkauft den Stapel
        self.run_lua('LZ.modules.Auction:SellStack(LZ.modules.Auction.merchantRows[4])')
        self.assertEqual([list(x.values()) for x in self.g.STUB.ah.used.values()], [[0, 2]])
        self.run_lua('MerchantFrame:Hide(); STUB.fire("MERCHANT_CLOSED")')
        self.assertEqual(self.mod.SellStack(self.mod, rows[4]), 0)                # ohne Händler: nichts

    def test_window_command_and_page(self):
        self.run_lua('LZ:HandleSlash("ah stoff")')
        win = self.g.LeeroylinkAuction
        self.assertTrue(win.shown)
        res = win.results
        self.assertEqual([res[i].id for i in range(1, len(res) + 1)], [2589, 4306])
        self.assertIn("Preise von Leeroyzan: Auctionator + 1 Freunde", str(win.status._text))
        self.run_lua('LZ.modules.Auction:ShowDetail(2589)')
        self.assertIn("Leinenstoff", str(win.detail.title._text))
        self.assertIn("14 Tage: 30c – 60c", str(win.detail.range._text))
        self.assertTrue(win.detail.bars[14].shown)
        self.run_lua('LZ:HandleSlash("ah schnäppchen")')
        res = win.results
        self.assertEqual([res[i].id for i in range(1, len(res) + 1)], [2589])
        self.run_lua('LZ:HandleSlash("ah")')
        self.assertFalse(win.shown)
        report = self.mod.Report(self.mod)
        self.assertIn("Realm: Testrealm Alliance", report)
        self.assertIn("Schnäppchen (mind. 20 % unter Ø14)", report)
        self.assertIn("Leinenstoff", report)
        self.run_lua('LZ.UI:Show("Auction")')
        self.assertIn("Leinenstoff", str(self.lz.UI.page.text._text))

    def test_without_prices_from_leeroyzan(self):
        """Ohne Leeroylink_Prices: eigene Scans und Händlerpreis, nichts bricht."""
        lua = lua51.LuaRuntime(unpack_returned_tuples=True)
        g = lua.globals()
        g.ADDON_DIR, g.TESTS_DIR = str(ROOT / "Leeroylink"), str(HERE)
        lua.execute('dofile(TESTS_DIR .. "/wow_stub.lua")')
        lua.execute(AH_STUB)
        lua.execute('STUB.loadAddon(ADDON_DIR); LZ = _G.Leeroylink; STUB.fire("ADDON_LOADED", "Leeroylink")'
                    '; STUB.fire("PLAYER_LOGIN"); STUB.advance(8); LZ.modules.Prices:Record(2589, 25)')
        ah = g.LZ.AH
        info = ah.Info(ah, 2589)
        self.assertEqual((info.price, info.own, info.vendor), (25, True, 13))
        self.assertIsNone(ah.Data())
        self.assertIn("Noch keine Preise von Leeroyzan", g.LZ.modules.Auction.Report(g.LZ.modules.Auction))
        lua.execute('LZ:HandleSlash("ah")')
        self.assertIn("Noch keine Preise", str(g.LeeroylinkAuction.status._text))
        self.assertEqual(str(g.LZ.gdb.selfcheck.ah.reason), "MISSING")
        from leeroy.linkdata import selfcheck_rows
        row = {r["key"]: r for r in selfcheck_rows({"selfcheck": {"ah": {"notLoaded": 1, "reason": "MISSING"}}})}["ah"]
        self.assertEqual(row["status"], "info")
        row = {r["key"]: r for r in selfcheck_rows({"selfcheck": {"ah": {"notLoaded": 1, "reason": "DISABLED"}}})}["ah"]
        self.assertEqual(row["status"], "warn")
        self.assertIn("DISABLED", row["lines"][0])


if __name__ == "__main__":
    unittest.main()
