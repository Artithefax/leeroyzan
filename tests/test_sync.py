"""Sync zwischen PCs: zwei (drei) simulierte PCs gleichen über einen Cloud-Ordner und über ein nachgebautes
GitHub-Repo ab – erster Einstieg, holen, hochladen, Konflikte, Zusammenführen von Leeroylink-Daten, gelöschte
Dateien, Einstellungen, Addon-Liste mit Paketen, Zeitverschiebung zwischen PCs, kopierter portabler Ordner.

    python3 -m unittest tests.test_sync
"""
import base64
import hashlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="lz-sync-"))
os.environ.setdefault("APPDATA", str(TMP / "appdata"))
sys.path.insert(0, str(ROOT))

from leeroy import sync  # noqa: E402
from leeroy import syncstore  # noqa: E402
from leeroy.lua import dump_lua_savedvariables, parse_lua_savedvariables  # noqa: E402

try:
    from lupa import lua51
except ImportError:
    lua51 = None

FL = "_forever_"
T0 = 1_760_000_000.0


def link_text(chars: dict, sessions: list, extra: dict | None = None) -> str:
    db = {"global": {"sessionLog": sessions, "loot": [], "realm": "Thunderstrike"}, "chars": chars}
    if extra:
        db["global"].update(extra)
    return dump_lua_savedvariables({"LeeroylinkDB": db})


class PC:
    """Ein simulierter PC: eigener Leeroyzan-Datenordner, eigener WoW-Ordner, eigene Gerätekennung."""

    def __init__(self, name: str, base: Path):
        self.name, self.dev = name, hashlib.sha256(name.encode()).hexdigest()[:16]
        self.data = base / name / "Leeroyzan-Data"
        self.wow = base / name / "World of Warcraft"
        (self.wow / FL / "Interface" / "AddOns").mkdir(parents=True, exist_ok=True)
        self.data.mkdir(parents=True, exist_ok=True)
        self.config: dict = {}
        self.inventory = None
        self.installed: set[str] = set()
        self.running = False

    def sv(self, account="1#1") -> Path:
        return self.wow / FL / "WTF" / "Account" / account / "SavedVariables"

    def write(self, rel: Path, text: str, t: float) -> Path:
        rel.parent.mkdir(parents=True, exist_ok=True)
        rel.write_text(text, encoding="utf-8")
        os.utime(rel, (t, t))
        return rel

    def sync(self, store, mode=None, cats=("leeroyzan", "leeroylink", "addondata", "addons"), now=None):
        with mock.patch.object(sync, "config_dir", lambda: self.data):
            return sync.sync_once(store, device=self.dev, name=self.name, root=str(self.wow), flavors=[FL],
                                  cats=set(cats), config=dict(self.config), flavor=FL, inventory=self.inventory,
                                  installed=set(self.installed), wtf_ok=not self.running,
                                  wow_running=lambda: self.running, mode=mode, app_version="test", now=now)

    def state(self) -> dict:
        with mock.patch.object(sync, "config_dir", lambda: self.data):
            return sync.load_state(self.dev)


class FolderSyncTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="pcs-", dir=TMP))
        self.cloud = self.base / "OneDrive"
        self.cloud.mkdir()
        self.a, self.b = PC("DESKTOP", self.base), PC("LAPTOP", self.base)

    def store(self):
        return syncstore.FolderStore(str(self.cloud))

    def seed_a(self):
        a = self.a
        a.write(a.sv() / "Questie.lua", "\nQuestieConfig = {\n\tx = 1,\n}\n", T0)
        a.write(a.sv() / "Leeroylink.lua", link_text({"Arti-Thunderstrike": {"lastSeen": T0, "money": 100}},
                                                     [{"id": "s1", "char": "Arti-Thunderstrike", "start": T0 - 3600,
                                                       "saved": T0, "played": 3600}]), T0)
        a.write(a.wow / FL / "WTF" / "Account" / "1#1" / "Thunderstrike" / "Arti" / "SavedVariables" / "Bagnon.lua",
                "\nBagnonCharacter = {}\n", T0)
        a.write(a.wow / FL / "WTF" / "Account" / "1#1" / "Thunderstrike" / "Arti" / "AddOns.txt", "Questie: enabled\n", T0)
        a.write(a.wow / FL / "WTF" / "Config.wtf", 'SET gxWindow "1"\n', T0)        # bleibt je PC
        a.write(a.data / "sessions" / "forever" / "20251009-1000_Arti.json", json.dumps({"id": "s1", "saved": 1}), T0)
        a.write(a.data / "guides" / "leveling.json", json.dumps({"title": "Leveling"}), T0)
        a.config = {"sets": {FL: {"Raid": ["Questie"]}}, "builds": [{"name": "Schamane"}]}

    def test_first_pc_uploads_everything(self):
        self.seed_a()
        res = self.a.sync(self.store(), now=T0 + 10)
        self.assertFalse(res["need_mode"])
        pushed = set(res["pushed"])
        self.assertIn(f"wtf/{FL}/Account/1#1/SavedVariables/Questie.lua", pushed)
        self.assertIn(f"wtf/{FL}/Account/1#1/Thunderstrike/Arti/AddOns.txt", pushed)
        self.assertIn("lz/config/sets.json", pushed)
        self.assertIn("lz/guides/leveling.json", pushed)
        self.assertFalse(any("Config.wtf" in p for p in pushed), "Grafikeinstellungen bleiben je PC")
        self.assertTrue((self.cloud / "Leeroyzan-Sync" / "devices" / f"{self.a.dev}.json").is_file())
        again = self.a.sync(self.store(), now=T0 + 20)
        self.assertEqual(again["pushed"] + again["pulled"], [], "zweiter Abgleich ohne Änderungen tut nichts")

    def test_new_pc_takes_over_the_store(self):
        self.seed_a()
        self.a.sync(self.store(), now=T0 + 10)
        b = self.b
        fresh = b.write(b.sv() / "Questie.lua", "\nQuestieConfig = {}\n", T0 + 500)   # neuer, aber leer
        res = b.sync(self.store(), now=T0 + 600)
        self.assertTrue(res["need_mode"], "erster Einstieg fragt nach")
        self.assertEqual(res["others"][0]["name"], "DESKTOP")
        self.assertEqual(fresh.read_text(encoding="utf-8"), "\nQuestieConfig = {}\n", "ohne Antwort ändert sich nichts")
        res = b.sync(self.store(), mode="remote", now=T0 + 610)
        self.assertIn("x = 1", fresh.read_text(encoding="utf-8"))
        self.assertTrue((b.wow / FL / "WTF" / "Account" / "1#1" / "Thunderstrike" / "Arti" / "SavedVariables" /
                         "Bagnon.lua").is_file())
        self.assertTrue((b.data / "guides" / "leveling.json").is_file())
        self.assertEqual(res["config"]["sets"], {FL: {"Raid": ["Questie"]}})
        self.assertTrue(res["backup"], "die alte Datei von B ist gesichert")
        saved = list(Path(res["backup"]).rglob("Questie.lua"))
        self.assertEqual(saved[0].read_text(encoding="utf-8"), "\nQuestieConfig = {}\n")
        self.assertFalse((b.wow / FL / "WTF" / "Config.wtf").exists())
        self.assertAlmostEqual(fresh.stat().st_mtime, T0, delta=1, msg="Zeit der Datei wie auf dem Ursprungs-PC")

    def test_join_reports_how_much_each_side_has(self):
        """Der fast leere Laptop war zuerst da, der Desktop mit allen Einstellungen steigt danach ein."""
        b = self.b
        b.write(b.sv() / "MoveAny.lua", "\nMoveAnyDB = {}\n", T0 + 900)
        b.sync(self.store(), now=T0 + 1000)
        self.seed_a()
        self.a.write(self.a.sv() / "MoveAny.lua", "\nMoveAnyDB = {" + "x = 1, " * 60000 + "}\n", T0 + 500)
        res = self.a.sync(self.store(), now=T0 + 1100)
        self.assertTrue(res["need_mode"])
        self.assertGreater(res["mine"]["bytes"], 300_000)
        self.assertEqual(res["theirs"]["files"], 1)
        self.assertEqual(sync.richer_side(res["mine"], res["theirs"]), "mine")
        self.assertEqual(sync.richer_side(res["theirs"], res["mine"]), "theirs")
        self.assertEqual(sync.richer_side({"bytes": 1000}, {"bytes": 1500}), "", "ähnlich viel")
        self.assertEqual(sync.richer_side({"bytes": 0}, {"bytes": 40}), "theirs", "neuer, leerer PC")
        self.assertIn("x = 1", (self.a.sv() / "MoveAny.lua").read_text(encoding="utf-8"), "nichts geändert")

    def test_changes_travel_both_ways(self):
        self.seed_a()
        a, b = self.a, self.b
        a.sync(self.store(), now=T0 + 10)
        b.sync(self.store(), mode="remote", now=T0 + 20)
        q = a.sv() / "Questie.lua"
        a.write(q, "\nQuestieConfig = {\n\tx = 2,\n}\n", T0 + 100)
        self.assertEqual(a.sync(self.store(), now=T0 + 110)["pushed"], [f"wtf/{FL}/Account/1#1/SavedVariables/Questie.lua"])
        res = b.sync(self.store(), now=T0 + 120)
        self.assertEqual([p for p, _ in res["pulled"]], [f"wtf/{FL}/Account/1#1/SavedVariables/Questie.lua"])
        self.assertEqual(res["pulled"][0][1], "DESKTOP")
        self.assertIn("x = 2", (b.sv() / "Questie.lua").read_text(encoding="utf-8"))
        b.write(b.data / "guides" / "dungeon.json", "{}", T0 + 200)
        b.sync(self.store(), now=T0 + 210)
        a.sync(self.store(), now=T0 + 220)
        self.assertTrue((a.data / "guides" / "dungeon.json").is_file())

    def test_deleted_guide_is_deleted_elsewhere_but_wow_files_never(self):
        self.seed_a()
        a, b = self.a, self.b
        a.sync(self.store(), now=T0 + 10)
        b.sync(self.store(), mode="remote", now=T0 + 20)
        (a.data / "guides" / "leveling.json").unlink()
        (a.sv() / "Questie.lua").unlink()
        a.sync(self.store(), now=T0 + 30)
        res = b.sync(self.store(), now=T0 + 40)
        self.assertEqual(res["deleted"], ["lz/guides/leveling.json"])
        self.assertFalse((b.data / "guides" / "leveling.json").exists())
        self.assertTrue(list(Path(res["backup"]).rglob("leveling.json")), "gelöschter Guide liegt in „vorher“")
        self.assertTrue((b.sv() / "Questie.lua").is_file(), "WoW-Dateien löscht der Sync nie")
        again = a.sync(self.store(), now=T0 + 50)
        self.assertFalse((a.sv() / "Questie.lua").exists(), "die gelöschte Datei kommt nicht von B zurück")
        self.assertEqual(again["pulled"], [])

    def test_conflict_newest_wins_and_loser_is_kept(self):
        self.seed_a()
        a, b = self.a, self.b
        a.sync(self.store(), now=T0 + 10)
        b.sync(self.store(), mode="remote", now=T0 + 20)
        a.write(a.sv() / "Questie.lua", "\nQuestieConfig = {\n\tfrom = \"A\",\n}\n", T0 + 100)
        b.write(b.sv() / "Questie.lua", "\nQuestieConfig = {\n\tfrom = \"B\",\n}\n", T0 + 200)
        a.sync(self.store(), now=T0 + 300)
        res = b.sync(self.store(), now=T0 + 310)
        self.assertEqual(res["conflicts"], [(f"wtf/{FL}/Account/1#1/SavedVariables/Questie.lua", "local", "DESKTOP")])
        kept = list(Path(res["backup"]).rglob("Questie.lua"))
        self.assertIn('"A"', kept[0].read_text(encoding="utf-8"))
        res = a.sync(self.store(), now=T0 + 320)
        self.assertIn('"B"', (a.sv() / "Questie.lua").read_text(encoding="utf-8"))
        self.assertTrue(list(Path(res["backup"]).rglob("Questie.lua")), "A sichert seine ältere Fassung")

    def test_leeroylink_data_is_merged(self):
        self.seed_a()
        a, b = self.a, self.b
        a.sync(self.store(), now=T0 + 10)
        b.sync(self.store(), mode="remote", now=T0 + 20)
        # A spielt Arti weiter, B (ohne vorher abzugleichen) einen Twink – beide schreiben Leeroylink.lua
        a.write(a.sv() / "Leeroylink.lua", link_text(
            {"Arti-Thunderstrike": {"lastSeen": T0 + 100, "money": 250, "recipes": {"1": "Trank"},
                                    "leeroy": {"deaths": 3}}},
            [{"id": "s1", "char": "Arti-Thunderstrike", "start": T0 - 3600, "saved": T0, "played": 3600},
             {"id": "s2", "char": "Arti-Thunderstrike", "start": T0 + 50, "saved": T0 + 100, "played": 50}],
            {"prices": {2589: {"t": T0 + 90, "last": 10, "hist": [{"t": T0 + 90, "p": 10}]}}}), T0 + 100)
        b.write(b.sv() / "Leeroylink.lua", link_text(
            {"Arti-Thunderstrike": {"lastSeen": T0, "money": 100, "recipes": {"2": "Verband"},
                                    "leeroy": {"deaths": 5}},
             "Twink-Thunderstrike": {"lastSeen": T0 + 200, "money": 5}},
            [{"id": "s1", "char": "Arti-Thunderstrike", "start": T0 - 3600, "saved": T0, "played": 3600},
             {"id": "s3", "char": "Twink-Thunderstrike", "start": T0 + 150, "saved": T0 + 200, "played": 50}],
            {"prices": {2589: {"t": T0 + 190, "last": 12, "hist": [{"t": T0 + 190, "p": 12}]}},
             "notes": {"text": "von B"}}), T0 + 200)
        a.sync(self.store(), now=T0 + 300)
        res = b.sync(self.store(), now=T0 + 310)
        self.assertEqual([p for p, _ in res["merged"]], [f"wtf/{FL}/Account/1#1/SavedVariables/Leeroylink.lua"])
        db = parse_lua_savedvariables((b.sv() / "Leeroylink.lua").read_text(encoding="utf-8"))["LeeroylinkDB"]
        self.assertEqual(set(db["chars"]), {"Arti-Thunderstrike", "Twink-Thunderstrike"})
        arti = db["chars"]["Arti-Thunderstrike"]
        self.assertEqual(arti["money"], 250, "der zuletzt gespielte Stand gilt")
        self.assertEqual(arti["recipes"], {"1": "Trank", "2": "Verband"}, "Rezepte kommen zusammen")
        self.assertEqual(arti["leeroy"]["deaths"], 5, "Zähler: der größere Wert, nicht doppelt")
        self.assertEqual([s["id"] for s in db["global"]["sessionLog"]], ["s1", "s2", "s3"])
        price = db["global"]["prices"][2589]
        self.assertEqual(price["last"], 12)
        self.assertEqual([h["p"] for h in price["hist"]], [10, 12])
        self.assertEqual(db["global"]["notes"], {"text": "von B"}, "sonst gilt die neuere Datei")
        a.sync(self.store(), now=T0 + 320)
        self.assertEqual((a.sv() / "Leeroylink.lua").read_bytes(), (b.sv() / "Leeroylink.lua").read_bytes())

    def test_wow_files_wait_while_wow_runs(self):
        self.seed_a()
        a, b = self.a, self.b
        a.sync(self.store(), now=T0 + 10)
        b.sync(self.store(), mode="remote", now=T0 + 20)
        a.write(a.sv() / "Questie.lua", "\nQuestieConfig = {\n\tx = 3,\n}\n", T0 + 100)
        a.write(a.data / "guides" / "neu.json", "{}", T0 + 100)
        a.sync(self.store(), now=T0 + 110)
        b.running = True
        res = b.sync(self.store(), now=T0 + 120)
        self.assertEqual([p for p, _ in res["pulled"]], ["lz/guides/neu.json"], "Leeroyzan-Daten auch während WoW läuft")
        self.assertIn("x = 1", (b.sv() / "Questie.lua").read_text(encoding="utf-8"))
        own = json.loads((self.cloud / "Leeroyzan-Sync" / "devices" / f"{b.dev}.json").read_text(encoding="utf-8"))
        self.assertIn(f"wtf/{FL}/Account/1#1/SavedVariables/Questie.lua", own["files"], "WTF-Einträge bleiben stehen")
        b.running = False
        res = b.sync(self.store(), now=T0 + 130)
        self.assertIn("x = 3", (b.sv() / "Questie.lua").read_text(encoding="utf-8"))

    def test_wow_started_during_sync_stops_writes(self):
        self.seed_a()
        a, b = self.a, self.b
        a.sync(self.store(), now=T0 + 10)
        b.sync(self.store(), mode="remote", now=T0 + 20)
        a.write(a.sv() / "Questie.lua", "\nQuestieConfig = {\n\tx = 4,\n}\n", T0 + 100)
        a.sync(self.store(), now=T0 + 110)
        b.running = True                    # WoW startet, nachdem der Abgleich begonnen hat
        with mock.patch.object(sync, "collect_local", wraps=sync.collect_local):
            res = sync_with_late_wow(b, self.store(), T0 + 120)
        self.assertIn((f"wtf/{FL}/Account/1#1/SavedVariables/Questie.lua", "wow"), res["skipped"])
        self.assertIn("x = 1", (b.sv() / "Questie.lua").read_text(encoding="utf-8"))
        b.running = False
        b.sync(self.store(), now=T0 + 130)
        self.assertIn("x = 4", (b.sv() / "Questie.lua").read_text(encoding="utf-8"), "beim nächsten Mal nachgeholt")

    def test_settings_travel_and_reset(self):
        self.seed_a()
        a, b = self.a, self.b
        a.sync(self.store(), now=T0 + 10)
        b.config = {"sets": {FL: {"Eigenes": ["X"]}}}
        res = b.sync(self.store(), mode="remote", now=T0 + 20)
        self.assertEqual(res["config"]["sets"], {FL: {"Raid": ["Questie"]}})
        b.config.update(res["config"])
        a.config["builds"] = []                 # A löscht alle Builds
        a.sync(self.store(), now=T0 + 30)
        res = b.sync(self.store(), now=T0 + 40)
        self.assertIn("builds", res["config"])
        self.assertIsNone(res["config"]["builds"])

    def test_clock_skew_does_not_hide_a_change(self):
        """B geht einen Tag vor: Eine spätere Änderung auf A muss trotzdem gewinnen."""
        self.seed_a()
        a, b = self.a, self.b
        a.sync(self.store(), now=T0 + 10)
        b.sync(self.store(), mode="remote", now=T0 + 20)
        b.write(b.sv() / "Questie.lua", "\nQuestieConfig = {\n\tskew = 1,\n}\n", T0 + 86400)
        b.sync(self.store(), now=T0 + 86400)
        a.sync(self.store(), now=T0 + 100)
        a.write(a.sv() / "Questie.lua", "\nQuestieConfig = {\n\tlater = 1,\n}\n", T0 + 200)
        a.sync(self.store(), now=T0 + 210)
        b.sync(self.store(), now=T0 + 86500)
        self.assertIn("later", (b.sv() / "Questie.lua").read_text(encoding="utf-8"))
        a.sync(self.store(), now=T0 + 220)
        self.assertIn("later", (a.sv() / "Questie.lua").read_text(encoding="utf-8"), "A verliert seine Änderung nicht")

    def test_copied_portable_folder_starts_fresh(self):
        self.seed_a()
        self.a.sync(self.store(), now=T0 + 10)
        clone = PC("KOPIE", self.base)
        clone.data = self.a.data                # derselbe Leeroyzan-Data-Ordner, aber ein anderer PC
        st = clone.state()
        self.assertEqual(st["base"], {}, "Basis eines anderen PCs gilt hier nicht")
        res = clone.sync(self.store(), now=T0 + 20)
        self.assertTrue(res["need_mode"])

    def test_sessions_and_deleted_lists_merge(self):
        a, b = self.a, self.b
        a.write(a.data / "sessions" / "forever" / "deleted.txt", "s9\n", T0)
        a.sync(self.store(), now=T0 + 10)
        b.sync(self.store(), mode="remote", now=T0 + 20)
        a.write(a.data / "sessions" / "forever" / "deleted.txt", "s9\ns1\n", T0 + 100)
        b.write(b.data / "sessions" / "forever" / "deleted.txt", "s9\ns2\n", T0 + 100)
        a.write(a.data / "sessions" / "forever" / "x.json", json.dumps({"id": "x", "saved": 5, "played": 9}), T0 + 100)
        b.write(b.data / "sessions" / "forever" / "x.json", json.dumps({"id": "x", "saved": 7, "played": 1}), T0 + 90)
        a.sync(self.store(), now=T0 + 110)
        res = b.sync(self.store(), now=T0 + 120)
        self.assertEqual(len(res["merged"]), 2)
        self.assertEqual((b.data / "sessions" / "forever" / "deleted.txt").read_text(encoding="utf-8").split(),
                         ["s1", "s2", "s9"])
        self.assertEqual(json.loads((b.data / "sessions" / "forever" / "x.json").read_text(encoding="utf-8"))["saved"], 7)

    def test_unused_objects_are_cleaned_up(self):
        self.seed_a()
        a = self.a
        a.sync(self.store(), now=T0 + 10)
        q = a.sv() / "Questie.lua"
        for i in range(3):
            a.write(q, f"\nQuestieConfig = {{\n\tv = {i},\n}}\n", T0 + 100 + i)
            a.sync(self.store(), now=T0 + 110 + i)
        objects = list((self.cloud / "Leeroyzan-Sync" / "objects").rglob("*.gz"))
        old = time.time() - 10 * 86400
        for f in objects:
            os.utime(f, (old, old))
        a.sync(self.store(), now=T0 + 3 * 86400)
        left = {f.name[:-3] for f in (self.cloud / "Leeroyzan-Sync" / "objects").rglob("*.gz")}
        own = json.loads((self.cloud / "Leeroyzan-Sync" / "devices" / f"{a.dev}.json").read_text(encoding="utf-8"))
        self.assertEqual(left, {e["h"] for e in own["files"].values()})

    def test_store_folder_missing(self):
        with self.assertRaises(syncstore.StoreError):
            syncstore.FolderStore(str(self.base / "gibtsnicht")).open()


