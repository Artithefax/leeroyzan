"""Nur für eine Sichtprüfung in der CI (wird wieder entfernt): Seite Hotfixes mit nachgebauten Daten zeigen."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="lz-shot-")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import hotfix_fixture as F  # noqa: E402
import leeroy.api as lz  # noqa: E402
import leeroy.ui.hotfixes as P  # noqa: E402
from leeroy import hotfixes as H  # noqa: E402
from test_hotfixes import FakeBlizzard  # noqa: E402

lz.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
lz.CONFIG_FILE.write_text(json.dumps({"language": "de", "check_on_start": False, "self_update_mode": "off",
                                      "test_autosync": False, "window": "1280x800+0+0"}), encoding="utf-8")
live = {}


def fetch(aid, lang):
    if os.environ.get("LIVE"):
        if (aid, lang) not in live:
            live[(aid, lang)] = H.fetch_article(aid, lang)
        return live[(aid, lang)]
    return H.fetch_article(aid, lang, opener=FakeBlizzard({"de": F.PAGE_DE, "en": F.PAGE_EN_AHEAD}[lang]))


P.fetch_article = fetch
P.remote_articles = lambda: []
app = lz.App()


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def shot(name):
    pump(0.5)
    name = ("live-" if os.environ.get("LIVE") else "fix-") + name
    subprocess.run(["import", "-window", "root", str(ROOT / "shots" / name)], check=False)


(ROOT / "shots").mkdir(exist_ok=True)
app.show_page("hotfixes")
pump(4)
key = ("24315281", "de")
if os.environ.get("LIVE"):
    # Neues vortäuschen: den ältesten Tag als „bekannt“ weglassen
    rec = app._hf_recs[key]
    snap = H.snapshot(rec)
    snap.pop(rec["days"][0]["iso"], None)
    app.cfg["hotfix_known"] = {"24315281-de": snap}
    app.show_page("addons")
    app.show_page("hotfixes")
    pump(1)
shot("1-alle-tage.png")
app.hf_tv.selection_set("d0")
shot("2-ein-tag.png")
app.hf_tv.selection_set("all")
app.hf_q_var.set("druide")
pump(0.6)
shot("3-suche.png")
app.hf_q_var.set("")
app.show_page("settings")
shot("4-einstellungen.png")
app.destroy()
