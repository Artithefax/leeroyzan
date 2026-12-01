"""Seite „Berufe“: das Berufe-Wiki – alle Rezepte eines Berufs mit Materialien, Fertigkeit und Quellen, alles mit
Links zu Wowhead. (Mixin, wird in App eingemischt)."""
from __future__ import annotations

import time
from pathlib import Path

from tkinter import filedialog, ttk
import tkinter as tk

from ..config import log, save_config
from ..discordshare import share_text_messages
from ..i18n import cur_lang, tr
from ..images import cached_image, can_convert, fetch_images, icon_url
from ..auction import auc_day_date, auctionator_savedvariables
from ..professions import (
    AH_CUT,
    BLOCK_PAUSE,
    DIFFICULTY,
    EDITIONS,
    SM_KINDS,
    SOURCES,
    WowheadBlocked,
    category_path,
    char_status,
    chars_with,
    difficulty,
    downloads_dir,
    find_saved_pages,
    import_saved_page,
    in_category,
    matches_show,
    reagent_origin,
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
    load_prices,
    newest_realm,
    price_map,
    prof_name,
    professions_for,
    recipe_cost,
    recipe_value,
    save_cached,
    save_detail,
    skill_for_name,
    skill_url,
    source_codes,
)
from ..reports import QUALITY_COLORS, fmt_money
from ..wowhead import WOWHEAD_EDITIONS, WOWHEAD_LISTS, WowheadChallenge, wowhead_list_more, wowhead_list_rows
from .dialogs import Placeholder
from .discordshare import DISCORD_BTN
from .theme import THEME

def money_short(copper) -> str:
    """Für die Liste: ab 1 Gold ohne Kupfer (1g 23s statt 1g 23s 45k)."""
    if copper is None:
        return ""
    c = int(copper)
    return fmt_money(c - c % 100 if c >= 10000 else c)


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


def show_labels() -> list[tuple[str, str]]:
    return [("all", tr("Alles")), ("known", tr("Kann ich herstellen")), ("learnable", tr("Jetzt lernbar")),
            ("later", tr("Kommt noch (Fertigkeit zu niedrig)")), ("missing", tr("Noch nicht gelernt"))]


CAT_ORDER = ("weapon", "armor", "consumable", "reagent", "enchant", "bag", "ammo", "gem", "glyph", "misc", "other",
             "unknown")


def cat_label(key: str) -> str:
    """Name eines Knotens im Kategorienbaum (Schlüssel aus professions.category_path)."""
    if key.startswith("t:"):
        return key[2:]
    return {"weapon": tr("Waffen"), "armor": tr("Rüstung"), "consumable": tr("Verbrauchbares"),
            "reagent": tr("Handwerkswaren"), "enchant": tr("Verzauberungen"), "bag": tr("Taschen & Köcher"),
            "ammo": tr("Munition"), "gem": tr("Edelsteine"), "glyph": tr("Glyphen"), "misc": tr("Verschiedenes"),
            "other": tr("Sonstiges"), "unknown": tr("Ohne Einteilung"),
            "1h": tr("Einhand"), "2h": tr("Zweihand"), "ranged": tr("Fernkampf"),
            "axe": tr("Axt"), "bow": tr("Bogen"), "gun": tr("Schusswaffe"), "mace": tr("Streitkolben"),
            "polearm": tr("Stangenwaffe"), "sword": tr("Schwert"), "staff": tr("Stab"), "fist": tr("Faustwaffe"),
            "dagger": tr("Dolch"), "thrown": tr("Wurfwaffe"), "crossbow": tr("Armbrust"), "wand": tr("Zauberstab"),
            "fishing": tr("Angelrute"),
            "head": tr("Kopf"), "neck": tr("Hals"), "shoulder": tr("Schultern"), "shirt": tr("Hemd"),
            "chest": tr("Brust"), "waist": tr("Taille"), "legs": tr("Beine"), "feet": tr("Füße"),
            "wrist": tr("Handgelenke"), "hands": tr("Hände"), "finger": tr("Finger"), "trinket": tr("Schmuckstück"),
            "shield": tr("Schild"), "back": tr("Rücken"), "tabard": tr("Wappenrock"), "offhand": tr("Nebenhand"),
            "cloth": tr("Stoff"), "leather": tr("Leder"), "mail": tr("Kette"), "plate": tr("Platte"),
            "potion": tr("Tränke"), "elixir": tr("Elixiere"), "flask": tr("Fläschchen"), "scroll": tr("Schriftrollen"),
            "food": tr("Essen & Trinken"), "enhancement": tr("Gegenstandsverbesserungen"), "bandage": tr("Verbände"),
            "parts": tr("Teile"), "explosives": tr("Sprengstoff"), "devices": tr("Geräte"),
            "jewelcrafting": tr("Juwelierskunst"), "metal": tr("Metall & Stein"), "meat": tr("Fleisch"),
            "herb": tr("Kräuter"), "elemental": tr("Elementar"), "enchanting": tr("Verzauberkunst")}.get(key, key)