def sync_with_late_wow(pc: PC, store, now):
    """Abgleich, bei dem WoW erst nach dem Einsammeln läuft (wtf_ok=True, aber wow_running() meldet es)."""
    with mock.patch.object(sync, "config_dir", lambda: pc.data):
        return sync.sync_once(store, device=pc.dev, name=pc.name, root=str(pc.wow), flavors=[FL],
                              cats={"leeroyzan", "leeroylink", "addondata"}, config=dict(pc.config), wtf_ok=True,
                              wow_running=lambda: True, now=now)


class AddonListTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="addons-", dir=TMP))
        self.cloud = self.base / "Dropbox"
        self.cloud.mkdir()
        self.a, self.b = PC("DESKTOP", self.base), PC("LAPTOP", self.base)

    def store(self):
        return syncstore.FolderStore(str(self.cloud))

    def addon(self, pc: PC, name: str, files: dict) -> Path:
        d = pc.wow / FL / "Interface" / "AddOns" / name
        for rel, text in files.items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(text, encoding="utf-8")
        return d

    def test_missing_addons_and_packs(self):
        a, b = self.a, self.b
        mine = self.addon(a, "MeinAddon", {"MeinAddon.toc": "## Title: Mein\n", "core.lua": "print(1)"})
        sources = {"cf:334372": {"type": "curseforge", "mod_id": 334372, "name": "Questie", "slug": "questie",
                                 "folders": ["Questie"]},
                   "author/bagnon": {"type": "github", "folders": ["Bagnon", "Bagnon_Config"], "asset_key": "classic"}}
        installed = [("Questie", "1", Path("x")), ("Bagnon", "1", Path("x")), ("Bagnon_Config", "1", Path("x")),
                     ("MeinAddon", "1", mine), ("Leeroylink", "1", Path("x"))]
        a.inventory = sync.addon_inventory(installed, sources)
        self.assertEqual(set(a.inventory), {"c:334372", "g:author/bagnon", "p:MeinAddon"}, "Leeroylink bringt Leeroyzan mit")
        a.installed = {n for n, _, _ in installed}
        a.sync(self.store(), now=T0 + 10)
        b.inventory, b.installed = {}, set()
        res = b.sync(self.store(), mode="remote", now=T0 + 20)
        got = {m["key"]: m for m in res["missing"]}
        self.assertEqual(set(got), {"c:334372", "g:author/bagnon", "p:MeinAddon"})
        self.assertEqual(got["c:334372"]["e"], {"t": "c", "i": 334372, "n": "Questie", "s": "questie"})
        self.assertEqual(got["g:author/bagnon"]["e"], {"t": "g", "r": "author/bagnon", "k": "classic"})
        self.assertEqual(got["p:MeinAddon"]["from"], "DESKTOP")
        data = sync.fetch_pack(self.store(), got["p:MeinAddon"]["h"])
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            self.assertEqual(sorted(zf.namelist()), ["MeinAddon/MeinAddon.toc", "MeinAddon/core.lua"])
        # Ein Addon, das B unter anderem Namen-Fall schon hat, fehlt nicht
        b.installed = {"questie"}
        res = b.sync(self.store(), now=T0 + 30)
        self.assertNotIn("c:334372", {m["key"] for m in res["missing"]})
        # B installiert alles; danach entfernt A Bagnon – B entfernt es nicht, meldet es aber
        b.inventory = {k: dict(v) for k, v in a.inventory.items()}
        b.installed = set(a.installed)
        self.assertEqual(b.sync(self.store(), now=T0 + 40)["missing"], [])
        a.inventory = {k: v for k, v in a.inventory.items() if k != "g:author/bagnon"}
        a.installed -= {"Bagnon", "Bagnon_Config"}
        a.sync(self.store(), now=T0 + 50)
        res = b.sync(self.store(), now=T0 + 60)
        self.assertEqual([r["key"] for r in res["removed_elsewhere"]], ["g:author/bagnon"])
        # B entfernt MeinAddon: kein erneutes Nachinstallieren auf B, und A soll es auch nicht verlieren
        b.inventory = {k: v for k, v in b.inventory.items() if k != "p:MeinAddon"}
        b.installed -= {"MeinAddon"}
        self.assertEqual(b.sync(self.store(), now=T0 + 70)["missing"], [])
        res = b.sync(self.store(), now=T0 + 80)
        self.assertEqual(res["missing"], [])

    def test_pack_is_deterministic(self):
        d = self.addon(self.a, "Det", {"a.lua": "x", "sub/b.lua": "y"})
        first = sync.zip_folder(d)
        os.utime(d / "a.lua", (T0, T0))
        self.assertEqual(first, sync.zip_folder(d), "gleiche Inhalte, gleiche Bytes – egal welche Dateizeit")

    def test_reinstall_is_not_retried_at_once(self):
        a, b = self.a, self.b
        a.inventory = {"g:x/y": {"e": {"t": "g", "r": "x/y"}, "d": ["Y"]}}
        a.installed = {"Y"}
        a.sync(self.store(), now=T0 + 10)
        b.inventory = {}
        res = b.sync(self.store(), mode="remote", now=T0 + 20)
        self.assertFalse(res["missing"][0]["retry"])
        with mock.patch.object(sync, "config_dir", lambda: b.data):
            sync.note_install_try(b.dev, ["g:x/y"], now=T0 + 21)
        res = b.sync(self.store(), now=T0 + 30)
        self.assertTrue(res["missing"][0]["retry"], "fehlgeschlagene Installation nicht bei jedem Abgleich neu")


