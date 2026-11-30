"""Hotfixes und Patchnotes von Blizzard: lädt Artikel von der WoW-Seite, zerlegt sie in Tage, Bereiche und Einträge,
hebt sie auf (offline lesbar) und erkennt, was seit dem letzten Blick neu oder ergänzt ist.

Blizzard pflegt je Spielversion EINEN fortlaufenden Hotfix-Artikel (WoW: Forever: News 24315281): neue Tage kommen
oben dazu, der Titel nennt den neuesten Tag. Aufbau der Seite (Stand 11/2026): H1-Titel, Zeile „von Blizzard
Entertainment am …“, H2 „Hotfixes“, dann je Tag eine Trennlinie, ein fetter Absatz mit dem Datum, fette Absätze für
die Bereiche (Klassen, Dungeons …) und verschachtelte Listen (Klasse → Spezialisierung → Änderung); Kommentare der
Entwickler stehen kursiv im Listenpunkt.

Das Zerlegen hängt nicht an CSS-Klassen der Seite: Leeroyzan sucht den Kasten mit dem meisten Fließtext und liest
Überschriften, fette Absätze und Listen daraus. So übersteht es kleinere Umbauten und liest auch Patchnotes (dort
sind die Bereiche oft echte Überschriften). Steckt der Text nur in einem Skript der Seite (JSON), wird er dort gesucht.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

from .config import config_dir, write_text_atomic
from .constants import APP_VERSION, UPDATE_REPO

NEWS_URL = "https://worldofwarcraft.blizzard.com/{locale}/news/{id}"
LOCALES = {"de": "de-de", "en": "en-us"}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Leeroyzan/" + APP_VERSION
TIMEOUT = 20
MAX_BYTES = 8_000_000
# Weitere Artikel für alle – ohne neue Version: hotfixes/articles.json im Repo, z. B. [{"id": "…", "name": "…"}]
LIST_URL = f"https://raw.githubusercontent.com/{UPDATE_REPO}/main/hotfixes/articles.json"
BUILTIN = [{"id": "24315281", "name": "WoW: Forever – Hotfixes"}]
CACHE_VERSION = 1


# ----- Artikel-Adressen ----------------------------------------------------------------------- #
def article_id(text: str) -> str:
    """Nummer eines Blizzard-Artikels aus einem Link (worldofwarcraft.blizzard.com/…/news/<id>,
    news.blizzard.com/…/article/<id>) oder der bloßen Nummer – sonst ""."""
    t = (text or "").strip()
    if re.fullmatch(r"\d{5,10}", t):
        return t
    try:
        u = urllib.parse.urlparse(t if "://" in t else "https://" + t)
        host = (u.hostname or "").lower()
    except ValueError:
        return ""
    if host != "blizzard.com" and not host.endswith(".blizzard.com"):
        return ""
    m = re.search(r"/(?:news|article|blog)/(\d{5,10})(?:[/?#]|$)", u.path + "/")
    return m.group(1) if m else ""


def article_url(aid: str, lang: str) -> str:
    return NEWS_URL.format(locale=LOCALES.get(lang, "en-us"), id=aid)


# ----- HTML in einen kleinen Baum --------------------------------------------------------------- #
VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
HEADINGS = frozenset(("h1", "h2", "h3", "h4", "h5", "h6"))
LISTS = frozenset(("ul", "ol"))
# Was nie zum Artikeltext gehört (Navigation, Kopf-/Fußzeilen, Formulare, Bilder …)
SKIP = frozenset(("nav", "header", "footer", "aside", "form", "button", "select", "option", "noscript", "template",
                  "svg", "iframe", "figure", "img", "video", "audio", "canvas", "picture", "label", "input",
                  "textarea", "dialog", "object", "head", "title"))
# Blockelemente: trennen Text; alles andere (strong, em, a, span …) läuft im Satz mit
BLOCKS = frozenset(("address", "article", "blockquote", "dd", "details", "div", "dl", "dt", "fieldset", "figcaption",
                    "hr", "li", "main", "ol", "p", "pre", "section", "summary", "table", "tbody", "td", "tfoot", "th",
                    "thead", "tr", "ul", "center")) | HEADINGS | SKIP
CONTENT = frozenset(("p", "ul", "ol", "blockquote", "table", "dl", "pre", "h2", "h3", "h4", "h5", "h6"))
# Nur diese laufen im Satz mit – unbekannte Tags (z. B. Blizzards Web-Komponenten <blz-…>) gelten als Kasten
INLINE = frozenset(("a", "abbr", "b", "bdi", "bdo", "cite", "code", "data", "del", "dfn", "em", "font", "i", "ins",
                    "kbd", "mark", "nobr", "q", "s", "samp", "small", "span", "strike", "strong", "sub", "sup", "time",
                    "tt", "u", "var", "wbr"))
BOLD = frozenset(("strong", "b"))
ITALIC = frozenset(("em", "i", "cite"))
INLINE_CLOSERS = frozenset(("a", "strong", "b", "em", "i", "span", "u", "small", "font", "cite", "code", "sup", "sub"))


class Node:
    __slots__ = ("tag", "attrs", "kids", "parent")

    def __init__(self, tag: str, attrs: dict | None = None, parent: "Node | None" = None):
        self.tag, self.attrs, self.kids, self.parent = tag, attrs or {}, [], parent

    def elements(self):
        return [k for k in self.kids if isinstance(k, Node)]


class _Dom(HTMLParser):
    """Duldsamer Parser: schließt offene <p> und <li> wie ein Browser, ignoriert verirrte End-Tags."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root")
        self.cur = self.root
        self.meta: dict[str, str] = {}
        self.scripts: list[tuple[str, str]] = []      # (type, Text)
        self.title = ""
        self._raw: tuple[str, list[str]] | None = None
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag in ("script", "style"):
            self._raw = (a.get("type", "").lower() if tag == "script" else "style", [])
            return
        if tag == "meta":
            key = (a.get("property") or a.get("name") or a.get("itemprop") or "").lower()
            if key and a.get("content"):
                self.meta.setdefault(key, a["content"])
            return
        if tag == "title":
            self._in_title = True
            return
        if tag == "template" and ("shadowrootmode" in a or "shadowroot" in a):
            tag = "div"                       # deklaratives Shadow-DOM: Inhalt gehört zur Seite
        if tag not in INLINE and tag != "br":
            self._close("p")
        if tag == "li":
            self._close("li", stop=LISTS)
        elif tag in ("dt", "dd"):
            self._close(tag, stop=frozenset(("dl",)))
        node = Node(tag, a, self.cur)
        self.cur.kids.append(node)
        if tag not in VOID:
            self.cur = node

    def _close(self, tag: str, stop: frozenset = frozenset()):
        """Schließt ein offenes <tag> – nur durch Inline-Elemente hindurch (bzw. bis zur nächsten Liste)."""
        n = self.cur
        while n is not self.root:
            if n.tag == tag:
                self.cur = n.parent
                return
            if n.tag in stop or (not stop and n.tag not in INLINE_CLOSERS):
                return
            n = n.parent

    def handle_endtag(self, tag):
        if self._raw is not None and tag in ("script", "style"):
            kind, chunks = self._raw
            self.scripts.append((kind, "".join(chunks)))
            self._raw = None
            return
        if tag == "title":
            self._in_title = False
            return
        if tag == "template" and self.cur.tag != "template":
            tag = next((n.tag for n in self._open() if n.tag in ("template", "div")), tag)
        n = self.cur
        while n is not self.root:
            if n.tag == tag:
                self.cur = n.parent
                return
            n = n.parent

    def _open(self):
        n = self.cur
        while n is not self.root:
            yield n
            n = n.parent

    def handle_data(self, data):
        if self._raw is not None:
            self._raw[1].append(data)
        elif self._in_title:
            self.title += data
        elif data:
            kids = self.cur.kids
            if kids and isinstance(kids[-1], str):
                kids[-1] += data
            else:
                kids.append(data)


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\u200b", "").replace("\ufeff", "")).strip()