STATUS_COLORS = {"known": "#40bf40", "learnable": "#ffd100", "later": "#8a8f8c"}


class ProfessionsPage:
    """Teil des Hauptfensters (wird in App eingemischt)."""

    PF_DETAIL_DELAY_MS = 600          # erst nach kurzem Verweilen die Quellen von Wowhead holen

    # ----- Aufbau ---------------------------------------------------------------------------- #
    def _page_professions(self):
        page, head = self._page("professions", tr("Nachschlagen"), tr("Berufe-Wiki"))
        self._pf_init_state()
        self.pf_q_var = tk.StringVar()
        self.pf_skill_var = tk.StringVar(value=str(self.cfg.get("prof_my_skill") or ""))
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

        ttk.Button(row, text=tr("Seite einlesen …"), command=self.profession_import_dialog).pack(side="left", padx=(8, 0))

        row2 = ttk.Frame(page)
        row2.pack(fill="x", pady=(8, 0))
        ttk.Label(row2, text=tr("Charakter:"), style="Body.TLabel").pack(side="left")
        self.pf_char_cb = ttk.Combobox(row2, state="readonly", width=22)
        self.pf_char_cb.pack(side="left", padx=(6, 0))
        self.pf_char_cb.bind("<<ComboboxSelected>>", lambda e: self._pf_char_changed())
        ttk.Label(row2, text=tr("Fertigkeit:"), style="Body.TLabel").pack(side="left", padx=(12, 0))
        sk = ttk.Spinbox(row2, from_=0, to=525, width=5, textvariable=self.pf_skill_var,
                         command=self._pf_skill_changed)
        sk.pack(side="left", padx=(6, 0))
        sk.bind("<KeyRelease>", lambda e: self._pf_skill_changed())
        ttk.Label(row2, text=tr("Zeigen:"), style="Body.TLabel").pack(side="left", padx=(12, 0))
        self.pf_show_cb = ttk.Combobox(row2, state="readonly", width=30, values=[lab for _, lab in show_labels()])
        self.pf_show_cb.pack(side="left", padx=(6, 0))
        keys = [k for k, _ in show_labels()]
        self.pf_show_cb.current(keys.index(self.cfg.get("prof_show")) if self.cfg.get("prof_show") in keys else 0)
        self.pf_show_cb.bind("<<ComboboxSelected>>", lambda e: self._pf_show_changed())
        self.pf_realm_cb = ttk.Combobox(row2, state="readonly", width=16)
        self.pf_realm_cb.bind("<<ComboboxSelected>>", lambda e: self._pf_realm_changed())
        ttk.Label(page, textvariable=self.pf_info_var, style="Body.TLabel", wraplength=900, justify="left").pack(
            anchor="w", fill="x", pady=(6, 0))
        self._pf_import_box(page)

        body = ttk.Frame(page)
        body.pack(fill="both", expand=True, pady=(8, 0))
        self.pf_body = body
        tree_box = ttk.Frame(body, width=220)
        tree_box.pack(side="left", fill="y")
        tree_box.pack_propagate(False)
        self.pf_cat_tv = ttk.Treeview(tree_box, show="tree", selectmode="browse")
        sb = ttk.Scrollbar(tree_box, orient="vertical", command=self.pf_cat_tv.yview)
        self.pf_cat_tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.pf_cat_tv.pack(side="left", fill="both", expand=True)
        self.pf_cat_tv.column("#0", width=200, stretch=True)
        self.pf_cat_tv.bind("<<TreeviewSelect>>", lambda e: self._pf_cat_selected())
        self.pf_cat_tv.bind("<<TreeviewOpen>>", lambda e: self._pf_cat_toggled(True))
        self.pf_cat_tv.bind("<<TreeviewClose>>", lambda e: self._pf_cat_toggled(False))
        left = ttk.Frame(body, width=470)
        left.pack(side="left", fill="y", padx=(10, 0))
        left.pack_propagate(False)
        frame, self.pf_tv = self._list(left, (("name", tr("Rezept")), ("lvl", tr("Stufe")), ("cost", tr("Kosten")),
                                              ("src", tr("Quelle")), ("known", tr("Status"))), (170, 58, 80, 90, 70),
                                       stretch=("name",))
        for col in ("name", "lvl", "cost"):
            self.pf_tv.heading(col, command=lambda c=col: self._pf_sort_by(c))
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
        self._pf_fill_chars()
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
            self._pf_price_data: dict | None = None    # Auctionator + geteilte Preise (alle Realms)
            self._pf_price_sig = None
            self._pf_prices: dict = {}                 # Realm -> {ID: {"ah", "day", "by"}}
            self._pf_sort = ("lvl", False)
            self._pf_cat: tuple = ()                    # gewählte Kategorie im Baum
            self._pf_open: set[str] = set()             # aufgeklappte Knoten
            self._pf_challenge = 0.0                   # Wowhead hat eine Schutzprüfung geschickt (Zeitpunkt)
            self._pf_tree_busy = False
            self._pf_dl_job = None
            self._pf_importing = False

    # ----- Seiten aus dem Browser einlesen (Wowhead lässt Programme nicht durch) ------------------------ #
    def _pf_import_box(self, page):
        box = self._card_box(page, pady=(8, 0), title=tr("Rezepte aus dem Browser holen"))
        self.pf_import_card = box.master if box.master is not page else box
        ttk.Label(box, style="Panel.TLabel", wraplength=1100, justify="left", text=tr(
            "Wowhead lässt Leeroyzan die Rezepte nicht mehr direkt abrufen – eine Schutzprüfung lässt nur Browser "
            "durch. So kommen sie trotzdem herein: 1. „Im Browser öffnen“. 2. Dort Strg+S drücken und die Seite "
            "(„Webseite, nur HTML“ reicht) in den Download-Ordner speichern. 3. Leeroyzan liest sie von selbst ein. "
            "Das ist je Beruf einmal nötig – danach bleibt die Liste hier, auch offline.")).pack(anchor="w")
        btns = ttk.Frame(box, style="Panel.TFrame")
        btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text=tr("Im Browser öffnen ↗"), style="Primary.TButton",
                   command=lambda: self.open_link(skill_url(self._pf_edition(), cur_lang(), self._pf_skill()))).pack(
            side="left")
        ttk.Button(btns, text=tr("Gespeicherte Seite wählen …"), command=self.profession_import_dialog).pack(
            side="left", padx=(8, 0))
        self.pf_dl_var = tk.StringVar(value="")
        ttk.Label(btns, textvariable=self.pf_dl_var, style="Panel.TLabel", foreground=THEME["text_faint2"]).pack(
            side="left", padx=(12, 0))
        self.pf_import_card.pack_forget()

    def _pf_show_import(self, show: bool):
        card = getattr(self, "pf_import_card", None)
        if card is None:
            return
        try:
            if show and card.winfo_manager() != "pack":
                card.pack(fill="x", pady=(8, 0), before=self.pf_body)
            elif not show and card.winfo_manager() == "pack":
                card.pack_forget()
            self.pf_dl_var.set(tr("Ich schaue in: {0}", self._pf_watch_dirs()[0]))
        except tk.TclError:
            pass

    def _pf_watch_dirs(self) -> list[Path]:
        dirs = [downloads_dir()]
        extra = self.cfg.get("prof_import_dir")
        if extra and Path(extra) not in dirs:
            dirs.append(Path(extra))
        return dirs

    def profession_import_dialog(self):
        paths = filedialog.askopenfilenames(
            title=tr("Gespeicherte Wowhead-Seiten wählen"), initialdir=str(self._pf_watch_dirs()[-1]),
            filetypes=[(tr("Webseiten"), "*.html *.htm"), (tr("Alle Dateien"), "*.*")])
        if paths:
            self.cfg["prof_import_dir"] = str(Path(paths[0]).parent)
            save_config(self.cfg)
            self._pf_import_files([Path(x) for x in paths], manual=True)

    def _pf_import_files(self, paths: list[Path], manual: bool = False):
        """Gespeicherte Seiten im Hintergrund lesen und wie einen Abruf von Wowhead aufheben."""
        if self._pf_importing:
            return
        self._pf_importing = True

        def work():
            done, bad = [], []
            for f in paths:
                try:
                    rec = import_saved_page(f)
                    save_cached(rec)
                    done.append(rec)
                except (OSError, ValueError) as e:
                    bad.append(f"{f.name}: {e}")
            return done, bad

        def finished(res, err):
            self._pf_importing = False
            done, bad = res if res else ([], [str(err)])
            for rec in done:
                key = (rec["edition"], rec["lang"], rec["skill"])
                self._pf_recs[key] = rec
                self._pf_errors.pop(key, None)
            if done:
                names = ", ".join(f"{prof_name(r['skill'], r['lang'])} ({len(r['recipes'])})" for r in done)
                self.notify(tr("Von Wowhead eingelesen: {0}", names), "ok", timeout=12000)
                log.info("Berufe eingelesen: %s", names)
                cur = [r for r in done if (r["edition"], r["lang"], r["skill"]) == self._pf_key()]
                if not cur and done and self._pf_alive():   # anderer Beruf: dorthin wechseln
                    r = done[-1]
                    if r["edition"] in EDITIONS and r["edition"] != self._pf_edition():
                        self.cfg["prof_edition"] = r["edition"]
                        self.pf_ed_cb.current(EDITIONS.index(r["edition"]))
                        self._pf_fill_profs()
                    if r["skill"] in getattr(self, "_pf_prof_ids", []):
                        self.pf_prof_cb.current(self._pf_prof_ids.index(r["skill"]))
                        self.cfg["prof_skill"] = r["skill"]
                    save_config(self.cfg)
                    self._pf_cat = ()
                    self._pf_fill_chars()
                if self._pf_alive():
                    self._pf_fill()
            if bad and manual:
                self.warn(tr("Nicht eingelesen:") + "\n" + "\n".join(bad))
            elif bad:
                log.info("Seiten nicht eingelesen: %s", "; ".join(bad))
        self.run_quiet(work, finished)

    def _pf_watch_downloads(self):
        """Solange die Seite offen ist: neue gespeicherte Wowhead-Seiten im Download-Ordner von selbst einlesen."""
        self._pf_dl_job = None
        if self.current_page != "professions" or not self._pf_alive():
            return
        since = float(self.cfg.get("prof_dl_since") or 0)
        found = []
        for d in self._pf_watch_dirs():
            found += find_saved_pages(d, since)
        if found:
            newest = max(f.stat().st_mtime for f in found)
            self.cfg["prof_dl_since"] = newest
            save_config(self.cfg)
            self._pf_import_files(found)
        self._pf_dl_job = self.after(4000, self._pf_watch_downloads)

    # ----- Charakter, Anzeige, Kategorien -------------------------------------------------------------- #
    def _pf_chars(self) -> list[dict]:
        return chars_with((getattr(self, "link_state", {}) or {}).get("chars", {}), self._pf_skill())

    def _pf_fill_chars(self):
        chars = self._pf_chars()
        self._pf_char_list = chars
        labels = [tr("— kein Charakter —")] + [f"{c['name']} ({c['rank']}" + (f"/{c['max']}" if c.get("max") else "") + ")"
                                                for c in chars]
        self.pf_char_cb.configure(values=labels)
        want = self.cfg.get("prof_char")
        idx = next((i + 1 for i, c in enumerate(chars) if c["key"] == want), 0)
        if not idx and chars and want is None:
            idx = 1                                  # anfangs: der Charakter mit der höchsten Fertigkeit
        self.pf_char_cb.current(idx)
        if idx:
            self.pf_skill_var.set(str(chars[idx - 1]["rank"] or ""))

    def _pf_char(self) -> dict | None:
        i = self.pf_char_cb.current() if getattr(self, "pf_char_cb", None) is not None else 0
        chars = getattr(self, "_pf_char_list", [])
        if 0 < i <= len(chars):
            ch = dict(chars[i - 1])
            sk = self._pf_my_skill()
            if sk is not None:
                ch["rank"] = sk                      # eingetippte Fertigkeit gilt („was wäre, wenn“)
            return ch
        return None

    def _pf_char_changed(self):
        i = self.pf_char_cb.current()
        chars = getattr(self, "_pf_char_list", [])
        self.cfg["prof_char"] = chars[i - 1]["key"] if 0 < i <= len(chars) else ""
        if 0 < i <= len(chars):
            self.pf_skill_var.set(str(chars[i - 1]["rank"] or ""))
            self.cfg["prof_my_skill"] = chars[i - 1]["rank"] or ""
        save_config(self.cfg)
        self._pf_fill()
        r = self._pf_selected_recipe()
        if r is not None:
            self._pf_show(r)

    def _pf_show_filter(self) -> str:
        keys = [k for k, _ in show_labels()]
        i = self.pf_show_cb.current() if getattr(self, "pf_show_cb", None) is not None else 0
        return keys[i] if 0 <= i < len(keys) else "all"

    def _pf_show_changed(self):
        self.cfg["prof_show"] = self._pf_show_filter()
        save_config(self.cfg)
        self._pf_fill()

    def _pf_status(self, r: dict, known_all: dict) -> str:
        """known / learnable / later für den gewählten Charakter – ohne Charakter aus der eingetippten Fertigkeit
        (bekannt = irgendein Charakter kennt es)."""
        ch = self._pf_char()
        if ch:
            return char_status(r, ch)
        if is_known(r, known_all):
            return "known"
        sk = self._pf_my_skill()
        if sk is None:
            return ""
        return "learnable" if sk >= (r.get("learnedat") or 0) else "later"

    def _pf_status_text(self, status: str, r: dict) -> str:
        return {"known": "✓", "learnable": tr("lernbar"),
                "later": tr("ab {0}", r.get("learnedat")) if r.get("learnedat") else tr("später")}.get(status, "")

    def _pf_cat_selected(self):
        if self._pf_tree_busy:
            return
        sel = self.pf_cat_tv.selection()
        path = tuple(sel[0].split("|")) if sel and sel[0] != "*" else ()
        if path != self._pf_cat:
            self._pf_cat = path
            self._pf_fill()

    def _pf_cat_toggled(self, opened: bool):
        node = self.pf_cat_tv.focus()
        if node:
            (self._pf_open.add if opened else self._pf_open.discard)(node)

    def _pf_fill_tree(self, counts: dict[tuple, int], total: int):
        """Baum aus den Kategorien der gerade passenden Rezepte, mit Anzahl; Auswahl und Aufgeklapptes bleiben."""
        tv = self.pf_cat_tv
        self._pf_tree_busy = True
        try:
            tv.delete(*tv.get_children())
            tv.insert("", "end", iid="*", text=f"{tr('Alle Rezepte')} ({total})")
            top = sorted({p[:1] for p in counts}, key=lambda p: (CAT_ORDER.index(p[0]) if p[0] in CAT_ORDER else 99, p))

            def add(parent: str, path: tuple):
                iid = "|".join(path)
                tv.insert(parent, "end", iid=iid, text=f"{cat_label(path[-1])} ({counts[path]})",
                          open=iid in self._pf_open or (len(path) == 1 and len(top) <= 2))
                kids = sorted({p[:len(path) + 1] for p in counts if len(p) > len(path) and p[:len(path)] == path},
                              key=lambda p: cat_label(p[-1]).casefold())
                for k in kids:
                    add(iid, k)
            for t in top:
                add("", t)
            want = "|".join(self._pf_cat) if self._pf_cat else "*"
            if not tv.exists(want):
                self._pf_cat, want = (), "*"
            tv.selection_set(want)
            node = tv.parent(want)
            while node:
                tv.item(node, open=True)
                node = tv.parent(node)
            tv.see(want)
        finally:
            self._pf_tree_busy = False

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
        txt.tag_configure("pfmoney", foreground=t["gold"])
        txt.tag_configure("pfsum", font=self.fonts["bold"], spacing1=4)
        txt.tag_configure("pfgain", foreground="#40bf40", font=self.fonts["bold"])
        txt.tag_configure("pfloss", foreground="#ff6b5b", font=self.fonts["bold"])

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
        self._pf_cat = ()
        self._pf_fill_chars()
        self.profession_open()

    def _pf_edition_changed(self):
        i = self.pf_ed_cb.current()
        if 0 <= i < len(EDITIONS):
            self.cfg["prof_edition"] = EDITIONS[i]
            save_config(self.cfg)
        self._pf_fill_profs()
        self._pf_cat = ()
        self._pf_fill_chars()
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
        save_config(self.cfg)
        self._pf_search_later()

    # ----- Laden ------------------------------------------------------------------------------ #
    def profession_open(self):
        """Seite gezeigt: sofort den letzten Stand (auch offline), älter als eine Woche → frisch von Wowhead."""
        self._pf_init_state()
        if self._pf_alive():
            self._pf_fill_chars()                 # Leeroylink-Daten kommen evtl. erst nach dem Aufbau
        key = self._pf_key()
        rec = self._pf_recs.get(key) or load_cached(*key)
        if rec:
            self._pf_recs[key] = rec
        self._pf_fill()
        if (not rec or not is_fresh(rec)) and not self._pf_challenged():
            self.profession_refresh()
        self._pf_load_prices()
        if self._pf_dl_job is None and self.cfg.get("prof_autoload", True):
            self._pf_dl_job = self.after(300, self._pf_watch_downloads)
        self.after(50, lambda: self._pf_alive() and self.pf_entry.focus_set())

    # ----- AH-Preise ----------------------------------------------------------------------------- #
    def _pf_load_prices(self, force: bool = False):
        """Preise wie auf der Seite Auktionshaus (Auctionator aller Accounts + Preise von Freunden), im Hintergrund;
        nur neu, wenn sich die Auctionator-Dateien geändert haben."""
        root, flavor = getattr(self, "root_path", None), getattr(self, "flavor", None)
        try:
            files = auctionator_savedvariables(root, flavor) if root and flavor else []
            sig = (root, flavor, tuple((str(f), f.stat().st_mtime) for f in files))
        except OSError:
            sig = (root, flavor, ())
        if not force and sig == self._pf_price_sig and self._pf_price_data is not None:
            if self._pf_alive():
                self._pf_fill_realms()             # nach einem Neuaufbau (Sprache) die Realm-Auswahl wieder zeigen
            return
        self._pf_price_sig = sig
        days = self.ah_shared_days() if hasattr(self, "ah_shared_days") else 14

        def work():                               # Lesen und erste Preisliste im Hintergrund (große Dateien)
            data = load_prices(root, flavor, days)
            newest = newest_realm(data)
            return data, newest, ({newest: price_map(data, newest)} if newest else {})

        def done(res, err):
            if err:
                log.warning("AH-Preise für die Berufe: %s", err)
                res = ({"realms": {}, "vendor": {}, "files": 0}, "", {})
            self._pf_price_data, self._pf_newest_realm, self._pf_prices = res
            if self._pf_alive():
                self._pf_fill_realms()
                self._pf_fill()
                r = self._pf_selected_recipe()
                if r is not None:
                    self._pf_show(r)
        self.run_quiet(work, done)

    def _pf_realms(self) -> list[str]:
        return sorted((self._pf_price_data or {}).get("realms") or {})

    def _pf_realm(self) -> str:
        realms = self._pf_realms()
        if not realms:
            return ""
        for want in (self.cfg.get("prof_realm"), getattr(getattr(self, "ah_realm_var", None), "get", lambda: "")()):
            if want in realms:
                return want
        return getattr(self, "_pf_newest_realm", "") if getattr(self, "_pf_newest_realm", "") in realms else realms[0]

    def _pf_fill_realms(self):
        realms = self._pf_realms()
        self.pf_realm_cb.configure(values=realms)
        if len(realms) > 1:
            self.pf_realm_cb.set(self._pf_realm())
            if self.pf_realm_cb.winfo_manager() != "pack":
                self.pf_realm_cb.pack(side="left", padx=(14, 0))
        else:
            self.pf_realm_cb.pack_forget()

    def _pf_realm_changed(self):
        self.cfg["prof_realm"] = self.pf_realm_cb.get()
        save_config(self.cfg)
        self._pf_fill()
        r = self._pf_selected_recipe()
        if r is not None:
            self._pf_show(r)

    def _pf_price_map(self) -> dict:
        realm = self._pf_realm()
        if not realm:
            return {}
        if realm not in self._pf_prices:
            self._pf_prices[realm] = price_map(self._pf_price_data, realm)
        return self._pf_prices[realm]

    def _pf_sort_by(self, col: str):
        cur, desc = self._pf_sort
        self._pf_sort = (col, not desc if col == cur else False)
        self._pf_fill()

    def _pf_blocked(self) -> bool:
        return time.time() < self._pf_block_until or self._pf_challenged()

    def _pf_challenged(self) -> bool:
        """Wowhead hat in den letzten sechs Stunden eine Schutzprüfung geschickt: nicht dauernd neu versuchen."""
        return time.time() - self._pf_challenge < 6 * 3600

    def profession_refresh(self, manual: bool = False):
        key = self._pf_key()
        if key in self._pf_loading:
            return
        if self._pf_blocked() and not manual:
            self._pf_info()
            self._pf_show_import(not self._pf_recs.get(key))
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
                if isinstance(err, WowheadChallenge):
                    self._pf_challenge = time.time()
                self._pf_errors[key] = err
                log.warning("Berufe %s nicht geladen: %s", key, err)
                if manual and not isinstance(err, WowheadChallenge):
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
        if isinstance(err, WowheadChallenge):
            return str(err)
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
        key = self._pf_key()
        self._pf_show_import(not rec and key not in self._pf_loading and (self._pf_challenged() or key in self._pf_errors))
        if not rec:
            self._pf_fill_tree({}, 0)
            self._pf_show(None)
            return
        sk = self._pf_my_skill()
        known = self._pf_known()
        show = self._pf_show_filter()
        rows = []
        status: dict[int, str] = {}
        for r in filter_recipes(rec, self.pf_q_var.get(), self._pf_filter(), sk, False):
            st = status[r["id"]] = self._pf_status(r, known)
            if matches_show(st, show):
                rows.append(r)
        cats = {r["id"]: category_path(r, rec) for r in rows}
        counts: dict[tuple, int] = {}
        for path in cats.values():
            for n in range(1, len(path) + 1):
                counts[path[:n]] = counts.get(path[:n], 0) + 1
        self._pf_fill_tree(counts, len(rows))
        if self._pf_cat:
            rows = [r for r in rows if in_category(cats[r["id"]], self._pf_cat)]
        prices = self._pf_price_map()
        costs = {r["id"]: recipe_cost(r, rec, prices) for r in rows}
        col, desc = self._pf_sort
        if col == "name":
            rows.sort(key=lambda r: r["name"].casefold(), reverse=desc)
        elif col == "cost":                       # ohne Preis ans Ende, unvollständige hinter vollständige
            priced = [r for r in rows if costs[r["id"]]["parts"] and costs[r["id"]]["total"]]
            rest = [r for r in rows if r not in priced]
            priced.sort(key=lambda r: (costs[r["id"]]["missing"] > 0, costs[r["id"]]["total"]), reverse=desc)
            rows = priced + rest
        elif desc:
            rows.reverse()
        for r in rows:
            iid = str(r["id"])
            if iid in self._pf_rows:
                continue
            codes = source_codes(r, rec)
            src = ", ".join(source_text(c) for c in codes[:3]) or "–"
            q = item_quality(rec, r["creates"][0]) if r.get("creates") else r.get("quality")
            tag = f"d_{difficulty(r, sk)}" if sk is not None else (f"q{q}" if isinstance(q, int) and 0 <= q < len(QUALITY_COLORS) else "")
            c = costs[r["id"]]
            cost = (money_short(c["total"]) + (" +?" if c["missing"] else "")) if c["total"] else ("?" if c["parts"] else "")
            tv.insert("", "end", iid=iid, values=(r["name"], r["learnedat"] or "", cost, src,
                                                  self._pf_status_text(status[r["id"]], r)),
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
            if rec.get("v", 0) < 3:
                parts.append(tr("ohne Kategorien – eine neu eingelesene Seite bringt sie mit"))
            ch = self._pf_char()
            if ch and not ch.get("book"):
                parts.append(tr("{0}: Berufsfenster im Spiel einmal öffnen, dann weiß Leeroyzan, was er kennt", ch["name"]))
        if key in self._pf_loading:
            parts.append(tr("wird von Wowhead geladen …"))
        elif not rec and self._pf_challenged():
            parts.append(tr("Noch keine Rezepte – Seite im Browser öffnen und speichern (siehe unten)."))
        elif self._pf_errors.get(key):
            parts.append(tr("Wowhead gerade nicht erreichbar") if rec else self._pf_error_text(self._pf_errors[key]))
        elif not rec and not self.cfg.get("prof_autoload", True):
            parts.append(tr("Noch nicht geladen – „⟳ Neu laden“ holt die Rezepte von Wowhead."))
        if rec and self._pf_price_data is not None:
            prices = self._pf_price_map()
            if prices:
                last = max((p["day"] for p in prices.values()), default=0)
                parts.append(tr("Kosten mit AH-Preisen ({0}, Stand {1})", self._pf_realm(),
                                auc_day_date(last).strftime(tr("%d.%m.%Y")) if last else "–"))
            else:
                parts.append(tr("Kosten nur mit Händlerpreisen – keine Auctionator-Preise gefunden"))
        self.pf_info_var.set("  ·  ".join(parts))

    def _pf_owned(self) -> dict[int, int]:
        """Wie viel deine Charaktere davon in Taschen und Bank haben (Leeroylink)."""
        out: dict[int, int] = {}
        for ch in ((getattr(self, "link_state", {}) or {}).get("chars") or {}).values():
            for where in ("bags", "bank"):
                for k, n in (ch.get(where) or {}).items():
                    if str(k).isdigit() and isinstance(n, int):
                        out[int(k)] = out.get(int(k), 0) + n
        return out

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
                if isinstance(err, WowheadChallenge):
                    self._pf_challenge = time.time()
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

    def _pf_link(self, text: str, url, extra: tuple = ()):
        """url: Adresse (öffnet den Browser) oder Funktion (z. B. ein anderes Rezept in der Liste zeigen)."""
        self.pf_links.append(url)
        self.pf_text.insert("end", text, ("pflink", f"pflink:{len(self.pf_links) - 1}", *extra))

    def _pf_link_click(self, event):
        idx = self.pf_text.index(f"@{event.x},{event.y}")
        for t in self.pf_text.tag_names(idx):
            if t.startswith("pflink:"):
                i = int(t.split(":", 1)[1])
                if i < len(self.pf_links):
                    target = self.pf_links[i]
                    target() if callable(target) else self.open_link(target)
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
        ch = self._pf_char()
        if ch:
            st = char_status(r, ch)
            txt.insert("end", f"{ch['name']} ({ch['rank']}): ", "pfrow")
            if st == "known":
                txt.insert("end", tr("kennt das Rezept ✓"), ("pfrow", "pfgain"))
            elif st == "learnable":
                txt.insert("end", tr("kann es jetzt lernen"), ("pfrow", "pfmoney"))
            else:
                txt.insert("end", tr("noch {0} Punkte bis {1}", (r.get("learnedat") or 0) - (ch["rank"] or 0),
                                     r.get("learnedat") or "?"), ("pfrow", "dim"))
            if not ch.get("book") and st != "known":
                txt.insert("end", "  " + tr("(Berufsfenster im Spiel noch nie geöffnet)"), ("pfrow", "dim"))
            txt.insert("end", "\n", "pfrow")
        who = is_known(r, self._pf_known())
        if who:
            txt.insert("end", tr("Bekannt bei: {0}", ", ".join(who)) + "\n", "pfrow")
        # Materialien mit Preisen (AH oder Händler, was günstiger ist) und dem, was deine Charaktere haben
        prices = self._pf_price_map()
        cost = recipe_cost(r, rec, prices)
        if r.get("reagents"):
            txt.insert("end", tr("Materialien") + "\n", "pfhead")
            owned = self._pf_owned()
            for wid, n, unit, src in cost["parts"]:
                e = rec["items"].get(str(wid)) or {}
                ic = self._pf_icon(e.get("icon", ""), 18, wanted)
                if ic:
                    txt.insert("end", " ", "pfrow")
                    txt.image_create("end", image=ic, padx=2)
                txt.insert("end", f" {n} × ", "pfrow")
                rq = e.get("q")
                self._pf_link(item_name(rec, wid), self._pf_url("item", wid),
                              ("pfrow",) + ((f"q{rq}",) if isinstance(rq, int) and 0 <= rq < len(QUALITY_COLORS) else ()))
                if unit:
                    txt.insert("end", "   " + fmt_money(unit * n), ("pfrow", "pfmoney"))
                    by = (prices.get(int(wid)) or {}).get("by") if src == "ah" else ""
                    label = tr("Händler") if src == "vendor" else (tr("AH, von {0}", by) if by else tr("AH"))
                    each = f" · {fmt_money(unit)} " + tr("je Stück") if n > 1 else ""
                    txt.insert("end", f"  ({label}{each})", ("pfrow", "dim"))
                else:
                    txt.insert("end", "   " + tr("kein Preis"), ("pfrow", "dim"))
                if owned.get(int(wid)):
                    txt.insert("end", "  · " + tr("du hast {0}", owned[int(wid)]), ("pfrow", "dim"))
                txt.insert("end", "\n", "pfrow")
                origin = reagent_origin(wid, rec)
                if origin["made_by"]:
                    mk = origin["made_by"][0]
                    txt.insert("end", "↳ " + tr("selbst herstellbar: "), ("pfrow2", "dim"))
                    self._pf_link(mk["name"], lambda m=mk: self._pf_goto(m), ("pfrow2",))
                    if mk.get("learnedat"):
                        txt.insert("end", "  " + tr("(ab {0})", mk["learnedat"]), ("pfrow2", "dim"))
                    txt.insert("end", "\n", "pfrow2")
                elif not origin["vendor"] and src != "ah":
                    txt.insert("end", "↳ " + tr("sammeln, farmen oder im AH kaufen – Fundorte auf Wowhead"),
                               ("pfrow2", "dim"))
                    txt.insert("end", "\n", "pfrow2")
            if cost["total"]:
                txt.insert("end", tr("Materialkosten: "), ("pfrow", "pfsum"))
                txt.insert("end", fmt_money(cost["total"]), ("pfrow", "pfsum", "pfmoney"))
                if cost["missing"]:
                    txt.insert("end", "  " + tr("+ {0} ohne Preis", cost["missing"]), ("pfrow", "dim"))
                txt.insert("end", "\n", "pfrow")
            value = recipe_value(r, rec, prices, cost)
            if value["ah"] or value["vendor"]:
                if value["ah"]:
                    txt.insert("end", tr("Im AH wert: "), "pfrow")
                    txt.insert("end", fmt_money(value["ah"]), ("pfrow", "pfmoney"))
                if value["vendor"]:
                    txt.insert("end", ("   ·   " if value["ah"] else "") + tr("Händler zahlt: "), "pfrow")
                    txt.insert("end", fmt_money(value["vendor"]), ("pfrow", "pfmoney"))
                txt.insert("end", "\n", "pfrow")
            if value["profit"] is not None:
                txt.insert("end", tr("Gewinn beim Verkauf im AH: "), "pfrow")
                txt.insert("end", fmt_money(value["profit"], sign=True),
                           ("pfrow", "pfgain" if value["profit"] >= 0 else "pfloss"))
                txt.insert("end", "  " + tr("(nach {0} % Gebühr)", int(AH_CUT * 100)), ("pfrow", "dim"))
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

    def _pf_goto(self, r: dict):
        """Ein anderes Rezept zeigen (z. B. das, das ein Material herstellt) – Filter, die es verstecken, gehen auf."""
        iid = str(r["id"])
        if not self.pf_tv.exists(iid):
            self._pf_cat = ()
            self.pf_q_var.set("")
            if self.pf_show_cb.current() != 0:
                self.pf_show_cb.current(0)
            if self.pf_src_cb.current() != 0:
                self.pf_src_cb.current(0)
            self._pf_fill()
        if self.pf_tv.exists(iid):
            self.pf_tv.selection_set(iid)
            self.pf_tv.see(iid)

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
        prices = self._pf_price_map()
        cost = recipe_cost(r, rec, prices)
        if r.get("reagents"):
            lines.append("**" + tr("Materialien") + "**" if markdown else tr("Materialien") + ":")
            for wid, n, unit, src in cost["parts"]:
                name = item_name(rec, wid)
                price = f" – {fmt_money(unit * n)}" if unit else ""
                lines.append(f"• {n} × " + (f"[{name}]({self._pf_url('item', wid)})" if markdown else name) + price)
            if cost["total"]:
                lines.append(tr("Materialkosten: ") + fmt_money(cost["total"]) +
                             (" " + tr("+ {0} ohne Preis", cost["missing"]) if cost["missing"] else ""))
            value = recipe_value(r, rec, prices, cost)
            if value["profit"] is not None:
                lines.append(tr("Gewinn beim Verkauf im AH: ") + fmt_money(value["profit"], sign=True))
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
