"""Testergebnisse über GitHub abgleichen: ein Issue je Testrunde im Leeroyzan-Repo, je Tester ein Kommentar.

Lesen geht ohne Anmeldung (öffentliches Repo). Zum Schreiben meldet sich jeder Tester einmal mit GitHub an – über den
„Device Flow“: Leeroyzan zeigt einen Code, der Tester bestätigt ihn auf github.com. Dafür braucht es eine GitHub-App
(oder OAuth-App) mit eingeschaltetem Device Flow; ihre Client-ID ist öffentlich und steht in constants.py oder in
testing/config.json im Repo (dann ohne neue Version änderbar). Ein Client-Secret gibt es in Leeroyzan nicht.
Jeder Tester ändert nur seinen eigenen Kommentar – GitHub lässt nichts anderes zu.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from .constants import TEST_CLIENT_ID, UPDATE_REPO, USER_AGENT
from .github import github_request, open_url
from .i18n import tr
from .testplan import comment_body, issue_body, issue_title, merge_newer, parse_comment, results_payload

API = "https://api.github.com"
DEVICE_CODE_URL = "https://github.com/login/device/code"
TOKEN_URL = "https://github.com/login/oauth/access_token"
CONFIG_URL = f"https://raw.githubusercontent.com/{UPDATE_REPO}/main/testing/config.json"
MAX_PAGES = 10


class SyncError(Exception):
    """Abgleich ging nicht – die Meldung ist für den Tester gedacht."""


class TokenError(SyncError):
    """Die Anmeldung gilt nicht mehr (abgelaufen oder zurückgezogen)."""


class Pending(Exception):
    """Der Tester hat den Code noch nicht bestätigt."""

    def __init__(self, slow: bool = False):
        super().__init__("pending")
        self.slow = slow


# ----- Einstellungen aus dem Repo ------------------------------------------------------------ #
def remote_config(fetch=None) -> dict:
    """testing/config.json im Repo: {"client_id", "round"} – leer, wenn es sie nicht gibt."""
    try:
        raw = (fetch or _get_raw)(CONFIG_URL)
        d = json.loads(raw.decode("utf-8-sig"))
    except (OSError, ValueError, urllib.error.URLError):
        return {}
    if not isinstance(d, dict):
        return {}
    out = {}
    if isinstance(d.get("client_id"), str) and re.fullmatch(r"[\w.-]{8,64}", d["client_id"]):
        out["client_id"] = d["client_id"]
    if isinstance(d.get("round"), str) and re.fullmatch(r"[\w. -]{1,20}", d["round"]):
        out["round"] = d["round"].strip()
    if isinstance(d.get("issue"), int) and d["issue"] > 0:        # fest vorgegebenes Issue der Runde
        out["issue"] = d["issue"]
    from .testform import google_url
    for key in ("form", "sheet"):                                   # Google-Formular und seine Tabelle
        if isinstance(d.get(key), str) and google_url(d[key]):
            out[key] = d[key].strip()
    return out


def _get_raw(url: str) -> bytes:
    with open_url(github_request(url, accept="application/json"), timeout=15) as r:
        return r.read()


def client_id(cfg: dict, remote: dict | None = None) -> str:
    """Eigene Einstellung vor dem Repo vor dem eingebauten Wert."""
    return (cfg.get("test_client_id") or "").strip() or (remote or {}).get("client_id", "") or TEST_CLIENT_ID


# ----- Anmeldung (Device Flow) --------------------------------------------------------------- #
def _post_form(url: str, data: dict) -> dict:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode("ascii"), method="POST",
                                 headers={"Accept": "application/json", "User-Agent": USER_AGENT})
    with open_url(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def start_login(cid: str, post=_post_form) -> dict:
    """{"device_code", "user_code", "verification_uri", "interval", "expires_in"}"""
    if not cid:
        raise SyncError(tr("Für die Anmeldung fehlt die Client-ID der GitHub-App."))
    try:
        d = post(DEVICE_CODE_URL, {"client_id": cid, "scope": "public_repo"})
    except urllib.error.HTTPError as e:
        raise SyncError(tr("GitHub hat die Anmeldung abgelehnt (HTTP {0}). Ist bei der App der Device Flow eingeschaltet?", e.code)) from None
    if d.get("error") or not d.get("device_code"):
        raise SyncError(tr("GitHub hat die Anmeldung abgelehnt: {0}", d.get("error_description") or d.get("error") or "?"))
    return {"device_code": d["device_code"], "user_code": d.get("user_code", ""),
            "verification_uri": d.get("verification_uri") or "https://github.com/login/device",
            "interval": max(5, int(d.get("interval") or 5)), "expires_in": int(d.get("expires_in") or 900)}


def poll_login(cid: str, device_code: str, post=_post_form) -> str:
    """Token, sobald der Tester bestätigt hat; sonst Pending (weiter warten) oder SyncError."""
    d = post(TOKEN_URL, {"client_id": cid, "device_code": device_code,
                         "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
    if d.get("access_token"):
        return str(d["access_token"])
    err = d.get("error", "")
    if err == "authorization_pending":
        raise Pending()
    if err == "slow_down":
        raise Pending(slow=True)
    if err == "expired_token":
        raise SyncError(tr("Der Code ist abgelaufen – bitte neu anmelden."))
    if err == "access_denied":
        raise SyncError(tr("Die Anmeldung wurde auf GitHub abgebrochen."))
    raise SyncError(tr("GitHub hat die Anmeldung abgelehnt: {0}", d.get("error_description") or err or "?"))


# ----- GitHub-API ------------------------------------------------------------------------------ #
class GitHub:
    """Die paar Aufrufe, die der Abgleich braucht. In Tests durch eine Attrappe ersetzt."""

    def __init__(self, token: str = "", repo: str = UPDATE_REPO):
        self.token, self.repo = token, repo

    def _call(self, method: str, path: str, data: dict | None = None) -> tuple[object, dict]:
        url = path if path.startswith("http") else API + path
        req = github_request(url, self.token)
        req.method = method
        if data is not None:
            req.data = json.dumps(data).encode("utf-8")
            req.add_header("Content-Type", "application/json")
        try:
            with open_url(req, timeout=20) as r:
                body = r.read()
                return (json.loads(body.decode("utf-8")) if body else None), dict(r.headers)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise TokenError(tr("Die GitHub-Anmeldung gilt nicht mehr – bitte neu anmelden.")) from None
            if e.code == 403 and e.headers.get("X-RateLimit-Remaining") == "0":
                raise SyncError(tr("GitHub-Abfragen für diese Stunde verbraucht – mit Anmeldung sind es viel mehr.")) from None
            if e.code in (403, 404) and self.token and method != "GET":
                raise SyncError(tr("GitHub lässt Leeroyzan hier nicht schreiben (HTTP {0}). Ist die App im Repo installiert "
                                   "und hat sie das Recht „Issues: Lesen und Schreiben“?", e.code)) from None
            if e.code == 410:
                raise SyncError(tr("Im Repo sind Issues ausgeschaltet.")) from None
            raise SyncError(tr("GitHub antwortet mit HTTP {0}.", e.code)) from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise SyncError(tr("GitHub ist nicht erreichbar: {0}", getattr(e, "reason", e))) from None

    def _pages(self, path: str) -> list:
        out, url = [], path
        for _ in range(MAX_PAGES):
            data, headers = self._call("GET", url)
            out.extend(data if isinstance(data, list) else [])
            m = re.search(r'<([^>]+)>;\s*rel="next"', headers.get("Link", "") or headers.get("link", ""))
            if not m:
                break
            url = m.group(1)
        return out

    def login(self) -> str:
        data, _ = self._call("GET", "/user")
        return str((data or {}).get("login") or "")

    def find_issue(self, title: str) -> int:
        for it in self._pages(f"/repos/{self.repo}/issues?state=all&per_page=100&sort=created&direction=desc"):
            if isinstance(it, dict) and it.get("title") == title and "pull_request" not in it:
                return int(it["number"])
        return 0

    def create_issue(self, title: str, body: str) -> int:
        data, _ = self._call("POST", f"/repos/{self.repo}/issues", {"title": title, "body": body})
        return int((data or {}).get("number") or 0)

    def comments(self, number: int) -> list[dict]:
        out = []
        for c in self._pages(f"/repos/{self.repo}/issues/{number}/comments?per_page=100"):
            if isinstance(c, dict):
                out.append({"id": int(c.get("id") or 0), "login": str((c.get("user") or {}).get("login") or ""),
                            "body": str(c.get("body") or ""), "updated": str(c.get("updated_at") or "")})
        return out

    def add_comment(self, number: int, body: str) -> int:
        data, _ = self._call("POST", f"/repos/{self.repo}/issues/{number}/comments", {"body": body})
        return int((data or {}).get("id") or 0)

    def edit_comment(self, cid: int, body: str) -> None:
        self._call("PATCH", f"/repos/{self.repo}/issues/comments/{cid}", {"body": body})


def payload_hash(store: dict, name: str) -> str:
    return hashlib.sha1(json.dumps(results_payload(store, name), sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def sync(store: dict, name: str, gh: GitHub, lang: str = "de") -> dict:
    """Ein Abgleich: Issue der Runde finden (mit Anmeldung notfalls anlegen), alle Kommentare lesen, die eigenen
    Ergebnisse mit denen im eigenen Kommentar zusammenführen und ihn schreiben, wenn sich etwas geändert hat.
    Ändert store; Ergebnis: {"issue", "testers", "pushed": bool, "readonly": bool}."""
    title = issue_title(store["round"])
    login = gh.login() if gh.token else ""
    if login and store.get("login") and store["login"] != login:      # anderes GitHub-Konto: eigener Kommentar neu
        store["comment"], store["pushed"] = 0, ""
    if login:
        store["login"] = login
    number = store.get("issue") or gh.find_issue(title)
    if not number and gh.token:
        number = gh.create_issue(title, issue_body(store["round"], lang))
    store["issue"] = number
    if not number:
        store["synced"] = int(time.time())
        return {"issue": 0, "testers": 0, "pushed": False, "readonly": not gh.token}
    others: dict[str, dict] = {}
    own_id = 0
    for c in gh.comments(number):
        d = parse_comment(c["body"])
        if d is None or (d["round"] and d["round"] != store["round"]):
            continue
        if login and c["login"] == login:
            if not own_id:
                own_id = c["id"]
                store["mine"] = merge_newer(store["mine"], d["results"])
            continue
        prev = others.get(c["login"])
        if prev is None or c["updated"] > prev["at"]:          # nur ein Kommentar je Konto zählt: der neueste
            others[c["login"]] = {"name": d["name"] or c["login"], "results": d["results"], "at": c["updated"], "app": d["app"]}
    store["others"] = others
    pushed = False
    if login and store["mine"]:
        h = payload_hash(store, name)
        if own_id and own_id != store.get("comment"):
            store["comment"], store["pushed"] = own_id, ""
        if not own_id:
            store["comment"] = gh.add_comment(number, comment_body(store, name, login, lang))
            store["pushed"], pushed = h, True
        elif store.get("pushed") != h:
            gh.edit_comment(own_id, comment_body(store, name, login, lang))
            store["pushed"], pushed = h, True
    store["synced"] = int(time.time())
    return {"issue": number, "testers": len(others) + (1 if store["mine"] else 0), "pushed": pushed, "readonly": not login}


def issue_url(store: dict, repo: str = UPDATE_REPO) -> str:
    return f"https://github.com/{repo}/issues/{store['issue']}" if store.get("issue") else f"https://github.com/{repo}/issues"
