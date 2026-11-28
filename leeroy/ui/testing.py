"""Seite „Testen“: Testpunkte für Tester – Funktion, Test, Ergebnis mit Beschreibung, Tester und Datum – und der
automatische Abgleich der Ergebnisse aller Tester über ein GitHub-Issue. (Mixin, wird in App eingemischt)."""
from __future__ import annotations

import time
import webbrowser
from datetime import datetime

from tkinter import ttk
import tkinter as tk

from ..config import log, save_config
from ..i18n import cur_lang, tr
from ..testcatalog import AREAS, CASES, area_name, case_text, needs_text
from ..testplan import (
    STATUS_MARK, all_results, case_state, csv_table, default_round, load_store, save_store, set_result, status_name, summary,
)
from ..testform import FormError, form_info, google_url, read_sheet, sync_form
from ..testsync import GitHub, Pending, SyncError, TokenError, client_id, issue_url, poll_login, remote_config, start_login, sync
from .theme import THEME

SYNC_EVERY_MS = 10 * 60 * 1000        # solange die Seite offen ist
PUSH_DELAY_MS = 4000                  # nach dem Speichern eines Ergebnisses
STATE_LABEL = {"open": "offen", "ok": "funktioniert", "part": "teilweise", "fail": "funktioniert nicht"}
FILTERS = [("all", "Alle Testpunkte"), ("todo", "Von mir noch offen"), ("fail", "Mit Fehlern"), ("open", "Von niemandem getestet")]


