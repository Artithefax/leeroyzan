"""Sync zwischen PCs: Leeroyzan-Daten, Leeroylink-Daten, Addon-Daten (WTF) und die Addon-Liste.

Ein Abgleich (sync_once):
  1. Eigene Dateien einsammeln (Prüfsummen; unveränderte Dateien aus dem Zwischenspeicher nach Größe und Zeit).
  2. Die Gerätedateien aller PCs lesen: Je Pfad gilt der neueste Eintrag als Stand der Ablage.
  3. Je Pfad ein Dreiwegevergleich mit dem Stand des letzten Abgleichs auf diesem PC (Basis):
       nur hier geändert  -> hochladen
       nur dort geändert  -> holen (die alte Fassung kommt vorher nach Leeroyzan-Data\\sync\\vorher)
       auf beiden PCs     -> zusammenführen (Sitzungen, Leeroylink, AH-Preise, gelöschte Sitzungen),
                             sonst gewinnt die neuere Datei; die andere landet ebenfalls in „vorher“.
  4. Die eigene Gerätedatei schreiben und die Basis merken.

WoW-Dateien (WTF) gleicht Leeroyzan nur ab, solange WoW nicht läuft – WoW schreibt sie beim Ausloggen neu und würde
alles, was Leeroyzan dazwischen hineinlegt, wieder überschreiben.
"""
from __future__ import annotations

import copy
import io
import json
import os
import re
import shutil
import time
import zipfile
from datetime import datetime
from pathlib import Path

from .config import config_dir, log
from .lua import LINK_ADDON, LINK_DB, OLD_LINK_ADDON, LuaParseError, dump_lua_savedvariables, parse_lua_savedvariables
from .races import merge_races
from .syncstore import MissingObject, StoreError, sha256

SYNC_FORMAT = 1
CATEGORIES = ("leeroyzan", "leeroylink", "addondata", "addons")
WTF_CATEGORIES = ("leeroylink", "addondata")
# Einstellungen, die zwischen PCs mitwandern (alles andere – Pfade, Fenster, Schlüssel – bleibt je PC)
CONFIG_KEYS = ("sets", "held", "builds", "wowhead_favs", "stat_templates", "sess_template", "waypoints", "day_start",
               "quest_guide")
LZ_DIRS = ("sessions", "guides", "ah_shared")       # Ordner in Leeroyzan-Data
MAX_FILE = 80 * 1024 * 1024                          # größere Dateien bleiben außen vor
MAX_PACK = 50 * 1024 * 1024                          # Addons ohne Quelle bis zu dieser Größe mitschicken
TOMBSTONE_DAYS = 90
BACKUP_DAYS = 14
GC_EVERY = 86400
HEARTBEAT = 6 * 3600
RETRY_INSTALL = 86400
EPS = 0.001
FLAVOR_RE = re.compile(r"^_[a-z0-9_]+_$", re.IGNORECASE)
SKIP_SUFFIXES = (".tmp", ".bak", ".old", ".lzsync")
LINK_SESSIONS_MAX = 30
LINK_LOOT_MAX = 500
LINK_PRICE_HIST = 40


# --------------------------------------------------------------------------- #
# Zustand dieses PCs
# --------------------------------------------------------------------------- #

def sync_dir() -> Path:
    return config_dir() / "sync"


def state_file() -> Path:
    return sync_dir() / "state.json"


def load_state(device: str) -> dict:
    """Der Zustand gehört zu diesem PC: Stammt er von einem anderen (portabler Ordner kopiert), fängt er neu an."""
    try:
        st = json.loads(state_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    if not isinstance(st, dict) or st.get("device") != device:
        if isinstance(st, dict) and st.get("device"):
            log.info("Sync: Zustand stammt von einem anderen PC – dieser PC beginnt neu")
        st = {"device": device}
    for key, empty in (("base", {}), ("seen", {}), ("own", {}), ("last", {}), ("packs", {}), ("tries", {}),
                       ("addon_base", {})):
        if not isinstance(st.get(key), dict):
            st[key] = empty
    return st


def save_state(st: dict) -> None:
    sync_dir().mkdir(parents=True, exist_ok=True)
    tmp = state_file().with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, state_file())


def reset_store_state(st: dict, store_id: str) -> None:
    """Andere Ablage: Basis und eigene Gerätedatei gelten nicht mehr (Prüfsummen und Pakete schon)."""
    st["store"] = store_id
    st["base"], st["own"], st["addon_base"], st["tries"] = {}, {}, {}, {}
    st.pop("gc_at", None)
    st.pop("mode", None)


# --------------------------------------------------------------------------- #
# Pfade: Ablage <-> dieser PC
# --------------------------------------------------------------------------- #

def path_category(p: str) -> str:
    if p.startswith("lz/"):
        return "leeroyzan"
    if p.startswith("wtf/"):
        return "leeroylink" if p.rsplit("/", 1)[-1].lower() == f"{LINK_ADDON.lower()}.lua" else "addondata"
    return ""


def _safe_parts(rel: str) -> list[str] | None:
    parts = rel.split("/")
    if any(not x or x in (".", "..") or any(c in x for c in ':\\*?"<>|') or x != x.strip() for x in parts):
        return None
    return parts