def _walk(node: Node):
    """Alle Elemente unter node (ohne node), in Dokumentreihenfolge, ohne Rekursion."""
    stack = list(reversed(node.elements()))
    while stack:
        n = stack.pop()
        yield n
        stack.extend(reversed(n.elements()))


def find_all(node: Node, tag: str) -> list[Node]:
    return [n for n in _walk(node) if n.tag == tag]


def text_of(node: Node) -> str:
    parts: list[str] = []
    stack: list = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, str):
            parts.append(n)
        elif n is node or n.tag not in SKIP:
            if n.tag in BLOCKS or n.tag == "br":
                parts.append(" ")
            stack.extend(reversed(n.kids))
    return norm("".join(parts))


# ----- Den Artikel finden -------------------------------------------------------------------------- #
def _lengths(root: Node) -> dict[int, tuple[int, int]]:
    """Je Element: (Zeichen Text, davon in Links) – ohne Navigation, Skripte usw. Von unten nach oben, ohne Rekursion."""
    out: dict[int, tuple[int, int]] = {}
    order: list[Node] = []
    stack = [root]
    while stack:
        n = stack.pop()
        order.append(n)
        stack.extend(k for k in n.elements() if k.tag not in SKIP)
    for n in reversed(order):
        total = link = 0
        for k in n.kids:
            if isinstance(k, str):
                c = len(k.strip())
                total += c
                if n.tag == "a":
                    link += c
            elif k.tag not in SKIP:
                t, lk = out.get(id(k), (0, 0))
                total += t
                link += t if n.tag == "a" else lk
        out[id(n)] = (total, link)
    return out


