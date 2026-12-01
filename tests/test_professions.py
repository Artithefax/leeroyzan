"""Berufe-Wiki: Wowhead-Fertigkeitsseite zerlegen, Rezept ↔ Rezeptgegenstand, Suche/Filter, Farben, bekannte
Rezepte, Quellen beim Anklicken, Sperre von Wowhead – und die Seite im Fenster.

    python3 -m unittest tests.test_professions          (Fenstertest unter Linux mit xvfb-run)
"""
import io
import json
import logging
import os
import sys
import tempfile
import time
import traceback
import unittest
import urllib.error
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="lz-prof-"))
os.environ.setdefault("APPDATA", str(TMP / "appdata"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import profession_fixture as F  # noqa: E402
from leeroy import professions as P  # noqa: E402
from leeroy.wowhead import WowheadChallenge  # noqa: E402

PAGES = {"skill=197": F.SKILL_197, "spell=18402": F.SPELL_18402, "spell=2389": F.SPELL_2389, "item=2598": F.ITEM_2598}


def fake_fetch(url: str) -> str:
    key = url.rsplit("/", 1)[1]
    if key not in PAGES:
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b""))
    return PAGES[key]


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.rec = P.parse_skill_page(F.SKILL_197, "de")
        self.by = {r["name"]: r for r in self.rec["recipes"]}

    def test_recipes(self):
        self.assertEqual(self.rec["title"], "Schneiderei")
        self.assertEqual(len(self.rec["recipes"]), 7)
        robe = self.by["Rote Leinenrobe"]
        self.assertEqual((robe["id"], robe["learnedat"], robe["colors"], robe["creates"]), (2389, 25, [25, 50, 67, 85], [2572, 1, 1]))
        self.assertEqual(robe["reagents"], [[2996, 3], [2320, 2], [2604, 2]])
        self.assertEqual(robe["source"], [2, 16, 21])
        self.assertEqual(self.by["Runenstoffgürtel"]["cost"], 10000)
        banner = self.by["Fraktionsbanner"]
        self.assertEqual((banner["colors"], banner["creates"], banner["learnedat"]), (None, None, None))

    def test_names_prefer_the_page_language(self):
        self.assertEqual(P.item_name(self.rec, 2598), "Muster: Rote Leinenrobe", "German beats the English comment name")
        self.assertEqual(P.item_name(self.rec, 14342), "Mondstoff")
        self.assertEqual(P.item_name(self.rec, 999999), "#999999")
        self.assertEqual(self.rec["items"]["2996"]["icon"], "inv_fabric_linen_02")
        self.assertEqual(self.rec["zones"], {"12": "Wald von Elwynn"})
        self.assertEqual([t["name"] for t in self.rec["trainers"]], ["Eldrin", "Daryl Stack"])

    def test_recipe_items(self):
        self.assertEqual(self.by["Rote Leinenrobe"]["item"], 2598, "by name")
        self.assertEqual(self.by["Dämonenherzgamaschen"]["item"], 274008)
        self.assertEqual(self.by["Mondstoffrobe"]["item"], 14526, "by the created item when the names differ")
        self.assertIsNone(self.by["Runenstoffgürtel"]["item"])
        vendor = self.rec["recipe_items"]["274008"]
        self.assertEqual(vendor["sm"], [{"n": "Aisarra Nightmeadow", "t": 1, "id": 264797, "z": 616}])
        self.assertEqual(vendor["skill"], 300)

    def test_no_recipe_list(self):
        with self.assertRaises(ValueError):
            P.parse_skill_page("<html><body><script>new Listview({id: 'trainers', data: []});</script></body></html>", "de")

    def test_filter_search_and_colors(self):
        names = lambda **kw: [r["name"] for r in P.filter_recipes(self.rec, **kw)]
        self.assertEqual(names()[:3], ["Rote Leinenrobe", "Schattenzwirnmaske", "Runenstoffgürtel"], "by skill")
        self.assertEqual(names()[-1], "Fraktionsbanner", "no level last")
        self.assertEqual(names(query="mondstoff"), ["Mondstoffrobe", "Dämonenherzgamaschen", "Flimmerkernwickeltücher"])
        self.assertEqual(names(query="aisarra"), ["Dämonenherzgamaschen"], "vendor names count")
        self.assertEqual(names(query="runenfaden gürtel"), ["Runenstoffgürtel"], "every word")
        self.assertEqual(names(flt="vendor"), ["Mondstoffrobe", "Dämonenherzgamaschen"])
        self.assertEqual(names(flt="drop"), ["Rote Leinenrobe", "Mondstoffrobe"])
        self.assertEqual(names(flt="trainer"), ["Runenstoffgürtel", "Fraktionsbanner"])
        self.assertEqual(names(flt="none"), ["Flimmerkernwickeltücher"])
        self.assertEqual(names(skill=215, only_makeable=True), ["Rote Leinenrobe", "Schattenzwirnmaske", "Runenstoffgürtel",
                                                                "Fraktionsbanner"])
        robe, belt, mask = self.by["Rote Leinenrobe"], self.by["Runenstoffgürtel"], self.by["Schattenzwirnmaske"]
        self.assertEqual([P.difficulty(robe, s) for s in (10, 25, 50, 70, 85, 300)], ["", "orange", "yellow", "green", "grey", "grey"])
        self.assertEqual((P.difficulty(belt, 215), P.difficulty(mask, 215)), ("orange", "yellow"))
        self.assertEqual(P.difficulty(robe, None), "")

    def test_known_from_leeroylink(self):
        chars = {"Rosa-Forever": {"name": "Rosa", "recipes": {"Schneiderei": {"list": {"Rote Leinenrobe": {}, "Runenstoffgürtel": {}}},
                                                              "Kochkunst": {"list": {"Gewürzbrot": {}}}}},
                 "Tom-Forever": {"name": "Tom", "recipes": {"Tailoring": {"list": {"Rote Leinenrobe": {}}}}}}
        known = P.known_recipes(chars, 197)
        self.assertEqual(P.is_known(self.by["Rote Leinenrobe"], known), ["Rosa", "Tom"])
        self.assertEqual(P.is_known(self.by["Mondstoffrobe"], known), [])
        self.assertEqual(P.known_recipes(chars, 185), {"gewürzbrot": ["Rosa"]})
        self.assertEqual((P.skill_for_name("Alchimie"), P.skill_for_name("Alchemie"), P.skill_for_name("Mining")), (171, 171, 186))

    def test_professions_per_edition(self):
        ids = lambda ed: [p[0] for p in P.professions_for(ed)]
        self.assertNotIn(755, ids("forever"))
        self.assertIn(755, ids("tbc"))
        self.assertNotIn(773, ids("tbc"))
        self.assertIn(773, ids("wotlk"))
        self.assertEqual(P.skill_url("forever", "de", 197), "https://www.wowhead.com/forever/de/skill=197")
        self.assertEqual(P.entity_url("classic", "en", "spell", 2389), "https://www.wowhead.com/classic/spell=2389")


