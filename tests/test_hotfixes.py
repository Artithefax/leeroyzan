"""Hotfixes von Blizzard: Zerlegen der Seite, Neues erkennen, Suchen, Teilen – und die Seite im Fenster.

    python3 -m unittest tests.test_hotfixes          (Fenstertest unter Linux mit xvfb-run)
"""
import json
import logging
import os
import sys
import tempfile
import time
import traceback
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="lz-hotfix-"))
os.environ.setdefault("APPDATA", str(TMP / "appdata"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import hotfix_fixture as F  # noqa: E402
from leeroy import hotfixes as H  # noqa: E402
from leeroy.discordshare import share_hotfix_messages  # noqa: E402


class FakeResponse:
    def __init__(self, body: str, url: str):
        self.body, self.url = body.encode("utf-8"), url

        class Headers:
            @staticmethod
            def get_content_charset():
                return "utf-8"
        self.headers = Headers()

    def read(self, n=-1):
        return self.body if n < 0 else self.body[:n]

    def geturl(self):
        return self.url

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeBlizzard:
    """Antwortet wie worldofwarcraft.blizzard.com – mit Weiterleitung auf news.blizzard.com."""

    def __init__(self, page: str):
        self.page = page
        self.requests = []

    def __call__(self, req, timeout=None):
        self.requests.append(req)
        return FakeResponse(self.page, req.full_url.replace("worldofwarcraft.blizzard.com", "news.blizzard.com")
                            .replace("/news/", "/article/"))


class ParseTests(unittest.TestCase):
    def test_hotfix_article(self):
        rec = H.parse_article(F.PAGE_DE)
        self.assertEqual(rec["title"], "World of Warcraft: Forever Hotfixes: 13. November 2026", "not the logo H1")
        self.assertEqual(rec["published"], "2026-11-25T23:16:00Z")
        self.assertEqual([d["iso"] for d in rec["days"]], ["2026-11-13", "2026-11-11"])
        self.assertEqual([b["text"] for b in rec["intro"] if b["t"] == "p"][0][:24], "Hier findet ihr eine Lis")
        day = rec["days"][0]
        kinds = [(b["t"], b.get("d"), b.get("b"), b["text"]) for b in day["items"]]
        self.assertEqual(kinds[0], ("cat", None, None, "Klassen"))
        self.assertIn(("li", 0, True, "Druide"), kinds)
        self.assertIn(("li", 1, True, "Wiederherstellung"), kinds)
        self.assertIn(("li", 2, False, "Die Heilung von Nachwachsen wurde um 5 % erhöht."), kinds)
        self.assertIn(("note", 1, None, "Kommentar der Entwickler: Alle anderen Siegel wurden schon so behandelt."), kinds)
        self.assertIn(("cat", None, None, "Dungeons"), kinds)
        self.assertEqual(H.day_entries(day), 7, "class and spec names are no entries, comments neither")
        everything = json.dumps(rec, ensure_ascii=False)
        for junk in ("Facebook", "Warcraft folgen", "Impressum", "News", "dataLayer", "color:red"):
            self.assertNotIn(junk, everything)

    def test_days_in_own_boxes_and_headings(self):
        rec = H.parse_article(F.PAGE_EN_DAYS_IN_DIVS)
        self.assertEqual([d["iso"] for d in rec["days"]], ["2026-11-06", "2026-11-05"])
        items = rec["days"][0]["items"]
        self.assertEqual(items[0], {"t": "h", "lv": 3, "text": "Professions"})
        self.assertEqual(items[-1]["t"], "note")
        self.assertNotIn("Legal", json.dumps(rec))

    def test_text_only_in_script(self):
        rec = H.parse_article(F.PAGE_SCRIPT_ONLY)
        self.assertEqual(len(rec["days"]), 1)
        self.assertEqual(H.day_entries(rec["days"][0]), 2)

    def test_patch_notes_without_days(self):
        page = ("<html><body><article><h1>Patch 1.16 Notes</h1><h2>Classes</h2><ul><li>Mages can now conjure larger "
                "tables for everybody in the raid group.</li></ul><h2>Professions</h2><p>Fishing is now a primary "
                "profession and everybody loves it more than ever before in the long history of the game.</p>"
                "</article></body></html>")
        rec = H.parse_article(page)
        self.assertEqual(rec["days"], [])
        self.assertEqual([b["t"] for b in rec["intro"]], ["h", "li", "h", "p"])

    def test_dates(self):
        for text in ("13. November 2026", "Freitag, 13. November 2026", "November 13, 2026", "November 13th, 2026",
                     "Friday, November 13, 2026", "13 Nov 2026", "13. November 2026:"):
            self.assertEqual(H.parse_date(text), "2026-11-13", text)
        for text in ("Klassen", "Patch 1.15.8", "Stufe 60 in 2026", "45. November 2026"):
            self.assertEqual(H.parse_date(text), "", text)

    def test_article_links(self):
        ok = ("https://worldofwarcraft.blizzard.com/de-de/news/24315281",
              "worldofwarcraft.blizzard.com/en-us/news/24315281/wow-forever-hotfixes",
              "https://news.blizzard.com/en-us/article/24315281/hotfixes?x=1", "24315281")
        for link in ok:
            self.assertEqual(H.article_id(link), "24315281", link)
        for link in ("https://evil.example/news/24315281", "https://blizzard.com.evil.example/news/24315281", "",
                     "news", "https://worldofwarcraft.blizzard.com/de-de/news"):
            self.assertEqual(H.article_id(link), "", link)
        self.assertEqual(H.article_url("1234567", "de"), "https://worldofwarcraft.blizzard.com/de-de/news/1234567")
        self.assertEqual(H.article_url("1234567", "en"), "https://worldofwarcraft.blizzard.com/en-us/news/1234567")


class NewsTests(unittest.TestCase):
    def test_changes(self):
        old, new = H.parse_article(F.PAGE_DE), H.parse_article(F.PAGE_DE_NEXT)
        self.assertEqual(H.changes(new, None), {}, "first look: nothing is new")
        known = H.snapshot(old)
        self.assertEqual(H.changes(old, known), {})
        self.assertEqual(H.changes(new, known), {"2026-11-14": "new", "2026-11-13": "more"})
        edited = json.loads(json.dumps(old))
        edited["days"][1]["items"][1]["text"] += " (korrigiert)"
        self.assertEqual(H.changes(edited, known), {"2026-11-11": "changed"})

    def test_search(self):
        day = H.parse_article(F.PAGE_DE)["days"][0]
        texts = lambda q: [b["text"] for b in H.filter_items(day["items"], q, day["date"])]
        druid = texts("druide")
        self.assertEqual(druid[:3], ["Klassen", "Druide", "Wiederherstellung"])
        self.assertEqual(len(druid), 5)
        self.assertEqual(texts("DRUIDE nachwachsen"), ["Klassen", "Druide", "Wiederherstellung",
                                                   "Die Heilung von Nachwachsen wurde um 5 % erhöht."])
        self.assertEqual(texts("siegel"), ["Klassen", "Paladin",
                                           "Kommentar der Entwickler: Alle anderen Siegel wurden schon so behandelt."])
        self.assertEqual(texts("todesminen"), ["Dungeons", "Die Todesminen",
                                               "Kapitän Grünhaut lässt jetzt zuverlässig Beute fallen."])
        self.assertEqual(texts("dungeons")[0], "Dungeons")
        self.assertEqual(texts("gibtsnicht"), [])
        self.assertEqual(len(texts("13. November")), len(day["items"]), "the date counts as context")
        self.assertEqual(H.matches(H.filter_items(day["items"], "druide")), 2)

    def test_text_and_discord(self):
        day = H.parse_article(F.PAGE_DE)["days"][0]
        plain = H.day_text(day)
        self.assertIn("KLASSEN\n• Fehler behoben", plain)
        self.assertIn("\n  ◦ Wiederherstellung\n    ▪ Die Heilung", plain)
        md = H.day_text(day, markdown=True)
        self.assertIn("• **Druide**", md)
        self.assertIn("*Kommentar der Entwickler:", md)
        url = "https://news.blizzard.com/de-de/article/24315281"
        msgs = share_hotfix_messages("Forever: 13. November 2026", url, md, "Hotfixes", "Schaut mal", "Rosa")
        self.assertEqual(len(msgs), 1)
        e = msgs[0]["embeds"][0]
        self.assertEqual((e["title"], e["url"]), ("Forever: 13. November 2026", url))
        self.assertIn("**Druide**", e["description"])
        self.assertEqual(msgs[0]["content"], "Schaut mal")
        self.assertEqual(msgs[0]["allowed_mentions"], {"parse": []})
        long = "\n".join(f"• Eintrag {i}: " + "x" * 90 for i in range(200))
        msgs = share_hotfix_messages("Lang", url, long)
        self.assertEqual(len(msgs), 3, "at most three messages")
        for m in msgs:
            self.assertLessEqual(len(m["embeds"][0]["description"]), 4096)
            self.assertEqual(m["embeds"][0]["url"], url)
        self.assertTrue(msgs[-1]["embeds"][0]["description"].endswith("alles Weitere im Artikel."))
        self.assertNotIn("content", msgs[1], "the comment only above the first one")


class LoadTests(unittest.TestCase):
    def test_fetch_and_cache(self):
        fake = FakeBlizzard(F.PAGE_DE)
        rec = H.fetch_article("24315281", "de", opener=fake)
        req = fake.requests[0]
        self.assertEqual(req.full_url, "https://worldofwarcraft.blizzard.com/de-de/news/24315281")
        self.assertIn("de-DE", req.get_header("Accept-language"))
        self.assertIn("Mozilla/5.0", req.get_header("User-agent"))
        self.assertEqual(rec["final_url"], "https://news.blizzard.com/de-de/article/24315281")
        self.assertEqual((rec["id"], rec["lang"]), ("24315281", "de"))
        self.assertLess(abs(rec["fetched"] - time.time()), 5)
        rec["id"] = "90000001"                    # eine Nummer, die kein anderer Test (oder Fenster) lädt
        H.save_cached(rec)
        back = H.load_cached("90000001", "de")
        self.assertEqual(back["days"], rec["days"])
        self.assertIsNone(H.load_cached("90000001", "en"))
        H.cache_path("1", "de").write_text("{kaputt", encoding="utf-8")
        self.assertIsNone(H.load_cached("1", "de"))
        with self.assertRaises(ValueError):
            H.fetch_article("1", "de", opener=FakeBlizzard("<html><body><nav>Nur Navigation</nav></body></html>"))

    def test_article_lists(self):
        raw = json.dumps([{"id": "https://worldofwarcraft.blizzard.com/de-de/news/24400000", "name": "Patch 1.16"},
                          {"id": "kaputt"}, "auch kaputt"]).encode()
        remote = H.remote_articles(fetch=lambda url: raw)
        self.assertEqual(remote, [{"id": "24400000", "name": "Patch 1.16"}])
        self.assertEqual(H.remote_articles(fetch=lambda url: b"<html>404</html>"), [])

        def offline(url):
            raise OSError("offline")
        self.assertEqual(H.remote_articles(fetch=offline), [])
        cfg = {"hotfix_articles": [{"id": "24500000", "name": ""}], "hotfix_hidden": ["24400000"]}
        ids = [a["id"] for a in H.article_list(cfg, remote)]
        self.assertEqual(ids, ["24315281", "24500000"], "built in first, hidden ones left out, own ones last")
        self.assertTrue(H.article_list(cfg, remote)[1]["own"])
        cfg["hotfix_hidden"] = []
        self.assertEqual([a["name"] for a in H.article_list(cfg, remote)][:2], ["WoW: Forever – Hotfixes", "Patch 1.16"])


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
        import leeroy.ui.hotfixes as P
        lz.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        lz.CONFIG_FILE.write_text(json.dumps({"language": "de", "check_on_start": False, "self_update_mode": "off",
                                              "test_autosync": False, "last_page": "addons"}), encoding="utf-8")
        for p in (lz.config_dir() / "hotfixes").glob("*.json"):
            p.unlink()
        pages = {("24315281", "de"): F.PAGE_DE, ("24315281", "en"): F.PAGE_EN_AHEAD}
        calls = []

        def fake_fetch(aid, lang):
            calls.append((aid, lang))
            if (aid, lang) not in pages:
                raise OSError("offline")
            return H.fetch_article(aid, lang, opener=FakeBlizzard(pages[(aid, lang)]))
        old = (P.fetch_article, P.remote_articles)
        P.fetch_article = fake_fetch
        P.remote_articles = lambda: [{"id": "24400000", "name": "Patch 1.16"}]
        errors = []

        class Collect(logging.Handler):          # Fehler, die Leeroyzan abfängt und nur ins Log schreibt
            def emit(self, record):
                if record.levelno >= logging.ERROR and record.exc_info:
                    errors.append(self.format(record))
        handler = Collect()
        lz.setup_logging()
        lz.log.addHandler(handler)
        app = lz.App()
        app.report_callback_exception = lambda e, v, tb: errors.append("".join(traceback.format_exception(e, v, tb)))

        def pump(sec=0.5, until=None):
            end = time.time() + sec
            while time.time() < end:
                app.update()
                if until and until():
                    return
                time.sleep(0.02)

        def text():
            return app.hf_text.get("1.0", "end")
        try:
            self.assertIn("hotfixes", app.pages)
            self.assertEqual(app.nav_buttons["hotfixes"].cget("text"), "Hotfixes")
            app.show_page("hotfixes")
            pump(3, until=lambda: app._hf_rec() is not None and len(app.tk.splitlist(app.hf_art_cb.cget("values"))) == 2)
            self.assertEqual(calls[0], ("24315281", "de"))
            self.assertEqual(app.hf_tv.get_children(), ("all", "d0", "d1"))
            self.assertEqual(app.hf_tv.item("d0", "values")[0], "13. November 2026")
            self.assertEqual(str(app.hf_tv.item("all", "values")[1]), "9")
            self.assertIn("Patch 1.16", app.tk.splitlist(app.hf_art_cb.cget("values")), "articles from the repository")
            self.assertIn("Kapitän Grünhaut", text())
            self.assertIn("Hier findet ihr", text())
            self.assertIn("Neuester Stand: 13. November 2026", app.hf_info_var.get())
            pump(2, until=lambda: ("24315281", "en") in app._hf_recs)
            pump(0.2)
            self.assertIn("Die englische Fassung ist weiter: November 25, 2026", app.hf_info_var.get(),
                          "the English page is compared quietly")
            # Artikel auf Englisch lesen, ohne die Oberfläche umzustellen – und zurück
            app.hf_lang_cb.current(1)
            app._hf_lang_changed()
            pump(0.3)
            self.assertEqual(app.cfg["hotfix_lang"], "en")
            self.assertIn("November 25, 2026", app.hf_tv.item("d0", "values")[0])
            self.assertNotIn("weiter", app.hf_info_var.get())
            app.hf_lang_cb.current(0)
            app._hf_lang_changed()
            pump(0.3)
            self.assertNotIn("hotfix_lang", app.cfg, "back to following the interface")
            self.assertEqual(app.hf_tv.item("d0", "values")[0], "13. November 2026")
            self.assertTrue((lz.config_dir() / "hotfixes" / "24315281-de.json").exists(), "kept for offline use")
            # ein Tag, dann suchen
            app.hf_tv.selection_set("d1")
            pump(0.2)
            self.assertIn("Auktionshaus", text())
            self.assertNotIn("Druide", text())
            app.hf_tv.selection_set("all")
            app.hf_q_var.set("druide")
            pump(0.6)
            self.assertIn("Wiederherstellung", text())
            self.assertNotIn("Todesminen", text())
            self.assertTrue(app.hf_text.tag_ranges("hfhit"), "hits are highlighted")
            self.assertEqual(str(app.hf_tv.item("d1", "values")[1]), "0")
            app.hotfix_copy()
            self.assertIn("Druide", app.clipboard_get())
            self.assertNotIn("Todesminen", app.clipboard_get())
            app.hf_q_var.set("")
            pump(0.5)
            # Blizzard trägt Neues ein, während eine andere Seite offen ist: Hinweis, Markierung, Seitenleiste
            app.show_page("addons")
            pages[("24315281", "de")] = F.PAGE_DE_NEXT
            app.check_hotfixes()
            pump(3, until=lambda: not app._hf_checking)
            self.assertIn("✦", app.nav_buttons["hotfixes"].cget("text"))
            banner = app.banners.get("hotfix-24315281")
            self.assertIsNotNone(banner, "notified")
            app.check_hotfixes()
            pump(3, until=lambda: not app._hf_checking)
            self.assertIsNotNone(app.banners.get("hotfix-24315281"))
            app.hotfix_show_article("24315281")
            pump(0.5)
            self.assertEqual(app.current_page, "hotfixes")
            self.assertIn("NEU", app.hf_tv.item("d0", "values")[0])
            self.assertEqual(app.hf_tv.item("d0", "values")[0].split()[0:3], ["14.", "November", "2026"])
            self.assertIn("ERGÄNZT", app.hf_tv.item("d1", "values")[0])
            self.assertIn("NEU", text())
            self.assertEqual(app.nav_buttons["hotfixes"].cget("text"), "Hotfixes", "seen")
            self.assertIsNone(app.banners.get("hotfix-24315281"), "the notice goes away once seen")
            self.assertEqual(H.changes(app._hf_rec(), app._hf_known(("24315281", "de"))), {})
            # nächster Besuch: nichts mehr neu
            app.show_page("addons")
            app.show_page("hotfixes")
            pump(0.3)
            self.assertNotIn("NEU", app.hf_tv.item("d0", "values")[0])
            # eigener Artikel: falscher Link, dann ein echter (offline – Hinweis statt Absturz)
            app.ask_text = lambda *a, **k: "https://example.com/news/1"
            app.hotfix_add()
            self.assertIsNotNone(app.banners.get("hotfix-add"))
            app.ask_text = lambda *a, **k: "https://worldofwarcraft.blizzard.com/de-de/news/24500000/patch"
            app.hotfix_add()
            pump(2, until=lambda: ("24500000", "de") in app._hf_errors)
            self.assertEqual(app.cfg["hotfix_articles"], [{"id": "24500000", "name": ""}])
            self.assertIn("ließen sich nicht laden", text())
            self.assertEqual(str(app.hf_discord_btn.cget("state")), "disabled")
            app.ask = lambda *a, **k: True
            app.hotfix_remove()
            self.assertEqual(app.cfg["hotfix_articles"], [])
            self.assertEqual(app._hf_current()["id"], "24315281")
            # Sprache wechseln: die Seite kommt wieder, der Artikel erscheint englisch
            app.change_language("en")
            pump(2, until=lambda: app._hf_rec() is not None)
            self.assertIn(("24315281", "en"), calls)
            self.assertIn("November 25, 2026", app.hf_tv.item("d0", "values")[0])
            self.assertEqual(app.hf_lang_cb.get(), "English")
            self.assertEqual(app.hf_tv.item("all", "values")[0], "All days")
            pump(0.3)
        finally:
            P.fetch_article, P.remote_articles = old
            for job in app.tk.splitlist(app.tk.call("after", "info")):
                app.after_cancel(job)
            app.destroy()
            lz.log.removeHandler(handler)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