def _has_date(n: Node) -> bool:
    """Steht in diesem Kasten ein Datum als eigener Absatz oder als Überschrift (Anfang eines Tages)?"""
    for k in _walk(n):
        if k.tag in DATE_TAGS:
            t = text_of(k)
            if len(t) <= 40 and parse_date(t):
                return True
    return False


DATE_TAGS = frozenset(("p", "strong", "b", "div")) | HEADINGS


def _signature(n: Node) -> tuple[str, str]:
    return n.tag, " ".join(sorted(n.attrs.get("class", "").split()))


def find_container(root: Node) -> Node | None:
    """Der Kasten mit dem Artikeltext: das Element, dessen direkte Absätze, Listen und Überschriften den meisten
    Text ohne Links haben. Liegt jeder Tag in einem eigenen gleichartigen Kasten, wird der gemeinsame genommen."""
    lens = _lengths(root)
    best, best_score = None, 0
    for n in [root, *(_walk(root))]:
        if n.tag in SKIP or n.tag in LISTS or n.tag in ("p", "li", "a", "table"):
            continue
        score = 0
        for k in n.kids:
            if isinstance(k, str):
                score += len(k.strip())
            elif k.tag in CONTENT:
                t, lk = lens.get(id(k), (0, 0))
                score += t - lk
        if score > best_score:
            best, best_score = n, score
    if best is None:
        return None
    for _ in range(6):            # bis zum gemeinsamen Kasten gleichartiger Geschwister (z. B. ein <div> je Tag)
        parent = best.parent
        if parent is None:
            break
        sig = _signature(best)
        if not _has_date(best):
            break
        twins = [k for k in parent.elements() if k is not best and _signature(k) == sig and _has_date(k)]
        if not twins:
            break
        best = parent
    return best