class CostTests(unittest.TestCase):
    def setUp(self):
        self.rec = P.parse_skill_page(F.SKILL_197, "de")
        self.by = {r["name"]: r for r in self.rec["recipes"]}
        self.prices = P.price_map(F.AUCTIONATOR, "Forever")

    def test_vendor_prices_from_wowhead(self):
        self.assertEqual(self.rec["items"]["2320"], {"n": "Grober Faden", "q": 1, "icon": "inv_fabric_linen_03", "buy": 10, "sell": 2})
        self.assertNotIn("buy", self.rec["items"]["14342"], "Mondstoff: kein Händler")
        self.assertEqual(self.rec["items"]["2572"]["sell"], 99)

    def test_prices(self):
        self.assertEqual(P.newest_realm(F.AUCTIONATOR), "Forever")
        self.assertEqual(self.prices[2996], {"ah": 95, "day": F.AUC_DAY, "by": ""})
        self.assertEqual(self.prices[14048]["by"], "Tom", "price from a friend")
        self.assertEqual(P.unit_price(self.rec, 2320, self.prices), (10, "vendor"), "vendor cheaper than AH")
        self.assertEqual(P.unit_price(self.rec, 2996, self.prices), (95, "ah"))
        self.assertEqual(P.unit_price(self.rec, 274030, self.prices), (None, ""))
        self.assertEqual(P.load_prices(None, "_forever_", 14), {"realms": {}, "vendor": {}, "files": 0})

    def test_cost_value_profit(self):
        robe = P.recipe_cost(self.by["Rote Leinenrobe"], self.rec, self.prices)
        self.assertEqual(robe, {"total": 405, "missing": 0,
                                "parts": [(2996, 3, 95, "ah"), (2320, 2, 10, "vendor"), (2604, 2, 50, "vendor")]})
        self.assertEqual(P.recipe_value(self.by["Rote Leinenrobe"], self.rec, self.prices),
                         {"ah": 1500, "vendor": 99, "profit": 1425 - 405})
        legs = self.by["Dämonenherzgamaschen"]
        cost = P.recipe_cost(legs, self.rec, self.prices)
        self.assertEqual((cost["total"], cost["missing"]), (3 * 180000 + 22 * 3000 + 8 * 5000, 1))
        self.assertEqual(P.recipe_value(legs, self.rec, self.prices)["profit"], None, "no profit with a missing price")
        self.assertEqual(P.recipe_cost(self.by["Rote Leinenrobe"], self.rec, None)["total"], 2 * 10 + 2 * 50,
                         "without Auctionator only vendor prices")
        self.assertEqual(P.recipe_value(self.by["Fraktionsbanner"], self.rec, self.prices),
                         {"ah": None, "vendor": None, "profit": None})