class LeeroylinkFileTests(unittest.TestCase):
    def test_lua_writer_roundtrip(self):
        value = {"LeeroylinkDB": {"global": {"sessionLog": [{"id": "a", "x": 1.25, "t": 1760000000}], "e": {}},
                                  "chars": {"Ärti-Realm": {"bags": {1: {"n": 2}, 3: "x\"y\n"}, "and": True}}}}
        text = dump_lua_savedvariables(value)
        self.assertEqual(parse_lua_savedvariables(text), value)

    @unittest.skipIf(lua51 is None, "lupa fehlt")
    def test_merged_file_loads_in_leeroylink(self):
        """Echte Leeroylink-Daten aus dem Spiel-Szenario zusammenführen – das Addon lädt das Ergebnis fehlerfrei."""
        sys.path.insert(0, str(ROOT / "tests"))
        import copy
        import run_addon_test
        _, text1, now = run_addon_test.run(ROOT / "Leeroylink", 1, None)       # so, wie WoW die Datei schreibt
        other = parse_lua_savedvariables(text1)
        db_other = other["LeeroylinkDB"]
        db_other["chars"]["Zweit-Testrealm"] = {"lastSeen": 1000, "money": 7, "bags": {}}
        first = next(iter(db_other["chars"]))
        old = copy.deepcopy(db_other["chars"][first])
        old["lastSeen"], old["money"] = 1, -1                                    # ein älterer Stand desselben Charakters
        db_other["chars"][first] = old
        merged = sync.merge_contents(f"wtf/{FL}/Account/1#1/SavedVariables/Leeroylink.lua",
                                     text1.encode(), 200, dump_lua_savedvariables(other).encode(), 100)
        self.assertIsNotNone(merged)
        mine = parse_lua_savedvariables(text1)["LeeroylinkDB"]
        db = parse_lua_savedvariables(merged.decode())["LeeroylinkDB"]
        self.assertEqual(set(db["chars"]), set(mine["chars"]) | {"Zweit-Testrealm"})
        self.assertEqual(db["chars"][first], mine["chars"][first], "der neuere Stand des Charakters gilt")
        self.assertEqual(db["global"]["sessionLog"], mine["global"]["sessionLog"])
        self.assertEqual(db["settings"], mine["settings"])
        tmp = Path(tempfile.mkdtemp(dir=TMP)) / "Leeroylink.lua"
        tmp.write_bytes(merged)
        failures, _, _ = run_addon_test.run(ROOT / "Leeroylink", 2, tmp, start_now=now + 15)   # wie nach /reload
        self.assertEqual(failures, 0, "Leeroylink arbeitet mit der zusammengeführten Datei wie mit seiner eigenen")