def local_target(p: str, root: str) -> tuple[str, object] | None:
    """Wohin ein Pfad der Ablage auf diesem PC gehört: ("config", Schlüssel) oder ("file", Pfad). None = gehört
    nicht hierher (unbekannter Bereich, Spielversion hier nicht installiert)."""
    parts = _safe_parts(p)
    if not parts or len(parts) < 3:
        return None
    if parts[0] == "lz":
        if parts[1] == "config" and len(parts) == 3 and parts[2].endswith(".json"):
            key = parts[2][:-5]
            return ("config", key) if key in CONFIG_KEYS else None
        if parts[1] in LZ_DIRS:
            return "file", config_dir().joinpath(*parts[1:])
        return None
    if parts[0] == "wtf" and root and FLAVOR_RE.match(parts[1]) and len(parts) >= 5 and parts[2] == "Account":
        game = Path(root) / parts[1]
        if not game.is_dir():
            return None
        return "file", game.joinpath("WTF", *parts[2:])
    return None


def wtf_files(root: str, flavor: str):
    """(Pfad in der Ablage, Datei) aller WTF-Dateien, die mitwandern: SavedVariables (Account und Charakter) und die
    Addon-Auswahl je Charakter (AddOns.txt). Grafik- und Tasteneinstellungen bleiben je PC."""
    base = Path(root) / flavor / "WTF" / "Account"
    if not base.is_dir():
        return
    pre = f"wtf/{flavor}/Account"
    for acc in sorted(base.iterdir()):
        if not acc.is_dir():
            continue
        sv = acc / "SavedVariables"
        for f in sorted(sv.glob("*.lua")) if sv.is_dir() else []:
            if f.is_file():
                yield f"{pre}/{acc.name}/SavedVariables/{f.name}", f
        for realm in sorted(acc.iterdir()):
            if not realm.is_dir() or realm.name == "SavedVariables":
                continue
            for char in sorted(realm.iterdir()):
                if not char.is_dir():
                    continue
                svc = char / "SavedVariables"
                for f in sorted(svc.glob("*.lua")) if svc.is_dir() else []:
                    if f.is_file():
                        yield f"{pre}/{acc.name}/{realm.name}/{char.name}/SavedVariables/{f.name}", f
                at = char / "AddOns.txt"
                if at.is_file():
                    yield f"{pre}/{acc.name}/{realm.name}/{char.name}/AddOns.txt", at