# ----- Blöcke: Überschriften, Tage, Bereiche, Einträge ------------------------------------------- #
MONTHS = {
    "januar": 1, "jänner": 1, "january": 1, "jan": 1, "februar": 2, "february": 2, "feb": 2, "märz": 3, "maerz": 3,
    "march": 3, "mär": 3, "mar": 3, "april": 4, "apr": 4, "mai": 5, "may": 5, "juni": 6, "june": 6, "jun": 6,
    "juli": 7, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9, "oktober": 10,
    "october": 10, "okt": 10, "oct": 10, "november": 11, "nov": 11, "dezember": 12, "december": 12, "dez": 12,
    "dec": 12,
}
_W = r"[A-Za-zÄÖÜäöüé]+"
DATE_PATTERNS = (
    re.compile(rf"(?:{_W},?\s+)?(\d{{1,2}})\.?\s*({_W})\.?\s+(\d{{4}})"),                       # 13. November 2026
    re.compile(rf"(?:{_W},?\s+)?({_W})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})"),         # November 13, 2026
)
NOTE_RE = re.compile(r"^(?:kommentare? der entwickler|anmerkung(?:en)? der entwickler|entwicklerkommentar|"
                     r"developers?[’'`]?\s*notes?|dev(?:eloper)?\s*notes?)\b", re.I)
BYLINE_RE = re.compile(r"^(?:von|by)\s+\S.{0,80}\b(?:am|on)\b", re.I)


def parse_date(text: str) -> str:
    """„13. November 2026“, „November 13, 2026“, „Freitag, 13. November 2026“ → "2026-11-13", sonst ""."""
    t = norm(text).strip(" :–-")
    for i, rx in enumerate(DATE_PATTERNS):
        m = rx.fullmatch(t)
        if not m:
            continue
        day, mon, year = (m.group(1), m.group(2), m.group(3)) if i == 0 else (m.group(2), m.group(1), m.group(3))
        month = MONTHS.get(mon.lower().rstrip("."))
        if month and 1 <= int(day) <= 31:
            return f"{int(year):04d}-{month:02d}-{int(day):02d}"
    return ""


def _inline(nodes) -> tuple[str, int, int, int, int]:
    """Text einer Zeile (ohne verschachtelte Listen) und wie viele Zeichen davon fett / kursiv / in Links stehen.
    → (Text, Zeichen, fett, kursiv, Link)"""
    parts: list[str] = []
    total = bold = ital = link = 0
    stack: list = [(n, False, False, False) for n in reversed(list(nodes))]
    while stack:
        n, b, i, a = stack.pop()
        if isinstance(n, str):
            parts.append(n)
            c = len(re.sub(r"\s+", "", n))
            total += c
            bold += c if b else 0
            ital += c if i else 0
            link += c if a else 0
            continue
        if n.tag in SKIP or n.tag in LISTS:
            continue
        if n.tag in BLOCKS or n.tag == "br":
            parts.append(" ")
        b2, i2, a2 = b or n.tag in BOLD, i or n.tag in ITALIC, a or n.tag == "a"
        if n.tag == "span":
            style = n.attrs.get("style", "").replace(" ", "").lower()
            b2 = b2 or "font-weight:bold" in style or "font-weight:700" in style
            i2 = i2 or "font-style:italic" in style
        stack.extend((k, b2, i2, a2) for k in reversed(n.kids))
    return norm("".join(parts)), total, bold, ital, link


def _mostly(part: int, total: int) -> bool:
    return total > 0 and part >= 0.9 * total


