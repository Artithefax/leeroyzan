"""Sync zwischen PCs: Einstellungen, automatischer Abgleich (Start, vor „Spielen“, nach dem Spielen, alle paar
Minuten), erste Verbindung, fehlende Addons nachinstallieren. (Mixin, wird in App eingemischt)."""
from __future__ import annotations

import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

from tkinter import filedialog, ttk
import tkinter as tk

from ..config import log, save_config
from ..constants import APP_VERSION
from ..files import addons_dir, disabled_dir, install_zip, open_in_explorer
from ..i18n import tr
from ..sync import (CATEGORIES, CONFIG_KEYS, addon_inventory, fetch_pack, load_state, note_error, note_install_try, richer_side,
                    sync_dir, sync_once)
from ..syncstore import TOKEN_URL, StoreError, cloud_folders, device_id, device_name, make_store
from ..wow import list_flavors, running_wow
from .theme import THEME

# Leere Werte, wenn eine Einstellung auf dem anderen PC geleert wurde (None = Schlüssel entfernen)
CONFIG_EMPTY = {"sets": {}, "held": {}, "builds": [], "wowhead_favs": [], "stat_templates": {}, "sess_template": "",
                "waypoints": {}, "quest_guide": None, "day_start": None}


class SyncMixin:
    """Teil des Hauptfensters (wird in App eingemischt)."""

    SYNC_EVERY = 5 * 60                 # Sekunden zwischen zwei Abgleichen im Hintergrund
    SYNC_POLL_MS = 15000                # so oft schaut Leeroyzan, ob WoW gerade beendet wurde
    SYNC_AFTER_GAME_MS = 8000           # WoW schreibt seine Dateien beim Beenden – kurz warten

    # ----- Zustand ------------------------------------------------------------------------ #
    def _sync_init(self):
        self.cfg.setdefault("sync_on", False)
        self.cfg.setdefault("sync_kind", "folder")
        self.cfg.setdefault("sync_folder", "")
        self.cfg.setdefault("sync_repo", "")
        self.cfg.setdefault("sync_github_token", "")
        self.cfg.setdefault("sync_cats", list(CATEGORIES))
        self.cfg.setdefault("sync_name", "")
        self._sync_device = device_id()
        self._sync_running = False
        self._sync_queued: list = []
        self._sync_last_ok = 0.0
        self._sync_last_try = 0.0
        self._sync_wow_was = False
        self._sync_need_mode = False
        self._sync_asking = False
        self._sync_play_skip = False
        self._sync_others: list[dict] = []
        self._sync_removed_seen: set[str] = set()
        self._sync_save_job = None

    def _sync_cats(self) -> set[str]:
        return {c for c in self.cfg.get("sync_cats") or [] if c in CATEGORIES}

    def _sync_configured(self) -> bool:
        if self.cfg.get("sync_kind") == "github":
            return bool((self.cfg.get("sync_github_token") or "").strip())
        return bool((self.cfg.get("sync_folder") or "").strip())

    def _sync_ready(self) -> bool:
        return bool(self.cfg.get("sync_on")) and self._sync_configured() and bool(self._sync_cats())

    def _sync_name(self) -> str:
        return (self.cfg.get("sync_name") or "").strip() or device_name()

    # ----- Auslöser --------------------------------------------------------------------- #
    def _sync_start(self):
        """Kurz nach dem Start von Leeroyzan."""
        if self._sync_ready():
            self.sync_now("start")

    def _watch_sync(self):
        """Alle 15 s: Ist WoW gerade beendet worden? Ist es Zeit für den nächsten Abgleich?"""
        try:
            if self._sync_ready():
                running = bool(self.root_path and self.flavor and running_wow(self.root_path, self.flavor))
                if self._sync_wow_was and not running:
                    log.info("Sync: WoW wurde beendet – gleiche gleich ab")
                    self.after(self.SYNC_AFTER_GAME_MS, lambda: self.sync_now("after_game"))
                elif not self._sync_need_mode and time.time() - self._sync_last_try > self.SYNC_EVERY:
                    self.sync_now("periodic")
                self._sync_wow_was = running
        except tk.TclError as e:
            log.warning("Sync beobachten: %s", e)
        finally:
            self.after(self.SYNC_POLL_MS, self._watch_sync)

    def _sync_before_play(self, cont) -> bool:
        """„Spielen“: erst den neuesten Stand holen. True = der Start geht nach dem Abgleich weiter (cont)."""
        if self._sync_play_skip:
            return False
        if time.time() - getattr(self, "_sync_play_pending", 0.0) < 600:
            return True                          # schon unterwegs (zweimal „Spielen“ gedrückt)
        if not self._sync_ready() or time.time() - self._sync_last_ok < 30:
            return False
        fired = {"done": False}
        self._sync_play_pending = time.time()

        def go():
            if fired["done"]:
                return
            fired["done"] = True
            self._sync_play_pending = 0.0
            self.dismiss("syncplay")
            self._sync_play_skip = True
            try:
                cont()
            finally:
                self._sync_play_skip = False
        self.notify(tr("Hole vor dem Start den neuesten Stand von deinen anderen PCs …"), "update",
                    [(tr("Ohne Warten starten"), go)], key="syncplay")
        self.sync_now("play", then=go)
        return True

    # ----- Abgleich ----------------------------------------------------------------------- #
    def sync_now(self, reason: str = "manual", then=None, mode: str | None = None):
        """Gleicht im Hintergrund ab. then() läuft danach (auch bei einem Fehler) – z. B. der Start von WoW."""
        manual = reason == "manual"
        if not self._sync_ready():
            if manual:
                self.notify(tr("Richte den Sync zuerst ein: Weg (Ordner oder GitHub) wählen und einschalten."), "warn",
                            [(tr("Einstellungen"), lambda: self.show_page("settings"))], key="syncsetup")
            if then:
                then()
            return
        if self._sync_running:
            if then or manual:
                self._sync_queued.append((reason, then, mode))
            return
        if self._sync_need_mode and mode is None and not manual and reason != "play":
            if then:
                then()
            return
        self._sync_running = True
        self._sync_last_try = time.time()
        root, flavor = self.root_path, self.flavor
        flavors = list_flavors(root) if root else []
        wtf_ok = not (root and flavor and running_wow(root, flavor))
        cats = self._sync_cats()
        cfg = dict(self.cfg)
        config = {k: self.cfg[k] for k in CONFIG_KEYS if k in self.cfg}
        inventory, installed = self._sync_inventory() if "addons" in cats and root and flavor else (None, set())
        device, name = self._sync_device, self._sync_name()
        self._sync_set_status(tr("Gleiche ab …"))

        def work():
            last = None
            for attempt in range(2):                 # GitHub: hat ein anderer PC dazwischen geschrieben, noch einmal
                store = make_store(cfg)
                if store is None:
                    raise StoreError(tr("Der Sync ist noch nicht eingerichtet."))
                try:
                    return sync_once(store, device=device, name=name, root=root, flavors=flavors, cats=cats,
                                     config=config, flavor=flavor, inventory=inventory, installed=installed,
                                     wtf_ok=wtf_ok, wow_running=lambda: bool(root and flavor and running_wow(root, flavor)),
                                     mode=mode, app_version=APP_VERSION)
                except StoreError as e:
                    last = e
                    if getattr(e, "status", 0) != 409:
                        raise
            raise last

        def done(res, err):
            self._sync_running = False
            after = then
            try:
                if err is not None:
                    self._sync_failed(err, reason)
                elif res.get("need_mode"):
                    after = None                     # läuft nach der Antwort
                    self._sync_ask_mode(res, reason, then)
                else:
                    self._sync_need_mode = False
                    self._sync_last_ok = time.time()
                    self._sync_apply(res, reason, wtf_ok)
            finally:
                if after:
                    after()
                if self._sync_queued:
                    r, t, m = self._sync_queued.pop(0)
                    self.after(200, lambda: self.sync_now(r, then=t, mode=m))
        self._sync_job(work, done, kind="write" if wtf_ok else "read")

    def _sync_inventory(self) -> tuple[dict | None, set[str]]:
        """Die installierten Addons – nur, wenn die Liste fertig eingelesen ist und zu den Ordnern passt. Sonst None:
        Eine halb eingelesene Liste sähe für die anderen PCs aus, als hätte man alles entfernt."""
        if getattr(self, "_scan_pending", None):
            return None, set()
        names: set[str] = set()
        for d in (addons_dir(self.root_path, self.flavor), disabled_dir(self.root_path, self.flavor)):
            try:
                names |= {c.name for c in d.iterdir() if c.is_dir() and not c.name.startswith(".")} if d.is_dir() else set()
            except OSError:
                return None, set()
        addons = list(getattr(self, "addons", None) or [])
        have = {a.name for a in addons}
        if names != have:
            return None, set()
        return addon_inventory([(a.name, a.version, a.folder) for a in addons], dict(self.sources())), have

    def _sync_job(self, func, done, kind: str = "write"):
        """Wie run_bg, aber ohne Statuszeile (der Abgleich läuft alle paar Minuten) und ohne Fehlerprotokoll für
        jeden Offline-Versuch. done(res, err) läuft im GUI-Thread."""
        job = self._next_job = getattr(self, "_next_job", 0) + 1
        self.running_jobs[job] = {"label": tr("Sync"), "kind": kind, "started": time.time()}
        self._show_activity()

        def worker():
            try:
                out = (func(), None)
            except Exception as e:  # noqa – kommt als Meldung in der Oberfläche an
                out = (None, e)
            self.jobs.put((job, lambda r: done(*r), None, out, None))

        threading.Thread(target=worker, daemon=True, name=f"sync-{job}").start()

    def _sync_failed(self, err: Exception, reason: str):
        text = str(err) if isinstance(err, StoreError) else tr("Unerwarteter Fehler: {0}", err)
        if isinstance(err, StoreError):
            log.info("Sync (%s): %s", reason, err)
        else:
            log.error("Sync (%s): %s", reason, err, exc_info=err)
        try:
            note_error(self._sync_device, text)
        except OSError:
            pass
        self._sync_set_status(tr("Letzter Versuch ging nicht: {0}", text))
        if reason in ("manual", "play", "settings"):
            extra = " " + tr("WoW startet trotzdem.") if reason == "play" else ""
            self.notify(tr("Sync ging nicht: {0}", text) + extra, "warn",
                        [(tr("Einstellungen"), lambda: self.show_page("settings"))], key="syncerr")

    def _sync_ask_mode(self, res: dict, reason: str, then):
        """Erste Verbindung mit einer Ablage, in der schon ein anderer PC liegt: Wie steigt dieser PC ein?"""
        self._sync_need_mode = True
        if self._sync_asking:                   # die Frage ist schon offen – danach weiter
            if then:
                self._sync_queued.append((reason, then, None))
            return
        others = res.get("others") or []
        who = ", ".join(f"„{o['name']}“" for o in others[:3])
        mine, theirs = res.get("mine") or {}, res.get("theirs") or {}
        richer = richer_side(mine, theirs)
        modes = ["remote", "newest", "local"]
        labels = {"remote": tr("Stand der Ablage übernehmen – für einen neuen PC"),
                  "newest": tr("Zusammenführen – je Datei gilt die neuere"),
                  "local": tr("Diesen PC hochladen – er gilt als der aktuelle Stand")}
        if richer == "mine":                         # dieser PC hat viel mehr: nicht vom fast leeren überschreiben
            modes = ["local", "newest", "remote"]
        elif richer == "":
            modes = ["newest", "remote", "local"]
        options = [labels[m] + (" " + tr("(empfohlen)") if i == 0 else "") for i, m in enumerate(modes)]
        text = tr("In der Sync-Ablage liegt schon ein Stand von {0}. Wie soll dieser PC einsteigen? Was dabei hier "
                  "überschrieben wird, sichert Leeroyzan vorher.", who)
        text += "\n\n" + tr("Dieser PC: {0}", self._sync_amount(mine)) + "\n" + tr("Ablage ({0}): {1}", who,
                                                                                    self._sync_amount(theirs))
        if richer == "mine":
            text += "\n\n" + tr("Achtung: Dieser PC hat deutlich mehr Daten als die Ablage. Übernimmst du die Ablage, "
                                 "ersetzt sie deine Addon-Einstellungen hier.")
        self._sync_set_status(tr("Wartet auf deine Entscheidung, wie dieser PC einsteigt."))
        self._sync_asking = True
        try:
            pick = self.ask_choice(text, options, default=0, ok=tr("Abgleichen"))
            if pick is not None and modes[pick] == "remote" and richer == "mine" and not self.ask(
                    tr("Wirklich die Ablage übernehmen? Dann ersetzen die Daten von {0} ({1}) die von diesem PC ({2}). "
                       "Die bisherigen liegen danach unter „Vorherige Stände“.", who, self._sync_amount(theirs),
                       self._sync_amount(mine)), yes=tr("Ablage übernehmen"), no=tr("Zurück")):
                pick = None
        finally:
            self._sync_asking = False
        if pick is None:
            self.notify(tr("Der Sync wartet, bis du entschieden hast, wie dieser PC einsteigt."), "warn",
                        [(tr("Jetzt entscheiden"), lambda: self.sync_now("manual"))], key="syncmode")
            if then:
                then()
            return
        self.dismiss("syncmode")
        self.sync_now(reason, then=then, mode=modes[pick])


    @staticmethod
    def _sync_amount(d: dict) -> str:
        """„34 Dateien, 12,3 MB, zuletzt geändert 01.12.2026 19:02“."""
        size = int(d.get("bytes") or 0)
        amount = f"{size / 1048576:.1f} MB" if size >= 1048576 else f"{max(1, round(size / 1024)) if size else 0} KB"
        text = tr("{0} Dateien, {1}", int(d.get("files") or 0), amount)
        if d.get("newest"):
            text += ", " + tr("zuletzt geändert {0}", datetime.fromtimestamp(d["newest"]).strftime(tr("%d.%m.%Y  %H:%M")))
        return text

    # ----- Ergebnis übernehmen -------------------------------------------------------------- #
    def _sync_apply(self, res: dict, reason: str, wtf_ok: bool):
        self._sync_others = res.get("others") or []
        if self.cfg.get("sync_kind") == "github" and not self.cfg.get("sync_repo") \
                and str(res.get("store", "")).startswith("github.com/"):
            self.cfg["sync_repo"] = res["store"].split("/", 1)[1]           # das angelegte Repo merken
            if getattr(self, "sync_repo_var", None) is not None:
                try:
                    self.sync_repo_var.set(self.cfg["sync_repo"])
                except tk.TclError:
                    pass
            save_config(self.cfg)
        if res["config"]:
            for key, value in res["config"].items():
                if value is None:
                    empty = CONFIG_EMPTY.get(key)
                    if empty is None:
                        self.cfg.pop(key, None)
                    else:
                        self.cfg[key] = type(empty)()
                else:
                    self.cfg[key] = value
            save_config(self.cfg)
            for fn in ("reload_sets", "refresh_sets_overview"):
                try:
                    getattr(self, fn)()
                except (AttributeError, tk.TclError):
                    pass
        if any(p.startswith("lz/sessions/") for p, _ in res["pulled"] + res["merged"]):
            self._sess_sig = None                    # Sitzungen von einem anderen PC: gleich neu einlesen und zuordnen
        if res["config"] or res["lz_changed"] or res["wtf_changed"]:
            self.data_changed()
            self.schedule_link_write()
            if self.current_page in ("sessions", "builds", "auction", "map", "characters", "wowhead", "sets"):
                try:
                    self.show_page(self.current_page)
                except tk.TclError:
                    pass
        summary = self._sync_summary(res)
        if summary:
            log.info("Sync (%s): %s", reason, summary)
            self.notify(summary, "ok", timeout=20000)
        if res["conflicts"]:
            names = ", ".join(sorted({self._sync_label(p) for p, _, _ in res["conflicts"]}))
            acts = [(tr("Ordner öffnen"), lambda: open_in_explorer(Path(res["backup"])))] if res.get("backup") else []
            self.notify(tr("Auf beiden PCs geändert: {0}. Es gilt die neuere Fassung, die andere liegt in "
                           "Leeroyzan-Data\\sync\\vorher.", names), "warn", acts, key="syncconflict")
        if res["errors"]:
            log.warning("Sync: %s", "; ".join(res["errors"]))
            self.notify(tr("Beim Sync ging nicht alles: {0}", res["errors"][0]), "warn", key="syncerr")
        waiting = sum(1 for _, why in res["skipped"] if why in ("missing", "wow"))
        state = tr("Abgeglichen: {0}.", datetime.fromtimestamp(res["at"]).strftime(tr("%d.%m.%Y  %H:%M")))
        if waiting:
            state += " " + tr("{0} Datei(en) folgen beim nächsten Abgleich (noch unterwegs oder WoW läuft).", waiting)
        elif not wtf_ok and self._sync_cats() & {"leeroylink", "addondata"}:
            state += " " + tr("WoW läuft – WoW-Dateien folgen nach dem Spielen.")
        self._sync_set_status(state)
        for r in res.get("removed_elsewhere") or []:
            if r["key"] not in self._sync_removed_seen:
                self._sync_removed_seen.add(r["key"])
                log.info("Sync: auf %s entfernt, hier noch installiert: %s", r["from"], ", ".join(r["d"]))
        if res["missing"] and wtf_ok:
            self._sync_install_missing(res["missing"], manual=reason == "manual")

    def _sync_label(self, p: str) -> str:
        name = p.rsplit("/", 1)[-1]
        if p.startswith("lz/config/"):
            return tr("Einstellung „{0}“", name[:-5])
        return name

    def _sync_summary(self, res: dict) -> str:
        """„Vom PC „LAPTOP“ übernommen: 2 Sitzungen, Leeroylink-Daten, 12 Addon-Dateien.“"""
        got = [p for p, _ in res["pulled"]] + [p for p, _ in res["merged"]] + list(res["deleted"])
        if not got:
            return ""
        sess = sum(1 for p in got if p.startswith("lz/sessions/") and p.endswith(".json"))
        guides = sum(1 for p in got if p.startswith("lz/guides/"))
        parts = []
        if sess:
            parts.append(tr("{0} Sitzung(en)", sess))
        if guides:
            parts.append(tr("{0} Guide(s)", guides))
        if any(p.startswith("lz/ah_shared/") for p in got):
            parts.append(tr("AH-Preise von Freunden"))
        if any(p.startswith("lz/config/") for p in got):
            parts.append(tr("Einstellungen (Sets, Builds, Vorlagen …)"))
        if any(p.rsplit("/", 1)[-1].lower() == "leeroylink.lua" for p in got):
            parts.append(tr("Leeroylink-Daten"))
        other = sum(1 for p in got if p.startswith("wtf/") and p.rsplit("/", 1)[-1].lower() != "leeroylink.lua")
        if other:
            parts.append(tr("{0} Addon-Datei(en)", other))
        who = sorted({w for _, w in res["pulled"]} | {w for _, w in res["merged"]})
        head = tr("Vom Sync übernommen") if not who else tr("Von {0} übernommen", ", ".join(f"„{w}“" for w in who))
        text = f"{head}: {', '.join(parts) or tr('{0} Datei(en)', len(got))}."
        if res["merged"]:
            text += " " + tr("Zusammengeführt: {0}.", ", ".join(sorted({self._sync_label(p) for p, _ in res["merged"]})))
        return text

    # ----- Fehlende Addons ----------------------------------------------------------------- #
    def _sync_install_missing(self, missing: list[dict], manual: bool = False):
        """Was ein anderer PC installiert hat und hier fehlt: aus CurseForge/GitHub installieren, Addons ohne Quelle
        aus dem mitgeschickten Paket."""
        todo = [m for m in missing if manual or not m.get("retry")]
        if not todo or not self.ready(modifies=False, quiet=True):
            return
        if not self.root_path or not self.flavor or running_wow(self.root_path, self.flavor):
            return
        note_install_try(self._sync_device, [m["key"] for m in todo])
        listed = [m["e"] for m in todo if m.get("e")]
        packs = [m for m in todo if not m.get("e") and m.get("h")]
        who = ", ".join(sorted({f"„{m['from']}“" for m in todo}))
        log.info("Sync: fehlende Addons von %s: %s", who, ", ".join(d for m in todo for d in m["d"]))
        if listed:
            self._run_list_import(listed, {}, what=tr("vom PC {0}", who), browser=False)
        if packs:
            self.after(300, lambda: self._sync_install_packs(packs, who))

    def _sync_install_packs(self, packs: list[dict], who: str, tries: int = 0):
        if not self.root_path or not self.flavor or running_wow(self.root_path, self.flavor):
            return                                   # beim nächsten Abgleich nach dem Spielen
        if not self.ready(modifies=False, quiet=True):
            if tries < 60:                           # ein anderer Vorgang läuft noch – höchstens fünf Minuten warten
                self.after(5000, lambda: self._sync_install_packs(packs, who, tries + 1))
            return
        cfg, root, flavor = dict(self.cfg), self.root_path, self.flavor

        def work():
            store = make_store(cfg)
            done, errors = [], []
            for m in packs:
                try:
                    data = fetch_pack(store, m["h"])
                    with tempfile.TemporaryDirectory(prefix="lz-sync-") as tmp:
                        z = Path(tmp) / f"{m['d'][0] if m['d'] else 'addon'}.zip"
                        z.write_bytes(data)
                        done += install_zip(z, root, flavor)
                except (StoreError, OSError, ValueError) as e:
                    errors.append(f"{', '.join(m['d'])}: {e}")
            return done, errors

        def finish(res):
            done, errors = res
            self.refresh()
            if done:
                self.notify(tr("Vom PC {0} mitgeschickt und installiert: {1}", who, ", ".join(done)), "ok", timeout=15000)
            if errors:
                self.warn(tr("Nicht installiert:") + "\n" + "\n".join(errors))
        self.run_bg(tr("Installiere Addons vom anderen PC"), work, finish)

    # ----- Einstellungen ------------------------------------------------------------------- #
    def _w_sync(self, parent):
        """Karte „Sync zwischen PCs“ auf der Seite Einstellungen."""
        box = ttk.Frame(parent, style="Panel.TFrame")
        faint = THEME["text_faint2"]
        self.sync_on_var = tk.BooleanVar(value=bool(self.cfg.get("sync_on")))
        self.sync_kind_var = tk.StringVar(value=self.cfg.get("sync_kind") or "folder")
        self.sync_folder_var = tk.StringVar(value=self.cfg.get("sync_folder", ""))
        self.sync_repo_var = tk.StringVar(value=self.cfg.get("sync_repo", ""))
        self.sync_token_var = tk.StringVar(value=self.cfg.get("sync_github_token", ""))
        self.sync_name_var = tk.StringVar(value=self.cfg.get("sync_name") or device_name())
        self.sync_status_var = tk.StringVar(value="")
        self.sync_cat_vars = {c: tk.BooleanVar(value=c in self._sync_cats()) for c in CATEGORIES}
        ttk.Checkbutton(box, text=tr("Spielstand von Addons und Leeroyzan zwischen meinen PCs abgleichen"),
                        variable=self.sync_on_var, style="Wrap.TCheckbutton", command=self._sync_save).pack(anchor="w")
        ttk.Label(box, style="Panel.TLabel", foreground=faint, wraplength=520, justify="left",
                  text=tr("Stufe, Ausrüstung, Gold und Quests speichert Blizzard ohnehin. Der Sync bringt den Rest "
                          "mit: was deine Addons und Leeroyzan auf diesem PC gespeichert haben.")).pack(anchor="w", pady=(4, 0))
        kind = ttk.Frame(box, style="Panel.TFrame")
        kind.pack(fill="x", pady=(10, 0))
        ttk.Label(kind, text=tr("Über"), style="Panel.TLabel").pack(side="left", padx=(0, 8))
        for value, label in (("folder", tr("Cloud-Ordner")), ("github", tr("Privates GitHub-Repo"))):
            ttk.Radiobutton(kind, text=label, value=value, variable=self.sync_kind_var,
                            command=self._sync_kind_changed).pack(side="left", padx=(0, 12))
        self._sync_folder_box = fb = ttk.Frame(box, style="Panel.TFrame")
        row = ttk.Frame(fb, style="Panel.TFrame")
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text=tr("Ordner"), style="Panel.TLabel").pack(side="left", padx=(0, 8))
        ttk.Button(row, text=tr("Durchsuchen…"), command=self._sync_browse).pack(side="right", padx=(8, 0))
        e = ttk.Entry(row, textvariable=self.sync_folder_var, width=24)
        e.pack(side="left", fill="x", expand=True)
        e.bind("<FocusOut>", lambda ev: self._sync_save())
        e.bind("<Return>", lambda ev: self._sync_save())
        found = cloud_folders()
        if found:
            sug = ttk.Frame(fb, style="Panel.TFrame")
            sug.pack(fill="x", pady=(6, 0))
            ttk.Label(sug, text=tr("Gefunden:"), style="Panel.TLabel", foreground=faint).pack(side="left", padx=(0, 6))
            for label, path in found[:4]:
                ttk.Button(sug, text=label, command=lambda p=path: self._sync_pick_folder(str(p))).pack(side="left",
                                                                                                         padx=(0, 6))
        ttk.Label(fb, style="Panel.TLabel", foreground=faint, wraplength=520, justify="left",
                  text=tr("Ein Ordner, den ein Cloud-Dienst auf all deinen PCs abgleicht (OneDrive, Google Drive, "
                          "Dropbox) – oder ein NAS. Leeroyzan legt darin den Ordner „Leeroyzan-Sync“ an.")).pack(
            anchor="w", pady=(6, 0))
        self._sync_github_box = gb = ttk.Frame(box, style="Panel.TFrame")
        for label, var, show in ((tr("Repo"), self.sync_repo_var, ""), (tr("Token"), self.sync_token_var, "•")):
            r = ttk.Frame(gb, style="Panel.TFrame")
            r.pack(fill="x", pady=(8, 0))
            ttk.Label(r, text=label, style="Panel.TLabel", width=7).pack(side="left", padx=(0, 8))
            if show:
                ttk.Button(r, text=tr("Token erstellen ↗"), command=lambda: self.open_link(TOKEN_URL)).pack(
                    side="right", padx=(8, 0))
            ent = ttk.Entry(r, textvariable=var, show=show, width=24)
            ent.pack(side="left", fill="x", expand=True)
            ent.bind("<FocusOut>", lambda ev: self._sync_save())
            ent.bind("<Return>", lambda ev: self._sync_save())
        ttk.Label(gb, style="Panel.TLabel", foreground=faint, wraplength=520, justify="left",
                  text=tr("Leer lassen = „<dein GitHub-Name>/leeroyzan-sync“; Leeroyzan legt es privat an. Der Token "
                          "braucht die Berechtigung „repo“ (bei einem Fine-grained-Token: Contents lesen und schreiben "
                          "für dieses Repo). Er bleibt verschlüsselt auf diesem PC.")).pack(anchor="w", pady=(6, 0))
        ttk.Separator(box).pack(fill="x", pady=(12, 8))
        self._sync_after_kind = box.winfo_children()[-1]
        ttk.Label(box, text=tr("Was mitwandert"), style="Panel.TLabel").pack(anchor="w")
        for cat, label in (("leeroyzan", tr("Leeroyzan-Daten: Sitzungen und Statistik, Guides, Builds, AH-Preise, Sets")),
                           ("leeroylink", tr("Leeroylink-Daten: Charaktere, Taschen und Bank, Notizen, Aufgaben, "
                                             "Karte – von zwei PCs zusammengeführt")),
                           ("addondata", tr("Daten aller Addons (SavedVariables im WTF-Ordner) – je Datei gilt die neuere")),
                           ("addons", tr("Fehlende Addons nachinstallieren (aus CurseForge/GitHub, Addons ohne Quelle "
                                         "als Paket)"))):
            ttk.Checkbutton(box, text=label, variable=self.sync_cat_vars[cat], style="Wrap.TCheckbutton",
                            command=self._sync_save).pack(anchor="w", pady=(4, 0))
        nrow = ttk.Frame(box, style="Panel.TFrame")
        nrow.pack(fill="x", pady=(10, 0))
        ttk.Label(nrow, text=tr("Name dieses PCs"), style="Panel.TLabel").pack(side="left", padx=(0, 8))
        ne = ttk.Entry(nrow, textvariable=self.sync_name_var, width=20)
        ne.pack(side="left")
        ne.bind("<FocusOut>", lambda ev: self._sync_save())
        ne.bind("<Return>", lambda ev: self._sync_save())
        ttk.Label(box, textvariable=self.sync_status_var, style="Panel.TLabel", wraplength=520,
                  justify="left").pack(anchor="w", pady=(10, 0))
        brow = ttk.Frame(box, style="Panel.TFrame")
        brow.pack(fill="x", pady=(8, 0))
        ttk.Button(brow, text=tr("Jetzt abgleichen"), style="Primary.TButton",
                   command=lambda: (self._sync_save(quiet=True), self.sync_now("manual"))).pack(side="left")
        ttk.Button(brow, text=tr("Ablage öffnen"), command=self._sync_open_store).pack(side="left", padx=(8, 0))
        ttk.Button(brow, text=tr("Vorherige Stände"), command=self._sync_open_backups).pack(side="left", padx=(8, 0))
        ttk.Label(box, style="Panel.TLabel", foreground=faint, wraplength=520, justify="left",
                  text=tr("WoW-Dateien gleicht Leeroyzan nur ab, solange WoW geschlossen ist: Vor „Spielen“ holt es den "
                          "neuesten Stand, nach dem Beenden schreibt es ihn zurück, sonst alle paar Minuten. Starte WoW "
                          "deshalb am besten über „Spielen“ – und lass Leeroyzan nach dem Spielen kurz laufen, damit "
                          "der Stand ankommt.")).pack(anchor="w", pady=(8, 0))
        self._sync_kind_changed(save=False)
        self._sync_show_state()
        return box

    def _sync_kind_changed(self, save: bool = True):
        github = self.sync_kind_var.get() == "github"
        try:
            self._sync_folder_box.pack_forget()
            self._sync_github_box.pack_forget()
            (self._sync_github_box if github else self._sync_folder_box).pack(fill="x", before=self._sync_after_kind)
        except (AttributeError, tk.TclError):
            pass
        if save:
            self._sync_save()

    def _sync_browse(self):
        d = filedialog.askdirectory(title=tr("Ordner für den Sync wählen"),
                                    initialdir=self.sync_folder_var.get() or str(Path.home()))
        if d:
            self._sync_pick_folder(d)

    def _sync_pick_folder(self, path: str):
        self.sync_folder_var.set(path)
        self._sync_save()

    def _sync_save(self, quiet: bool = False):
        """Einstellungen übernehmen; hat sich etwas Wesentliches geändert, gleich (kurz verzögert) abgleichen."""
        before = (self.cfg.get("sync_on"), self.cfg.get("sync_kind"), self.cfg.get("sync_folder"),
                  self.cfg.get("sync_repo"), self.cfg.get("sync_github_token"), tuple(self.cfg.get("sync_cats") or []))
        try:
            self.cfg["sync_on"] = bool(self.sync_on_var.get())
            self.cfg["sync_kind"] = self.sync_kind_var.get() if self.sync_kind_var.get() in ("folder", "github") else "folder"
            self.cfg["sync_folder"] = self.sync_folder_var.get().strip().strip('"')
            self.cfg["sync_repo"] = self.sync_repo_var.get().strip()
            self.cfg["sync_github_token"] = self.sync_token_var.get().strip()
            self.cfg["sync_cats"] = [c for c in CATEGORIES if self.sync_cat_vars[c].get()]
            name = self.sync_name_var.get().strip()[:40]
            self.cfg["sync_name"] = "" if name == device_name() else name
        except (AttributeError, tk.TclError):
            return
        save_config(self.cfg)
        after = (self.cfg.get("sync_on"), self.cfg.get("sync_kind"), self.cfg.get("sync_folder"),
                 self.cfg.get("sync_repo"), self.cfg.get("sync_github_token"), tuple(self.cfg.get("sync_cats") or []))
        self._sync_show_state()
        if after != before and not quiet and self._sync_ready():
            if self._sync_save_job:
                try:
                    self.after_cancel(self._sync_save_job)
                except tk.TclError:
                    pass
            self._sync_need_mode = False
            self._sync_save_job = self.after(1500, lambda: self.sync_now("settings"))

    def _sync_set_status(self, text: str):
        self._sync_status_text = text
        self._sync_show_state()

    def _sync_show_state(self):
        var = getattr(self, "sync_status_var", None)
        if var is None:
            return
        if not self.cfg.get("sync_on"):
            text = tr("Aus.")
        elif not self._sync_configured():
            text = tr("Wähle einen Cloud-Ordner oder trage einen GitHub-Token ein.")
        elif not self._sync_cats():
            text = tr("Wähle aus, was mitwandern soll.")
        else:
            text = getattr(self, "_sync_status_text", "")
            if not text:
                try:
                    last = load_state(self._sync_device).get("last") or {}
                except OSError:
                    last = {}
                if last.get("error"):
                    text = tr("Letzter Versuch ging nicht: {0}", last["error"])
                elif last.get("at"):
                    text = tr("Abgeglichen: {0}.", datetime.fromtimestamp(last["at"]).strftime(tr("%d.%m.%Y  %H:%M")))
                else:
                    text = tr("Noch nicht abgeglichen.")
            if self._sync_others:
                text += "\n" + tr("Andere PCs: {0}", ", ".join(
                    f"{o['name']} ({datetime.fromtimestamp(o['updated']).strftime(tr('%d.%m.%Y  %H:%M'))})"
                    for o in self._sync_others[:4]))
        try:
            var.set(text)
        except tk.TclError:
            pass

    def _sync_open_store(self):
        store = make_store(self.cfg)
        if store is None:
            self.info(tr("Der Sync ist noch nicht eingerichtet."))
            return
        if store.kind == "github":
            self.open_link(store.location() if store.repo else "https://github.com")
            return
        where = Path(store.location())
        open_in_explorer(where if where.is_dir() else where.parent)

    def _sync_open_backups(self):
        d = sync_dir() / "vorher"
        d.mkdir(parents=True, exist_ok=True)
        open_in_explorer(d)