class LoadTests(unittest.TestCase):
    def test_fetch_cache_and_detail(self):
        rec = P.fetch_profession("forever", "de", 197, fetch=fake_fetch)
        self.assertEqual((rec["skill"], rec["edition"], rec["lang"]), (197, "forever", "de"))
        self.assertTrue(P.is_fresh(rec))
        rec["skill"] = 9197                           # eine Nummer, die kein Fenstertest lädt
        P.save_cached(rec)
        self.assertEqual(P.load_cached("forever", "de", 9197)["recipes"], rec["recipes"])
        self.assertIsNone(P.load_cached("forever", "en", 9197))
        rec["fetched"] = time.time() - P.MAX_AGE - 5
        self.assertFalse(P.is_fresh(rec))
        by = {r["name"]: r for r in rec["recipes"]}
        det = P.fetch_detail("forever", "de", by["Rote Leinenrobe"], fetch=fake_fetch)
        self.assertEqual(det["item"], 2598)
        self.assertEqual([x["id"] for x in det["lists"]], ["taught-by-item", "dropped-by", "fished-in"])
        det = P.fetch_detail("forever", "de", by["Runenstoffgürtel"], fetch=fake_fetch)
        self.assertEqual([(x["id"], x["rows"][0]["name"]) for x in det["lists"]], [("taught-by-npc", "Daryl Stack")])
        self.assertIsNone(det["item"])
        P.save_detail("forever", "de", 18402, det)
        self.assertEqual(P.load_detail("forever", "de", 18402)["lists"], det["lists"])

    def test_wowhead_blocks(self):
        def human(url):
            raise urllib.error.HTTPError(url, 405, "Not Allowed", {}, io.BytesIO(b""))
        with self.assertRaises(P.WowheadBlocked):
            P.fetch_profession("forever", "de", 197, fetch=human)
        with self.assertRaises(P.WowheadBlocked):
            P.fetch_profession("forever", "de", 197, fetch=lambda u: "<!DOCTYPE html><html><head><title>Human Verification</title>")
        with self.assertRaises(urllib.error.HTTPError):
            P.fetch_profession("forever", "de", 4242, fetch=fake_fetch)


