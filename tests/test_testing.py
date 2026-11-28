"""Testen: Katalog, Ergebnisse, Tabelle, Abgleich zwischen Testern über ein GitHub-Issue (mit einer Attrappe von
GitHub), Anmeldung per Device Flow und die Seite im Fenster.

    python3 -m unittest tests.test_testing          (Fenster-Teil unter Linux mit xvfb-run)
"""
import csv
import io
import json
import os
import sys
import tempfile
import time
import traceback
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="lz-testing-"))
os.environ.setdefault("APPDATA", str(TMP / "appdata"))
sys.path.insert(0, str(ROOT))

from leeroy import testcatalog as tc, testform as tf, testplan as tp, testsync as ts  # noqa: E402

FORM_URL = "https://docs.google.com/forms/d/e/1FAIpQLSfakeFormId/viewform"
SHEET_URL = "https://docs.google.com/spreadsheets/d/e/2PACXfakeSheet/pubhtml?gid=0&single=true"


class FakeGoogle:
    """Google-Formular mit Antworttabelle im Speicher."""
    TITLES = {1001: "Tester", 1002: "Testpunkt", 1003: "Funktion", 1004: "Ergebnis", 1005: "Beschreibung", 1006: "Daten"}

    def __init__(self, titles=None):
        self.titles = titles or dict(self.TITLES)
        self.rows: list[dict] = []
        self.posts = 0

    def page(self) -> str:
        items = [[100 + i, t, None, 0, [[eid, None, 1 if t in ("Testpunkt", "Daten") else 0]]]
                 for i, (eid, t) in enumerate(self.titles.items())]
        data = [None, ["", items, None, None, None, [0, 0], None, 1, "Leeroyzan-Test"], "/forms", "Leeroyzan-Test"]
        return f"<html><script>var FB_PUBLIC_LOAD_DATA_ = {json.dumps(data)};</script></html>"

    def get(self, url):
        if "/forms/" in url:
            return self.page(), url
        assert "output=csv" in url, url
        out = io.StringIO()
        w = csv.writer(out)
        heads = ["Zeitstempel"] + list(self.titles.values())
        w.writerow(heads)
        for r in self.rows:
            w.writerow([r.get(h, "") for h in heads])
        return out.getvalue(), url

    def post(self, url, data):
        assert url == "https://docs.google.com/forms/d/e/1FAIpQLSfakeFormId/formResponse", url
        row = {"Zeitstempel": "28.11.2026 19:00:00"}
        for k, v in data.items():
            row[self.titles[int(k.split(".")[1])]] = v
        self.rows.append(row)
        self.posts += 1
        return 200


class FakeGitHub:
    """GitHub mit Issues und Kommentaren im Speicher; jeder Tester hat ein eigenes Objekt (eigener Token)."""
    issues: dict = {}
    calls: list = []

    def __init__(self, token: str, login: str):
        self.token, self._login = token, login

    @classmethod
    def reset(cls):
        cls.issues, cls.calls = {}, []

    def login(self) -> str:
        return self._login

    def find_issue(self, title: str) -> int:
        return next((n for n, i in self.issues.items() if i["title"] == title), 0)

    def create_issue(self, title: str, body: str) -> int:
        n = len(self.issues) + 100
        self.issues[n] = {"title": title, "body": body, "comments": []}
        self.calls.append(("create_issue", self._login))
        return n

    def comments(self, number: int) -> list:
        return [dict(c) for c in self.issues[number]["comments"]]

    def add_comment(self, number: int, body: str) -> int:
        cid = sum(len(i["comments"]) for i in self.issues.values()) + 1000
        self.issues[number]["comments"].append({"id": cid, "login": self._login, "body": body,
                                                "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ")})
        self.calls.append(("add", self._login))
        return cid

    def edit_comment(self, cid: int, body: str) -> None:
        for i in self.issues.values():
            for c in i["comments"]:
                if c["id"] == cid:
                    assert c["login"] == self._login, "only your own comment"
                    c["body"], c["updated"] = body, time.strftime("%Y-%m-%dT%H:%M:%SZ")
        self.calls.append(("edit", self._login))