class _Blocks:
    """Wandelt den Artikelkasten in eine flache Liste von Blöcken:
    {"t": "h", "lv": 2, "text"} · {"t": "date", "text", "iso"} · {"t": "cat", "text"} · {"t": "p", "text"} ·
    {"t": "li", "d": Tiefe, "text", "b": fett} · {"t": "note", "d": Tiefe, "text"} (Kommentar der Entwickler)."""

    def __init__(self):
        self.out: list[dict] = []
        self.byline = ""

    def run(self, container: Node) -> list[dict]:
        self._flow(container)
        return self.out

    def _flow(self, node: Node):
        buf: list = []                         # Inline-Text direkt im Kasten (ohne <p>)
        for k in node.kids:
            if isinstance(k, str) or (k.tag in INLINE and not _contains_block(k)):
                buf.append(k)
                continue
            if k.tag == "br":
                self._para(buf)
                buf = []
                continue
            self._para(buf)
            buf = []
            tag = k.tag
            if tag in SKIP or tag == "hr":
                continue
            if tag in HEADINGS:
                self._heading(k)
            elif tag in ("p", "blockquote", "pre", "dt", "dd", "summary", "figcaption", "address"):
                if any(isinstance(c, Node) and c.tag in LISTS | {"p", "div"} for c in k.kids):
                    self._flow(k)               # <blockquote> mit Absätzen oder Listen
                else:
                    self._para(k.kids, quote=tag == "blockquote")
            elif tag in LISTS:
                self._list(k, 0)
            elif tag == "table":
                for tr_ in find_all(k, "tr"):
                    cells = [text_of(c) for c in tr_.elements() if c.tag in ("td", "th")]
                    line = " | ".join(c for c in cells if c)
                    if line:
                        self.out.append({"t": "p", "text": line})
            else:
                self._flow(k)
        self._para(buf)

    def _heading(self, k: Node):
        text = text_of(k)
        if not text:
            return
        iso = parse_date(text)
        if iso:
            self.out.append({"t": "date", "text": text, "iso": iso})
        else:
            self.out.append({"t": "h", "lv": int(k.tag[1]), "text": text})

    def _para(self, nodes, quote: bool = False):
        text, total, bold, ital, link = _inline(nodes)
        if not text:
            return
        if _mostly(link, total) and len(text) < 60:
            return                              # Teilen-Knöpfe, „Mehr lesen“, Social-Media-Links
        iso = parse_date(text)
        if iso and (len(text) <= 40):
            self.out.append({"t": "date", "text": text, "iso": iso})
        elif not self.byline and BYLINE_RE.match(text) and len(text) < 140 and not self._has_days():
            self.byline = text
        elif _mostly(bold, total) and len(text) <= 90:
            self.out.append({"t": "cat", "text": text})
        elif _mostly(ital, total) or NOTE_RE.match(text) or quote:
            self.out.append({"t": "note", "d": 0, "text": text})
        else:
            self.out.append({"t": "p", "text": text})

    def _has_days(self) -> bool:
        return any(b["t"] == "date" for b in self.out)

    def _list(self, lst: Node, depth: int):
        if depth == 0 and _link_list(lst):
            return
        for li in lst.elements():
            if li.tag in LISTS:                 # <ul> direkt in <ul> (kommt vor): eine Stufe tiefer
                self._list(li, depth + 1)
                continue
            if li.tag != "li":
                continue
            text, total, bold, ital, link = _inline(li.kids)
            if text:
                if _mostly(ital, total) or NOTE_RE.match(text):
                    self.out.append({"t": "note", "d": depth, "text": text})
                else:
                    self.out.append({"t": "li", "d": depth, "text": text, "b": _mostly(bold, total) and len(text) <= 90})
            for sub in _walk(li):              # verschachtelte Listen (auch in <div> oder <p> im Listenpunkt)
                if sub.tag in LISTS and _nearest_li(sub) is li:
                    self._list(sub, depth + 1 if text else depth)


def _contains_block(n: Node) -> bool:
    return any(d.tag not in INLINE and d.tag != "br" and d.tag not in SKIP for d in _walk(n))


def _link_list(lst: Node) -> bool:
    """Eine Liste nur aus kurzen Links (Teilen-Knöpfe, „Warcraft folgen“, Navigation)."""
    items = [li for li in lst.elements() if li.tag == "li"]
    if not items:
        return False
    for li in items:
        text, total, _b, _i, link = _inline(li.kids)
        if text and not (_mostly(link, total) and len(text) < 40):
            return False
    return True


def _nearest_li(n: Node) -> Node | None:
    p = n.parent
    while p is not None and p.tag != "li":
        p = p.parent
    return p


def _script_html(scripts: list[tuple[str, str]]) -> str:
    """Artikeltext, der nur als JSON in einem Skript steckt (Seiten, die erst im Browser zusammengebaut werden):
    die längste JSON-Zeichenkette mit HTML-Listen oder -Absätzen."""
    best = ""
    for kind, text in scripts:
        if kind == "style" or "<" not in text and "\\u003c" not in text:
            continue
        for m in re.finditer(r'"((?:[^"\\]|\\.){200,})"', text):
            raw = m.group(1)
            if not re.search(r"(?:<|\\u003[cC])(?:li|p|ul|h[2-4])\b", raw):
                continue
            try:
                s = json.loads(f'"{raw}"')
            except ValueError:
                continue
            if len(s) > len(best):
                best = s
    return best