class FakeGitHub:
    """Genug von der GitHub-API für den Sync: Repo, Blobs, Bäume, Commits, Branch."""

    def __init__(self, exists=True, private=True, login="arti"):
        self.login, self.private = login, private
        self.repos: dict[str, dict] = {}
        self.blobs: dict[str, bytes] = {}
        self.trees: dict[str, dict] = {}
        self.commits: dict[str, dict] = {}
        self.calls: list[str] = []
        if exists:
            self._new_repo(f"{login}/leeroyzan-sync")

    def _sha(self, data: bytes) -> str:
        return hashlib.sha1(data).hexdigest()

    def _new_repo(self, full: str) -> dict:
        readme = b"# Leeroyzan-Sync\n"
        bs = self._sha(readme)
        self.blobs[bs] = readme
        tree = self._sha(json.dumps({"README.md": bs}).encode())
        self.trees[tree] = {"README.md": bs}
        c = self._sha(f"init{full}".encode())
        self.commits[c] = {"tree": tree, "parents": [], "message": "Initial commit"}
        self.repos[full] = {"private": self.private, "default_branch": "main", "head": c,
                            "permissions": {"push": True}}
        return self.repos[full]

    def __call__(self, method: str, url: str, body):
        path = url.replace("https://api.github.com", "")
        self.calls.append(f"{method} {path.split('?')[0]}")
        if path == "/user":
            return 200, {"login": self.login}
        if method == "POST" and path == "/user/repos":
            full = f"{self.login}/{body['name']}"
            self.private = body["private"]
            r = self._new_repo(full)
            return 201, {"private": r["private"], "default_branch": "main", "permissions": {"push": True}}
        parts = path.split("?")[0].split("/")
        full = f"{parts[2]}/{parts[3]}"
        repo = self.repos.get(full)
        if repo is None:
            return 404, {"message": "Not Found"}
        rest = "/".join(parts[4:])
        if rest == "":
            return 200, {"private": repo["private"], "default_branch": "main", "permissions": repo["permissions"]}
        if rest == "git/ref/heads/main":
            return 200, {"object": {"sha": repo["head"]}}
        if method == "GET" and rest.startswith("git/commits/"):
            c = self.commits[rest.split("/")[-1]]
            return 200, {"tree": {"sha": c["tree"]}, "message": c["message"]}
        if method == "GET" and rest.startswith("git/trees/"):
            t = self.trees[rest.split("/")[-1]]
            return 200, {"tree": [{"path": p, "sha": s, "type": "blob"} for p, s in t.items()], "truncated": False}
        if method == "GET" and rest.startswith("git/blobs/"):
            return 200, {"encoding": "base64", "content": base64.b64encode(self.blobs[rest.split("/")[-1]]).decode()}
        if method == "POST" and rest == "git/blobs":
            data = base64.b64decode(body["content"])
            s = self._sha(b"blob" + data)
            self.blobs[s] = data
            return 201, {"sha": s}
        if method == "POST" and rest == "git/trees":
            t = dict(self.trees[body["base_tree"]]) if body.get("base_tree") else {}
            for e in body["tree"]:
                if e.get("sha") is None:
                    t.pop(e["path"], None)
                else:
                    t[e["path"]] = e["sha"]
            s = self._sha(json.dumps(t, sort_keys=True).encode())
            self.trees[s] = t
            return 201, {"sha": s}
        if method == "POST" and rest == "git/commits":
            s = self._sha(json.dumps(body, sort_keys=True).encode() + str(len(self.commits)).encode())
            self.commits[s] = {"tree": body["tree"], "parents": body["parents"], "message": body["message"]}
            return 201, {"sha": s}
        if method == "PATCH" and rest == "git/refs/heads/main":
            new = self.commits[body["sha"]]
            if not body.get("force") and repo["head"] not in new["parents"]:
                return 422, {"message": "Update is not a fast forward"}
            repo["head"] = body["sha"]
            return 200, {}
        return 404, {"message": f"unbekannt: {method} {rest}"}

    def files(self, full="arti/leeroyzan-sync") -> dict:
        return self.trees[self.commits[self.repos[full]["head"]]["tree"]]


class GitHubSyncTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="gh-", dir=TMP))
        self.gh = FakeGitHub(exists=False)
        self.a, self.b = PC("DESKTOP", self.base), PC("LAPTOP", self.base)

    def store(self, repo=""):
        return syncstore.GitHubStore(repo, "ghp_test", request=self.gh)

    def test_two_pcs_over_github(self):
        a, b = self.a, self.b
        a.write(a.sv() / "Questie.lua", "\nQuestieConfig = {}\n", T0)
        a.write(a.data / "guides" / "g.json", "{}", T0)
        res = a.sync(self.store(), now=T0 + 10)
        self.assertIn("arti/leeroyzan-sync", res["store"], "Repo wurde angelegt (privat)")
        self.assertTrue(self.gh.repos["arti/leeroyzan-sync"]["private"])
        files = self.gh.files()
        self.assertIn("store.json", files)
        self.assertIn(f"devices/{a.dev}.json", files)
        self.assertEqual(sum(1 for p in files if p.startswith("objects/")), 2)
        res = b.sync(self.store("arti/leeroyzan-sync"), mode="remote", now=T0 + 20)
        self.assertEqual(len(res["pulled"]), 2)
        self.assertEqual((b.sv() / "Questie.lua").read_text(encoding="utf-8"), "\nQuestieConfig = {}\n")
        before = len(self.gh.commits)
        b.sync(self.store("arti/leeroyzan-sync"), now=T0 + 30)
        self.assertEqual(len(self.gh.commits), before, "nichts geändert – kein Commit")

    def test_history_restarts_and_drops_unused(self):
        a = self.a
        q = a.write(a.sv() / "Questie.lua", "\nQuestieConfig = {v=0}\n", T0)
        a.sync(self.store(), now=T0 + 10)
        for i in range(1, 4):
            a.write(q, f"\nQuestieConfig = {{v={i}}}\n", T0 + i * 100)
            a.sync(self.store(), now=T0 + i * 100 + 10)
        self.assertEqual(sum(1 for p in self.gh.files() if p.startswith("objects/")), 4)
        with mock.patch.object(syncstore.time, "time", return_value=time.time() + 20 * 86400):
            a.write(q, "\nQuestieConfig = {v=9}\n", T0 + 1000)
            a.sync(self.store(), now=T0 + 1010)
        objs = [p for p in self.gh.files() if p.startswith("objects/")]
        self.assertEqual(len(objs), 1, "nach dem Neubeginn nur noch der benutzte Inhalt")
        head = self.gh.commits[self.gh.repos["arti/leeroyzan-sync"]["head"]]
        self.assertEqual(head["parents"], [], "Verlauf beginnt neu")
        self.b.sync(self.store("arti/leeroyzan-sync"), mode="remote", now=T0 + 2000)
        self.assertIn("v=9", (self.b.sv() / "Questie.lua").read_text(encoding="utf-8"))

    def test_public_repo_is_refused(self):
        gh = FakeGitHub(exists=True, private=False)
        with self.assertRaises(syncstore.StoreError) as ctx:
            syncstore.GitHubStore("arti/leeroyzan-sync", "t", request=gh).open()
        self.assertIn("öffentlich", str(ctx.exception))

    def test_bad_token(self):
        store = syncstore.GitHubStore("arti/x", "t", request=lambda m, u, b: (401, {"message": "Bad credentials"}))
        with self.assertRaises(syncstore.StoreError) as ctx:
            store.open()
        self.assertIn("Token", str(ctx.exception))

    def test_concurrent_push_is_reported(self):
        a, b = self.a, self.b
        a.write(a.sv() / "Questie.lua", "\nQuestieConfig = {}\n", T0)
        a.sync(self.store(), now=T0 + 10)
        store = self.store("arti/leeroyzan-sync")
        store.open()
        b.write(b.data / "guides" / "x.json", "{}", T0 + 5)
        a.write(a.data / "guides" / "y.json", "{}", T0 + 5)
        a.sync(self.store("arti/leeroyzan-sync"), mode="newest", now=T0 + 20)      # A schreibt dazwischen
        with mock.patch.object(syncstore.GitHubStore, "open", lambda self, create=True: self.info), \
                self.assertRaises(syncstore.StoreError) as ctx:
            b.sync(store, mode="remote", now=T0 + 30)
        self.assertEqual(getattr(ctx.exception, "status", 0), 409)