class CatalogTests(unittest.TestCase):
    def test_catalog(self):
        ids = [c["id"] for c in tc.CASES]
        self.assertEqual(len(ids), len(set(ids)), "unique IDs")
        self.assertGreaterEqual(len(ids), 80)
        self.assertEqual({c["area"] for c in tc.CASES}, set(tc.AREAS), "every area has test points")
        for c in tc.CASES:
            for lang in ("de", "en"):
                func, test, expect = tc.case_text(c, lang)
                self.assertTrue(func and test and expect, c["id"])
            self.assertTrue(all(n in tc.NEEDS for n in c["needs"]), c["id"])
            self.assertRegex(c["id"], r"^[a-z]+-\d\d$")
        self.assertEqual(tp.default_round("2.8.0"), "2.8")
        self.assertEqual(tp.default_round("10.12.3"), "10.12")


class ResultTests(unittest.TestCase):
    def test_results_comment_and_table(self):
        st = tp.empty_store("2.8")
        tp.set_result(st, "map-01", "ok", "Weg | Orte stimmen\nalles gut", "_forever_", now=1_700_000_000)
        tp.set_result(st, "travel-02", "fail", "Pfeil zeigt falsch", now=1_700_000_100)
        self.assertEqual(tp.clean_results({"x": {"s": "nope", "t": 5}, "map-01": {"s": "ok", "t": 0}}), {}, "invalid ones dropped")
        body = tp.comment_body(st, "Anna", "anna-gh")
        self.assertIn(tp.MARKER, body)
        self.assertIn("Weg \\| Orte stimmen<br>alles gut", body, "the table survives | and line breaks")
        self.assertIn("@anna-gh", body)
        d = tp.parse_comment(body)
        self.assertEqual((d["name"], d["round"]), ("Anna", "2.8"))
        self.assertEqual(d["results"]["travel-02"]["s"], "fail")
        self.assertIsNone(tp.parse_comment("Nice tool!"))
        self.assertIsNone(tp.parse_comment(tp.MARKER + " ```json\n{broken\n```"))
        issue = tp.issue_body("2.8")
        self.assertTrue(all(c["id"] in issue for c in tc.CASES))
        st["others"]["bob"] = {"name": "Bob", "results": {"map-01": {"s": "part", "note": "Orte fehlen", "t": 1_700_000_050}}}
        res = tp.all_results(st, "Anna")
        self.assertEqual([r["who"] for r in res["map-01"]], ["Bob", "Anna"], "newest first")
        self.assertEqual(tp.case_state(res["map-01"]), "part")
        self.assertEqual(tp.case_state([]), "open")
        s = tp.summary(st, "Anna")
        self.assertEqual((s["mine"], s["covered"], s["testers"], s["fails"]), (2, 2, 2, 1))
        rows = list(csv.reader(io.StringIO(tp.csv_table(st, "Anna", "de")), delimiter=";"))
        self.assertEqual(rows[0][:3], ["ID", "Bereich", "Funktion"])
        self.assertIn("Tut die Funktion, was sie soll? (Beschreibung)", rows[0])
        self.assertEqual(len(rows) - 1, len(tc.CASES) + 1, "one row per result, untested points with empty fields")
        map_rows = [r for r in rows if r[0] == "map-01"]
        self.assertEqual({r[6] for r in map_rows}, {"Anna", "Bob"})
        self.assertEqual(next(r for r in map_rows if r[6] == "Bob")[8], "teilweise")

    def test_store_on_disk(self):
        st = tp.load_store("9.9")
        self.assertEqual(st["mine"], {})
        tp.set_result(st, "start-01", "ok", "")
        tp.save_store(st)
        self.assertEqual(tp.load_store("9.9")["mine"]["start-01"]["s"], "ok")
        tp.store_path("9.9").write_text("kaputt", encoding="utf-8")
        self.assertEqual(tp.load_store("9.9")["mine"], {})


