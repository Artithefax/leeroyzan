"""Seite „Berufe“: das Berufe-Wiki – alle Rezepte eines Berufs mit Materialien, Fertigkeit und Quellen, alles mit
Links zu Wowhead. (Mixin, wird in App eingemischt)."""
from __future__ import annotations

import time

from tkinter import ttk
import tkinter as tk

from ..config import log, save_config
from ..discordshare import share_text_messages
from ..i18n import cur_lang, tr
from ..images import cached_image, can_convert, fetch_images, icon_url
from ..professions import (
    BLOCK_PAUSE,
    DIFFICULTY,
    EDITIONS,
    SM_KINDS,
    SOURCES,
    WowheadBlocked,
    difficulty,
    entity_url,
    fetch_detail,
    fetch_profession,
    filter_recipes,
    is_fresh,
    is_known,
    item_name,
    item_quality,
    known_recipes,
    load_cached,
    load_detail,
    prof_name,
    professions_for,
    save_cached,
    save_detail,
    skill_for_name,
    skill_url,
    source_codes,
)
from ..reports import QUALITY_COLORS, fmt_money
from ..wowhead import WOWHEAD_EDITIONS, WOWHEAD_LISTS, wowhead_list_more, wowhead_list_rows
from .dialogs import Placeholder
from .discordshare import DISCORD_BTN
from .theme import THEME

DIFF_COLORS = {"orange": "#ff8040", "yellow": "#ffff00", "green": "#40bf40", "grey": "#9d9d9d"}
NOT_YET = "#5b625f"               # noch nicht lernbar – dunkler als „grau“ (lernbar, bringt aber nichts mehr)
DETAIL_ROWS = 8


def diff_text(kind: str) -> str:
    return {"orange": tr("orange"), "yellow": tr("gelb"), "green": tr("grün"), "grey": tr("grau")}.get(kind, "")


def source_text(code: int) -> str:
    return {1: tr("Hergestellt"), 2: tr("Drop"), 3: tr("PvP"), 4: tr("Quest"), 5: tr("Händler"), 6: tr("Lehrer"),
            7: tr("Entdeckung"), 8: tr("Einlösung"), 10: tr("Startfähigkeit"), 11: tr("Ereignis"), 12: tr("Erfolg"),
            16: tr("Geangelt"), 17: tr("Gesammelt"), 21: tr("Taschendiebstahl"),
            23: tr("Gekürschnert")}.get(code, SOURCES.get(code, str(code)))


def filter_labels() -> list[tuple[str, str]]:
    return [("all", tr("Alle Quellen")), ("trainer", tr("Lehrer")), ("vendor", tr("Händler")),
            ("drop", tr("Drop")), ("quest", tr("Quest")), ("none", tr("Ohne Angabe"))]