if __name__ == "__main__":
    unittest.main()


try:
    import tkinter
    tkinter.Tk().destroy()
    HAS_DISPLAY = True
except Exception:  # noqa: BLE001 - kein tkinter oder keine Anzeige
    HAS_DISPLAY = False


@unittest.skipUnless(HAS_DISPLAY, "needs tkinter and a display")
class SyncWindowTests(unittest.TestCase):
    """Das echte Fenster als zweiter PC: erste Verbindung (Frage beantworten), Dateien und Einstellungen übernehmen,
    fehlende Addons nachinstallieren, „Spielen“ wartet auf den Abgleich."""

    def pump(self, app, until, seconds=15.0):
        deadline = time.time() + seconds
        while time.time() < deadline and not until():
            app.update()
            time.sleep(0.02)
        return until()

    def test_second_pc_joins_in_the_window(self):
        import leeroy.api as lz
        from leeroy import config as lzconfig
        base = Path(tempfile.mkdtemp(prefix="win-", dir=TMP))
        cloud = base / "OneDrive"
        cloud.mkdir()
        a = PC("DESKTOP", base)
        a.write(a.sv() / "Questie.lua", "\nQuestieConfig = {\n\tvonA = true,\n}\n", T0)
        mine = a.wow / FL / "Interface" / "AddOns" / "MeinAddon"
        mine.mkdir(parents=True)
        (mine / "MeinAddon.toc").write_text("## Interface: 11508\n## Title: Mein\ncore.lua\n", encoding="utf-8")
        (mine / "core.lua").write_text("-- von A\n", encoding="utf-8")
        a.inventory = sync.addon_inventory(
            [("MeinAddon", "1", mine), ("Questie", "1", Path("x"))],
            {"cf:334372": {"type": "curseforge", "mod_id": 334372, "name": "Questie", "slug": "questie",
                           "folders": ["Questie"]}})
        a.installed = {"MeinAddon", "Questie"}
        a.config = {"sets": {FL: {"Raid": ["Questie"]}}}
        a.sync(syncstore.FolderStore(str(cloud)), now=time.time() - 60)

        b_wow = base / "LAPTOP" / "World of Warcraft"
        (b_wow / FL / "Interface" / "AddOns").mkdir(parents=True)
        b_data = base / "LAPTOP" / "Leeroyzan-Data"
        old_cfg = lzconfig.CONFIG_FILE.read_bytes() if lzconfig.CONFIG_FILE.exists() else None
        lzconfig.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        lzconfig.CONFIG_FILE.write_text(json.dumps({
            "wow_root": str(b_wow), "flavor": FL, "language": "de", "check_on_start": False, "self_update_mode": "off",
            "test_autosync": False, "hotfix_autoload": False, "prof_autoload": False, "wow_update_check": False,
            "sync_on": True, "sync_kind": "folder", "sync_folder": str(cloud)}), encoding="utf-8")
        lzconfig._LAST_SAVED.clear()
        imported = []
        with mock.patch.object(sync, "config_dir", lambda: b_data):
            app = lz.App()
            try:
                app.update()
                app._run_list_import = lambda todo, sets, what=None, browser=True: imported.append((todo, browser))
                self.assertTrue(self.pump(app, lambda: not getattr(app, "_scan_pending", None)))
                asked = []

                def answer():
                    for key, frame in list(app.banners.items()):
                        if key.startswith("ask"):
                            asked.append(frame._wrap_label.cget("text"))
                            frame._buttons[0].invoke()          # „Abgleichen“ mit „Stand der Ablage übernehmen“
                            return
                    app.after(50, answer)
                app.after(50, answer)
                app.sync_now("manual")
                questie = b_wow / FL / "WTF" / "Account" / "1#1" / "SavedVariables" / "Questie.lua"
                pack = b_wow / FL / "Interface" / "AddOns" / "MeinAddon" / "core.lua"
                self.assertTrue(self.pump(app, lambda: questie.exists() and pack.exists() and imported),
                                f"asked={asked} banners={list(app.banners)} status={app.sync_status_var.get()}")
                self.assertIn("DESKTOP", asked[0])
                self.assertIn("Dieser PC: 0 Dateien", asked[0])
                self.assertNotIn("Achtung", asked[0])
                self.assertIn("vonA", questie.read_text(encoding="utf-8"))
                self.assertEqual(app.cfg["sets"], {FL: {"Raid": ["Questie"]}})
                self.assertEqual(imported[0], ([{"t": "c", "i": 334372, "n": "Questie", "s": "questie"}], False))
                self.assertEqual(pack.read_text(encoding="utf-8"), "-- von A\n")
                self.assertIn("Abgeglichen", app.sync_status_var.get())
                self.assertIn("DESKTOP", app.sync_status_var.get())
                self.assertFalse(app._sync_need_mode)
                # „Spielen“: erst abgleichen, dann genau einmal weiter
                app._sync_last_ok = 0
                started = []
                self.assertTrue(app._sync_before_play(lambda: started.append(1)))
                self.assertIn("syncplay", app.banners)
                self.assertTrue(app._sync_before_play(lambda: started.append(9)), "zweiter Klick: kein zweiter Abgleich")
                self.assertTrue(self.pump(app, lambda: started))
                for _ in range(20):
                    app.update()
                    time.sleep(0.02)
                self.assertEqual(started, [1], "WoW startet genau einmal")
                self.assertNotIn("syncplay", app.banners)
                self.assertFalse(app._sync_play_skip)
                self.assertFalse(app._sync_before_play(lambda: started.append(2)), "gerade abgeglichen – kein Warten")
                # Einstellungen: auf GitHub umschalten und zurück, ohne Fehler
                app.show_page("settings")
                app.sync_kind_var.set("github")
                app._sync_kind_changed()
                app.update()
                self.assertEqual(app.cfg["sync_kind"], "github")
                app.sync_kind_var.set("folder")
                app._sync_kind_changed()
                app.update()
            finally:
                for job in app.tk.splitlist(app.tk.call("after", "info")):
                    app.after_cancel(job)
                app.destroy()
                if old_cfg is not None:
                    lzconfig.CONFIG_FILE.write_bytes(old_cfg)
                lzconfig._LAST_SAVED.clear()