try:
    import tkinter
    tkinter.Tk().destroy()
    HAS_DISPLAY = True
except Exception:  # noqa: BLE001
    HAS_DISPLAY = False


@unittest.skipUnless(HAS_DISPLAY, "needs tkinter and a display")
class PageTests(unittest.TestCase):
    def test_page(self):
        import leeroy.api as lz
        import leeroy.ui.professions as UI
        lz.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        lz.CONFIG_FILE.write_text(json.dumps({"language": "de", "check_on_start": False, "self_update_mode": "off",
                                              "test_autosync": False, "hotfix_autoload": False, "last_page": "addons",
                                              "prof_skill": 197}), encoding="utf-8")
        for p in (lz.config_dir() / "professions").rglob("*.json"):
            p.unlink()
        calls, blocked, challenge = [], [], []
        downloads = Path(tempfile.mkdtemp(prefix="dl-"))
        old_dl = UI.downloads_dir
        UI.downloads_dir = lambda: downloads

        def fetch_prof(ed, lang, skill):
            calls.append(("skill", ed, lang, skill))
            if challenge:
                raise WowheadChallenge("https://www.wowhead.com")
            if blocked:
                raise P.WowheadBlocked("Wowhead 405")
            return P.fetch_profession(ed, lang, skill, fetch=fake_fetch)

        def fetch_det(ed, lang, recipe):
            calls.append(("detail", recipe["id"]))
            return P.fetch_detail(ed, lang, recipe, fetch=fake_fetch)
        old = (UI.fetch_profession, UI.fetch_detail, UI.load_prices)
        UI.fetch_profession, UI.fetch_detail = fetch_prof, fetch_det
        UI.load_prices = lambda root, flavor, days: F.AUCTIONATOR
        errors = []

        class Collect(logging.Handler):
            def emit(self, record):
                if record.levelno >= logging.ERROR and record.exc_info:
                    errors.append(self.format(record))
        handler = Collect()
        lz.setup_logging()
        lz.log.addHandler(handler)
        app = lz.App()
        app.report_callback_exception = lambda e, v, tb: errors.append("".join(traceback.format_exception(e, v, tb)))
        opened = []
        app.open_link = opened.append
        app.link_state.setdefault("chars", {})["Rosa-Forever"] = {
            "name": "Rosa", "recipes": {"Schneiderei": {"rank": 215, "max": 225, "list": {"Rote Leinenrobe": {}}}}, "skills": [],
            "bags": {"2320": 4}, "bank": {}}

        def pump(sec=0.5, until=None):
            end = time.time() + sec
            while time.time() < end:
                app.update()
                if until and until():
                    return
                time.sleep(0.02)

        def text():
            return app.pf_text.get("1.0", "end")
        try:
            self.assertIn("professions", app.pages)
            app.show_page("professions")
            pump(3, until=lambda: app._pf_rec() is not None and app.pf_tv.get_children() and app._pf_price_data is not None)
            pump(0.2)
            self.assertEqual(calls[0], ("skill", "forever", "de", 197))
            self.assertEqual(app.pf_prof_cb.get(), "Schneiderei")
            rows = app.pf_tv.get_children()
            self.assertEqual(len(rows), 7)
            self.assertEqual(app.pf_tv.item("2389", "values")[0], "Rote Leinenrobe")
            self.assertEqual(app.pf_tv.item("2389", "values")[2], "4s 5k", "material cost: AH and vendor")
            self.assertEqual(app.pf_tv.item("2389", "values")[3], "Drop, Geangelt, Taschendiebstahl")
            self.assertEqual(app.pf_char_cb.get(), "Rosa (215/225)", "the character with this profession")
            self.assertEqual(app.pf_skill_var.get(), "215")
            self.assertEqual(app.pf_tv.item("2389", "values")[4], "✓", "Rosa knows it")
            self.assertEqual(app.pf_tv.item("18402", "values")[4], "lernbar", "learned at 210, Rosa has 215")
            self.assertEqual(app.pf_tv.item("22759", "values")[4], "ab 300")
            # Kategorien: Rüstung → Brust → Stoff
            tv = app.pf_cat_tv
            self.assertEqual(tv.item("*", "text"), "Alle Rezepte (7)")
            self.assertEqual(tv.item("armor", "text"), "Rüstung (6)")
            self.assertEqual(tv.item("armor|chest", "text"), "Brust (2)")
            self.assertEqual(tv.item("armor|chest|cloth", "text"), "Stoff (2)")
            self.assertEqual(tv.item("other", "text"), "Sonstiges (1)")
            tv.selection_set("armor|chest")
            pump(0.2)
            self.assertEqual(set(app.pf_tv.get_children()), {"2389", "18560"})
            self.assertEqual(tv.item("armor|chest", "text"), "Brust (2)", "the tree stays as it was")
            tv.selection_set("*")
            pump(0.2)
            self.assertEqual(len(app.pf_tv.get_children()), 7)
            self.assertEqual(app.pf_tv.item("1292977", "values")[2], "64g 60s +?", "a price is missing")
            self.assertEqual(app.pf_tv.item("12086", "values")[2], "?")
            self.assertIn("7 Rezepte", app.pf_info_var.get())
            self.assertIn("Kosten mit AH-Preisen (Forever, Stand 30.11.2026)", app.pf_info_var.get())
            self.assertEqual(app.pf_realm_cb.winfo_manager(), "pack", "two realms: the realm choice shows")
            self.assertEqual(app.pf_realm_cb.get(), "Forever")
            # nach Kosten sortieren: vollständige zuerst, dann unvollständige, ohne Preis am Ende
            app._pf_sort_by("cost")
            self.assertEqual(app.pf_tv.get_children()[:2], ("1229504", "2389"))
            self.assertEqual(app.pf_tv.get_children()[-1], "12086")
            app._pf_sort_by("lvl")
            self.assertTrue((lz.config_dir() / "professions" / "forever-de-197.json").exists())
            # Rezept wählen: Übersicht sofort, Quellen nach kurzem Warten
            app.pf_tv.selection_set("2389")
            pump(0.2)
            t = text()
            for part in ("Rote Leinenrobe", "Stellt her:", "Lernbar ab 25", " 25 ", " 85 ", "3 × Leinenstoffballen",
                         "Muster: Rote Leinenrobe", "Bekannt bei: Rosa", "2s 85k  (AH · 95k je Stück)",
                         "2 × Grober Faden   20k  (Händler · 10k je Stück)", "Materialkosten: 4s 5k",
                         "Im AH wert: 15s", "Händler zahlt: 99k", "Gewinn beim Verkauf im AH: +10s 20k", "du hast 4",
                         "Rosa (215): kennt das Rezept ✓"):
                self.assertIn(part, t)
            # anderer Realm: andere Preise, gemerkt
            app.pf_realm_cb.set("Alter Realm")
            app._pf_realm_changed()
            self.assertEqual(app.pf_tv.item("2389", "values")[2], "2s 70k")
            self.assertEqual(app.cfg["prof_realm"], "Alter Realm")
            app.pf_realm_cb.set("Forever")
            app._pf_realm_changed()
            pump(2, until=lambda: ("detail", 2389) in calls and "Waldspinne" in text())
            self.assertIn("Gedroppt von (2)", text())
            self.assertIn("Waldspinne", text())
            self.assertIn("Wald von Elwynn", text())
            # Links öffnen Wowhead
            links = app.pf_links
            self.assertIn("https://www.wowhead.com/forever/de/spell=2389", links)
            self.assertIn("https://www.wowhead.com/forever/de/item=2996", links)
            self.assertIn("https://www.wowhead.com/forever/de/item=2598", links)
            self.assertIn("https://www.wowhead.com/forever/de/npc=30", links)
            idx = app.pf_text.tag_ranges(f"pflink:{links.index('https://www.wowhead.com/forever/de/item=2996')}")[0]
            app.pf_text.see(idx)
            app.pf_text.update_idletasks()
            x, y, w, h = app.pf_text.bbox(idx)
            app._pf_link_click(SimpleNamespace(x=x + 2, y=y + h // 2))
            self.assertEqual(opened[-1], "https://www.wowhead.com/forever/de/item=2996")
            app.profession_open_web()
            self.assertEqual(opened[-1], "https://www.wowhead.com/forever/de/spell=2389")
            app.profession_copy()
            self.assertIn("3 × Leinenstoffballen – 2s 85k", app.clipboard_get())
            self.assertIn("Materialkosten: 4s 5k", app.clipboard_get())
            # Lehrerrezept: genaue Lehrer von der Seite des Rezepts; zweimal anklicken = einmal laden
            app.pf_tv.selection_set("18402")
            pump(2, until=lambda: "Daryl Stack" in text() and "Gelehrt von" in text())
            self.assertIn("Ausbildung 1g", text())
            app.pf_tv.selection_set("2389")
            pump(0.2)
            app.pf_tv.selection_set("18402")
            pump(0.9)
            self.assertEqual(calls.count(("detail", 18402)), 1, "kept, not loaded twice")
            # Suche, Filter, eigene Fertigkeit
            app.pf_q_var.set("mondstoff")
            pump(0.5)
            self.assertEqual(set(app.pf_tv.get_children()), {"18560", "1292977", "22759"})
            self.assertIn("3 von 7 Rezepten", app.pf_info_var.get())
            app.pf_q_var.set("")
            app.pf_src_cb.current(2)                  # Händler
            app._pf_filter_changed()
            self.assertEqual(set(app.pf_tv.get_children()), {"18560", "1292977"})
            app.pf_src_cb.current(0)
            app._pf_filter_changed()
            app.pf_show_cb.current(2)                 # jetzt lernbar
            app._pf_show_changed()
            self.assertEqual(set(app.pf_tv.get_children()), {"12086", "18402", "1229504"})
            self.assertEqual(list(app.pf_tv.item("18402")["tags"]), ["d_orange"])
            app.pf_show_cb.current(1)                 # kann ich herstellen
            app._pf_show_changed()
            self.assertEqual(set(app.pf_tv.get_children()), {"2389"})
            self.assertEqual(list(app.pf_tv.item("2389")["tags"]), ["d_grey"])
            app.pf_show_cb.current(3)                 # kommt noch
            app._pf_show_changed()
            self.assertEqual(set(app.pf_tv.get_children()), {"22759", "1292977", "18560"})
            # was wäre mit Fertigkeit 300?
            app.pf_skill_var.set("300")
            app._pf_skill_changed()
            pump(0.5)
            self.assertEqual(set(app.pf_tv.get_children()), set())
            self.assertEqual(app.cfg["prof_my_skill"], 300)
            app.pf_show_cb.current(0)
            app._pf_show_changed()
            # Material ohne Preis und ohne Händler: woher?
            app.pf_tv.selection_set("1292977")
            pump(0.2)
            self.assertIn("sammeln, farmen oder im AH kaufen", text())
            # kein Charakter: Status aus der eingetippten Fertigkeit, ✓ wenn irgendwer es kennt
            app.pf_char_cb.current(0)
            app._pf_char_changed()
            app.pf_skill_var.set("")
            app._pf_skill_changed()
            pump(0.5)
            self.assertEqual(app.pf_tv.item("2389", "values")[4], "✓")
            self.assertEqual(app.pf_tv.item("18402", "values")[4], "")
            # anderer Beruf, Wowhead sperrt: Hinweis statt Absturz, kein zweiter Abruf während der Pause
            blocked.append(1)
            app.pf_prof_cb.current(app._pf_prof_ids.index(171))
            app._pf_prof_changed()
            pump(2, until=lambda: ("forever", "de", 171) in app._pf_errors)
            self.assertIn("Mensch", text())
            self.assertTrue(app._pf_blocked())
            n = len(calls)
            app.show_page("addons")
            app.show_page("professions")
            pump(0.3)
            self.assertEqual(len(calls), n, "no request while Wowhead wants a pause")
            app.profession_refresh(manual=True)
            pump(3, until=lambda: len(calls) > n and app.banners.get("prof-load") is not None)
            self.assertIsNotNone(app.banners.get("prof-load"))
            # Wowhead lässt Programme nicht durch: Hinweis mit Weg über den Browser, Seite aus dem Download-Ordner
            blocked.clear()
            app._pf_block_until = 0.0
            app.dismiss("prof-load")
            challenge.append(1)
            app.pf_prof_cb.current(app._pf_prof_ids.index(202))
            app._pf_prof_changed()
            pump(2, until=lambda: ("forever", "de", 202) in app._pf_errors and app.pf_import_card.winfo_manager())
            self.assertEqual(app.pf_import_card.winfo_manager(), "pack")
            self.assertIn("Noch keine Rezepte", app.pf_info_var.get())
            self.assertIsNone(app.banners.get("prof-load"), "no warning banner – the box explains it")
            n = len(calls)
            app.show_page("addons")
            app.show_page("professions")
            pump(0.3)
            self.assertEqual(len(calls), n, "not asked again while Wowhead only lets browsers through")
            saved = F.SKILL_197.replace("<title>Schneiderei - Fertigkeit - WoW Forever</title>",
                                        '<title>Ingenieurskunst - Fertigkeit - WoW Forever</title>'
                                        '<link rel="canonical" href="https://www.wowhead.com/forever/de/skill=202/ingenieurskunst">')
            (downloads / "Ingenieurskunst - Fertigkeit - WoW Forever.html").write_text(saved + " " * 20000, encoding="utf-8")
            pump(8, until=lambda: app._pf_rec() is not None and app.pf_tv.get_children())
            self.assertEqual(len(app.pf_tv.get_children()), 7, "read from the saved page")
            self.assertEqual(app.pf_import_card.winfo_manager(), "", "box goes away")
            self.assertTrue((lz.config_dir() / "professions" / "forever-de-202.json").exists())
            challenge.clear()
            app._pf_challenge = 0.0
            # zurück zur Schneiderei: kommt aus dem Speicher; die Pause ist vorbei
            blocked.clear()
            app._pf_block_until = 0.0
            app.pf_prof_cb.current(app._pf_prof_ids.index(197))
            app._pf_prof_changed()
            pump(0.3)
            self.assertEqual(len(app.pf_tv.get_children()), 7)
            # Englisch: Seite kommt wieder, lädt die englische Fassung
            app.change_language("en")
            pump(2, until=lambda: ("skill", "forever", "en", 197) in calls and app._pf_rec() is not None)
            self.assertEqual(app.pf_prof_cb.get(), "Tailoring")
            self.assertEqual(app.pf_src_cb.get(), "All sources")
            self.assertEqual(app.pf_realm_cb.winfo_manager(), "pack")
            self.assertIn("Costs with AH prices (Forever", app.pf_info_var.get())
            pump(0.3)
        finally:
            UI.fetch_profession, UI.fetch_detail, UI.load_prices = old
            UI.downloads_dir = old_dl
            for job in app.tk.splitlist(app.tk.call("after", "info")):
                app.after_cancel(job)
            app.destroy()
            lz.log.removeHandler(handler)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()


class ChallengeTests(unittest.TestCase):
    """Wowhead lässt nur Browser durch: HTTP 202 ohne Inhalt mit x-amzn-waf-action – eine klare Meldung statt
    „keine Rezeptliste“, und eine gespeicherte Seite lässt sich einlesen."""

    def test_challenge_is_recognised(self):
        from unittest import mock
        import leeroy.wowhead as W

        class Resp(io.BytesIO):
            status = 202
            headers = {"x-amzn-waf-action": "challenge"}

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        with mock.patch.object(W.urllib.request, "urlopen", lambda req, timeout=20: Resp(b"")):
            with self.assertRaises(WowheadChallenge) as ctx:
                W.wowhead_text("https://www.wowhead.com/forever/de/skill=202")
        self.assertIn("Schutzprüfung", str(ctx.exception))
        self.assertTrue(W.is_challenge(202, {}, b"  "))
        self.assertFalse(W.is_challenge(200, {}, b"<html>"))

    def test_saved_page(self):
        folder = Path(tempfile.mkdtemp(prefix="saved-"))
        page = F.SKILL_197.replace("</title>", '</title><link rel="canonical" '
                                   'href="https://www.wowhead.com/forever/de/skill=197/schneiderei">')
        (folder / "Schneiderei - Fertigkeit - WoW Forever.html").write_text(page + " " * 20000, encoding="utf-8")
        (folder / "anderes.html").write_text("<html>" + " " * 30000 + "</html>", encoding="utf-8")
        found = P.find_saved_pages(folder)
        self.assertEqual([f.name for f in found], ["Schneiderei - Fertigkeit - WoW Forever.html"])
        rec = P.import_saved_page(found[0])
        self.assertEqual((rec["edition"], rec["lang"], rec["skill"], len(rec["recipes"])), ("forever", "de", 197, 7))
        self.assertEqual(P.find_saved_pages(folder, since=found[0].stat().st_mtime), [], "only newer files")
        self.assertEqual(P.page_identity('<meta property="og:url" content="https://www.wowhead.com/classic/skill=164">'),
                         ("classic", "en", 164))
        with self.assertRaises(ValueError):
            P.import_saved_page(folder / "anderes.html")

    def test_categories_and_characters(self):
        rec = P.parse_skill_page(F.SKILL_197, "de")
        rec["items"]["900"] = {"n": "Großes Schwert", "c": 2, "sc": 8, "sl": 17}
        rec["items"]["901"] = {"n": "Trank", "c": 0, "sc": 1, "sl": 0}
        self.assertEqual(P.category_path({"name": "x", "creates": [900, 1, 1]}, rec), ("weapon", "2h", "sword"))
        self.assertEqual(P.category_path({"name": "x", "creates": [901, 1, 1]}, rec), ("consumable", "potion"))
        self.assertEqual(P.category_path({"name": "Armschiene verzaubern - Ausdauer"}, rec), ("enchant", "t:Armschiene"))
        self.assertEqual(P.category_path({"name": "x", "creates": [999, 1, 1]}, rec), ("unknown",))
        chars = {"Rosa-Forever": {"name": "Rosa", "recipes": {"Schneiderei": {"rank": 215, "max": 225,
                                                                              "list": {"Rote Leinenrobe": {}}}}},
                 "Tom-Forever": {"name": "Tom", "skills": [{"name": "Schneiderei", "rank": 40}]},
                 "Kim-Forever": {"name": "Kim", "skills": [{"name": "Alchimie", "rank": 300}]}}
        cs = P.chars_with(chars, 197)
        self.assertEqual([(c["name"], c["rank"], c["book"]) for c in cs], [("Rosa", 215, True), ("Tom", 40, False)])
        by = {r["name"]: r for r in rec["recipes"]}
        self.assertEqual(P.char_status(by["Rote Leinenrobe"], cs[0]), "known")
        self.assertEqual(P.char_status(by["Runenstoffgürtel"], cs[0]), "learnable")
        self.assertEqual(P.char_status(by["Mondstoffrobe"], cs[0]), "later")
        self.assertTrue(P.matches_show("later", "missing") and not P.matches_show("known", "missing"))
        self.assertEqual(P.reagent_origin(2320, rec)["vendor"], 10)
