"""Seite „Hotfixes“: Blizzards Hotfixes und Patchnotes in Leeroyzan – nach Tagen, durchsuchbar, mit Hinweis auf
Neues. (Mixin, wird in App eingemischt)."""
from __future__ import annotations

import time

from tkinter import ttk
import tkinter as tk

from ..config import log, save_config
from ..discordshare import share_hotfix_messages
from ..hotfixes import (
    BULLETS,
    article_id,
    article_list,
    LOCALES,
    article_url,
    changes,
    day_entries,
    day_key,
    day_text,
    fetch_article,
    filter_items,
    load_cached,
    matches,
    norm,
    remote_articles,
    save_cached,
    snapshot,
)
from ..i18n import LANGUAGES, cur_lang, tr
from .dialogs import Placeholder
from .discordshare import DISCORD_BTN
from .theme import THEME

HOTFIX_MARK = "✦"


def badge_text(kind: str) -> str:
    return {"new": tr("NEU"), "more": tr("ERGÄNZT"), "changed": tr("GEÄNDERT")}.get(kind, "")


class HotfixesPage:
    """Teil des Hauptfensters (wird in App eingemischt)."""

    HOTFIX_POLL_MS = 2 * 3600 * 1000       # im Hintergrund alle zwei Stunden nachsehen
    HOTFIX_FRESH_S = 30 * 60               # beim Öffnen neu laden, wenn der Stand älter ist

    # ----- Aufbau ---------------------------------------------------------------------------- #
    def _page_hotfixes(self):
        page, head = self._page("hotfixes", tr("Von Blizzard"), tr("Hotfixes & Patchnotes"))
        self._hf_init_state()
        self.hf_art_var = tk.StringVar()
        self.hf_q_var = tk.StringVar()
        self.hf_info_var = tk.StringVar(value=tr("Die Hotfixes werden geladen, sobald du die Seite öffnest."))
        self._hf_rows: dict[str, dict | None] = {}
        self._hf_search_job = None

        row = ttk.Frame(page)
        row.pack(fill="x", pady=(12, 0))
        self.hf_art_cb = ttk.Combobox(row, textvariable=self.hf_art_var, state="readonly", width=34)
        self.hf_art_cb.pack(side="left")
        self.hf_art_cb.bind("<<ComboboxSelected>>", lambda e: self._hf_article_changed())
        self._hf_lang_codes = [c for c in LANGUAGES if c in LOCALES]
        self.hf_lang_cb = ttk.Combobox(row, state="readonly", width=9, values=[LANGUAGES[c] for c in self._hf_lang_codes])
        self.hf_lang_cb.pack(side="left", padx=(8, 0))
        self.hf_lang_cb.current(self._hf_lang_codes.index(self._hf_lang()))
        self.hf_lang_cb.bind("<<ComboboxSelected>>", lambda e: self._hf_lang_changed())
        self.hf_entry = ttk.Entry(row, textvariable=self.hf_q_var)
        self.hf_entry.pack(side="left", fill="x", expand=True, padx=(8, 0))
        Placeholder(self.hf_entry, self.hf_q_var, tr("Suchen, z. B. Druide, Todesminen oder Auktionshaus"))
        self.hf_q_var.trace_add("write", lambda *a: self._hf_search_later())
        self.hf_entry.bind("<Escape>", lambda e: self.hf_q_var.set(""))
        ttk.Button(row, text=tr("⟳ Neu laden"), command=lambda: self.hotfix_refresh(manual=True)).pack(
            side="left", padx=(8, 0))
        ttk.Label(page, textvariable=self.hf_info_var, style="Body.TLabel").pack(anchor="w", pady=(8, 0))

        body = ttk.Frame(page)
        body.pack(fill="both", expand=True, pady=(8, 0))
        left = ttk.Frame(body, width=330)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        frame, self.hf_tv = self._list(left, (("day", tr("Tag")), ("n", tr("Einträge"))), (240, 80), stretch=("day",))
        frame.pack(fill="both", expand=True)
        self.hf_tv.tag_configure("badge", foreground=THEME["update"])
        self.hf_tv.bind("<<TreeviewSelect>>", lambda e: self._hf_render())
        lb = ttk.Frame(left)
        lb.pack(fill="x", pady=(8, 0))
        ttk.Button(lb, text=tr("＋ Artikel …"), command=self.hotfix_add).pack(side="left")
        self.hf_remove_btn = ttk.Button(lb, text=tr("Entfernen"), command=self.hotfix_remove)
        self.hf_remove_btn.pack(side="left", padx=(6, 0))

        box = self._card_box(body, pady=(0, 0), side="left", fill="both", expand=True, padx=(14, 0))
        tf, self.hf_text = self._text(box, height=8)
        tf.pack(fill="both", expand=True)
        self._hf_tags()
        btns = ttk.Frame(box, style="Panel.TFrame")
        btns.pack(fill="x", pady=(10, 0))
        self.hf_web_btn = ttk.Button(btns, text=tr("Bei Blizzard öffnen ↗"), style="Primary.TButton",
                                     command=self.hotfix_open_web)
        self.hf_web_btn.pack(side="left")
        self.hf_copy_btn = ttk.Button(btns, text=tr("Text kopieren"), command=self.hotfix_copy)
        self.hf_copy_btn.pack(side="left", padx=(6, 0))
        self.hf_discord_btn = ttk.Button(btns, text=DISCORD_BTN, command=self.share_hotfix_discord)
        self.hf_discord_btn.pack(side="left", padx=(6, 0))
        ttk.Label(btns, text=tr("Quelle: worldofwarcraft.blizzard.com"), style="Panel.TLabel",
                  foreground=THEME["text_faint2"]).pack(side="right")
        self._hf_fill_articles()
        self._hf_buttons()
        self._hf_update_nav()

    def _hf_init_state(self):
        """Was einen Neuaufbau der Oberfläche (Sprache) überlebt."""
        if getattr(self, "_hf_recs", None) is None:
            self._hf_recs: dict[tuple[str, str], dict] = {}       # (Artikel, Sprache) -> zerlegter Artikel
            self._hf_badges: dict[tuple[str, str], dict] = {}     # was bei diesem Besuch als neu markiert ist
            self._hf_pending: dict[tuple[str, str], dict] = {}    # Neues aus der Hintergrundprüfung, noch nicht gesehen
            self._hf_errors: dict[tuple[str, str], str] = {}
            self._hf_loading: set[tuple[str, str]] = set()
            self._hf_notified: set[str] = set()
            self._hf_remote: list[dict] | None = None
            self._hf_checking = False

    def _hf_tags(self):
        t, txt = THEME, self.hf_text
        fam, size = self.fonts["base"][0], self.fonts["base"][1]
        txt.tag_configure("hfday", foreground=t["gold"], font=self.fonts["card"], spacing1=14, spacing3=4)
        txt.tag_configure("hfbadge", foreground=t["update"], font=self.fonts["label"])
        txt.tag_configure("hfcat", foreground=t["text"], font=self.fonts["bold"], spacing1=10, spacing3=2)
        txt.tag_configure("hfp", spacing1=3, spacing3=3)
        txt.tag_configure("hfintro", foreground=t["text_dim"], spacing3=4)
        txt.tag_configure("hfbold", font=self.fonts["bold"])
        txt.tag_configure("hfnote", foreground=t["text_dim"], font=(fam, size, "italic"))
        txt.tag_configure("hfhit", background=t["btn_primary"], foreground=t["btn_text"])
        for d in range(6):
            m = 6 + 20 * d
            txt.tag_configure(f"hfli{d}", lmargin1=m, lmargin2=m + 14, spacing1=1, spacing3=1)
            txt.tag_configure(f"hfnt{d}", lmargin1=m + 14, lmargin2=m + 14, spacing1=1, spacing3=2)

    # ----- Artikel ----------------------------------------------------------------------------- #
    def hotfix_articles(self) -> list[dict]:
        self._hf_init_state()
        return article_list(self.cfg, self._hf_remote)

    def _hf_name(self, a: dict) -> str:
        rec = self._hf_recs.get((a["id"], self._hf_lang()))
        return a.get("name") or (rec or {}).get("title") or tr("Artikel {0}", a["id"])

    def _hf_fill_articles(self, select: str = ""):
        arts = self.hotfix_articles()
        self._hf_art_ids = [a["id"] for a in arts]
        self.hf_art_cb.configure(values=[self._hf_name(a) for a in arts])
        want = select or self.cfg.get("hotfix_article") or (arts[0]["id"] if arts else "")
        if want not in self._hf_art_ids and arts:
            want = arts[0]["id"]
        if want in self._hf_art_ids:
            self.hf_art_cb.current(self._hf_art_ids.index(want))
        else:
            self.hf_art_var.set("")

    def _hf_current(self) -> dict | None:
        i = self.hf_art_cb.current() if getattr(self, "hf_art_cb", None) is not None else -1
        arts = self.hotfix_articles()
        ids = getattr(self, "_hf_art_ids", [])
        if 0 <= i < len(ids):
            return next((a for a in arts if a["id"] == ids[i]), None)
        return arts[0] if arts else None

    def _hf_key(self) -> tuple[str, str] | None:
        a = self._hf_current()
        return (a["id"], self._hf_lang()) if a else None

    def _hf_lang(self) -> str:
        """Sprache des Artikels: eigene Wahl auf der Seite, sonst die der Oberfläche. (Blizzards deutsche Fassung
        hinkt der englischen oft Tage hinterher.)"""
        code = self.cfg.get("hotfix_lang")
        return code if code in LOCALES else (cur_lang() if cur_lang() in LOCALES else "en")

    def _hf_lang_changed(self):
        i = self.hf_lang_cb.current()
        code = self._hf_lang_codes[i] if 0 <= i < len(self._hf_lang_codes) else cur_lang()
        if code == cur_lang():
            self.cfg.pop("hotfix_lang", None)           # wie die Oberfläche – folgt ihr auch künftig
        else:
            self.cfg["hotfix_lang"] = code
        save_config(self.cfg)
        self.hotfix_open()

    def _hf_other_lang(self) -> str:
        return next((c for c in self._hf_lang_codes if c != self._hf_lang()), "") if hasattr(self, "_hf_lang_codes") else ""

    def _hf_article_changed(self):
        a = self._hf_current()
        if not a:
            return
        self.cfg["hotfix_article"] = a["id"]
        save_config(self.cfg)
        self.hf_q_var.set("")
        self.hotfix_open()

    # ----- Öffnen und Laden ---------------------------------------------------------------------- #
    def hotfix_open(self):
        """Seite gezeigt: sofort den letzten Stand (auch offline), dann – wenn er älter ist – frisch von Blizzard."""
        self._hf_init_state()
        key = self._hf_key()
        if key is None:
            self._hf_show(None)
            return
        self._hf_badges.pop(key, None)
        rec = self._hf_recs.get(key) or load_cached(*key)
        if rec:
            self._hf_recs[key] = rec
        self._hf_show(rec)
        auto = self.cfg.get("hotfix_autoload", True)
        if auto and self._hf_remote is None:
            self._hf_load_remote()
        if auto and (not rec or time.time() - float(rec.get("fetched") or 0) > self.HOTFIX_FRESH_S):
            self.hotfix_refresh()
        other = self._hf_other_lang()
        if other:
            okey = (key[0], other)
            orec = self._hf_recs.get(okey) or load_cached(*okey)
            if orec:
                self._hf_recs[okey] = orec
            if auto and (not orec or time.time() - float(orec.get("fetched") or 0) > self.HOTFIX_FRESH_S):
                self.hotfix_refresh(lang=other)

    def _hf_load_remote(self):
        self._hf_remote = []                    # nur einmal je Start fragen

        def done(res, err):
            if res:
                self._hf_remote = res
                if getattr(self, "hf_art_cb", None) is not None and self.hf_art_cb.winfo_exists():
                    cur = self._hf_current()
                    self._hf_fill_articles(select=cur["id"] if cur else "")
        self.run_quiet(remote_articles, done)

    def hotfix_refresh(self, manual: bool = False, lang: str = ""):
        """Frisch von Blizzard laden. lang: die andere Sprache leise mitladen (nur zum Vergleich, wer weiter ist)."""
        key = self._hf_key()
        quiet = bool(lang) and key is not None and lang != key[1]
        if key is not None and lang:
            key = (key[0], lang)
        if key is None or key in self._hf_loading:
            return
        self._hf_loading.add(key)
        if not quiet:
            self._hf_info()
            if not self._hf_recs.get(key):
                self._set_text(self.hf_text, parts=[(tr("Lade die Hotfixes von Blizzard …"), "dim")])

        def work():
            rec = fetch_article(*key)
            save_cached(rec)
            return rec

        def done(rec, err):
            self._hf_loading.discard(key)
            if quiet:
                if rec:
                    self._hf_recs[key] = rec
                    if self.current_page == "hotfixes" and getattr(self, "hf_info_var", None) is not None:
                        self._hf_info()
                return
            if err:
                self._hf_errors[key] = str(err)
                log.warning("Hotfixes %s nicht geladen: %s", key, err)
                if manual:
                    self.notify(tr("Die Hotfixes ließen sich gerade nicht laden: {0}", err), "warn", key="hotfix-load")
            else:
                self._hf_errors.pop(key, None)
                self._hf_recs[key] = rec
                self._hf_name_from(rec)
                if manual:
                    self.set_status(tr("Hotfixes geladen."))
            if self.current_page == "hotfixes" and self._hf_key() == key and getattr(self, "hf_tv", None) is not None \
                    and self.hf_tv.winfo_exists():
                self._hf_show(self._hf_recs.get(key))
        self.run_quiet(work, done)

    def _hf_name_from(self, rec: dict):
        """Eigene Artikel ohne Namen bekommen den Titel der Seite."""
        changed = False
        for a in self.cfg.get("hotfix_articles") or []:
            if a.get("id") == rec["id"] and not a.get("name") and rec.get("title"):
                a["name"] = norm(rec["title"])[:80]
                changed = True
        if changed:
            save_config(self.cfg)
            if getattr(self, "hf_art_cb", None) is not None and self.hf_art_cb.winfo_exists():
                self._hf_fill_articles(select=rec["id"])

    # ----- Merken, was gesehen wurde --------------------------------------------------------------- #
    def _hf_known(self, key) -> dict | None:
        known = (self.cfg.get("hotfix_known") or {}).get(f"{key[0]}-{key[1]}")
        return known if isinstance(known, dict) else None

    def _hf_set_known(self, key, snap: dict):
        self.cfg.setdefault("hotfix_known", {})[f"{key[0]}-{key[1]}"] = snap
        save_config(self.cfg)

    def _hf_seen(self, rec: dict):
        """Die Seite zeigt diesen Stand: Neues bleibt bei diesem Besuch markiert und gilt danach als gesehen."""
        key = (rec["id"], rec["lang"])
        badges = self._hf_badges.setdefault(key, {})
        badges.update(self._hf_pending.pop(key, {}))
        badges.update(changes(rec, self._hf_known(key)))
        snap = snapshot(rec)
        if snap != self._hf_known(key):
            self._hf_set_known(key, snap)
        self.dismiss(f"hotfix-{rec['id']}")
        self._hf_update_nav()

    def _hf_update_nav(self):
        b = getattr(self, "nav_buttons", {}).get("hotfixes")
        if b is None:
            return
        try:
            b.configure(text=f"{tr('Hotfixes')}   {HOTFIX_MARK}" if getattr(self, "_hf_pending", None) else tr("Hotfixes"))
        except tk.TclError:
            pass

    # ----- Anzeigen ------------------------------------------------------------------------------- #
    def _hf_show(self, rec: dict | None):
        """Tagesliste und Text für einen Artikel (oder den Hinweis, dass noch nichts da ist)."""
        if getattr(self, "hf_tv", None) is None or not self.hf_tv.winfo_exists():
            return
        if rec and self.current_page == "hotfixes":
            self._hf_seen(rec)
        self._hf_fill_days(rec)
        self._hf_info()
        self._hf_render()
        self._hf_buttons()

    def _hf_rec(self) -> dict | None:
        key = self._hf_key()
        return self._hf_recs.get(key) if key else None

    def _hf_fill_days(self, rec: dict | None, keep: str = ""):
        tv = self.hf_tv
        keep = keep or (tv.selection()[0] if tv.selection() else "all")
        tv.delete(*tv.get_children())
        self._hf_rows = {}
        if not rec:
            return
        badges = self._hf_badges.get((rec["id"], rec["lang"]), {})
        q = self.hf_q_var.get().strip()
        days = rec.get("days") or []
        if days:
            total = sum(day_entries(d) for d in days) if not q else \
                sum(matches(filter_items(d["items"], q, d["date"])) for d in days)
            tv.insert("", "end", iid="all", values=(tr("Alle Tage"), total))
            self._hf_rows["all"] = None
        else:
            tv.insert("", "end", iid="all", values=(tr("Artikel"), ""))
            self._hf_rows["all"] = None
        for i, d in enumerate(days):
            iid = f"d{i}"
            n = matches(filter_items(d["items"], q, d["date"])) if q else day_entries(d)
            badge = badges.get(day_key(d))
            label = d["date"] + (f"   {HOTFIX_MARK} {badge_text(badge)}" if badge else "")
            tags = ["badge"] if badge else []
            if q and not n:
                tags.append("dim")
            if i % 2:
                tags.append("odd")
            tv.insert("", "end", iid=iid, values=(label, n), tags=tags)
            self._hf_rows[iid] = d
        sel = keep if tv.exists(keep) else "all"
        tv.selection_set(sel)
        tv.see(sel)

    def _hf_info(self):
        key = self._hf_key()
        if key is None:
            self.hf_info_var.set(tr("Kein Artikel ausgewählt – mit „＋ Artikel …“ einen Blizzard-Link hinzufügen."))
            return
        rec = self._hf_recs.get(key)
        parts = []
        if rec:
            days = rec.get("days") or []
            if days:
                parts.append(tr("Neuester Stand: {0}", days[0]["date"]))
                parts.append(tr("{0} Tage", len(days)) if len(days) != 1 else tr("1 Tag"))
            parts.append(tr("geladen {0}", time.strftime(tr("%d.%m.%Y  %H:%M"),
                                                          time.localtime(float(rec.get("fetched") or 0)))))
        if key in self._hf_loading:
            parts.append(tr("wird aktualisiert …"))
        elif self._hf_errors.get(key):
            parts.append(tr("Aktualisieren ging gerade nicht (offline?)") if rec else
                         tr("Laden ging gerade nicht: {0}", self._hf_errors[key]))
        new = len(self._hf_badges.get(key, {}))
        if new:
            parts.append(tr("{0} neu oder ergänzt", new))
        ahead = self._hf_ahead()
        if ahead:
            parts.append(tr("Die englische Fassung ist weiter: {0}", ahead) if self._hf_other_lang() == "en"
                         else tr("Die deutsche Fassung ist weiter: {0}", ahead))
        self.hf_info_var.set("  ·  ".join(parts) if parts else tr("Noch nicht geladen."))

    def _hf_ahead(self) -> str:
        """Neuester Tag der anderen Sprachfassung, wenn sie weiter ist als die gezeigte – sonst ""."""
        key, other = self._hf_key(), self._hf_other_lang()
        if not key or not other:
            return ""
        mine, theirs = self._hf_recs.get(key), self._hf_recs.get((key[0], other))
        if not theirs or not theirs.get("days"):
            return ""
        newest = theirs["days"][0]
        if mine and mine.get("days") and (mine["days"][0].get("iso") or "") >= (newest.get("iso") or ""):
            return ""
        return newest["date"] if newest.get("iso") else ""

    def _hf_selected_days(self) -> list[dict]:
        rec = self._hf_rec()
        if not rec:
            return []
        sel = self.hf_tv.selection()
        d = self._hf_rows.get(sel[0]) if sel else None
        return [d] if d else list(rec.get("days") or [])

    def _hf_search_later(self):
        if self._hf_search_job is not None:
            try:
                self.after_cancel(self._hf_search_job)
            except tk.TclError:
                pass
        self._hf_search_job = self.after(250, self._hf_search_now)

    def _hf_search_now(self):
        self._hf_search_job = None
        if getattr(self, "hf_tv", None) is None or not self.hf_tv.winfo_exists():
            return
        self._hf_fill_days(self._hf_rec())
        self._hf_render()

    def _hf_render(self):
        txt = self.hf_text
        rec = self._hf_rec()
        txt.configure(state="normal")
        txt.delete("1.0", "end")
        if not rec:
            key = self._hf_key()
            if key and key in self._hf_loading:
                msg = tr("Lade die Hotfixes von Blizzard …")
            elif key and self._hf_errors.get(key):
                msg = tr("Die Hotfixes ließen sich nicht laden: {0}\n\nIst Leeroyzan online? „⟳ Neu laden“ versucht es "
                         "noch einmal; „Bei Blizzard öffnen“ zeigt den Artikel im Browser.", self._hf_errors[key])
            else:
                msg = tr("Noch nichts geladen. „⟳ Neu laden“ holt die Hotfixes von Blizzard.")
            txt.insert("end", msg, "dim")
            txt.configure(state="disabled")
            return
        q = self.hf_q_var.get().strip()
        sel = self.hf_tv.selection()
        one = self._hf_rows.get(sel[0]) if sel else None
        days = [one] if one else list(rec.get("days") or [])
        badges = self._hf_badges.get((rec["id"], rec["lang"]), {})
        if not days:                            # Artikel ohne Tage (z. B. Patchnotes): alles als ein Text
            intro = rec.get("intro") or []
            items = filter_items(intro, q) if q else intro
            self._hf_items(items)
            if q and not items:
                txt.insert("end", tr("Nichts gefunden für „{0}“.", q), "dim")
        elif not one and not q:                 # Einleitung des Hotfix-Artikels, klein über den Tagen
            for b in rec.get("intro") or []:
                if b["t"] in ("p", "note"):
                    txt.insert("end", b["text"] + "\n", "hfintro")
        shown = 0
        for d in days:
            items = filter_items(d["items"], q, d["date"]) if q else d["items"]
            if q and not items:
                continue
            shown += 1
            txt.insert("end", d["date"], "hfday")
            badge = badges.get(day_key(d))
            if badge:
                txt.insert("end", f"   {HOTFIX_MARK} {badge_text(badge)}", ("hfday", "hfbadge"))
            txt.insert("end", "\n", "hfday")
            self._hf_items(items)
        if q and not shown and days:
            txt.insert("end", tr("Nichts gefunden für „{0}“.", q), "dim")
        if q:
            self._hf_highlight(q)
        txt.configure(state="disabled")
        txt.yview_moveto(0)

    def _hf_items(self, items: list[dict]):
        txt = self.hf_text
        for b in items:
            t, d = b["text"], min(int(b.get("d", 0)), 5)
            if b["t"] in ("cat", "h"):
                txt.insert("end", t + "\n", "hfcat")
            elif b["t"] == "li":
                txt.insert("end", BULLETS[min(d, 3)] + " ", f"hfli{d}")
                txt.insert("end", t + "\n", (f"hfli{d}", "hfbold") if b.get("b") else f"hfli{d}")
            elif b["t"] == "note":
                txt.insert("end", t + "\n", (f"hfnt{d}", "hfnote"))
            else:
                txt.insert("end", t + "\n", "hfp")

    def _hf_highlight(self, q: str):
        txt = self.hf_text
        for w in {w for w in norm(q).split(" ") if len(w) >= 2}:
            start = "1.0"
            count = tk.IntVar()
            for _ in range(2000):
                pos = txt.search(w, start, "end", nocase=True, count=count)
                if not pos or not count.get():
                    break
                end = f"{pos}+{count.get()}c"
                txt.tag_add("hfhit", pos, end)
                start = end

    def _hf_buttons(self):
        rec = self._hf_rec()
        a = self._hf_current()
        for b in (self.hf_copy_btn, self.hf_discord_btn):
            b.configure(state="normal" if rec else "disabled")
        self.hf_web_btn.configure(state="normal" if a else "disabled")
        self.hf_remove_btn.configure(state="normal" if a else "disabled")

    # ----- Aktionen ----------------------------------------------------------------------------- #
    def hotfix_show_article(self, aid: str):
        """Aus einem Hinweis: Seite öffnen und diesen Artikel zeigen."""
        self.cfg["hotfix_article"] = aid
        if getattr(self, "hf_art_cb", None) is not None:
            self._hf_fill_articles(select=aid)
        self.show_page("hotfixes")

    def hotfix_open_web(self):
        a = self._hf_current()
        if a:
            rec = self._hf_rec()
            self.open_link((rec or {}).get("final_url") or article_url(a["id"], self._hf_lang()))

    def _hf_shown_text(self, markdown: bool = False) -> tuple[str, str]:
        """(Überschrift, Text) dessen, was gerade zu sehen ist."""
        rec = self._hf_rec()
        days = self._hf_selected_days()
        q = self.hf_q_var.get().strip()
        a = self._hf_current() or {}
        name = self._hf_name(a) if a else (rec or {}).get("title", "")
        blocks = []
        for d in days:
            items = filter_items(d["items"], q, d["date"]) if q else d["items"]
            if items:
                head = "" if len(days) == 1 else (f"__**{d['date']}**__\n" if markdown else f"{d['date']}\n")
                blocks.append(head + day_text(d, items, markdown=markdown))
        if not days and rec:
            blocks.append(day_text({"items": rec.get("intro") or []}, markdown=markdown))
        title = f"{name}: {days[0]['date']}" if len(days) == 1 else name
        return title, "\n\n".join(blocks)

    def hotfix_copy(self):
        title, text = self._hf_shown_text()
        if not text:
            return
        self.clipboard_clear()
        self.clipboard_append(f"{title}\n\n{text}")
        self.set_status(tr("Hotfixes in die Zwischenablage kopiert."))

    def share_hotfix_discord(self):
        rec = self._hf_rec()
        if not rec:
            return
        title, text = self._hf_shown_text(markdown=True)
        if not text:
            return
        url = rec.get("final_url") or rec.get("url") or ""
        self.discord_share(tr("Hotfixes „{0}“", title),
                           lambda c, a, o: share_hotfix_messages(title, url, text, tr("Hotfixes von Blizzard"), c, a))

    def hotfix_add(self):
        link = self.ask_text(tr("Link zu einem Blizzard-Artikel mit Hotfixes oder Patchnotes "
                                "(z. B. https://worldofwarcraft.blizzard.com/de-de/news/24315281):"), ok=tr("Hinzufügen"))
        if not link:
            return
        aid = article_id(link)
        if not aid:
            self.notify(tr("Das ist kein Link zu einem Blizzard-Artikel (worldofwarcraft.blizzard.com/…/news/… oder "
                           "news.blizzard.com/…/article/…)."), "warn", key="hotfix-add")
            return
        own = self.cfg.setdefault("hotfix_articles", [])
        if not any(a.get("id") == aid for a in own) and aid not in {a["id"] for a in self.hotfix_articles()}:
            own.append({"id": aid, "name": ""})
        hidden = self.cfg.get("hotfix_hidden") or []
        if aid in hidden:
            hidden.remove(aid)
        self.cfg["hotfix_article"] = aid
        save_config(self.cfg)
        self._hf_fill_articles(select=aid)
        self.hf_q_var.set("")
        self.hotfix_open()

    def hotfix_remove(self):
        a = self._hf_current()
        if not a or not self.ask(tr("„{0}“ aus der Liste nehmen? Mit „＋ Artikel …“ und dem Link kommt er wieder.",
                                    self._hf_name(a)), yes=tr("Entfernen"), no=tr("Abbrechen")):
            return
        own = self.cfg.get("hotfix_articles") or []
        if any(x.get("id") == a["id"] for x in own):
            self.cfg["hotfix_articles"] = [x for x in own if x.get("id") != a["id"]]
        if not a.get("own") or any(a["id"] == b["id"] for b in article_list({}, self._hf_remote)):
            hidden = self.cfg.setdefault("hotfix_hidden", [])
            if a["id"] not in hidden:
                hidden.append(a["id"])
        self.cfg.pop("hotfix_article", None)
        save_config(self.cfg)
        self._hf_fill_articles()
        self.hotfix_open()

    # ----- Im Hintergrund: Neues melden ----------------------------------------------------------- #
    def _watch_hotfixes(self):
        try:
            if self.cfg.get("hotfix_notify", True) and self.cfg.get("hotfix_autoload", True):
                self.check_hotfixes()
        finally:
            self.after(self.HOTFIX_POLL_MS, self._watch_hotfixes)

    def check_hotfixes(self):
        """Alle Artikel frisch laden; was seit dem letzten Blick neu oder ergänzt ist, oben melden."""
        self._hf_init_state()
        if self._hf_checking:
            return
        self._hf_checking = True
        lang = self._hf_lang()
        need_remote = self._hf_remote is None
        known_remote = list(self._hf_remote or [])
        mine = {"hotfix_articles": list(self.cfg.get("hotfix_articles") or []),
                "hotfix_hidden": list(self.cfg.get("hotfix_hidden") or [])}

        def work():
            remote = remote_articles() if need_remote else None
            arts = article_list(mine, remote if remote is not None else known_remote)
            recs, errs = [], []
            for a in arts:
                try:
                    rec = fetch_article(a["id"], lang)
                    save_cached(rec)
                    recs.append(rec)
                except Exception as e:  # noqa – offline, Seite umgebaut …
                    errs.append(f"{a['id']}: {e}")
            return remote, recs, errs

        def done(res, err):
            self._hf_checking = False
            if err or not res:
                log.info("Hotfix-Prüfung: %s", err)
                return
            remote, recs, errs = res
            for e in errs:
                log.info("Hotfix-Prüfung: %s", e)
            if remote is not None:
                self._hf_remote = remote
            for rec in recs:
                self._hf_checked(rec)
            self._hf_update_nav()
            if getattr(self, "hf_art_cb", None) is not None and self.hf_art_cb.winfo_exists():
                cur = self._hf_current()
                self._hf_fill_articles(select=cur["id"] if cur else "")
        self.run_quiet(work, done)

    def _hf_checked(self, rec: dict):
        key = (rec["id"], rec["lang"])
        self._hf_recs[key] = rec
        self._hf_name_from(rec)
        known = self._hf_known(key)
        if known is None:                       # erster Blick: alles Bisherige gilt als bekannt
            self._hf_set_known(key, snapshot(rec))
            return
        if self.current_page == "hotfixes" and self._hf_key() == key:
            self._hf_show(rec)                  # wird gerade angesehen – Markierung direkt in der Seite
            return
        ch = changes(rec, known)
        if not ch:
            return
        self._hf_pending[key] = ch
        sig = f"{key}:" + ",".join(f"{k}={snapshot(rec).get(k, {}).get('h')}" for k in sorted(ch))
        if sig in self._hf_notified:
            return
        self._hf_notified.add(sig)
        by_key = {day_key(d): d for d in rec.get("days") or []}
        dates = [by_key[k]["date"] for k in ch if k in by_key][:2]
        name = next((self._hf_name(a) for a in self.hotfix_articles() if a["id"] == rec["id"]), rec.get("title", ""))
        if any(v == "new" for v in ch.values()):
            text = tr("Neue Hotfixes von Blizzard – {0}: {1}", name, ", ".join(dates))
        else:
            text = tr("Blizzard hat die Hotfixes ergänzt – {0}: {1}", name, ", ".join(dates))
        self.notify(text, "update", [(tr("Ansehen"), lambda aid=rec["id"]: self.hotfix_show_article(aid))],
                    key=f"hotfix-{rec['id']}")