@unittest.skipUnless(HAS_DISPLAY, "needs tkinter and a display")
class SyncJoinGuardTests(unittest.TestCase):
    """Der PC mit den Daten steigt nach dem fast leeren ein: Leeroyzan empfiehlt „Diesen PC hochladen“ und fragt nach,
    bevor die Ablage ihn überschreibt."""

    def test_richer_pc_is_not_overwritten_by_accident(self):
        import leeroy.api as lz
        from leeroy import config as lzconfig
        base = Path(tempfile.mkdtemp(prefix="guard-", dir=TMP))
        cloud = base / "OneDrive"
        cloud.mkdir()
        laptop = PC("LAPTOP", base)
        laptop.write(laptop.sv() / "MoveAny.lua", "\nMoveAnyDB = {}\n", time.time() - 100)
        laptop.sync(syncstore.FolderStore(str(cloud)), now=time.time() - 90)
        wow = base / "DESKTOP" / "World of Warcraft"
        (wow / FL / "Interface" / "AddOns").mkdir(parents=True)
        mine = wow / FL / "WTF" / "Account" / "1#1" / "SavedVariables" / "MoveAny.lua"
        mine.parent.mkdir(parents=True)
        mine.write_text("\nMoveAnyDB = {" + "scale = 1.5, " * 40000 + "}\n", encoding="utf-8")
        data = base / "DESKTOP" / "Leeroyzan-Data"
        old_cfg = lzconfig.CONFIG_FILE.read_bytes() if lzconfig.CONFIG_FILE.exists() else None
        lzconfig.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        lzconfig.CONFIG_FILE.write_text(json.dumps({
            "wow_root": str(wow), "flavor": FL, "language": "de", "check_on_start": False, "self_update_mode": "off",
            "test_autosync": False, "hotfix_autoload": False, "prof_autoload": False, "wow_update_check": False,
            "sync_on": True, "sync_kind": "folder", "sync_folder": str(cloud),
            "sync_cats": ["leeroyzan", "leeroylink", "addondata"]}), encoding="utf-8")
        lzconfig._LAST_SAVED.clear()
        with mock.patch.object(sync, "config_dir", lambda: data):
            app = lz.App()
            try:
                app.update()
                seen = []

                def answer():
                    for key, frame in list(app.banners.items()):
                        if not key.startswith("ask"):
                            continue
                        text = frame._wrap_label.cget("text")
                        seen.append(text)
                        if len(seen) == 1:                     # Frage: absichtlich „Ablage übernehmen“ wählen
                            def walk(w):
                                yield w
                                for c in w.winfo_children():
                                    yield from walk(c)
                            combo = [w for w in walk(frame) if w.winfo_class() == "TCombobox"]
                            values = combo[0].cget("values")
                            combo[0].set([v for v in values if "Ablage übernehmen" in v][0])
                            seen.append(list(values))
                            frame._buttons[0].invoke()
                        elif len(seen) == 3:                   # Rückfrage: „Zurück“
                            frame._buttons[1].invoke()
                            return
                        app.after(50, answer)
                        return
                    app.after(50, answer)
                app.after(50, answer)
                app.sync_now("manual")
                deadline = time.time() + 15
                while time.time() < deadline and "syncmode" not in app.banners:
                    app.update()
                    time.sleep(0.02)
                self.assertIn("syncmode", app.banners, seen)
                question, options, confirm = seen[0], seen[1], seen[2]
                self.assertIn("Achtung", question)
                self.assertIn("Dieser PC: 1 Dateien", question)
                self.assertTrue(options[0].startswith("Diesen PC hochladen") and "(empfohlen)" in options[0], options)
                self.assertIn("Wirklich die Ablage übernehmen", confirm)
                self.assertIn("scale = 1.5", mine.read_text(encoding="utf-8"), "nichts überschrieben")
                self.assertTrue(app._sync_need_mode)
            finally:
                for job in app.tk.splitlist(app.tk.call("after", "info")):
                    app.after_cancel(job)
                app.destroy()
                if old_cfg is not None:
                    lzconfig.CONFIG_FILE.write_bytes(old_cfg)
                lzconfig._LAST_SAVED.clear()