class SyncTests(unittest.TestCase):
    def setUp(self):
        FakeGitHub.reset()

    def test_two_testers(self):
        anna, bob = tp.empty_store("2.8"), tp.empty_store("2.8")
        # Bob liest ohne Anmeldung: noch kein Issue
        info = ts.sync(bob, "Bob", FakeGitHub("", ""))
        self.assertEqual((info["issue"], info["readonly"]), (0, True))
        self.assertEqual(FakeGitHub.issues, {}, "nobody signed in: no issue")
        # Anna (angemeldet) legt das Issue an und schreibt ihren Kommentar
        tp.set_result(anna, "map-01", "ok", "passt")
        info = ts.sync(anna, "Anna", FakeGitHub("tokA", "anna"))
        self.assertTrue(info["pushed"])
        n = info["issue"]
        self.assertEqual(FakeGitHub.issues[n]["title"], "Leeroyzan-Test 2.8")
        self.assertIn("map-01", FakeGitHub.issues[n]["body"])
        # nichts geändert: kein neuer Schreibzugriff
        FakeGitHub.calls.clear()
        self.assertFalse(ts.sync(anna, "Anna", FakeGitHub("tokA", "anna"))["pushed"])
        self.assertEqual(FakeGitHub.calls, [])
        # Bob sieht Annas Ergebnis, trägt selbst ein und schreibt
        tp.set_result(bob, "map-01", "fail", "Karte leer")
        info = ts.sync(bob, "Bob", FakeGitHub("tokB", "bob"))
        self.assertEqual(info["testers"], 2)
        self.assertEqual(bob["others"]["anna"]["results"]["map-01"]["note"], "passt")
        # Anna sieht Bob
        ts.sync(anna, "Anna", FakeGitHub("tokA", "anna"))
        res = tp.all_results(anna, "Anna")["map-01"]
        self.assertEqual(sorted(r["who"] for r in res), ["Anna", "Bob"])
        # Anna ändert ihr Ergebnis: derselbe Kommentar wird bearbeitet, kein zweiter
        tp.set_result(anna, "map-01", "part", "Orte fehlen", now=time.time() + 5)
        ts.sync(anna, "Anna", FakeGitHub("tokA", "anna"))
        mine = [c for c in FakeGitHub.issues[n]["comments"] if c["login"] == "anna"]
        self.assertEqual(len(mine), 1)
        self.assertEqual(tp.parse_comment(mine[0]["body"])["results"]["map-01"]["s"], "part")
        # nur lesen (abgemeldet): Bob sieht trotzdem alles
        ro = tp.empty_store("2.8")
        info = ts.sync(ro, "Carl", FakeGitHub("", ""))
        self.assertTrue(info["readonly"])
        self.assertEqual(set(ro["others"]), {"anna", "bob"})

    def test_second_pc_other_rounds_and_names(self):
        st = tp.empty_store("2.8")
        tp.set_result(st, "start-01", "ok", "alt", now=1000)
        gh = FakeGitHub("tok", "anna")
        ts.sync(st, "Anna", gh)
        n = st["issue"]
        # zweiter PC: andere Ergebnisse, gleiches Konto – zusammengeführt, neuer gewinnt
        pc2 = tp.empty_store("2.8")
        tp.set_result(pc2, "start-01", "fail", "neu", now=2000)
        tp.set_result(pc2, "start-02", "ok", "", now=2000)
        ts.sync(pc2, "Anna", gh)
        self.assertEqual(pc2["mine"]["start-01"]["note"], "neu")
        ts.sync(st, "Anna", gh)
        self.assertEqual(set(st["mine"]), {"start-01", "start-02"})
        self.assertEqual(st["mine"]["start-01"]["note"], "neu")
        # Kommentar einer anderen Runde und normale Kommentare zählen nicht
        other = tp.empty_store("2.7")
        tp.set_result(other, "start-01", "ok", "")
        FakeGitHub.issues[n]["comments"].append({"id": 5, "login": "eve", "body": tp.comment_body(other, "Eve", "eve"), "updated": "z"})
        FakeGitHub.issues[n]["comments"].append({"id": 6, "login": "dan", "body": "Super Tool!", "updated": "z"})
        ts.sync(st, "Anna", gh)
        self.assertNotIn("eve", st["others"])
        self.assertNotIn("dan", st["others"])
        # ein anderes Konto auf diesem PC: eigener, neuer Kommentar
        ts.sync(st, "Anna", FakeGitHub("tok2", "anna2"))
        self.assertEqual(len([c for c in FakeGitHub.issues[n]["comments"] if c["login"] == "anna2"]), 1)
        self.assertIn("anna", st["others"], "the old account is just another tester now")

    def test_device_flow_and_config(self):
        answers = []

        def post(url, data):
            answers.append((url, data))
            if url == ts.DEVICE_CODE_URL:
                return {"device_code": "dc", "user_code": "ABCD-1234", "verification_uri": "https://github.com/login/device",
                        "interval": 5, "expires_in": 900}
            return replies.pop(0)
        replies = [{"error": "authorization_pending"}, {"error": "slow_down"}, {"access_token": "gho_x"}]
        d = ts.start_login("Iv1.abc", post=post)
        self.assertEqual(d["user_code"], "ABCD-1234")
        with self.assertRaises(ts.Pending):
            ts.poll_login("Iv1.abc", d["device_code"], post=post)
        with self.assertRaises(ts.Pending) as cm:
            ts.poll_login("Iv1.abc", d["device_code"], post=post)
        self.assertTrue(cm.exception.slow)
        self.assertEqual(ts.poll_login("Iv1.abc", "dc", post=post), "gho_x")
        replies = [{"error": "access_denied"}]
        with self.assertRaises(ts.SyncError):
            ts.poll_login("Iv1.abc", "dc", post=post)
        with self.assertRaises(ts.SyncError):
            ts.start_login("", post=post)
        self.assertEqual(ts.remote_config(lambda url: b'{"client_id": "Iv1.0123456789", "round": "2.8"}'),
                         {"client_id": "Iv1.0123456789", "round": "2.8"})
        self.assertEqual(ts.remote_config(lambda url: b'{"issue": 42, "round": ""}'), {"issue": 42})
        self.assertEqual(ts.remote_config(lambda url: b"<html>"), {})
        self.assertEqual(ts.remote_config(lambda url: b'{"client_id": "bad id!"}'), {})
        self.assertEqual(ts.client_id({"test_client_id": " own "}, {"client_id": "remote"}), "own")
        self.assertEqual(ts.client_id({}, {"client_id": "remote"}), "remote")

    def test_api_errors_and_paging(self):
        pages = {
            "https://api.github.com/repos/o/r/issues/7/comments?per_page=100":
                ([{"id": 1, "user": {"login": "a"}, "body": "x", "updated_at": "1"}],
                 {"Link": '<https://api.github.com/p2>; rel="next"'}),
            "https://api.github.com/p2": ([{"id": 2, "user": {"login": "b"}, "body": "y", "updated_at": "2"}], {}),
        }

        class Resp:
            def __init__(self, data, headers):
                self.data, self.headers = json.dumps(data).encode(), headers

            def read(self):
                return self.data

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_open(req, timeout=30):
            if req.full_url.endswith("/user"):
                raise urllib.error.HTTPError(req.full_url, 401, "bad", {}, None)
            return Resp(*pages[req.full_url])
        old = ts.open_url
        ts.open_url = fake_open
        try:
            gh = ts.GitHub("tok", "o/r")
            self.assertEqual([c["login"] for c in gh.comments(7)], ["a", "b"])
            with self.assertRaises(ts.TokenError):
                gh.login()
        finally:
            ts.open_url = old