def _ld_json(scripts: list[tuple[str, str]]) -> dict:
    """Schema.org-Angaben (NewsArticle): Titel, Datum, ggf. Text."""
    for kind, text in scripts:
        if kind != "application/ld+json":
            continue
        try:
            data = json.loads(text.strip())
        except ValueError:
            continue
        todo = data if isinstance(data, list) else [data]
        while todo:
            d = todo.pop(0)
            if isinstance(d, dict):
                if isinstance(d.get("@graph"), list):
                    todo.extend(d["@graph"])
                if d.get("headline") or d.get("articleBody"):
                    return d
    return {}


def _pick_title(h1s: list[str], others: list[str]) -> str:
    """Die H1, die am besten zu og:title/<title> passt (nicht das Logo der Seite); sonst og:title, schema.org, <title>."""
    others = [norm(o) for o in others if norm(o)]
    words = set(re.findall(r"\w+", " ".join(others).casefold()))
    h1s = [h for h in (norm(x) for x in h1s) if h]
    if h1s:
        scored = sorted(h1s, key=lambda h: -len(set(re.findall(r"\w+", h.casefold())) & words))
        if not words or set(re.findall(r"\w+", scored[0].casefold())) & words:
            return scored[0]
    return others[0] if others else (h1s[0] if h1s else "")


def _block_size(blocks: list[dict]) -> int:
    return sum(len(b.get("text", "")) for b in blocks if b["t"] in ("li", "p", "note"))


def parse_article(html_text: str, url: str = "") -> dict:
    """HTML einer Artikelseite → {"title", "published", "byline", "intro": [Blöcke], "days": [{"date", "iso", "items"}]}."""
    dom = _Dom()
    dom.feed(html_text)
    dom.close()
    ld = _ld_json(dom.scripts)
    title = _pick_title([text_of(n) for n in find_all(dom.root, "h1")],
                        [dom.meta.get("og:title", ""), str(ld.get("headline") or ""), dom.title])
    title = re.sub(r"\s+[-–|]\s+(?:WoW|World of Warcraft|Blizzard News)$", "", title)
    published = (dom.meta.get("article:published_time") or str(ld.get("datePublished") or "")
                 or next((n.attrs.get("datetime", "") for n in find_all(dom.root, "time") if n.attrs.get("datetime")), ""))
    conv = _Blocks()
    container = find_container(dom.root)
    blocks = conv.run(container) if container is not None else []
    if _block_size(blocks) < 200:            # Text nur im Skript oder nur als schema.org-Angabe?
        inner = _script_html(dom.scripts)
        if inner:
            sub = _Dom()
            sub.feed(inner)
            sub.close()
            c2 = find_container(sub.root)
            alt = _Blocks().run(c2) if c2 is not None else []
            if _block_size(alt) > _block_size(blocks):
                blocks = alt
    if _block_size(blocks) < 200 and isinstance(ld.get("articleBody"), str) and ld["articleBody"].strip():
        blocks = [{"t": "p", "text": norm(p)} for p in re.split(r"\n\s*\n|\r\n\r\n", ld["articleBody"]) if norm(p)]
    blocks = [b for b in blocks if not (b["t"] == "h" and b["text"] == title)]
    intro, days = split_days(blocks)
    return {"title": title, "published": published, "byline": conv.byline, "url": url, "intro": intro, "days": days}


