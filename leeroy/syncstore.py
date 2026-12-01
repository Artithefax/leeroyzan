"""Ablage für den Sync zwischen PCs: ein Ordner (OneDrive, Google Drive, Dropbox, NAS, USB-Stick) oder ein privates
GitHub-Repo. Beide speichern dasselbe:

    store.json                   Kennung der Ablage
    devices/<Gerät>.json         je PC: welche Dateien er hat (Prüfsumme, Zeit), was gelöscht wurde, seine Addons
    objects/ab/<sha256>.gz       Dateiinhalte, gzip, unveränderlich (der Name ist die Prüfsumme des Inhalts)

Jeder PC schreibt nur seine eigene Gerätedatei – zwei PCs kommen sich so nie in die Quere, auch wenn der Cloud-Dienst
eine Weile braucht. Inhalte heißen nach ihrer Prüfsumme: Was schon da ist, wird nicht noch einmal hochgeladen, und
eine erst halb angekommene Datei fällt beim Prüfen auf (dann beim nächsten Abgleich).
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import json
import os
import platform
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from .constants import USER_AGENT
from .github import open_url, parse_repo
from .i18n import tr

STORE_FORMAT = 1
STORE_DIR = "Leeroyzan-Sync"
DEVICE_RE = re.compile(r"^[0-9a-f]{16}$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
GC_MIN_AGE = 3 * 86400              # nicht mehr benutzte Inhalte erst nach drei Tagen löschen
SQUASH_DAYS = 14                    # GitHub: so lange reicht der Verlauf zurück, dann beginnt er neu (Repo bleibt klein)


class StoreError(Exception):
    """Die Ablage ist nicht erreichbar oder lehnt ab – mit einer Meldung für die Oberfläche."""


class MissingObject(StoreError):
    """Ein Inhalt fehlt noch oder ist unvollständig (Cloud-Dienst noch nicht fertig)."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pack(data: bytes) -> bytes:
    """gzip ohne Zeitstempel: Gleicher Inhalt ergibt immer dieselben Bytes."""
    return gzip.compress(data, compresslevel=6, mtime=0)


def unpack(blob: bytes, h: str) -> bytes:
    try:
        data = gzip.decompress(blob)
    except (OSError, EOFError) as e:
        raise MissingObject(f"{h[:12]}: {e}") from None
    if sha256(data) != h:
        raise MissingObject(f"{h[:12]}: Prüfsumme passt nicht")
    return data


# --------------------------------------------------------------------------- #
# Dieser PC
# --------------------------------------------------------------------------- #

def _machine_guid() -> str:
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                                winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)) as k:
                return str(winreg.QueryValueEx(k, "MachineGuid")[0])
        except OSError:
            pass
    for f in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            text = Path(f).read_text(encoding="ascii").strip()
            if text:
                return text
        except OSError:
            pass
    return f"{platform.node()}-{uuid.getnode():012x}"


def device_id() -> str:
    """Feste Kennung dieses PCs (und Windows-Kontos). Kopiert man den portablen Leeroyzan-Ordner auf einen anderen
    PC, bekommt er dort eine andere – sonst würden sich zwei PCs für denselben halten."""
    user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
    return sha256(f"leeroyzan-sync|{_machine_guid()}|{user}".encode("utf-8"))[:16]


def device_name() -> str:
    return (os.environ.get("COMPUTERNAME") or platform.node() or "PC").strip()[:40] or "PC"


def cloud_folders() -> list[tuple[str, Path]]:
    """Ordner von Cloud-Diensten auf diesem PC (Name, Pfad) – als Vorschläge für den Sync-Ordner."""
    out: list[tuple[str, Path]] = []
    seen: set[str] = set()

    def add(name: str, p) -> None:
        try:
            p = Path(p)
            key = str(p.resolve()).lower()
            if p.is_dir() and key not in seen:
                seen.add(key)
                out.append((name, p))
        except (OSError, ValueError):
            pass

    for var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        if os.environ.get(var):
            add("OneDrive", os.environ[var])
    home = Path.home()
    add("OneDrive", home / "OneDrive")
    try:                                                      # Dropbox schreibt seinen Ordner in info.json
        info = json.loads((Path(os.environ.get("LOCALAPPDATA") or home) / "Dropbox" / "info.json").read_text(
            encoding="utf-8"))
        for v in info.values():
            if isinstance(v, dict) and v.get("path"):
                add("Dropbox", v["path"])
    except (OSError, ValueError, AttributeError):
        pass
    add("Dropbox", home / "Dropbox")
    for letter in "GHIJ":                                     # Google Drive für den Desktop: eigenes Laufwerk
        for sub in ("Meine Ablage", "My Drive"):
            add("Google Drive", Path(f"{letter}:/") / sub)
    add("Google Drive", home / "Google Drive")
    add("iCloud Drive", home / "iCloudDrive")
    return out


