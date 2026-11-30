"""Nur für eine Sichtprüfung in der CI (wird wieder entfernt): Seite Berufe mit nachgebauten Daten."""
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
import leeroy.api as lz  # noqa: E402
import leeroy.ui.professions as UI  # noqa: E402
from leeroy import professions as P  # noqa: E402
from test_professions import fake_fetch  # noqa: E402

lz.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
lz.CONFIG_FILE.write_text(json.dumps({"language": "de", "check_on_start": False, "self_update_mode": "off",
                                      "test_autosync": False, "hotfix_autoload": False, "window": "1280x800+0+0",
                                      "prof_skill": 197}), encoding="utf-8")
UI.fetch_profession = lambda ed, lang, sk: P.fetch_profession(ed, lang, sk, fetch=fake_fetch)
UI.fetch_detail = lambda ed, lang, r: P.fetch_detail(ed, lang, r, fetch=fake_fetch)
app = lz.App()
app.link_state.setdefault("chars", {})["Rosa-Forever"] = {
    "name": "Rosa", "recipes": {"Schneiderei": {"rank": 215, "max": 225, "list": {"Rote Leinenrobe": {}}}}, "skills": []}


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def shot(name):
    pump(0.6)
    subprocess.run(["import", "-window", "root", str(ROOT / "shots" / name)], check=False)


(ROOT / "shots").mkdir(exist_ok=True)
app.show_page("professions")
pump(2)
app.pf_tv.selection_set("2389")
pump(2)
shot("p1-rezept.png")
app.pf_tv.selection_set("18402")
pump(2)
shot("p2-lehrer.png")
app.pf_skill_var.set("215")
app._pf_skill_changed()
app.pf_q_var.set("")
pump(0.5)
app.pf_tv.selection_set("1292977")
pump(1.5)
shot("p3-fertigkeit.png")
app.destroy()