class FormTests(unittest.TestCase):
    def test_form_page_and_links(self):
        g = FakeGoogle()
        info = tf.parse_form_page(g.page(), FORM_URL)
        self.assertEqual(info["action"], "https://docs.google.com/forms/d/e/1FAIpQLSfakeFormId/formResponse")
        self.assertEqual(info["entries"], {"tester": 1001, "case": 1002, "func": 1003, "result": 1004, "note": 1005, "data": 1006})
        with self.assertRaises(tf.FormError):
            tf.parse_form_page(FakeGoogle({1: "Name", 2: "Daten"}).page(), FORM_URL)      # ohne Testpunkt
        with self.assertRaises(tf.FormError):
            tf.parse_form_page("<html>Anmelden</html>", "https://accounts.google.com/ServiceLogin?continue=x")
        with self.assertRaises(tf.FormError):
            tf.parse_form_page("<html>nichts</html>", FORM_URL)
        with self.assertRaises(tf.FormError):
            tf.form_info("https://example.com/form")
        self.assertEqual(tf.sheet_csv_url(SHEET_URL),
                         "https://docs.google.com/spreadsheets/d/e/2PACXfakeSheet/pub?gid=0&single=true&output=csv")
        self.assertEqual(tf.sheet_csv_url("https://docs.google.com/spreadsheets/d/abcDEF123/edit#gid=77"),
                         "https://docs.google.com/spreadsheets/d/abcDEF123/export?format=csv&gid=77")
        with self.assertRaises(tf.FormError):
            tf.sheet_csv_url("https://evil.example/sheet")
        self.assertEqual(ts.remote_config(lambda url: json.dumps({"form": FORM_URL, "sheet": "https://evil.example/x"}).encode()),
                         {"form": FORM_URL})

    def test_two_testers_through_the_form(self):
        g = FakeGoogle()
        anna, bob = tp.empty_store("2.9"), tp.empty_store("2.9")
        tp.set_result(anna, "map-01", "fail", "Karte, leer \"komisch\"", now=1_700_000_000)
        tp.set_result(anna, "start-01", "ok", "", now=1_700_000_010)
        info = tf.sync_form(anna, "Anna", FORM_URL, SHEET_URL, get=g.get, post=g.post)
        self.assertEqual((info["sent"], g.posts), (2, 2))
        row = next(r for r in g.rows if r["Testpunkt"] == "map-01")
        self.assertEqual((row["Tester"], row["Ergebnis"], row["Funktion"]), ("Anna", "funktioniert nicht", "Wege und Orte"))
        # nichts geändert: nichts geschickt
        tf.sync_form(anna, "Anna", FORM_URL, SHEET_URL, get=g.get, post=g.post)
        self.assertEqual(g.posts, 2)
        # ohne Namen geht nichts raus, gelesen wird trotzdem
        tp.set_result(bob, "map-01", "ok", "geht doch", now=1_700_000_100)
        info = tf.sync_form(bob, "", FORM_URL, SHEET_URL, get=g.get, post=g.post)
        self.assertTrue(info["noname"])
        self.assertEqual(g.posts, 2)
        self.assertEqual(bob["others"]["form:anna"]["results"]["map-01"]["note"], 'Karte, leer "komisch"')
        info = tf.sync_form(bob, "Bob", FORM_URL, SHEET_URL, get=g.get, post=g.post)
        self.assertEqual((info["sent"], info["testers"]), (1, 2))
        tf.sync_form(anna, "anna ", FORM_URL, SHEET_URL, get=g.get, post=g.post)           # Name ohne Groß/Klein und Leerzeichen
        res = tp.all_results(anna, "Anna")["map-01"]
        self.assertEqual([(r["who"], r["s"]) for r in res], [("Bob", "ok"), ("Anna", "fail")])
        # Anna ändert: neue Zeile, die neueste zählt
        tp.set_result(anna, "map-01", "ok", "jetzt geht es", now=1_700_000_200)
        tf.sync_form(anna, "Anna", FORM_URL, SHEET_URL, get=g.get, post=g.post)
        self.assertEqual(g.posts, 4)
        tf.sync_form(bob, "Bob", FORM_URL, SHEET_URL, get=g.get, post=g.post)
        self.assertEqual(bob["others"]["form:anna"]["results"]["map-01"]["note"], "jetzt geht es")
        # zweiter PC von Anna: holt ihre Ergebnisse aus der Tabelle und schickt sie nicht noch einmal
        pc2 = tp.empty_store("2.9")
        tf.sync_form(pc2, "Anna", FORM_URL, SHEET_URL, get=g.get, post=g.post)
        self.assertEqual(set(pc2["mine"]), {"map-01", "start-01"})
        self.assertNotIn("form:anna", pc2["others"])
        self.assertEqual(g.posts, 4)
        # Zeilen anderer Runden und kaputte Zeilen zählen nicht
        g.rows.append({"Tester": "Eve", "Testpunkt": "map-01", "Daten": json.dumps({"r": "2.8", "s": "ok", "t": 1})})
        g.rows.append({"Tester": "Dan", "Testpunkt": "map-01", "Daten": "kein json"})
        tf.sync_form(bob, "Bob", FORM_URL, SHEET_URL, get=g.get, post=g.post)
        self.assertEqual(set(bob["others"]), {"form:anna"})
        with self.assertRaises(tf.FormError):
            tf.read_sheet(SHEET_URL, "2.9", get=lambda url: ("<html>Anmelden</html>", url))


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
        import leeroy.ui.testing as T
        FakeGitHub.reset()
        lz.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        lz.CONFIG_FILE.write_text(json.dumps({"language": "de", "check_on_start": False, "self_update_mode": "off",
                                              "tester_name": "Rosa", "test_round": "7.7"}), encoding="utf-8")
        old_gh, old_rc, old_form = T.GitHub, T.remote_config, (T.form_info, T.read_sheet, T.sync_form)
        T.GitHub = lambda token: FakeGitHub(token, "rosa" if token else "")
        T.remote_config = lambda: {}
        errors = []
        app = lz.App()
        app.report_callback_exception = lambda e, v, tb: errors.append("".join(traceback.format_exception(e, v, tb)))

        def pump(sec=0.5, until=None):
            end = time.time() + sec
            while time.time() < end:
                app.update()
                if until and until():
                    return
                time.sleep(0.02)
        try:
            app.show_page("tests")
            pump(2, until=lambda: not app._test_busy)
            self.assertEqual(len(app.test_tv.get_children()), len(tc.CASES))
            self.assertIn("Noch kein Testlauf", app.test_state_var.get())
            # Ergebnis eintragen
            app.test_tv.selection_set("map-01")
            pump(0.2)
            self.assertIn("Wege und Orte", app.test_text.get("1.0", "end"))
            app.test_status_var.set("fail")
            app.test_save()
            self.assertNotIn("map-01", app._test_store["mine"], "a failure needs a description")
            app.test_note.insert("1.0", "Karte bleibt leer")
            app.test_save(advance=True)
            r = app._test_store["mine"]["map-01"]
            self.assertEqual((r["s"], r["note"]), ("fail", "Karte bleibt leer"))
            self.assertEqual(app.test_tv.selection(), ("map-02",), "on to the next point")
            self.assertIn("Rosa", app.test_tv.item("map-01", "values")[4])
            self.assertEqual(tp.load_store("7.7")["mine"]["map-01"]["s"], "fail", "saved on disk")
            # Filter: von mir noch offen
            app.test_filter_cb.current(1)
            app.test_refresh()
            self.assertFalse(app.test_tv.exists("map-01"))
            app.test_filter_cb.current(2)
            app.test_refresh()
            self.assertEqual(app.test_tv.get_children(), ("map-01",))
            app.test_filter_cb.current(0)
            app.test_refresh()
            # angemeldet abgleichen: Issue und Kommentar entstehen
            app.cfg["test_github_token"] = "tok"
            app.test_sync(manual=True)
            pump(3, until=lambda: not app._test_busy)
            self.assertIn("Abgeglichen", app.test_state_var.get())
            n = app._test_store["issue"]
            self.assertEqual(FakeGitHub.issues[n]["title"], "Leeroyzan-Test 7.7")
            body = FakeGitHub.issues[n]["comments"][0]["body"]
            self.assertIn("Karte bleibt leer", body)
            self.assertIn("**Rosa**", body)
            self.assertIn("@rosa", app.test_login_var.get())
            # ein zweiter Tester taucht nach dem nächsten Abgleich auf
            bob = tp.empty_store("7.7")
            tp.set_result(bob, "start-01", "ok", "läuft")
            ts.sync(bob, "Bob", FakeGitHub("tokB", "bob"))
            app.test_sync(manual=True)
            pump(3, until=lambda: not app._test_busy)
            self.assertIn("Bob", app.test_tv.item("start-01", "values")[4])
            # Tabelle zum Verteilen
            app.download_dir = lambda: TMP / "dl"
            app.test_export()
            files = list((TMP / "dl").glob("Leeroyzan-Testplan_7.7*.csv"))
            self.assertEqual(len(files), 1)
            text = files[0].read_text(encoding="utf-8-sig")
            self.assertIn("Karte bleibt leer", text)
            self.assertIn("Bob", text)
            app.test_logout()
            self.assertIn("nicht angemeldet", app.test_login_var.get())
            # Google-Formular einrichten: danach läuft der Abgleich darüber
            g = FakeGoogle()
            T.form_info = lambda url: tf.form_info(url, get=g.get)
            T.read_sheet = lambda url, rnd: tf.read_sheet(url, rnd, get=g.get)
            T.sync_form = lambda st, name, form, sheet, lang: tf.sync_form(st, name, form, sheet, lang, get=g.get, post=g.post)
            app.test_form_dialog()
            app.test_form_var.set(FORM_URL)
            app.test_sheet_var.set(SHEET_URL)
            app._test_form_check()
            pump(3, until=lambda: "Passt" in app.test_form_result.get() and not app._test_busy)
            self.assertIn("Passt", app.test_form_result.get())
            self.assertIn("Google-Formular", app.test_login_var.get())
            pump(3, until=lambda: g.posts)
            self.assertEqual(g.posts, 1, "Rosa's result went to the form")
            self.assertEqual(g.rows[0]["Beschreibung"], "Karte bleibt leer")
            app._test_form_win.destroy()
            app.change_language("en")
            pump(0.3)
            app.show_page("tests")
            pump(2, until=lambda: not app._test_busy)
            self.assertEqual(len(app.test_tv.get_children()), len(tc.CASES))
        finally:
            T.GitHub, T.remote_config = old_gh, old_rc
            T.form_info, T.read_sheet, T.sync_form = old_form
            for job in app.tk.splitlist(app.tk.call("after", "info")):
                app.after_cancel(job)
            app.destroy()
        self.assertEqual(errors, [], "\n".join(errors))


if __name__ == "__main__":
    unittest.main()