def split_days(blocks: list[dict]) -> tuple[list[dict], list[dict]]:
    """Blöcke vor dem ersten Datum = Einleitung; danach je Datum ein Tag. Ein Datum, das zweimal vorkommt, wird ein Tag."""
    intro: list[dict] = []
    days: list[dict] = []
    by_key: dict[str, dict] = {}
    cur = None
    for b in blocks:
        if b["t"] == "date":
            key = b["iso"] or b["text"]
            cur = by_key.get(key)
            if cur is None:
                cur = by_key[key] = {"date": b["text"], "iso": b["iso"], "items": []}
                days.append(cur)
        elif cur is None:
            intro.append(b)
        else:
            cur["items"].append(b)
    days = [d for d in days if d["items"]]
    return intro, days


# ----- Laden und aufheben -------------------------------------------------------------------------- #
def fetch_html(url: str, lang: str, opener=None, timeout: float = TIMEOUT) -> tuple[str, str]:
    """→ (HTML, Adresse nach Weiterleitungen)"""
    accept_lang = "de-DE,de;q=0.9,en;q=0.6" if lang == "de" else "en-US,en;q=0.9"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
                                               "Accept-Language": accept_lang})
    with (opener or urllib.request.urlopen)(req, timeout=timeout) as r:
        raw = r.read(MAX_BYTES)
        charset = "utf-8"
        try:
            charset = r.headers.get_content_charset() or "utf-8"
        except AttributeError:
            pass
        final = r.geturl() if hasattr(r, "geturl") else url
    return raw.decode(charset, "replace"), final or url


def fetch_article(aid: str, lang: str, opener=None) -> dict:
    """Artikel laden und zerlegen. ValueError, wenn die Seite keinen lesbaren Text hat."""
    url = article_url(aid, lang)
    text, final = fetch_html(url, lang, opener)
    rec = parse_article(text, url)
    if not rec["days"] and _block_size(rec["intro"]) < 80:
        raise ValueError("Die Seite enthielt keinen lesbaren Artikeltext.")
    rec.update({"id": aid, "lang": lang, "fetched": time.time(), "final_url": final, "v": CACHE_VERSION})
    return rec


def cache_path(aid: str, lang: str) -> Path:
    return config_dir() / "hotfixes" / f"{aid}-{lang}.json"


def save_cached(rec: dict) -> None:
    p = cache_path(rec["id"], rec["lang"])
    p.parent.mkdir(parents=True, exist_ok=True)
    write_text_atomic(p, json.dumps(rec, ensure_ascii=False))