def config_bytes(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def collect_local(st: dict, root: str, flavors: list[str], scope: set[str], config: dict,
                  skipped: list | None = None) -> dict[str, dict]:
    """{Pfad: {"h", "t", "s", "abs" | "cfg"}} aller Dateien dieses PCs in den gewählten Bereichen."""
    out: dict[str, dict] = {}
    seen = st["seen"]

    def add(p: str, f: Path) -> None:
        try:
            s = f.stat()
        except OSError:
            return
        if s.st_size > MAX_FILE:
            if skipped is not None:
                skipped.append((p, "big"))
            return
        c = seen.get(p)
        if isinstance(c, list) and len(c) == 3 and c[0] == s.st_size and c[1] == s.st_mtime_ns:
            h = c[2]
        else:
            try:
                h = sha256(f.read_bytes())
            except OSError:
                return
            seen[p] = [s.st_size, s.st_mtime_ns, h]
        out[p] = {"h": h, "t": round(s.st_mtime, 3), "s": s.st_size, "abs": f}

    if "leeroyzan" in scope:
        for d in LZ_DIRS:
            base = config_dir() / d
            for f in sorted(base.rglob("*")) if base.is_dir() else []:
                if f.is_file() and not f.name.endswith(SKIP_SUFFIXES):
                    add("lz/" + f.relative_to(config_dir()).as_posix(), f)
        for key in CONFIG_KEYS:
            if key in config and config[key] not in (None, "", [], {}):
                data = config_bytes(config[key])
                out[f"lz/config/{key}.json"] = {"h": sha256(data), "t": 0.0, "s": len(data), "cfg": key, "data": data}
    if root and any(c in scope for c in WTF_CATEGORIES):
        for flavor in flavors:
            for p, f in wtf_files(root, flavor):
                if path_category(p) in scope:
                    add(p, f)
    alive = set(out)
    for p in [p for p in seen if p not in alive and path_category(p) in scope]:
        del seen[p]
    return out


# --------------------------------------------------------------------------- #
# Stand der Ablage
# --------------------------------------------------------------------------- #

def remote_view(manifests: dict[str, dict]) -> dict[str, dict]:
    """Je Pfad der neueste Eintrag über alle PCs: {"h" (None = gelöscht), "t", "dev"}."""
    best: dict[str, tuple] = {}
    for dev, m in manifests.items():
        for p, e in (m.get("files") or {}).items():
            if isinstance(e, dict) and isinstance(e.get("h"), str):
                cand = (float(e.get("t") or 0), 1, dev, e["h"], int(e.get("s") or 0))
                if p not in best or cand[:3] > best[p][:3]:
                    best[p] = cand
        for p, t in (m.get("gone") or {}).items():
            cand = (float(t or 0), 0, dev, None, 0)
            if p not in best or cand[:3] > best[p][:3]:
                best[p] = cand
    return {p: {"t": c[0], "dev": c[2], "h": c[3], "s": c[4]} for p, c in best.items()}


def decide(local: str | None, remote: str | None, base: str | None) -> str:
    """Dreiwegevergleich je Pfad: same | pull | push | conflict."""
    if local == remote:
        return "same"
    if local == base:
        return "pull"
    if remote == base:
        return "push"
    return "conflict"


# --------------------------------------------------------------------------- #
# Zusammenführen, wenn eine Datei auf zwei PCs geändert wurde
# --------------------------------------------------------------------------- #

def _merge_lines(a: bytes, b: bytes) -> bytes:
    lines = {x.strip() for x in (a + b"\n" + b).decode("utf-8", "replace").splitlines() if x.strip()}
    return ("\n".join(sorted(lines)) + "\n").encode("utf-8")


def _merge_session(a: bytes, b: bytes) -> bytes | None:
    try:
        x, y = json.loads(a), json.loads(b)
    except ValueError:
        return None

    def rank(s):
        return (int(s.get("saved") or 0), int(s.get("played") or 0), int(s.get("imported") or 0)) \
            if isinstance(s, dict) else (-1,)
    return a if rank(x) >= rank(y) else b


def _merge_prices(a: bytes, b: bytes) -> bytes | None:
    """AH-Preise von Freunden: je Gegenstand gilt der neueste Preis, Importe werden vereint."""
    try:
        x, y = json.loads(a), json.loads(b)
    except ValueError:
        return None
    if not (isinstance(x, dict) and isinstance(y, dict)):
        return None
    out = copy.deepcopy(x)
    realms = out.setdefault("realms", {})
    for realm, items in (y.get("realms") or {}).items():
        cur = realms.setdefault(realm, {})
        for k, v in (items or {}).items():
            old = cur.get(k)
            try:
                if old is None or float(v[1]) > float(old[1]):
                    cur[k] = v
            except (TypeError, ValueError, IndexError):
                continue
    seen, imports = set(), []
    for e in list(x.get("imports") or []) + list(y.get("imports") or []):
        key = json.dumps(e, sort_keys=True)
        if key not in seen:
            seen.add(key)
            imports.append(e)
    imports.sort(key=lambda e: float(e.get("at") or 0) if isinstance(e, dict) else 0)
    out["imports"] = imports[-200:]
    return json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _merge_char(a, b):
    """Ein Charakter auf zwei PCs: Der zuletzt gespielte Stand gilt (Taschen, Bank, Gold sind Momentaufnahmen);
    gelernte Rezepte und Abklingzeiten kommen zusammen, Zähler nehmen den größeren Wert."""
    if not isinstance(a, dict):
        return copy.deepcopy(b)
    if not isinstance(b, dict):
        return copy.deepcopy(a)
    new, old = (b, a) if _num(b.get("lastSeen")) >= _num(a.get("lastSeen")) else (a, b)
    out = copy.deepcopy(new)
    for k in ("recipes", "cooldowns"):
        if isinstance(old.get(k), dict):
            merged = copy.deepcopy(old[k])
            merged.update(out.get(k) if isinstance(out.get(k), dict) else {})
            out[k] = merged
    lo, ln = old.get("leeroy"), out.get("leeroy")
    if isinstance(lo, dict) and isinstance(ln, dict):
        for k in ("deaths", "pullDeaths", "last"):
            if k in ln or k in lo:
                ln[k] = max(_num(ln.get(k)), _num(lo.get(k)))
                if float(ln[k]).is_integer():
                    ln[k] = int(ln[k])
        zones = dict(lo.get("byZone") or {}) if isinstance(lo.get("byZone"), dict) else {}
        for z, n in (ln.get("byZone") or {}).items() if isinstance(ln.get("byZone"), dict) else []:
            zones[z] = max(_num(zones.get(z)), _num(n))
        if zones:
            ln["byZone"] = {z: int(n) if float(n).is_integer() else n for z, n in zones.items()}
    for k in ("lastSeen", "scannedAt"):
        if k in old or k in out:
            out[k] = max(_num(old.get(k)), _num(out.get(k)))
            if float(out[k]).is_integer():
                out[k] = int(out[k])
    return out


def _as_list(v) -> list:
    if isinstance(v, list):
        return v
    if isinstance(v, dict):
        return [v[k] for k in sorted(v, key=lambda x: (not isinstance(x, int), str(x)))]
    return []


def merge_link_db(a: dict, b: dict, a_newer: bool) -> dict:
    """Zwei Fassungen von LeeroylinkDB vereinen: Charaktere je nach letztem Spielen, Sitzungen, Beute-Tagebuch und
    Preise vereint; alles andere (Einstellungen, Fehlerlog, Wunschliste) aus der neueren Datei."""
    new, old = (a, b) if a_newer else (b, a)
    out = copy.deepcopy(new)
    chars = {}
    oc = old.get("chars") if isinstance(old.get("chars"), dict) else {}
    nc = new.get("chars") if isinstance(new.get("chars"), dict) else {}
    for key in list(oc) + [k for k in nc if k not in oc]:
        chars[key] = _merge_char(oc.get(key), nc.get(key)) if key in oc and key in nc else copy.deepcopy(
            nc.get(key, oc.get(key)))
    if chars:
        out["chars"] = chars
    go = old.get("global") if isinstance(old.get("global"), dict) else {}
    gn = out.get("global") if isinstance(out.get("global"), dict) else None
    if gn is None:
        if go:
            out["global"] = copy.deepcopy(go)
        return out
    # Sitzungen: je ID die weiter fortgeschrittene, die neuesten LINK_SESSIONS_MAX
    sess = {}
    for s in _as_list(go.get("sessionLog")) + _as_list(gn.get("sessionLog")):
        if not isinstance(s, dict):
            continue
        sid = str(s.get("id") or f"{s.get('char')}:{s.get('start')}")
        cur = sess.get(sid)
        if cur is None or (_num(s.get("saved")), _num(s.get("played"))) >= (_num(cur.get("saved")), _num(cur.get("played"))):
            sess[sid] = copy.deepcopy(s)
    if sess:
        gn["sessionLog"] = sorted(sess.values(), key=lambda s: _num(s.get("start")))[-LINK_SESSIONS_MAX:]
    # Beute-Tagebuch
    loot, seen = [], set()
    for e in _as_list(go.get("loot")) + _as_list(gn.get("loot")):
        if not isinstance(e, dict):
            continue
        key = (e.get("t"), e.get("item"), e.get("char"), e.get("who"), e.get("n"))
        if key not in seen:
            seen.add(key)
            loot.append(copy.deepcopy(e))
    if loot:
        gn["loot"] = sorted(loot, key=lambda e: _num(e.get("t")))[-LINK_LOOT_MAX:]
    # Preise aus dem Auktionshaus: je Gegenstand der neueste, Verläufe vereint
    po = go.get("prices") if isinstance(go.get("prices"), dict) else {}
    pn = gn.get("prices") if isinstance(gn.get("prices"), dict) else None
    if po and pn is not None:
        for item, eo in po.items():
            en = pn.get(item)
            if not isinstance(en, dict):
                pn[item] = copy.deepcopy(eo)
                continue
            if not isinstance(eo, dict):
                continue
            hist, keys = [], set()
            for x in _as_list(eo.get("hist")) + _as_list(en.get("hist")):
                if isinstance(x, dict) and (x.get("t"), x.get("p")) not in keys:
                    keys.add((x.get("t"), x.get("p")))
                    hist.append(copy.deepcopy(x))
            top = copy.deepcopy(en if _num(en.get("t")) >= _num(eo.get("t")) else eo)
            top["hist"] = sorted(hist, key=lambda x: _num(x.get("t")))[-LINK_PRICE_HIST:]
            pn[item] = top
    # Levelrennen: je Teilnehmer die neuere Meldung
    if isinstance(go.get("races"), (dict, list)) and go.get("races"):
        gn["races"] = merge_races(gn.get("races") if isinstance(gn.get("races"), (dict, list)) else {}, go["races"])
    # Namen, die ein Charakter früher hatte (Name-Forever -> Name-Realm)
    if isinstance(go.get("charAliases"), dict):
        aliases = copy.deepcopy(go["charAliases"])
        aliases.update(gn.get("charAliases") if isinstance(gn.get("charAliases"), dict) else {})
        gn["charAliases"] = aliases
    return out


def _merge_link_file(a: bytes, b: bytes, a_newer: bool) -> bytes | None:
    try:
        va = parse_lua_savedvariables(a.decode("utf-8", "replace"))
        vb = parse_lua_savedvariables(b.decode("utf-8", "replace"))
    except LuaParseError as e:
        log.warning("Sync: Leeroylink-Daten nicht lesbar, die neuere Datei gilt: %s", e)
        return None
    da, db = va.get(LINK_DB), vb.get(LINK_DB)
    if not (isinstance(da, dict) and isinstance(db, dict)):
        return None
    out = dict(va if a_newer else vb)
    for k, v in (vb if a_newer else va).items():
        out.setdefault(k, v)
    out[LINK_DB] = merge_link_db(da, db, a_newer)
    return dump_lua_savedvariables(out).encode("utf-8")


def merge_contents(p: str, local: bytes, t_local: float, remote: bytes, t_remote: float) -> bytes | None:
    """Führt zwei Fassungen zusammen, wo das geht – sonst None (dann gilt die neuere Datei)."""
    name = p.rsplit("/", 1)[-1]
    if p.startswith("lz/sessions/") and name == "deleted.txt":
        return _merge_lines(local, remote)
    if p.startswith("lz/sessions/") and name.endswith(".json"):
        return _merge_session(local, remote)
    if p.startswith("lz/ah_shared/") and name.endswith(".json"):
        return _merge_prices(local, remote)
    if path_category(p) == "leeroylink":
        return _merge_link_file(local, remote, t_local >= t_remote)
    return None


# --------------------------------------------------------------------------- #
# Addon-Liste: welche Addons auf welchem PC installiert sind
# --------------------------------------------------------------------------- #

def source_entry(sid: str, src: dict) -> dict | None:
    """Eintrag wie in einer Download-Liste (sharing.build_list), ohne feste Datei: der andere PC lädt das Neueste."""
    if src.get("type") == "curseforge":
        if type(src.get("mod_id")) is not int:
            return None
        return {"t": "c", "i": src["mod_id"], "n": str(src.get("name", "")), "s": str(src.get("slug", ""))}
    e = {"t": "g", "r": sid}
    if src.get("asset_key"):
        e["k"] = src["asset_key"]
    return e


def addon_inventory(addons: list[tuple[str, str, Path]], sources: dict) -> dict[str, dict]:
    """{Schlüssel: {"e" (Quelle), "d" (Ordner), "dir" (nur Pakete)}} der installierten Addons dieser Spielversion.
    Schlüssel: c:<CurseForge-ID>, g:<owner/repo> oder p:<Ordner> für Addons ohne Quelle (die reisen als Paket)."""
    names = {n for n, _, _ in addons}
    by_name = {n.lower(): (n, path) for n, _, path in addons}
    out: dict[str, dict] = {}
    linked: set[str] = set()
    for sid, src in sources.items():
        folders = sorted(set(src.get("folders", [])) & names)
        if not folders:
            continue
        e = source_entry(sid, src)
        if e is None:
            continue
        linked |= set(folders)
        key = f"c:{e['i']}" if e["t"] == "c" else f"g:{sid.lower()}"
        out[key] = {"e": e, "d": folders}
    skip = {LINK_ADDON.lower(), OLD_LINK_ADDON.lower()}
    for low, (name, path) in by_name.items():
        if name in linked or low in skip or name.startswith("."):
            continue
        out[f"p:{name}"] = {"e": None, "d": [name], "dir": path}
    return out


def folder_fingerprint(folder: Path) -> tuple[str, int]:
    """Schneller Fingerabdruck eines Addon-Ordners (Dateinamen, Größen, Zeiten) und seine Größe."""
    rows, size = [], 0
    for f in sorted(folder.rglob("*")):
        if f.is_file():
            s = f.stat()
            size += s.st_size
            rows.append(f"{f.relative_to(folder).as_posix()}|{s.st_size}|{s.st_mtime_ns}")
    return sha256("\n".join(rows).encode("utf-8")), size


def zip_folder(folder: Path) -> bytes:
    """ZIP eines Addon-Ordners mit festen Zeitstempeln – gleicher Inhalt, gleiche Bytes."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                info = zipfile.ZipInfo(f"{folder.name}/{f.relative_to(folder).as_posix()}", (1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                zf.writestr(info, f.read_bytes())
    return buf.getvalue()


def update_addon_record(prev: dict, inv: dict, now: float) -> dict:
    """Eigene Addon-Liste fortschreiben: t = seit wann installiert, x = wann entfernt (0 = installiert)."""
    rec = {}
    for key, v in inv.items():
        p = prev.get(key) if isinstance(prev.get(key), dict) else {}
        t = p.get("t") if p and not p.get("x") else now
        r = {"d": v["d"], "t": t or now, "x": 0}
        if v.get("e"):
            r["e"] = v["e"]
        if v.get("h"):
            r["h"], r["z"] = v["h"], v.get("z", 0)
        rec[key] = r
    for key, p in prev.items():
        if key not in inv and isinstance(p, dict):
            x = p.get("x") or now
            if now - x < TOMBSTONE_DAYS * 86400:
                rec[key] = {**p, "x": x}
    return rec


def missing_addons(manifests: dict[str, dict], me: str, flavor: str, inv: dict, installed: set[str]) -> list[dict]:
    """Addons, die ein anderer PC installiert hat (und nach dem letzten Entfernen irgendwo), hier aber fehlen."""
    events: dict[str, dict] = {}
    for dev, m in manifests.items():
        rec = ((m.get("addons") or {}).get(flavor) or {})
        for key, r in rec.items():
            if not isinstance(r, dict):
                continue
            ev = events.setdefault(key, {"add": 0.0, "rem": 0.0, "r": None, "dev": ""})
            if r.get("x"):
                ev["rem"] = max(ev["rem"], _num(r["x"]))
            elif dev != me and _num(r.get("t")) >= ev["add"]:
                ev.update(add=_num(r.get("t")), r=r, dev=dev)
    low = {n.lower() for n in installed}
    out = []
    for key, ev in sorted(events.items()):
        r = ev["r"]
        if not r or key in inv or ev["rem"] >= ev["add"]:
            continue
        if any(str(d).lower() in low for d in r.get("d", [])):
            continue
        if not r.get("e") and not r.get("h"):
            continue
        out.append({"key": key, "e": r.get("e"), "d": list(r.get("d", [])), "h": r.get("h", ""), "z": r.get("z", 0),
                    "from": (manifests.get(ev["dev"]) or {}).get("name") or ev["dev"]})
    return out


# --------------------------------------------------------------------------- #
# Vorherige Fassungen sichern
# --------------------------------------------------------------------------- #

class Backup:
    """Was ein Abgleich überschreibt (oder verwirft), landet in Leeroyzan-Data\\sync\\vorher\\<Zeit>."""

    def __init__(self, now: float):
        self.dir = sync_dir() / "vorher" / datetime.fromtimestamp(now).strftime("%Y%m%d-%H%M%S")
        self.used = False

    def keep_file(self, p: str, src: Path) -> None:
        try:
            if src.is_file():
                dest = self.dir.joinpath(*p.split("/"))
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
                self.used = True
        except OSError as e:
            log.warning("Sync: Sicherung von %s fehlgeschlagen: %s", p, e)

    def keep_bytes(self, p: str, data: bytes, origin: str) -> None:
        try:
            safe = re.sub(r"[^\w.-]+", "_", origin)[:40] or "PC"
            dest = self.dir.joinpath(f"_von_{safe}", *p.split("/"))
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            self.used = True
        except OSError as e:
            log.warning("Sync: Sicherung von %s fehlgeschlagen: %s", p, e)


def prune_backups(now: float | None = None, days: int = BACKUP_DAYS, keep_min: int = 3) -> int:
    base = sync_dir() / "vorher"
    if not base.is_dir():
        return 0
    now = now or time.time()
    dirs = sorted((d for d in base.iterdir() if d.is_dir()), key=lambda d: d.name)
    removed = 0
    for d in dirs[:-keep_min] if len(dirs) > keep_min else []:
        try:
            if now - d.stat().st_mtime > days * 86400:
                shutil.rmtree(d)
                removed += 1
        except OSError:
            pass
    return removed


def _write_file(dest: Path, data: bytes, t: float) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".lzsync")
    tmp.write_bytes(data)
    os.replace(tmp, dest)
    if t > 0:
        try:
            os.utime(dest, (t, t))
        except OSError:
            pass


# --------------------------------------------------------------------------- #
# Ein Abgleich
# --------------------------------------------------------------------------- #

def store_others(manifests: dict[str, dict], me: str) -> list[dict]:
    """Die anderen PCs in der Ablage: [{"id", "name", "updated"}], zuletzt aktive zuerst."""
    out = [{"id": d, "name": m.get("name") or d, "updated": _num(m.get("updated"))}
           for d, m in manifests.items() if d != me]
    return sorted(out, key=lambda x: -x["updated"])


def data_summary(files: dict[str, dict]) -> dict:
    """Wie viel eine Seite hat: Dateien (ohne Einstellungen), Bytes und die neueste Änderung – für die Frage beim
    ersten Einstieg, damit ein PC mit viel Daten nicht vom fast leeren anderen überschrieben wird."""
    rows = [e for p, e in files.items() if not p.startswith("lz/config/")]
    wtf = [e for p, e in files.items() if p.startswith("wtf/")]
    return {"files": len(rows), "bytes": sum(int(e.get("s") or 0) for e in rows),
            "wtf_bytes": sum(int(e.get("s") or 0) for e in wtf),
            "newest": max((_num(e.get("t")) for e in rows), default=0.0)}


def richer_side(mine: dict, theirs: dict) -> str:
    """'mine', 'theirs' oder '' (ähnlich viel): welche Seite deutlich mehr Spieldaten hat."""
    a, b = int(mine.get("bytes") or 0), int(theirs.get("bytes") or 0)
    if a and not b or a > 2 * b and a - b > 16 * 1024:
        return "mine"
    if b and not a or b > 2 * a and b - a > 16 * 1024:
        return "theirs"
    return ""


def sync_once(store, *, device: str, name: str, root: str, flavors: list[str], cats: set[str], config: dict,
              flavor: str = "", inventory: dict | None = None, installed: set[str] | None = None,
              wtf_ok: bool = True, wow_running=lambda: False, mode: str | None = None, app_version: str = "",
              now: float | None = None) -> dict:
    """Gleicht diesen PC mit der Ablage ab. Ergebnis für die Oberfläche (siehe res unten). Bei der ersten Verbindung
    mit einer Ablage, in der schon andere PCs liegen, kommt {"need_mode": True, ...} zurück, ohne etwas zu ändern –
    dann entscheidet der Nutzer: remote (Stand der Ablage übernehmen), local (diesen PC hochladen) oder newest."""
    now = now or time.time()
    res = {"pulled": [], "pushed": [], "merged": [], "conflicts": [], "deleted": [], "skipped": [], "config": {},
           "missing": [], "removed_elsewhere": [], "others": [], "need_mode": False, "wtf_changed": False,
           "lz_changed": False, "errors": [], "store": store.label(), "at": now}
    info = store.open(create=True)
    res["store"] = store.label()
    st = load_state(device)
    if st.get("store") != info.get("id"):
        reset_store_state(st, info.get("id"))
    manifests = store.manifests()
    res["others"] = store_others(manifests, device)
    first = not st["base"] and not st["own"]
    if first and res["others"] and mode not in ("remote", "local", "newest"):
        res["need_mode"] = True                 # erst fragen – dafür zeigen, wie viel jede Seite hat
        cats_ = {c for c in cats if c in CATEGORIES}
        scope_ = {c for c in cats_ if c not in WTF_CATEGORIES or (wtf_ok and root)}
        mine = collect_local(st, root, flavors, scope_, config)
        theirs = {p: r for p, r in remote_view(manifests).items()
                  if r["h"] and path_category(p) in scope_ and local_target(p, root) is not None}
        res["mine"], res["theirs"] = data_summary(mine), data_summary(theirs)
        return res
    if not first:
        mode = "newest"
    cats = {c for c in cats if c in CATEGORIES}
    scope = {c for c in cats if c not in WTF_CATEGORIES or (wtf_ok and root)}
    local = collect_local(st, root, flavors, scope, config, res["skipped"])
    remote = remote_view(manifests)
    prev_own = st["own"] if isinstance(st.get("own"), dict) else {}
    prev_files = prev_own.get("files") if isinstance(prev_own.get("files"), dict) else {}
    prev_gone = prev_own.get("gone") if isinstance(prev_own.get("gone"), dict) else {}
    base = st["base"]
    files: dict[str, dict] = {}
    gone: dict[str, float] = {}
    backup = Backup(now)
    names = {d: (m.get("name") or d) for d, m in manifests.items()}

    def keep_previous(p: str) -> None:
        if p in prev_files:
            files[p] = prev_files[p]
        elif p in prev_gone:
            gone[p] = prev_gone[p]

    def get_remote(p: str, r: dict) -> bytes | None:
        try:
            return store.get(r["h"])
        except MissingObject:
            res["skipped"].append((p, "missing"))
            return None

    def read_local(p: str, lo: dict) -> bytes | None:
        if "data" in lo:
            return lo["data"]
        try:
            data = lo["abs"].read_bytes()
        except OSError:
            res["skipped"].append((p, "read"))
            return None
        if sha256(data) != lo["h"]:              # gerade geändert: mit dem neuen Inhalt weiter
            lo["h"] = sha256(data)
        return data

    def write_local(p: str, data: bytes, t: float) -> bool:
        target = local_target(p, root)
        if target is None:
            res["skipped"].append((p, "foreign"))
            return False
        kind, where = target
        if kind == "config":
            try:
                res["config"][where] = json.loads(data)
            except ValueError:
                res["skipped"].append((p, "bad"))
                return False
            return True
        if path_category(p) in WTF_CATEGORIES:
            if wow_running():
                res["skipped"].append((p, "wow"))
                return False
            res["wtf_changed"] = True
        else:
            res["lz_changed"] = True
        lo = local.get(p)
        if lo and lo.get("abs"):
            backup.keep_file(p, lo["abs"])
        try:
            _write_file(where, data, t)
        except OSError as e:
            res["errors"].append(f"{p}: {e}")
            return False
        try:
            s = where.stat()
            st["seen"][p] = [s.st_size, s.st_mtime_ns, sha256(data)]
        except OSError:
            pass
        return True

    def delete_local(p: str) -> bool:
        lo = local.get(p)
        if not lo:
            return True
        if lo.get("cfg"):
            res["config"][lo["cfg"]] = None      # auf dem anderen PC geleert: hier auch
            return True
        if path_category(p) in WTF_CATEGORIES:
            return False                         # WoW-Dateien nie löschen
        backup.keep_file(p, lo["abs"])
        try:
            lo["abs"].unlink()
        except OSError as e:
            res["errors"].append(f"{p}: {e}")
            return False
        st["seen"].pop(p, None)
        res["lz_changed"] = True
        return True

    def push(p: str, h: str, data: bytes, t: float, r: dict | None) -> None:
        store.put(h, data)
        files[p] = {"h": h, "t": round(max(t, (r["t"] + EPS) if r else 0), 3), "s": len(data)}
        base[p] = h
        res["pushed"].append(p)

    paths = set(local) | {p for p in remote if path_category(p) in scope} | {p for p in base if path_category(p) in scope}
    for p in sorted(paths):
        cat = path_category(p)
        if cat not in scope or local_target(p, root) is None and p not in local:
            keep_previous(p)
            continue
        lo, r = local.get(p), remote.get(p)
        L, R, B = (lo or {}).get("h"), (r or {}).get("h"), base.get(p)
        if lo:
            pf = prev_files.get(p)
            if isinstance(pf, dict) and pf.get("h") == L:       # seit dem letzten Abgleich unverändert
                lo["t"] = max(lo["t"], _num(pf.get("t")))
            elif lo.get("cfg"):                                   # Einstellungen haben keine Dateizeit
                lo["t"] = now
        action = decide(L, R, B)
        if action == "conflict":
            if L is None:
                action = "pull"
            elif R is None:
                action = "push"
            elif mode == "remote":
                action = "pull"
            elif mode == "local":
                action = "push"
        try:
            if action == "same":
                if L is not None:
                    files[p] = {"h": L, "t": round(max(lo["t"], r["t"] if r else 0), 3), "s": lo["s"]}
                    base[p] = L
                else:
                    base.pop(p, None)
                    if p in prev_gone:
                        gone[p] = prev_gone[p]
            elif action == "pull":
                if R is None:                       # dort gelöscht
                    if cat in WTF_CATEGORIES:       # WoW-Dateien bleiben hier, wandern aber nicht mehr mit
                        if L is not None:
                            base[p] = L
                        continue
                    if delete_local(p):
                        if L is not None:
                            res["deleted"].append(p)
                        base.pop(p, None)
                    else:
                        keep_previous(p)
                    continue
                data = get_remote(p, r)
                if data is None or not write_local(p, data, r["t"]):
                    keep_previous(p)
                    continue
                files[p] = {"h": R, "t": r["t"], "s": len(data)}
                base[p] = R
                res["pulled"].append((p, names.get(r["dev"], r["dev"])))
            elif action == "push":
                if L is None:                       # hier gelöscht: Löschmarke (andere PCs löschen nur Leeroyzan-Daten)
                    gone[p] = round(max(now, (r["t"] + EPS) if r else 0), 3)
                    base.pop(p, None)
                    res["pushed"].append(p)
                    continue
                data = read_local(p, lo)
                if data is None:
                    keep_previous(p)
                    continue
                push(p, lo["h"], data, lo["t"], r)
            else:                                   # auf beiden PCs geändert
                mine, theirs = read_local(p, lo), get_remote(p, r)
                if mine is None or theirs is None:
                    keep_previous(p)
                    continue
                merged = merge_contents(p, mine, lo["t"], theirs, r["t"])
                who = names.get(r["dev"], r["dev"])
                if merged is not None:
                    h = sha256(merged)
                    if h != lo["h"] and not write_local(p, merged, now):
                        keep_previous(p)
                        continue
                    if h == R:
                        files[p] = {"h": h, "t": r["t"], "s": len(merged)}
                        base[p] = h
                    else:
                        push(p, h, merged, now, r)
                        res["pushed"].remove(p)
                    res["merged"].append((p, who))
                elif lo["t"] >= r["t"]:             # die neuere Datei gewinnt, die andere wird aufbewahrt
                    backup.keep_bytes(p, theirs, who)
                    push(p, lo["h"], mine, lo["t"], r)
                    res["pushed"].remove(p)
                    res["conflicts"].append((p, "local", who))
                else:
                    if not write_local(p, theirs, r["t"]):
                        keep_previous(p)
                        continue
                    files[p] = {"h": R, "t": r["t"], "s": len(theirs)}
                    base[p] = R
                    res["conflicts"].append((p, "remote", who))
        except StoreError:
            raise
        except OSError as e:
            res["errors"].append(f"{p}: {e}")
            keep_previous(p)
    for p, t in prev_gone.items():                  # Löschmarken eine Weile weitertragen
        if p not in files and p not in gone and now - _num(t) < TOMBSTONE_DAYS * 86400 and path_category(p) in scope:
            gone[p] = t
    for p in set(prev_files) | set(prev_gone):      # gerade nicht abgeglichen (WoW läuft): Einträge stehen lassen
        if path_category(p) in cats and path_category(p) not in scope and p not in files and p not in gone:
            keep_previous(p)
    for p in list(base):
        if path_category(p) not in cats:            # abgewählte Bereiche vergessen
            del base[p]

    # ----- Addon-Liste ------------------------------------------------------------------ #
    addons_rec = copy.deepcopy(prev_own.get("addons") or {}) if isinstance(prev_own.get("addons"), dict) else {}
    if "addons" in cats and flavor and inventory is not None:
        packs = st["packs"]
        for key, v in inventory.items():
            if not key.startswith("p:") or not v.get("dir"):
                continue
            try:
                fp, size = folder_fingerprint(Path(v["dir"]))
                if size > MAX_PACK:
                    res["skipped"].append((key, "big"))
                    continue
                known = packs.get(key) if isinstance(packs.get(key), dict) else {}
                if known.get("fp") == fp and known.get("h") and store.has(known["h"]):
                    v["h"], v["z"] = known["h"], known.get("z", 0)
                    continue
                data = zip_folder(Path(v["dir"]))
                v["h"], v["z"] = sha256(data), len(data)
                store.put(v["h"], data)
                packs[key] = {"fp": fp, "h": v["h"], "z": v["z"]}
            except OSError as e:
                res["errors"].append(f"{key}: {e}")
        for key in [k for k in packs if k not in inventory]:
            del packs[key]
        addons_rec[flavor] = update_addon_record(addons_rec.get(flavor) or {}, inventory, now)
        if wtf_ok:
            tries = st["tries"]
            view = dict(manifests)                      # mit der eigenen, gerade fortgeschriebenen Liste
            view[device] = {**(manifests.get(device) or {}), "addons": addons_rec}
            for m in missing_addons(view, device, flavor, inventory, installed or set()):
                m["retry"] = now - _num(tries.get(m["key"])) < RETRY_INSTALL
                res["missing"].append(m)
            mine = addons_rec[flavor]
            for dev, m in manifests.items():
                if dev == device:
                    continue
                for key, r in ((m.get("addons") or {}).get(flavor) or {}).items():
                    if isinstance(r, dict) and r.get("x") and key in inventory \
                            and _num(r["x"]) > _num((mine.get(key) or {}).get("t")):
                        res["removed_elsewhere"].append({"key": key, "d": r.get("d", []), "from": names.get(dev, dev)})
    elif "addons" not in cats:
        addons_rec = {}

    # ----- Eigene Gerätedatei ----------------------------------------------------------- #
    own = {"format": SYNC_FORMAT, "device": device, "name": name, "app": app_version, "files": files, "gone": gone,
           "addons": addons_rec, "updated": prev_own.get("updated", now)}
    changed = any(own.get(k) != prev_own.get(k) for k in ("files", "gone", "addons", "name", "format"))
    if changed or now - _num(prev_own.get("updated")) > HEARTBEAT:
        own["updated"] = now
        store.put_manifest(device, own)
    all_manifests = dict(manifests)
    all_manifests[device] = own
    keep = set()
    for m in all_manifests.values():
        keep |= {e["h"] for e in (m.get("files") or {}).values() if isinstance(e, dict) and e.get("h")}
        for rec in (m.get("addons") or {}).values():
            keep |= {r["h"] for r in (rec or {}).values() if isinstance(r, dict) and r.get("h")}
    gc = now - _num(st.get("gc_at")) > GC_EVERY
    store.commit(f"Leeroyzan-Sync: {name}", keep=keep, gc=gc)
    if gc:
        st["gc_at"] = now
        prune_backups(now)
    st["own"] = own
    st["mode"] = None
    st["last"] = {"at": now, "pulled": len(res["pulled"]), "pushed": len(res["pushed"]),
                  "merged": len(res["merged"]), "conflicts": len(res["conflicts"]), "error": ""}
    save_state(st)
    res["backup"] = str(backup.dir) if backup.used else ""
    return res


def note_install_try(device: str, keys: list[str], now: float | None = None) -> None:
    """Merkt sich, dass diese Addons gerade installiert werden – kein neuer Versuch beim nächsten Abgleich."""
    st = load_state(device)
    for k in keys:
        st["tries"][k] = now or time.time()
    save_state(st)


def note_error(device: str, text: str) -> None:
    st = load_state(device)
    st["last"] = {**(st.get("last") or {}), "error": text, "error_at": time.time()}
    save_state(st)


def fetch_pack(store, h: str) -> bytes:
    store.open(create=False)
    return store.get(h)