class TestingPage:
    """Teil des Hauptfensters (wird in App eingemischt)."""

    # ----- Aufbau ------------------------------------------------------------------------- #
    def _page_tests(self):
        t = THEME
        page, head = self._page("tests", tr("Werkzeuge"), tr("Tests"))
        self.test_state_var = tk.StringVar()
        ttk.Label(head, textvariable=self.test_state_var, style="Body.TLabel").pack(side="right", anchor="s")
        self._test_remote: dict = dict(self.cfg.get("test_remote") or {})        # zuletzt gelesene testing/config.json
        self._test_round = self.cfg.get("test_round") or default_round()
        self._test_store = load_store(self._test_round)
        self._test_busy = getattr(self, "_test_busy", False)          # die Seite wird beim Sprachwechsel neu gebaut
        self._test_push_job = None
        self._test_poll_job = getattr(self, "_test_poll_job", None)
        self._test_login = getattr(self, "_test_login", None)
        self._test_rows: list[dict] = []
        self._test_sel = ""

        bar = ttk.Frame(page)
        bar.pack(fill="x", pady=(12, 0))
        ttk.Label(bar, text=tr("Dein Name:"), style="Body.TLabel").pack(side="left")
        self.test_name_var = tk.StringVar(value=self.cfg.get("tester_name", ""))
        ne = ttk.Entry(bar, textvariable=self.test_name_var, width=18)
        ne.pack(side="left", padx=(6, 0))
        ne.bind("<FocusOut>", lambda e: self._test_save_name())
        ne.bind("<Return>", lambda e: self._test_save_name())
        self.test_login_var = tk.StringVar()
        ttk.Label(bar, textvariable=self.test_login_var, style="Body.TLabel").pack(side="left", padx=(16, 0))
        self.test_login_btn = ttk.Button(bar, text=tr("Mit GitHub anmelden"), command=self.test_login)
        self.test_login_btn.pack(side="left", padx=(8, 0))
        ttk.Button(bar, text=tr("Als Tabelle speichern"), command=self.test_export).pack(side="right")
        ttk.Button(bar, text=tr("Ergebnisse online ↗"), command=self.test_open_online).pack(side="right", padx=(0, 8))
        self.test_sync_btn = ttk.Button(bar, text=tr("Jetzt abgleichen"), style="Primary.TButton", command=lambda: self.test_sync(manual=True))
        self.test_sync_btn.pack(side="right", padx=(0, 8))

        fbar = ttk.Frame(page)
        fbar.pack(fill="x", pady=(10, 0))
        self.test_area_var, self.test_filter_var = tk.StringVar(), tk.StringVar()
        self._test_area_keys = [""] + list(AREAS)
        self.test_area_cb = ttk.Combobox(fbar, textvariable=self.test_area_var, state="readonly", width=24)
        self.test_area_cb.pack(side="left")
        self.test_area_cb.bind("<<ComboboxSelected>>", lambda e: self.test_refresh())
        self.test_filter_cb = ttk.Combobox(fbar, textvariable=self.test_filter_var, state="readonly", width=24,
                                           values=[tr(n) for _, n in FILTERS])
        self.test_filter_cb.pack(side="left", padx=(8, 0))
        self.test_filter_cb.current(0)
        self.test_filter_cb.bind("<<ComboboxSelected>>", lambda e: self.test_refresh())
        self.test_progress_var = tk.StringVar()
        ttk.Label(fbar, textvariable=self.test_progress_var, style="Hint.TLabel").pack(side="left", padx=(14, 0))

        body = ttk.Frame(page)
        body.pack(fill="both", expand=True, pady=(10, 0))
        side = ttk.Frame(body, width=420)
        side.pack(side="right", fill="y", padx=(12, 0))
        side.pack_propagate(False)
        cols = (("area", tr("Bereich")), ("func", tr("Funktion")), ("test", tr("Test")), ("res", tr("Ergebnis")),
                ("who", tr("Tester")), ("date", tr("Datum")))
        frame, tv = self._list(body, cols, (130, 190, 300, 150, 130, 90), stretch=("test",), height=16)
        frame.pack(side="left", fill="both", expand=True)
        tv.tag_configure("fail", foreground=t["warn"])
        tv.tag_configure("ok", foreground=t["ok"])
        tv.bind("<<TreeviewSelect>>", lambda e: self._test_show())
        self.test_tv = tv

        box = self._card_box(side, pady=(0, 0), fill="both", expand=True)
        tf, self.test_text = self._text(box, height=9)
        tf.pack(fill="both", expand=True)
        self._tag_text(self.test_text)
        ttk.Label(box, text=tr("Dein Ergebnis"), style="CardKicker.TLabel").pack(anchor="w", pady=(10, 4))
        self.test_status_var = tk.StringVar(value="")
        srow = ttk.Frame(box, style="Panel.TFrame")
        srow.pack(fill="x")
        labels = {"ok": "funktioniert", "part": "teilweise", "fail": "funktioniert nicht", "skip": "nicht getestet"}
        for i, (s, label) in enumerate(labels.items()):
            ttk.Radiobutton(srow, text=tr(label), value=s, variable=self.test_status_var).grid(
                row=i // 2, column=i % 2, sticky="w", padx=(0, 10))
        ttk.Label(box, text=tr("Tut die Funktion, was sie soll? Was ist passiert?"), style="Panel.TLabel").pack(anchor="w", pady=(8, 2))
        nf = tk.Frame(box, bg=t["border_soft"])
        nf.pack(fill="x")
        self.test_note = tk.Text(nf, height=5, wrap="word", bg=t.get("field", t["bg"]), fg=t["text"],
                                 insertbackground=t["text"], relief="flat", padx=8, pady=6, font=self.fonts["base"])
        self.test_note.pack(fill="x", padx=1, pady=1)
        self.test_note.bind("<Control-Return>", lambda e: (self.test_save(), "break")[1])
        brow = ttk.Frame(box, style="Panel.TFrame")
        brow.pack(fill="x", pady=(8, 0))
        ttk.Button(brow, text=tr("Speichern"), style="Primary.TButton", command=self.test_save).pack(side="left")
        ttk.Button(brow, text=tr("Speichern und weiter"), command=lambda: self.test_save(advance=True)).pack(side="left", padx=(8, 0))
        self._test_fill_filters()
        self._test_login_label()

    def _test_fill_filters(self):
        lang = cur_lang()
        self.test_area_cb.configure(values=[tr("Alle Bereiche")] + [area_name(a, lang) for a in AREAS])
        if self.test_area_cb.current() < 0:
            self.test_area_cb.current(0)

    # ----- Öffnen, Liste ----------------------------------------------------------------------- #
    def tests_open(self):
        """Seite gezeigt: Liste füllen, einmal abgleichen, danach alle 10 Minuten (solange die Seite offen ist)."""
        self.test_refresh()
        if not self.cfg.get("test_autosync", True):          # Fenstertests: kein Netz
            return
        self.test_sync()
        if self._test_poll_job is None:
            self._test_poll_job = self.after(SYNC_EVERY_MS, self._test_poll)

    def _test_poll(self):
        self._test_poll_job = None
        if self.current_page == "tests":
            self.test_sync()
            self._test_poll_job = self.after(SYNC_EVERY_MS, self._test_poll)

    def _test_me(self) -> str:
        return self.test_name_var.get().strip() or self._test_store.get("login") or tr("ich")

    def test_refresh(self):
        tv = self.test_tv
        lang = cur_lang()
        res = all_results(self._test_store, self._test_me())
        area = self._test_area_keys[self.test_area_cb.current()] if self.test_area_cb.current() > 0 else ""
        flt = FILTERS[max(0, self.test_filter_cb.current())][0]
        mine = self._test_store["mine"]
        keep = self._test_sel
        tv.delete(*tv.get_children())
        self._test_rows = []
        for c in CASES:
            if area and c["area"] != area:
                continue
            lst = res.get(c["id"], [])
            state = case_state(lst)
            if flt == "todo" and c["id"] in mine:
                continue
            if flt == "fail" and state != "fail":
                continue
            if flt == "open" and state != "open":
                continue
            func, test, _ = case_text(c, lang)
            tested = [r for r in lst if r["s"] != "skip"]
            marks = " ".join(f"{STATUS_MARK[r['s']]} {r['who']}" for r in tested[:3]) + (f" +{len(tested) - 3}" if len(tested) > 3 else "")
            date = datetime.fromtimestamp(lst[0]["t"]).strftime(tr("%d.%m.%Y")) if lst else ""
            res_text = tr(STATE_LABEL[state])
            if c["id"] in mine and mine[c["id"]]["note"]:
                res_text += " · " + mine[c["id"]]["note"].splitlines()[0][:60]
            i = len(self._test_rows)
            self._test_rows.append(c)
            tags = (("odd",) if i % 2 else ()) + ({"fail": ("fail",), "ok": ("ok",), "open": ("dim",)}.get(state, ()))
            tv.insert("", "end", iid=c["id"], tags=tags, values=(area_name(c["area"], lang), func, test, res_text, marks, date))
        if keep and tv.exists(keep):
            tv.selection_set(keep)
            tv.see(keep)
        s = summary(self._test_store, self._test_me())
        self.test_progress_var.set(tr("Du: {0} von {1} getestet · zusammen {2} · {3} Tester · {4} mit Fehlern",
                                      s["mine"], s["total"], s["covered"], s["testers"], s["fails"]))
        if not tv.selection():
            self._test_show()

    def _test_case(self, cid: str) -> dict | None:
        return next((c for c in CASES if c["id"] == cid), None)

    def _test_show(self):
        sel = self.test_tv.selection()
        lang = cur_lang()
        parts = []
        if not sel:
            self._test_sel = ""
            parts += [(tr("Tests") + "\n", "title"),
                      (tr("Wähle links einen Testpunkt. Probiere aus, was unter „Test“ steht, und trage ein, ob die Funktion "
                          "tut, was sie soll – mit einer kurzen Beschreibung, was passiert ist.") + "\n\n", ""),
                      (tr("Dein Name und das Datum kommen automatisch dazu. Leeroyzan gleicht die Ergebnisse aller Tester "
                          "von selbst ab – du siehst, was die anderen gefunden haben, und sie deine.") + "\n", "dim")]
            self._set_text(self.test_text, parts=parts)
            self.test_status_var.set("")
            self.test_note.delete("1.0", "end")
            return
        cid = sel[0]
        c = self._test_case(cid)
        if c is None:
            return
        changed = cid != self._test_sel
        self._test_sel = cid
        func, test, expect = case_text(c, lang)
        parts += [(func + "\n", "title"), (f"{c['id']} · {area_name(c['area'], lang)}\n", "dim"),
                  ("\n" + tr("Test") + "\n", "hl"), (test + "\n", ""),
                  ("\n" + tr("Erwartet") + "\n", "hl"), (expect + "\n", "")]
        if c["needs"]:
            parts.append(("\n" + tr("Voraussetzung: {0}", needs_text(c["needs"], lang)) + "\n", "dim"))
        lst = all_results(self._test_store, self._test_me()).get(cid, [])
        if lst:
            parts.append(("\n" + tr("Ergebnisse") + "\n", "hl"))
            for r in lst:
                tag = {"ok": "ok", "fail": "warn", "part": "warn"}.get(r["s"], "dim")
                parts.append((f"{STATUS_MARK[r['s']]} {r['who']} · {datetime.fromtimestamp(r['t']).strftime(tr('%d.%m.%Y  %H:%M'))}"
                              f" · {status_name(r['s'], lang)}" + (f" · {r['v']}" if r.get("v") else "") + "\n", tag))
                if r["note"]:
                    parts.append(("   " + r["note"].replace("\n", "\n   ") + "\n", ""))
        self._set_text(self.test_text, parts=parts)
        if changed:
            mine = self._test_store["mine"].get(cid)
            self.test_status_var.set(mine["s"] if mine else "")
            self.test_note.delete("1.0", "end")
            if mine:
                self.test_note.insert("1.0", mine["note"])

    # ----- Eintragen ------------------------------------------------------------------------ #
    def _test_save_name(self):
        name = self.test_name_var.get().strip()[:60]
        if name != self.cfg.get("tester_name", ""):
            self.cfg["tester_name"] = name
            save_config(self.cfg)
            if self._test_store["mine"]:
                self._test_schedule_push()

    def test_save(self, advance: bool = False):
        cid = self._test_sel
        status = self.test_status_var.get()
        if not cid:
            return
        if status not in ("ok", "part", "fail", "skip"):
            self.set_status(tr("Wähle zuerst, ob die Funktion funktioniert."))
            return
        note = self.test_note.get("1.0", "end").strip()
        if status in ("part", "fail") and not note:
            self.set_status(tr("Bitte kurz beschreiben, was nicht geklappt hat."))
            self.test_note.focus_set()
            return
        self._test_save_name()
        if self._test_form() and not self.test_name_var.get().strip():
            self.set_status(tr("Trag oben deinen Namen ein – erst dann gehen deine Ergebnisse an die anderen."))
        set_result(self._test_store, cid, status, note, self.flavor or "")
        save_store(self._test_store)
        self.cfg["tests_active"] = True
        self.set_status(tr("Ergebnis gespeichert: {0}", cid))
        nxt = None
        if advance:
            ids = [c["id"] for c in self._test_rows]
            if cid in ids and ids.index(cid) + 1 < len(ids):
                nxt = ids[ids.index(cid) + 1]
        self.test_refresh()
        if nxt and self.test_tv.exists(nxt):
            self.test_tv.selection_set(nxt)
            self.test_tv.see(nxt)
        self._test_schedule_push()

    def _test_schedule_push(self):
        if self._test_push_job:
            try:
                self.after_cancel(self._test_push_job)
            except tk.TclError:
                pass
        self._test_push_job = self.after(PUSH_DELAY_MS, self._test_push_now)

    def _test_push_now(self):
        self._test_push_job = None
        if self._test_form() or self.cfg.get("test_github_token"):
            self.test_sync()

    def _test_form(self, remote: dict | None = None) -> tuple[str, str] | None:
        """(Formular-Link, Tabellen-Link), wenn ein Google-Formular eingerichtet ist – eigene Einstellung vor dem Repo."""
        remote = self._test_remote if remote is None else remote
        form = (self.cfg.get("test_form") or "").strip() or remote.get("form", "")
        sheet = (self.cfg.get("test_sheet") or "").strip() or remote.get("sheet", "")
        return (form, sheet) if form and sheet and google_url(form) and google_url(sheet) else None

    def test_open_online(self):
        f = self._test_form()
        webbrowser.open(f[1] if f else issue_url(self._test_store), new=2)

    # ----- Abgleich ----------------------------------------------------------------------- #
    def test_sync(self, manual: bool = False):
        if self._test_busy:
            if manual:
                self._test_schedule_push()
            return
        self._test_busy = True
        self.test_state_var.set(tr("Gleiche ab …"))
        token, lang = self.cfg.get("test_github_token", ""), cur_lang()
        name = self.test_name_var.get().strip()
        store = {**self._test_store, "mine": dict(self._test_store["mine"]), "others": dict(self._test_store["others"])}
        want_round = self.cfg.get("test_round", "")
        own_form = (self.cfg.get("test_form") or "", self.cfg.get("test_sheet") or "")

        def work():
            remote = remote_config()
            rnd = want_round or remote.get("round") or default_round()
            st = store if rnd == store["round"] else load_store(rnd)
            form = (own_form[0].strip() or remote.get("form", ""), own_form[1].strip() or remote.get("sheet", ""))
            if form[0] and form[1]:
                info = dict(sync_form(st, name, form[0], form[1], lang), backend="form")
                return remote, st, info
            if remote.get("issue") and st.get("issue") != remote["issue"]:      # Issue im Repo festgelegt
                st["issue"], st["comment"], st["pushed"] = remote["issue"], 0, ""
            info = dict(sync(st, name or st.get("login") or "", GitHub(token), lang), backend="github")
            return remote, st, info

        def done(res, err):
            self._test_busy = False
            if err:
                if isinstance(err, TokenError):
                    self.cfg["test_github_token"] = ""
                    save_config(self.cfg)
                    self._test_login_label()
                msg = str(err) if isinstance(err, (SyncError, FormError)) else tr("Abgleich fehlgeschlagen: {0}", err)
                log.warning("Testen: %s", err)
                self.test_state_var.set(msg)
                if manual:
                    self.warn(msg)
                return
            remote, st, info = res
            if remote:
                self._test_remote = remote
                if remote != self.cfg.get("test_remote"):
                    self.cfg["test_remote"] = remote
                    save_config(self.cfg)
            if st["round"] == self._test_store["round"]:
                # was während des Abgleichs neu eingetragen wurde, bleibt
                for cid, r in self._test_store["mine"].items():
                    if cid not in st["mine"] or r["t"] > st["mine"][cid]["t"]:
                        st["mine"][cid] = r
            self._test_store = st
            self._test_round = st["round"]
            save_store(st)
            if info["backend"] == "form":
                text = tr("Abgeglichen um {0} · {1} Tester", time.strftime("%H:%M"), info["testers"])
                if info["noname"] and st["mine"]:
                    text = tr("Trag oben deinen Namen ein – erst dann gehen deine Ergebnisse an die anderen.")
            elif info["readonly"]:
                text = tr("Gelesen: {0} Tester. Zum Mitschreiben mit GitHub anmelden.", info["testers"])
            else:
                text = tr("Abgeglichen um {0} · {1} Tester", time.strftime("%H:%M"), info["testers"])
            if info["backend"] == "github" and not info["issue"]:
                text = tr("Noch kein Testlauf auf GitHub – er entsteht mit dem ersten angemeldeten Tester.")
            self.test_state_var.set(text)
            self._test_login_label()
            if self.current_page == "tests":
                self.test_refresh()
        self.run_quiet(work, done)

    # ----- Anmeldung ---------------------------------------------------------------------- #
    def _test_login_label(self):
        login = self._test_store.get("login") if self.cfg.get("test_github_token") else ""
        if self._test_form():
            self.test_login_var.set(tr("Abgleich: Google-Formular"))
            self.test_login_btn.configure(text=tr("Formular einrichten …"), command=self.test_form_dialog)
        elif self.cfg.get("test_github_token"):
            self.test_login_var.set(tr("GitHub: @{0}", login) if login else tr("GitHub: angemeldet"))
            self.test_login_btn.configure(text=tr("Abmelden"), command=self.test_logout)
        else:
            self.test_login_var.set(tr("GitHub: nicht angemeldet"))
            self.test_login_btn.configure(text=tr("Mit GitHub anmelden"), command=self.test_login)

    def test_logout(self):
        self.cfg["test_github_token"] = ""
        save_config(self.cfg)
        self._test_login_label()
        self.set_status(tr("Von GitHub abgemeldet – deine Ergebnisse bleiben hier gespeichert."))

    def test_login(self):
        cid = client_id(self.cfg, self._test_remote)
        if not cid:
            self.test_form_dialog()
            return

        def done(res, err):
            if err:
                self.warn(str(err) if isinstance(err, SyncError) else tr("Anmeldung fehlgeschlagen: {0}", err))
                return
            self._test_login = {**res, "cid": cid, "until": time.time() + res["expires_in"]}
            self.clipboard_clear()
            self.clipboard_append(res["user_code"])
            self.notify(tr("Auf GitHub den Code {0} eingeben (er ist schon kopiert) und Leeroyzan erlauben. Leeroyzan wartet hier.",
                           res["user_code"]), "info", [(tr("GitHub öffnen"), lambda: webbrowser.open(res["verification_uri"], new=2))],
                        key="test-login", timeout=0)
            webbrowser.open(res["verification_uri"], new=2)
            self.after(res["interval"] * 1000, self._test_login_poll)
        self.run_quiet(lambda: start_login(cid), done)

    def _test_login_poll(self):
        lg = self._test_login
        if not lg:
            return
        if time.time() > lg["until"]:
            self._test_login = None
            self.warn(tr("Der Code ist abgelaufen – bitte neu anmelden."))
            return

        def done(token, err):
            if err:
                if isinstance(err, Pending):
                    if err.slow:
                        lg["interval"] += 5
                    self.after(lg["interval"] * 1000, self._test_login_poll)
                    return
                self._test_login = None
                self.warn(str(err))
                return
            self._test_login = None
            self.cfg["test_github_token"] = token
            save_config(self.cfg)
            self.dismiss("test-login")
            self.notify(tr("Mit GitHub angemeldet – deine Ergebnisse gehen ab jetzt an die anderen Tester."), "ok", timeout=8000)
            self._test_login_label()
            self.test_sync()
        self.run_quiet(lambda: poll_login(lg["cid"], lg["device_code"]), done)

    def _test_token_dialog(self):
        """Ohne GitHub-App: ein eigener Token (klassisch, Recht public_repo) geht auch."""
        t = THEME
        win = tk.Toplevel(self)
        win.title(tr("GitHub-Anmeldung"))
        win.configure(bg=t["bg"])
        win.transient(self)
        f = ttk.Frame(win, padding=16)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text=tr("Für die Anmeldung per Code ist noch keine GitHub-App eingerichtet. Du kannst stattdessen einen "
                             "eigenen Token einfügen: GitHub → Settings → Developer settings → Personal access tokens → "
                             "Tokens (classic) → Recht „public_repo“."),
                  style="Body.TLabel", wraplength=460, justify="left").pack(anchor="w")
        var = tk.StringVar()
        e = ttk.Entry(f, textvariable=var, width=60, show="•")
        e.pack(fill="x", pady=(10, 0))
        e.focus_set()

        def ok():
            tok = var.get().strip()
            if tok:
                self.cfg["test_github_token"] = tok
                save_config(self.cfg)
                self._test_login_label()
                self.test_sync(manual=True)
            win.destroy()
        row = ttk.Frame(f)
        row.pack(fill="x", pady=(12, 0))
        ttk.Button(row, text=tr("Übernehmen"), style="Primary.TButton", command=ok).pack(side="left")
        ttk.Button(row, text=tr("Token anlegen ↗"), command=lambda: webbrowser.open(
            "https://github.com/settings/tokens/new?scopes=public_repo&description=Leeroyzan-Test", new=2)).pack(side="left", padx=(8, 0))
        ttk.Button(row, text=tr("Abbrechen"), command=win.destroy).pack(side="right")
        e.bind("<Return>", lambda ev: ok())

    # ----- Google-Formular einrichten ------------------------------------------------------- #
    def test_form_dialog(self):
        """Formular- und Tabellen-Link eintragen und prüfen (für den, der die Tests verteilt)."""
        t = THEME
        win = tk.Toplevel(self)
        win.title(tr("Formular einrichten"))
        win.configure(bg=t["bg"])
        win.transient(self)
        self._test_form_win = win
        f = ttk.Frame(win, padding=16)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text=tr("Die Ergebnisse aller Tester landen über ein Google-Formular in einer Google-Tabelle – die Tester "
                             "brauchen dafür kein Konto. Fragen im Formular (Kurzantwort, „Beschreibung“ als Absatz): Tester, "
                             "Testpunkt, Funktion, Ergebnis, Beschreibung, Daten. Keine Anmeldung verlangen, keine E-Mail-"
                             "Adressen sammeln. Die Antworttabelle im Web als CSV veröffentlichen (Datei → Freigeben → Im Web "
                             "veröffentlichen)."),
                  style="Body.TLabel", wraplength=520, justify="left").pack(anchor="w")
        cur = self._test_form() or ("", "")
        self.test_form_var, self.test_sheet_var = tk.StringVar(value=cur[0]), tk.StringVar(value=cur[1])
        for label, var in ((tr("Link zum Ausfüllen des Formulars („Senden“ → Link):"), self.test_form_var),
                           (tr("Link der Antworttabelle (veröffentlicht als CSV oder für jeden mit dem Link lesbar):"), self.test_sheet_var)):
            ttk.Label(f, text=label, style="Body.TLabel").pack(anchor="w", pady=(12, 2))
            ttk.Entry(f, textvariable=var, width=80).pack(fill="x")
        self.test_form_result = tk.StringVar()
        ttk.Label(f, textvariable=self.test_form_result, style="Body.TLabel", wraplength=520, justify="left").pack(anchor="w", pady=(10, 0))
        row = ttk.Frame(f)
        row.pack(fill="x", pady=(12, 0))
        ttk.Button(row, text=tr("Prüfen und übernehmen"), style="Primary.TButton", command=self._test_form_check).pack(side="left")
        ttk.Button(row, text=tr("Für testing/config.json kopieren"), command=self._test_form_copy).pack(side="left", padx=(8, 0))
        ttk.Button(row, text=tr("Schließen"), command=win.destroy).pack(side="right")
        if not self._test_form():
            ttk.Button(row, text=tr("Stattdessen GitHub-Token …"), command=lambda: (win.destroy(), self._test_token_dialog())).pack(side="right", padx=(0, 8))

    def _test_form_check(self):
        form, sheet = self.test_form_var.get().strip(), self.test_sheet_var.get().strip()
        rnd = self._test_store["round"]
        self.test_form_result.set(tr("Prüfe …"))

        def work():
            info = form_info(form)
            testers = read_sheet(sheet, rnd)
            return info, testers

        def done(res, err):
            win = getattr(self, "_test_form_win", None)
            if win is None or not win.winfo_exists():
                return
            if err:
                self.test_form_result.set(str(err) if isinstance(err, FormError) else tr("Prüfen fehlgeschlagen: {0}", err))
                return
            info, testers = res
            self.cfg["test_form"], self.cfg["test_sheet"] = form, sheet
            save_config(self.cfg)
            self._test_store["form"] = dict(info, url=form)
            optional = [k for k in ("tester", "func", "result", "note") if k not in info["entries"]]
            text = tr("Passt: das Formular hat {0} bekannte Fragen, die Tabelle {1} Tester.", len(info["entries"]), len(testers))
            if optional:
                text += " " + tr("Für eine lesbare Tabelle fehlen noch: {0}.", ", ".join(
                    {"tester": "Tester", "func": "Funktion", "result": "Ergebnis", "note": "Beschreibung"}[k] for k in optional))
            text += " " + tr("Damit alle Tester das Formular benutzen, die Links in testing/config.json im Repo eintragen.")
            self.test_form_result.set(text)
            self._test_login_label()
            self.test_sync()
        self.run_quiet(work, done)

    def _test_form_copy(self):
        import json
        text = json.dumps({"form": self.test_form_var.get().strip(), "sheet": self.test_sheet_var.get().strip()}, ensure_ascii=False)[1:-1]
        self.clipboard_clear()
        self.clipboard_append(text)
        self.set_status(tr("Kopiert: {0}", text))

    # ----- Tabelle -------------------------------------------------------------------------- #
    def test_export(self):
        text = csv_table(self._test_store, self._test_me(), cur_lang())
        p = self._unique_path(f"Leeroyzan-Testplan_{self._test_store['round']}", ".csv")
        p.write_text(text, encoding="utf-8-sig")
        log.info("Testplan gespeichert: %s", p)
        from ..files import open_in_explorer
        self.notify(tr("Testplan als Tabelle gespeichert: {0}", p), "ok", [(tr("Ordner öffnen"), lambda: open_in_explorer(p.parent))],
                    key="saved", timeout=20000)