def load_cached(aid: str, lang: str) -> dict | None:
    try:
        rec = json.loads(cache_path(aid, lang).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(rec, dict) or rec.get("v") != CACHE_VERSION or not isinstance(rec.get("days"), list):
        return None
    return rec


# ----- Was ist neu? ------------------------------------------------------------------------------- #
def day_key(day: dict) -> str:
    return day.get("iso") or day.get("date", "")


def day_entries(day: dict) -> int:
    """Einträge eines Tages (ohne Bereichs- und Klassennamen)."""
    return sum(1 for b in day["items"] if b["t"] in ("li", "p") and not b.get("b"))


def _day_hash(day: dict) -> str:
    return hashlib.sha1("\n".join(b.get("text", "") for b in day["items"]).encode("utf-8")).hexdigest()[:12]


def snapshot(rec: dict) -> dict:
    """Stand eines Artikels zum Merken: je Tag Prüfsumme und Zahl der Einträge."""
    return {day_key(d): {"h": _day_hash(d), "n": day_entries(d)} for d in rec.get("days", [])}


def changes(rec: dict, known: dict | None) -> dict[str, str]:
    """Tage, die seit known neu ("new"), ergänzt ("more") oder geändert ("changed") sind. Ohne known (erster Blick): nichts."""
    if not isinstance(known, dict):
        return {}
    out: dict[str, str] = {}
    for d in rec.get("days", []):
        k = day_key(d)
        old = known.get(k)
        if not isinstance(old, dict):
            out[k] = "new"
        elif old.get("h") != _day_hash(d):
            out[k] = "more" if day_entries(d) > int(old.get("n") or 0) else "changed"
    return out


# ----- Suchen ----------------------------------------------------------------------------------- #
def filter_items(items: list[dict], query: str, context: str = "") -> list[dict]:
    """Einträge eines Tages, die zur Suche passen – mit ihrem Zusammenhang (Bereich, Klasse, Spezialisierung).
    Ein Eintrag passt, wenn jedes Suchwort in ihm, seinem Bereich oder seinen übergeordneten Einträgen vorkommt –
    „Druide“ zeigt also alles unter Druide, „Druide Wiederherstellung“ nur die Spezialisierung."""
    words = [w for w in norm(query).casefold().split(" ") if w]
    if not words:
        return list(items)
    keep: set[int] = set()
    cat_i: int | None = None
    stack: list[tuple[int, int]] = []           # (Tiefe, Index) der übergeordneten Einträge
    for i, b in enumerate(items):
        if b["t"] in ("cat", "h"):
            cat_i, stack = i, []
            path = [b["text"]]
        else:
            d = b.get("d", 0)
            while stack and stack[-1][0] >= d:
                stack.pop()
            path = ([items[cat_i]["text"]] if cat_i is not None else []) + [items[j]["text"] for _, j in stack] + [b["text"]]
            if b["t"] == "li":
                stack.append((d, i))
        hay = (context + " " + " ".join(path)).casefold()
        if all(w in hay for w in words):
            keep.add(i)
            if b["t"] not in ("cat", "h"):
                keep.update(j for _, j in stack)
                if cat_i is not None:
                    keep.add(cat_i)
    return [b for i, b in enumerate(items) if i in keep]


def matches(items: list[dict]) -> int:
    return sum(1 for b in items if b["t"] in ("li", "p", "note") and not b.get("b"))


# ----- Als Text (Discord, Zwischenablage) ------------------------------------------------------------ #
BULLETS = ("•", "◦", "▪", "·")


def day_text(day: dict, items: list[dict] | None = None, markdown: bool = False) -> str:
    lines: list[str] = []
    for b in day["items"] if items is None else items:
        t = b["text"]
        if b["t"] in ("cat", "h"):
            lines += ["", f"**{t}**" if markdown else t.upper() if len(t) < 40 else t]
        elif b["t"] == "li":
            d = b.get("d", 0)
            lines.append("  " * d + BULLETS[min(d, 3)] + " " + (f"**{t}**" if markdown and b.get("b") else t))
        elif b["t"] == "note":
            lines.append("  " * (b.get("d", 0) + 1) + (f"*{t}*" if markdown else t))
        else:
            lines.append(t)
    return "\n".join(lines).strip()


# ----- Welche Artikel ------------------------------------------------------------------------------ #
def remote_articles(fetch=None) -> list[dict]:
    """hotfixes/articles.json im Repo – so kommen neue Artikel zu allen, ohne neue Version. Leer bei Fehlern."""
    try:
        if fetch is None:
            from .github import http_get
            raw = http_get(LIST_URL, accept="application/json")
        else:
            raw = fetch(LIST_URL)
        data = json.loads(raw.decode("utf-8-sig"))
    except (OSError, ValueError):
        return []
    rows = data.get("articles") if isinstance(data, dict) else data
    out = []
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict) and article_id(str(r.get("id", ""))):
            out.append({"id": article_id(str(r["id"])), "name": norm(str(r.get("name") or ""))[:80]})
    return out


def article_list(cfg: dict, remote: list[dict] | None = None) -> list[dict]:
    """Eingebaute, aus dem Repo und selbst hinzugefügte Artikel – ohne ausgeblendete, jede Nummer einmal.
    → [{"id", "name", "own": bool}]"""
    hidden = set(cfg.get("hotfix_hidden") or [])
    out: dict[str, dict] = {}
    for src, own in ((BUILTIN, False), (remote or [], False), (cfg.get("hotfix_articles") or [], True)):
        for a in src:
            aid = article_id(str(a.get("id", ""))) if isinstance(a, dict) else ""
            if not aid or (aid in hidden and not own):
                continue
            prev = out.get(aid, {})
            out[aid] = {"id": aid, "name": a.get("name") or prev.get("name") or aid, "own": own or prev.get("own", False)}
    return list(out.values())