# --------------------------------------------------------------------------- #
# Ablage in einem Ordner
# --------------------------------------------------------------------------- #

class FolderStore:
    kind = "folder"

    def __init__(self, base: str):
        b = Path(str(base).strip().strip('"')).expanduser()
        self.base = b
        self.root = b if b.name == STORE_DIR else b / STORE_DIR
        self.info: dict = {}

    def label(self) -> str:
        return str(self.root)

    def location(self) -> str:
        return str(self.root)

    def open(self, create: bool = True) -> dict:
        if not str(self.base).strip() or not self.base.is_dir():
            raise StoreError(tr("Der Sync-Ordner {0} ist nicht erreichbar.", self.base))
        f = self.root / "store.json"
        try:
            self.info = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.info = {}
        if not isinstance(self.info, dict) or not self.info.get("id"):
            if not create:
                raise StoreError(tr("In {0} liegt noch keine Leeroyzan-Ablage.", self.root))
            self.info = {"format": STORE_FORMAT, "id": uuid.uuid4().hex, "created": int(time.time())}
            try:
                (self.root / "devices").mkdir(parents=True, exist_ok=True)
                (self.root / "objects").mkdir(exist_ok=True)
                self._write(f, json.dumps(self.info, indent=1).encode("utf-8"))
            except OSError as e:
                raise StoreError(tr("In den Sync-Ordner lässt sich nicht schreiben: {0}", e)) from None
        if int(self.info.get("format", 1)) > STORE_FORMAT:
            raise StoreError(tr("Die Ablage stammt von einer neueren Leeroyzan-Version – bitte Leeroyzan aktualisieren."))
        return self.info

    def _write(self, path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)

    def manifests(self) -> dict[str, dict]:
        out = {}
        d = self.root / "devices"
        for f in d.glob("*.json") if d.is_dir() else []:
            if not DEVICE_RE.match(f.stem):          # z. B. Konfliktkopien des Cloud-Dienstes
                continue
            try:
                m = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue                              # gerade unterwegs – beim nächsten Mal
            if isinstance(m, dict) and isinstance(m.get("files"), dict):
                out[f.stem] = m
        return out

    def _obj(self, h: str) -> Path:
        return self.root / "objects" / h[:2] / f"{h}.gz"

    def has(self, h: str) -> bool:
        return self._obj(h).is_file()

    def get(self, h: str) -> bytes:
        try:
            blob = self._obj(h).read_bytes()
        except OSError:
            raise MissingObject(h[:12]) from None
        return unpack(blob, h)

    def put(self, h: str, data: bytes) -> None:
        p = self._obj(h)
        if not p.is_file():
            self._write(p, pack(data))

    def put_manifest(self, dev: str, m: dict) -> None:
        self._write(self.root / "devices" / f"{dev}.json",
                    json.dumps(m, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"))

    def commit(self, message: str, keep: set[str] | None = None, gc: bool = False) -> int:
        """Ordner: alles liegt schon. gc=True löscht Inhalte, die kein PC mehr braucht (älter als drei Tage)."""
        if not gc or keep is None:
            return 0
        removed = 0
        now = time.time()
        for f in (self.root / "objects").glob("*/*.gz"):
            h = f.name[:-3]
            try:
                if HASH_RE.match(h) and h not in keep and now - f.stat().st_mtime > GC_MIN_AGE:
                    f.unlink()
                    removed += 1
            except OSError:
                pass
        for f in (self.root / "objects").glob("*/*.tmp"):        # Reste abgebrochener Schreibvorgänge
            try:
                if now - f.stat().st_mtime > GC_MIN_AGE:
                    f.unlink()
            except OSError:
                pass
        return removed


# --------------------------------------------------------------------------- #
# Ablage in einem privaten GitHub-Repo
# --------------------------------------------------------------------------- #

API = "https://api.github.com"
TOKEN_URL = "https://github.com/settings/tokens/new?scopes=repo&description=Leeroyzan-Sync"
DEFAULT_REPO_NAME = "leeroyzan-sync"


class GitHubStore:
    """Jeder Abgleich wird ein Commit (Blobs, Baum, Commit, Branch weiterschieben). Alle SQUASH_DAYS Tage beginnt der
    Verlauf neu mit nur noch den benutzten Inhalten – so wächst das Repo nicht endlos."""
    kind = "github"
    _manifest_cache: dict[str, dict] = {}         # Blob-SHA -> Gerätedatei (gilt über Abgleiche hinweg)

    def __init__(self, repo: str, token: str, request=None):
        self.repo = (repo or "").strip()
        self.token = (token or "").strip()
        self._request = request or self._urllib
        self.info: dict = {}
        self.branch = ""
        self.head = ""
        self.chain = 0.0
        self.tree: dict[str, str] = {}            # Pfad -> Blob-SHA
        self.staged: dict[str, str | None] = {}   # Pfad -> neue Blob-SHA (None = löschen)

    def label(self) -> str:
        return f"github.com/{self.repo}"

    def location(self) -> str:
        return f"https://github.com/{self.repo}"

    # ----- HTTP ----------------------------------------------------------------------- #
    def _urllib(self, method: str, url: str, body: dict | None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "User-Agent": USER_AGENT, "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "Authorization": f"Bearer {self.token}"})
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with open_url(req, timeout=60) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as e:
            try:
                payload = json.loads(e.read() or b"{}")
            except ValueError:
                payload = {}
            return e.code, payload if isinstance(payload, dict) else {}

    def _api(self, method: str, path: str, body: dict | None = None, ok=(200, 201)) -> dict:
        try:
            status, data = self._request(method, API + path, body)
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            raise StoreError(tr("GitHub ist nicht erreichbar ({0}). Bist du online?", getattr(e, "reason", e))) from None
        if status in ok:
            return data
        msg = str(data.get("message", "")) if isinstance(data, dict) else ""
        if status == 401:
            raise StoreError(tr("GitHub lehnt den Token ab. Bitte in den Einstellungen einen gültigen Token eintragen."))
        if status == 403 and "rate limit" in msg.lower():
            raise StoreError(tr("GitHub-Abfragelimit erreicht – der Sync versucht es später noch einmal."))
        err = StoreError(tr("GitHub antwortet mit Fehler {0}: {1}", status, msg or "?"))
        err.status = status
        raise err

    # ----- Öffnen ------------------------------------------------------------------- #
    def open(self, create: bool = True) -> dict:
        if not self.token:
            raise StoreError(tr("Für den Sync über GitHub fehlt der Token."))
        if not self.repo:
            user = self._api("GET", "/user")
            self.repo = f"{user.get('login')}/{DEFAULT_REPO_NAME}"
        try:
            self.repo = parse_repo(self.repo)
        except ValueError as e:
            raise StoreError(str(e)) from None
        q = urllib.parse.quote
        owner, name = self.repo.split("/", 1)
        try:
            meta = self._api("GET", f"/repos/{q(owner)}/{q(name)}")
        except StoreError as e:
            if getattr(e, "status", 0) != 404 or not create:
                if getattr(e, "status", 0) == 404:
                    raise StoreError(tr("Das Repo {0} gibt es nicht (oder der Token sieht es nicht).", self.repo)) from None
                raise
            meta = self._create_repo(owner, name)
        if not meta.get("private"):
            raise StoreError(tr("Das Repo {0} ist öffentlich. Für den Sync bitte ein privates Repo verwenden – "
                                "deine Spieldaten gehen niemanden etwas an.", self.repo))
        if meta.get("permissions") and not meta["permissions"].get("push"):
            raise StoreError(tr("Der Token darf nicht in {0} schreiben.", self.repo))
        self.branch = meta.get("default_branch") or "main"
        self._load_head(create)
        return self.info

    def _create_repo(self, owner: str, name: str) -> dict:
        user = self._api("GET", "/user")
        body = {"name": name, "private": True, "auto_init": True,
                "description": "Leeroyzan: Sync zwischen PCs (automatisch verwaltet)"}
        try:
            if str(user.get("login", "")).lower() == owner.lower():
                return self._api("POST", "/user/repos", body)
            return self._api("POST", f"/orgs/{urllib.parse.quote(owner)}/repos", body)
        except StoreError as e:
            if getattr(e, "status", 0) in (403, 404, 422):
                raise StoreError(tr("Der Token darf das Repo {0} nicht anlegen. Lege es auf GitHub selbst an (privat) "
                                    "oder gib dem Token die Berechtigung „repo“.", self.repo)) from None
            raise

    def _load_head(self, create: bool) -> None:
        q = urllib.parse.quote
        try:
            ref = self._api("GET", f"/repos/{self.repo}/git/ref/heads/{q(self.branch)}")
        except StoreError as e:
            if getattr(e, "status", 0) not in (404, 409) or not create:
                raise
            self._init_empty()
            ref = self._api("GET", f"/repos/{self.repo}/git/ref/heads/{q(self.branch)}")
        self.head = ref["object"]["sha"]
        commit = self._api("GET", f"/repos/{self.repo}/git/commits/{self.head}")
        m = re.search(r"chain:\s*(\d+)", commit.get("message", ""))
        self.chain = float(m.group(1)) if m else 0.0
        tree = self._api("GET", f"/repos/{self.repo}/git/trees/{commit['tree']['sha']}?recursive=1")
        if tree.get("truncated"):
            raise StoreError(tr("Das Sync-Repo ist zu groß zum Lesen. Bitte ein neues, leeres Repo verwenden."))
        self.tree = {e["path"]: e["sha"] for e in tree.get("tree", []) if e.get("type") == "blob"}
        self.staged = {}
        if "store.json" in self.tree:
            try:
                self.info = json.loads(self._blob(self.tree["store.json"]))
            except (ValueError, StoreError):
                self.info = {}
        if not isinstance(self.info, dict) or not self.info.get("id"):
            if not create:
                raise StoreError(tr("In {0} liegt noch keine Leeroyzan-Ablage.", self.label()))
            self.info = {"format": STORE_FORMAT, "id": uuid.uuid4().hex, "created": int(time.time())}
            self._stage("store.json", json.dumps(self.info, indent=1).encode("utf-8"))
        if int(self.info.get("format", 1)) > STORE_FORMAT:
            raise StoreError(tr("Die Ablage stammt von einer neueren Leeroyzan-Version – bitte Leeroyzan aktualisieren."))

    def _init_empty(self) -> None:
        """Ein ganz leeres Repo (ohne Commit) bekommt über die Contents-API seine erste Datei."""
        info = {"format": STORE_FORMAT, "id": uuid.uuid4().hex, "created": int(time.time())}
        self._api("PUT", f"/repos/{self.repo}/contents/store.json", {
            "message": "Leeroyzan-Sync: Ablage angelegt",
            "content": base64.b64encode(json.dumps(info, indent=1).encode("utf-8")).decode("ascii")})

    # ----- Lesen und Schreiben ------------------------------------------------------- #
    def _blob(self, sha: str) -> bytes:
        data = self._api("GET", f"/repos/{self.repo}/git/blobs/{sha}")
        if data.get("encoding") != "base64":
            raise StoreError(tr("Unerwartete Antwort von GitHub."))
        return base64.b64decode(data.get("content", ""))

    def _stage(self, path: str, data: bytes) -> None:
        res = self._api("POST", f"/repos/{self.repo}/git/blobs",
                        {"content": base64.b64encode(data).decode("ascii"), "encoding": "base64"})
        self.staged[path] = res["sha"]

    def manifests(self) -> dict[str, dict]:
        out = {}
        for path, sha in self.tree.items():
            m = re.fullmatch(r"devices/([0-9a-f]{16})\.json", path)
            if not m:
                continue
            cached = self._manifest_cache.get(sha)
            if cached is None:
                try:
                    cached = json.loads(self._blob(sha))
                except ValueError:
                    continue
                if len(self._manifest_cache) > 200:
                    self._manifest_cache.clear()
                self._manifest_cache[sha] = cached
            if isinstance(cached, dict) and isinstance(cached.get("files"), dict):
                out[m.group(1)] = cached
        return out

    @staticmethod
    def _obj(h: str) -> str:
        return f"objects/{h[:2]}/{h}.gz"

    def has(self, h: str) -> bool:
        p = self._obj(h)
        return bool(self.staged.get(p) or p in self.tree)

    def get(self, h: str) -> bytes:
        sha = self.staged.get(self._obj(h)) or self.tree.get(self._obj(h))
        if not sha:
            raise MissingObject(h[:12])
        return unpack(self._blob(sha), h)

    def put(self, h: str, data: bytes) -> None:
        if not self.has(h):
            self._stage(self._obj(h), pack(data))

    def put_manifest(self, dev: str, m: dict) -> None:
        self._stage(f"devices/{dev}.json",
                    json.dumps(m, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"))

    def commit(self, message: str, keep: set[str] | None = None, gc: bool = False) -> int:
        """Ein Commit für alles Geänderte. Ist der Verlauf älter als SQUASH_DAYS, beginnt er neu – dann nur mit den
        Inhalten, die noch ein PC braucht. Hat inzwischen ein anderer PC geschrieben, gibt es einen StoreError
        (status 409): einfach noch einmal abgleichen."""
        now = time.time()
        squash = keep is not None and (not self.chain or now - self.chain > SQUASH_DAYS * 86400)
        if squash and not self.staged and not any(self._unused(p, keep) for p in self.tree):
            squash = False                          # nichts aufzuräumen und nichts Neues: kein Commit nötig
        if not self.staged and not squash:
            return 0
        removed = 0
        if squash:
            files = dict(self.tree)
            files.update({p: s for p, s in self.staged.items() if s})
            for p in [p for p in files if self._unused(p, keep)]:
                del files[p]
                removed += 1
            entries = [{"path": p, "mode": "100644", "type": "blob", "sha": s} for p, s in sorted(files.items())]
            tree = self._api("POST", f"/repos/{self.repo}/git/trees", {"tree": entries})
            parents, chain = [], now
        else:
            base = self._api("GET", f"/repos/{self.repo}/git/commits/{self.head}")["tree"]["sha"]
            entries = [{"path": p, "mode": "100644", "type": "blob", "sha": s} for p, s in sorted(self.staged.items())]
            tree = self._api("POST", f"/repos/{self.repo}/git/trees", {"base_tree": base, "tree": entries})
            parents, chain = [self.head], self.chain or now
        commit = self._api("POST", f"/repos/{self.repo}/git/commits",
                           {"message": f"{message}\n\nchain: {int(chain)}", "tree": tree["sha"], "parents": parents})
        if squash:                                  # nur weiter, wenn niemand dazwischen geschrieben hat
            cur = self._api("GET", f"/repos/{self.repo}/git/ref/heads/{urllib.parse.quote(self.branch)}")
            if cur["object"]["sha"] != self.head:
                err = StoreError(tr("Ein anderer PC hat gerade abgeglichen – bitte gleich noch einmal."))
                err.status = 409
                raise err
        try:
            self._api("PATCH", f"/repos/{self.repo}/git/refs/heads/{urllib.parse.quote(self.branch)}",
                      {"sha": commit["sha"], "force": squash})
        except StoreError as e:
            if getattr(e, "status", 0) == 422:
                err = StoreError(tr("Ein anderer PC hat gerade abgeglichen – bitte gleich noch einmal."))
                err.status = 409
                raise err from None
            raise
        self.head, self.chain = commit["sha"], chain
        for p, s in self.staged.items():
            if s:
                self.tree[p] = s
        if squash:
            self.tree = {p: s for p, s in self.tree.items() if not self._unused(p, keep)}
        self.staged = {}
        return removed

    @staticmethod
    def _unused(path: str, keep: set[str]) -> bool:
        return path.startswith("objects/") and path.endswith(".gz") and path.rsplit("/", 1)[-1][:-3] not in keep


def make_store(cfg: dict):
    """Die eingestellte Ablage (oder None, wenn noch nichts eingestellt ist)."""
    if cfg.get("sync_kind") == "github":
        if not (cfg.get("sync_github_token") or "").strip():
            return None
        return GitHubStore(cfg.get("sync_repo", ""), cfg.get("sync_github_token", ""))
    folder = (cfg.get("sync_folder") or "").strip()
    return FolderStore(folder) if folder else None