class ProfessionsPage:
    """Teil des Hauptfensters (wird in App eingemischt)."""

    PF_DETAIL_DELAY_MS = 600          # erst nach kurzem Verweilen die Quellen von Wowhead holen

    # ----- Aufbau ---------------------------------------------------------------------------- #
    def _page_professions(self):
        page, head = self._page("professions", tr("Nachschlagen"), tr("Berufe-Wiki"))
        self._pf_init_state()
        self.pf_q_var = tk.StringVar()
        self.pf_skill_var = tk.StringVar(value=str(self.cfg.get("prof_my_skill") or ""))
        self.pf_only_var = tk.BooleanVar(value=bool(self.cfg.get("prof_only_makeable", False)))
        self.pf_info_var = tk.StringVar(value="")
        self._pf_rows: dict[str, dict] = {}
        self._pf_search_job = None
        self._pf_detail_job = None
        self.pf_links: list[str] = []
        self.pf_imgs: dict = {}

        row = ttk.Frame(page)
        row.pack(fill="x", pady=(12, 0))
        self.pf_prof_cb = ttk.Combobox(row, state="readonly", width=18)
        self.pf_prof_cb.pack(side="left")
        self.pf_prof_cb.bind("<<ComboboxSelected>>", lambda e: self._pf_prof_changed())
        self.pf_ed_cb = ttk.Combobox(row, state="readonly", width=20,
                                     values=[tr(dict(WOWHEAD_EDITIONS)[e]) for e in EDITIONS])
        self.pf_ed_cb.pack(side="left", padx=(8, 0))
        self.pf_ed_cb.current(EDITIONS.index(self._pf_edition()))
        self.pf_ed_cb.bind("<<ComboboxSelected>>", lambda e: self._pf_edition_changed())
        self.pf_entry = ttk.Entry(row, textvariable=self.pf_q_var)
        self.pf_entry.pack(side="left", fill="x", expand=True, padx=(8, 0))
        Placeholder(self.pf_entry, self.pf_q_var, tr("Suchen: Rezept, Material, Händler …"))
        self.pf_q_var.trace_add("write", lambda *a: self._pf_search_later())
        self.pf_entry.bind("<Escape>", lambda e: self.pf_q_var.set(""))
        self.pf_src_cb = ttk.Combobox(row, state="readonly", width=14, values=[label for _, label in filter_labels()])
        self.pf_src_cb.pack(side="left", padx=(8, 0))
        keys = [k for k, _ in filter_labels()]
        self.pf_src_cb.current(keys.index(self.cfg.get("prof_filter")) if self.cfg.get("prof_filter") in keys else 0)
        self.pf_src_cb.bind("<<ComboboxSelected>>", lambda e: self._pf_filter_changed())
        ttk.Button(row, text=tr("⟳ Neu laden"), command=lambda: self.profession_refresh(manual=True)).pack(
            side="left", padx=(8, 0))

        row2 = ttk.Frame(page)
        row2.pack(fill="x", pady=(8, 0))
        ttk.Label(row2, text=tr("Deine Fertigkeit:"), style="Body.TLabel").pack(side="left")
        sk = ttk.Spinbox(row2, from_=0, to=525, width=5, textvariable=self.pf_skill_var,
                         command=self._pf_skill_changed)
        sk.pack(side="left", padx=(6, 0))
        sk.bind("<KeyRelease>", lambda e: self._pf_skill_changed())
        ttk.Checkbutton(row2, text=tr("nur, was ich schon herstellen kann"), variable=self.pf_only_var,
                        command=self._pf_skill_changed, style="Plain.TCheckbutton").pack(side="left", padx=(10, 0))
        ttk.Label(row2, textvariable=self.pf_info_var, style="Body.TLabel", wraplength=700, justify="left").pack(
            side="left", padx=(14, 0), fill="x", expand=True)

        body = ttk.Frame(page)
        body.pack(fill="both", expand=True, pady=(8, 0))
        left = ttk.Frame(body, width=470)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        frame, self.pf_tv = self._list(left, (("name", tr("Rezept")), ("lvl", tr("Stufe")), ("src", tr("Quelle")),
                                              ("known", "✓")), (222, 64, 128, 35), stretch=("name",))
        frame.pack(fill="both", expand=True)
        for i, c in enumerate(QUALITY_COLORS):
            self.pf_tv.tag_configure(f"q{i}", foreground=c)
        for k, c in DIFF_COLORS.items():
            self.pf_tv.tag_configure(f"d_{k}", foreground=c)
        self.pf_tv.tag_configure("d_", foreground=NOT_YET)
        self.pf_tv.bind("<<TreeviewSelect>>", lambda e: self._pf_selected())
        self.pf_tv.bind("<Double-1>", lambda e: self.profession_open_web())

        box = self._card_box(body, pady=(0, 0), side="left", fill="both", expand=True, padx=(14, 0))
        tf, self.pf_text = self._text(box, height=8)
        tf.pack(fill="both", expand=True)
        self._pf_tags()
        btns = ttk.Frame(box, style="Panel.TFrame")
        btns.pack(fill="x", pady=(10, 0))
        self.pf_web_btn = ttk.Button(btns, text=tr("Auf Wowhead öffnen ↗"), style="Primary.TButton",
                                     command=self.profession_open_web)
        self.pf_web_btn.pack(side="left")
        self.pf_copy_btn = ttk.Button(btns, text=tr("Text kopieren"), command=self.profession_copy)
        self.pf_copy_btn.pack(side="left", padx=(6, 0))
        self.pf_discord_btn = ttk.Button(btns, text=DISCORD_BTN, command=self.share_profession_discord)
        self.pf_discord_btn.pack(side="left", padx=(6, 0))
        self._pf_fill_profs()
        self._set_text(self.pf_text, parts=[(tr("Wähle links ein Rezept – rechts stehen Materialien, Fertigkeit und "
                                                "woher du es bekommst, alles mit Links zu Wowhead."), "dim")])
        self._pf_buttons()

    def _pf_init_state(self):
        if getattr(self, "_pf_recs", None) is None:
            self._pf_recs: dict[tuple, dict] = {}         # (Ausgabe, Sprache, Beruf) -> Rezepte
            self._pf_details: dict[tuple, dict] = {}      # (Ausgabe, Sprache, Rezept) -> Quellen von Wowhead
            self._pf_errors: dict[tuple, Exception] = {}
            self._pf_loading: set[tuple] = set()
            self._pf_block_until = 0.0
            self._pf_img_asked: set = set()

    def _pf_tags(self):
        t, txt = THEME, self.pf_text
        fam, size = self.fonts["base"][0], self.fonts["base"][1]
        txt.tag_configure("pftitle", font=self.fonts["card"], spacing3=2)
        txt.tag_configure("pfhead", foreground=t["gold"], font=self.fonts["label"], spacing1=12, spacing3=4)
        txt.tag_configure("pfsub", foreground=t["text"], font=self.fonts["bold"], spacing1=6)
        txt.tag_configure("pfrow", lmargin1=14, lmargin2=34, spacing1=1, spacing3=1)
        txt.tag_configure("pfrow2", lmargin1=30, lmargin2=50, spacing1=1, spacing3=1)
        txt.tag_configure("pfnote", foreground=t["text_dim"], font=(fam, size, "italic"))
        txt.tag_configure("pflink", underline=False)
        txt.tag_bind("pflink", "<Button-1>", self._pf_link_click)
        txt.tag_bind("pflink", "<Enter>", lambda e: txt.configure(cursor="hand2"))
        txt.tag_bind("pflink", "<Leave>", lambda e: txt.configure(cursor=""))
        for i, c in enumerate(QUALITY_COLORS):
            txt.tag_configure(f"q{i}", foreground=c)
        for k, c in DIFF_COLORS.items():
            txt.tag_configure(f"d_{k}", foreground=c, font=self.fonts["bold"])

    # ----- Auswahl: Beruf, Ausgabe, Filter -------------------------------------------------------- #
    def _pf_edition(self) -> str:
        ed = self.cfg.get("prof_edition") or self.cfg.get("wowhead_edition") or "forever"
        return ed if ed in EDITIONS else "forever"

    def _pf_profs(self) -> list[tuple]:
        return professions_for(self._pf_edition())

    def _pf_default_skill(self) -> int:
        """Gespeicherte Wahl, sonst der erste Herstellungsberuf eines Charakters aus Leeroylink."""
        want = self.cfg.get("prof_skill")
        ids = [p[0] for p in self._pf_profs()]
        if want in ids:
            return want
        for c in (getattr(self, "link_state", {}) or {}).get("chars", {}).values():
            for s in c.get("skills") or []:
                sid = skill_for_name(s.get("name"))
                if sid in ids[:8]:
                    return sid
        return 197 if 197 in ids else ids[0]

    def _pf_fill_profs(self):
        profs = self._pf_profs()
        self._pf_prof_ids = [p[0] for p in profs]
        self.pf_prof_cb.configure(values=[prof_name(p[0], cur_lang()) for p in profs])
        self.pf_prof_cb.current(self._pf_prof_ids.index(self._pf_default_skill()))

    def _pf_skill(self) -> int:
        i = self.pf_prof_cb.current() if getattr(self, "pf_prof_cb", None) is not None else -1
        ids = getattr(self, "_pf_prof_ids", [])
        return ids[i] if 0 <= i < len(ids) else self._pf_default_skill()

    def _pf_key(self) -> tuple:
        return (self._pf_edition(), cur_lang(), self._pf_skill())

    def _pf_prof_changed(self):
        self.cfg["prof_skill"] = self._pf_skill()
        save_config(self.cfg)
        self.pf_q_var.set("")
        self.profession_open()

    def _pf_edition_changed(self):
        i = self.pf_ed_cb.current()
        if 0 <= i < len(EDITIONS):
            self.cfg["prof_edition"] = EDITIONS[i]
            save_config(self.cfg)
        self._pf_fill_profs()
        self.profession_open()

    def _pf_filter_changed(self):
        keys = [k for k, _ in filter_labels()]
        i = self.pf_src_cb.current()
        self.cfg["prof_filter"] = keys[i] if 0 <= i < len(keys) else "all"
        save_config(self.cfg)
        self._pf_fill()

    def _pf_filter(self) -> str:
        keys = [k for k, _ in filter_labels()]
        i = self.pf_src_cb.current()
        return keys[i] if 0 <= i < len(keys) else "all"

    def _pf_my_skill(self) -> int | None:
        raw = self.pf_skill_var.get().strip()
        return int(raw) if raw.isdigit() and int(raw) > 0 else None

    def _pf_skill_changed(self):
        sk = self._pf_my_skill()
        self.cfg["prof_my_skill"] = sk or ""
        self.cfg["prof_only_makeable"] = bool(self.pf_only_var.get())
        save_config(self.cfg)
        self._pf_search_later()

    # ----- Laden ------------------------------------------------------------------------------ #
    def profession_open(self):
        """Seite gezeigt: sofort den letzten Stand (auch offline), älter als eine Woche → frisch von Wowhead."""
        self._pf_init_state()
        key = self._pf_key()
        rec = self._pf_recs.get(key) or load_cached(*key)
        if rec:
            self._pf_recs[key] = rec
        self._pf_fill()
        if not rec or not is_fresh(rec):
            self.profession_refresh()
        self.after(50, lambda: self._pf_alive() and self.pf_entry.focus_set())

    def _pf_blocked(self) -> bool:
        return time.time() < self._pf_block_until

    def profession_refresh(self, manual: bool = False):
        key = self._pf_key()
        if key in self._pf_loading:
            return
        if self._pf_blocked() and not manual:
            self._pf_info()
            return
        if not self.cfg.get("prof_autoload", True) and not manual:
            self._pf_info()
            return
        self._pf_loading.add(key)
        self._pf_info()

        def work():
            rec = fetch_profession(*key)
            save_cached(rec)
            return rec

        def done(rec, err):
            self._pf_loading.discard(key)
            if err:
                if isinstance(err, WowheadBlocked):
                    self._pf_block_until = time.time() + BLOCK_PAUSE
                self._pf_errors[key] = err
                log.warning("Berufe %s nicht geladen: %s", key, err)
                if manual:
                    self.notify(self._pf_error_text(err), "warn", key="prof-load")
            else:
                self._pf_errors.pop(key, None)
                self._pf_recs[key] = rec
                if manual:
                    self.set_status(tr("{0}: {1} Rezepte von Wowhead geladen.", prof_name(key[2], key[1]),
                                       len(rec["recipes"])))
            if self.current_page == "professions" and self._pf_key() == key and self._pf_alive():
                self._pf_fill()
        self.run_quiet(work, done)

    def _pf_error_text(self, err) -> str:
        if isinstance(err, WowheadBlocked):
            return tr("Wowhead möchte gerade bestätigt haben, dass ein Mensch fragt (zu viele Abrufe). In ein paar "
                      "Minuten geht es wieder – bis dahin zeigt Leeroyzan, was es schon hat.")
        return tr("Wowhead ließ sich gerade nicht erreichen: {0}", err)

    def _pf_alive(self) -> bool:
        return getattr(self, "pf_tv", None) is not None and self.pf_tv.winfo_exists()

    def _pf_rec(self) -> dict | None:
        return self._pf_recs.get(self._pf_key())

    # ----- Liste ------------------------------------------------------------------------------- #
    def _pf_search_later(self):
        if self._pf_search_job is not None:
            try:
                self.after_cancel(self._pf_search_job)
            except tk.TclError:
                pass
        self._pf_search_job = self.after(200, self._pf_search_now)

    def _pf_search_now(self):
        self._pf_search_job = None
        if self._pf_alive():
            self._pf_fill()

    def _pf_known(self) -> dict:
        return known_recipes((getattr(self, "link_state", {}) or {}).get("chars", {}), self._pf_skill())

    def _pf_fill(self):
        tv = self.pf_tv
        keep = tv.selection()[0] if tv.selection() else ""
        tv.delete(*tv.get_children())
        self._pf_rows = {}
        rec = self._pf_rec()
        self._pf_info()
        if not rec:
            self._pf_show(None)
            return
        sk = self._pf_my_skill()
        rows = filter_recipes(rec, self.pf_q_var.get(), self._pf_filter(), sk, bool(self.pf_only_var.get()))
        known = self._pf_known()
        for r in rows:
            iid = str(r["id"])
            if iid in self._pf_rows:
                continue
            codes = source_codes(r, rec)
            src = ", ".join(source_text(c) for c in codes[:3]) or "–"
            q = item_quality(rec, r["creates"][0]) if r.get("creates") else r.get("quality")
            tag = f"d_{difficulty(r, sk)}" if sk is not None else (f"q{q}" if isinstance(q, int) and 0 <= q < len(QUALITY_COLORS) else "")
            who = is_known(r, known)
            tv.insert("", "end", iid=iid, values=(r["name"], r["learnedat"] or "", src, "✓" if who else ""),
                      tags=(tag,) if tag else ())
            self._pf_rows[iid] = r
        self._pf_info(len(rows))
        if keep and tv.exists(keep):
            tv.selection_set(keep)
            tv.see(keep)
        elif not tv.selection():
            self._pf_show(None)

    def _pf_info(self, shown: int | None = None):
        if getattr(self, "pf_info_var", None) is None:
            return
        key = self._pf_key()
        rec = self._pf_recs.get(key)
        parts = []
        if rec:
            n = len(rec.get("recipes") or [])
            parts.append(tr("{0} Rezepte", n) if shown is None or shown == n else tr("{0} von {1} Rezepten", shown, n))
            parts.append(tr("Stand {0}", time.strftime(tr("%d.%m.%Y  %H:%M"), time.localtime(float(rec.get("fetched") or 0)))))
        if key in self._pf_loading:
            parts.append(tr("wird von Wowhead geladen …"))
        elif self._pf_errors.get(key):
            parts.append(tr("Wowhead gerade nicht erreichbar") if rec else self._pf_error_text(self._pf_errors[key]))
        elif not rec and not self.cfg.get("prof_autoload", True):
            parts.append(tr("Noch nicht geladen – „⟳ Neu laden“ holt die Rezepte von Wowhead."))
        self.pf_info_var.set("  ·  ".join(parts))

    def _pf_selected_recipe(self) -> dict | None:
        sel = self.pf_tv.selection() if self._pf_alive() else ()
        return self._pf_rows.get(sel[0]) if sel else None

    def _pf_selected(self):
        r = self._pf_selected_recipe()
        self._pf_show(r)
        if self._pf_detail_job is not None:
            try:
                self.after_cancel(self._pf_detail_job)
            except tk.TclError:
                pass
            self._pf_detail_job = None
        if r is not None:
            dkey = (self._pf_edition(), cur_lang(), r["id"])
            if dkey not in self._pf_details:
                det = load_detail(*dkey)
                if det:
                    self._pf_details[dkey] = det
                    self._pf_show(r)
                else:
                    self._pf_detail_job = self.after(self.PF_DETAIL_DELAY_MS, lambda: self._pf_load_detail(r))

    def _pf_load_detail(self, r: dict):
        self._pf_detail_job = None
        dkey = (self._pf_edition(), cur_lang(), r["id"])
        if dkey in self._pf_loading or dkey in self._pf_details or self._pf_blocked():
            return
        if not self.cfg.get("prof_autoload", True):
            return
        self._pf_loading.add(dkey)
        self._pf_show(r)
        ed, lang = dkey[0], dkey[1]

        def work():
            det = fetch_detail(ed, lang, r)
            save_detail(ed, lang, r["id"], det)
            return det

        def done(det, err):
            self._pf_loading.discard(dkey)
            if err:
                if isinstance(err, WowheadBlocked):
                    self._pf_block_until = time.time() + BLOCK_PAUSE
                self._pf_errors[dkey] = err
                log.info("Quellen für Rezept %s nicht geladen: %s", dkey, err)
            else:
                self._pf_errors.pop(dkey, None)
                self._pf_details[dkey] = det
            if self._pf_alive() and self._pf_selected_recipe() is r:
                self._pf_show(r)
        self.run_quiet(work, done)

    # ----- Rechts: das Rezept -------------------------------------------------------------------- #
    def _pf_url(self, kind: str, wid) -> str:
        return entity_url(self._pf_edition(), cur_lang(), kind, wid)

    def _pf_link(self, text: str, url: str, extra: tuple = ()):
        self.pf_links.append(url)
        self.pf_text.insert("end", text, ("pflink", f"pflink:{len(self.pf_links) - 1}", *extra))

    def _pf_link_click(self, event):
        idx = self.pf_text.index(f"@{event.x},{event.y}")
        for t in self.pf_text.tag_names(idx):
            if t.startswith("pflink:"):
                i = int(t.split(":", 1)[1])
                if i < len(self.pf_links):
                    self.open_link(self.pf_links[i])
                return

    def _pf_icon(self, name: str, size: int, wanted: list):
        if not name or not can_convert():
            return None
        url = icon_url(name, "medium" if size > 20 else "small")
        key = (url, (size, size))
        img = self.pf_imgs.get(key)
        if img is None:
            path = cached_image(url, (size, size), fetch=False)
            if path:
                try:
                    img = self.pf_imgs[key] = tk.PhotoImage(master=self, file=str(path))
                except tk.TclError:
                    img = self.pf_imgs[key] = False
            elif key not in self._pf_img_asked:
                wanted.append(key)
        return img or None

    def _pf_show(self, r: dict | None):
        txt = self.pf_text
        rec = self._pf_rec()
        self.pf_links = []
        txt.configure(state="normal")
        txt.delete("1.0", "end")
        self._pf_buttons()
        if not rec:
            key = self._pf_key()
            if key in self._pf_loading:
                msg = tr("Lade die Rezepte von Wowhead …")
            elif self._pf_errors.get(key):
                msg = self._pf_error_text(self._pf_errors[key])
            else:
                msg = tr("Noch nichts geladen. „⟳ Neu laden“ holt die Rezepte von Wowhead.")
            txt.insert("end", msg, "dim")
            txt.configure(state="disabled")
            return
        if r is None:
            txt.insert("end", tr("Wähle links ein Rezept – rechts stehen Materialien, Fertigkeit und woher du es "
                                 "bekommst, alles mit Links zu Wowhead."), "dim")
            txt.configure(state="disabled")
            return
        wanted: list = []
        made = r["creates"][0] if r.get("creates") else None
        q = item_quality(rec, made) if made else r.get("quality")
        qtag = f"q{q}" if isinstance(q, int) and 0 <= q < len(QUALITY_COLORS) else ""
        icon = (rec["items"].get(str(made)) or {}).get("icon") if made else ""
        img = self._pf_icon(icon, 36, wanted)
        if img:
            txt.image_create("end", image=img, padx=0)
            txt.insert("end", "  ", "pftitle")
        self._pf_link(r["name"], self._pf_url("spell", r["id"]), ("pftitle",) + ((qtag,) if qtag else ()))
        txt.insert("end", "\n")
        if made:
            txt.insert("end", tr("Stellt her: "), "dim")
            n = r["creates"][1] if len(r["creates"]) > 1 else 1
            self._pf_link(item_name(rec, made), self._pf_url("item", made), (qtag,) if qtag else ())
            if n and n > 1:
                txt.insert("end", f"  × {n}")
            txt.insert("end", "\n")
        # Fertigkeit
        txt.insert("end", tr("Fertigkeit") + "\n", "pfhead")
        if r.get("learnedat"):
            txt.insert("end", tr("Lernbar ab {0}", r["learnedat"]), "pfrow")
        else:
            txt.insert("end", tr("Lernbar: keine Angabe"), "pfrow")
        if r.get("colors"):
            txt.insert("end", "   ", "pfrow")
            for kind, val in zip(DIFFICULTY, r["colors"]):
                txt.insert("end", f" {val} ", ("pfrow", f"d_{kind}"))
        txt.insert("end", "\n", "pfrow")
        sk = self._pf_my_skill()
        if sk is not None:
            d = difficulty(r, sk)
            if d:
                txt.insert("end", tr("Bei deiner Fertigkeit {0}: ", sk), "pfrow")
                txt.insert("end", diff_text(d), ("pfrow", f"d_{d}"))
                txt.insert("end", "\n", "pfrow")
            else:
                txt.insert("end", tr("Bei deiner Fertigkeit {0}: noch nicht lernbar", sk) + "\n", "pfrow")
        who = is_known(r, self._pf_known())
        if who:
            txt.insert("end", tr("Bekannt bei: {0}", ", ".join(who)) + "\n", "pfrow")
        # Materialien
        if r.get("reagents"):
            txt.insert("end", tr("Materialien") + "\n", "pfhead")
            for wid, n in r["reagents"]:
                e = rec["items"].get(str(wid)) or {}
                ic = self._pf_icon(e.get("icon", ""), 18, wanted)
                if ic:
                    txt.insert("end", " ", "pfrow")
                    txt.image_create("end", image=ic, padx=2)
                txt.insert("end", f" {n} × ", "pfrow")
                rq = e.get("q")
                self._pf_link(item_name(rec, wid), self._pf_url("item", wid),
                              ("pfrow",) + ((f"q{rq}",) if isinstance(rq, int) and 0 <= rq < len(QUALITY_COLORS) else ()))
                txt.insert("end", "\n", "pfrow")
        self._pf_sources(r, rec)
        txt.configure(state="disabled")
        if wanted:
            self._pf_img_asked.update(wanted)

            def got(n, err):
                if self._pf_alive() and self._pf_selected_recipe() is r:
                    self._pf_show(r)
            self.run_quiet(lambda: fetch_images(list(wanted)), got)

    def _pf_sources(self, r: dict, rec: dict):
        txt = self.pf_text
        txt.insert("end", tr("Woher") + "\n", "pfhead")
        codes = source_codes(r, rec)
        if codes:
            txt.insert("end", ", ".join(source_text(c) for c in codes), "pfrow")
            if r.get("cost"):
                txt.insert("end", "  ·  " + tr("Ausbildung {0}", fmt_money(r["cost"])), "pfrow")
            txt.insert("end", "\n", "pfrow")
        else:
            txt.insert("end", tr("Wowhead nennt in der Übersicht keine Quelle.") + "\n", ("pfrow", "dim"))
        it = rec.get("recipe_items", {}).get(str(r.get("item"))) if r.get("item") else None
        if it:
            txt.insert("end", tr("Rezept: "), "pfrow")
            iq = it.get("quality")
            self._pf_link(it["name"], self._pf_url("item", it["id"]),
                          ("pfrow",) + ((f"q{iq}",) if isinstance(iq, int) and 0 <= iq < len(QUALITY_COLORS) else ()))
            if it.get("skill"):
                txt.insert("end", "  " + tr("(benötigt {0} {1})", prof_name(self._pf_skill(), cur_lang()), it["skill"]),
                           ("pfrow", "dim"))
            txt.insert("end", "\n", "pfrow")
        zone_name = self._wh_zone_name() if hasattr(self, "_wh_zone_name") else (lambda z: "")

        def zone(z) -> str:
            name = rec.get("zones", {}).get(str(z)) or (zone_name(z) if z else "")
            return name if name and not str(name).startswith("#") else ""
        dkey = (self._pf_edition(), cur_lang(), r["id"])
        det = self._pf_details.get(dkey)
        if det:
            for lst in det.get("lists") or []:
                if lst["id"] == "taught-by-item":
                    continue
                label = tr(WOWHEAD_LISTS.get(lst["id"], lst["id"]))
                txt.insert("end", label + (f" ({lst['total']})" if lst["total"] > 1 else "") + "\n", "pfsub")
                for row in wowhead_list_rows(lst, zone, DETAIL_ROWS):
                    txt.insert("end", "• ", "pfrow2")
                    if row.get("id") is not None and row.get("kind"):
                        rq = row.get("quality")
                        self._pf_link(row["name"], self._pf_url(row["kind"], row["id"]),
                                      ("pfrow2",) + ((f"q{rq}",) if isinstance(rq, int) else ()))
                    else:
                        txt.insert("end", row["name"], "pfrow2")
                    if row.get("info"):
                        txt.insert("end", "  " + row["info"], ("pfrow2", "dim"))
                    txt.insert("end", "\n", "pfrow2")
                more = wowhead_list_more(lst, DETAIL_ROWS)
                if more:
                    self._pf_link(more, self._pf_url("item" if lst["id"] != "taught-by-npc" else "spell",
                                                     det.get("item") if lst["id"] != "taught-by-npc" else r["id"]),
                                  ("pfrow2", "dim"))
                    txt.insert("end", "\n", "pfrow2")
            if not any(x["id"] != "taught-by-item" for x in det.get("lists") or []):
                txt.insert("end", tr("Wowhead führt keine Händler, Lehrer, Drops oder Quests dafür.") + "\n",
                           ("pfrow", "dim"))
            return
        # noch keine Einzelheiten: was die Übersicht weiß
        for s in (it or {}).get("sm") or []:
            kind = SM_KINDS.get(s.get("t"), "")
            lab = {1: tr("Bei"), 2: tr("In"), 3: tr("In"), 5: tr("Quest")}.get(s.get("t"), "")
            txt.insert("end", "• " + (lab + " " if lab else ""), "pfrow2")
            if kind:
                self._pf_link(s["n"], self._pf_url(kind, s["id"]), ("pfrow2",))
            else:
                txt.insert("end", s["n"], "pfrow2")
            z = zone(s.get("z"))
            if z:
                txt.insert("end", "  " + z, ("pfrow2", "dim"))
            txt.insert("end", "\n", "pfrow2")
        if 6 in codes and rec.get("trainers") and not (it and it.get("sm")):
            names = rec["trainers"][:6]
            txt.insert("end", "• " + tr("Lehrer, z. B. "), "pfrow2")
            for i, t in enumerate(names):
                if i:
                    txt.insert("end", ", ", "pfrow2")
                self._pf_link(t["name"], self._pf_url("npc", t["id"]), ("pfrow2",))
            txt.insert("end", "\n", "pfrow2")
        if dkey in self._pf_loading:
            txt.insert("end", tr("Lade alle Quellen von Wowhead …") + "\n", ("pfrow", "pfnote"))
        elif self._pf_errors.get(dkey) or self._pf_blocked():
            txt.insert("end", (self._pf_error_text(WowheadBlocked()) if self._pf_blocked() else
                               tr("Alle Quellen ließen sich gerade nicht laden.")) + "\n", ("pfrow", "pfnote"))
        txt.insert("end", "\n")
        self._pf_link(tr("Alles zum Rezept auf Wowhead ↗"), self._pf_url("spell", r["id"]), ("pfrow", "dim"))

    def _pf_buttons(self):
        r = self._pf_selected_recipe() if self._pf_alive() else None
        for b in (self.pf_copy_btn, self.pf_discord_btn):
            b.configure(state="normal" if r else "disabled")

    # ----- Aktionen ----------------------------------------------------------------------------- #
    def profession_open_web(self):
        r = self._pf_selected_recipe()
        self.open_link(self._pf_url("spell", r["id"]) if r else skill_url(self._pf_edition(), cur_lang(), self._pf_skill()))

    def _pf_recipe_text(self, r: dict, markdown: bool = False) -> str:
        rec = self._pf_rec() or {}
        lines = []
        if r.get("creates"):
            lines.append(tr("Stellt her: {0}", item_name(rec, r["creates"][0])))
        if r.get("learnedat"):
            lines.append(tr("Lernbar ab {0}", r["learnedat"]) +
                         (f" ({' / '.join(str(c) for c in r['colors'])})" if r.get("colors") else ""))
        if r.get("reagents"):
            lines.append("**" + tr("Materialien") + "**" if markdown else tr("Materialien") + ":")
            for wid, n in r["reagents"]:
                name = item_name(rec, wid)
                lines.append(f"• {n} × " + (f"[{name}]({self._pf_url('item', wid)})" if markdown else name))
        codes = source_codes(r, rec)
        if codes:
            src = ", ".join(source_text(c) for c in codes)
            if r.get("cost"):
                src += " · " + tr("Ausbildung {0}", fmt_money(r["cost"]))
            lines.append(("**" + tr("Woher") + ":** " if markdown else tr("Woher") + ": ") + src)
        it = rec.get("recipe_items", {}).get(str(r.get("item"))) if r.get("item") else None
        if it:
            lines.append(tr("Rezept: ") + (f"[{it['name']}]({self._pf_url('item', it['id'])})" if markdown else it["name"]))
            for s in it.get("sm") or []:
                lines.append("  – " + s["n"])
        return "\n".join(lines)

    def profession_copy(self):
        r = self._pf_selected_recipe()
        if not r:
            return
        self.clipboard_clear()
        self.clipboard_append(f"{r['name']}\n{self._pf_recipe_text(r)}\n{self._pf_url('spell', r['id'])}")
        self.set_status(tr("Rezept in die Zwischenablage kopiert."))

    def share_profession_discord(self):
        r = self._pf_selected_recipe()
        if not r:
            return
        prof = prof_name(self._pf_skill(), cur_lang())
        self.discord_share(tr("Rezept „{0}“", r["name"]),
                           lambda c, a, o: share_text_messages(r["name"], self._pf_recipe_text(r, markdown=True),
                                                               self._pf_url("spell", r["id"]),
                                                               tr("Berufe-Wiki · {0}", prof), comment=c, author=a))
