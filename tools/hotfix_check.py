"""Liest die Hotfix-Artikel live von Blizzard und zeigt, was Leeroyzan daraus macht – als Frühwarnung, falls Blizzard
die Seite umbaut. Läuft im Test-Job (darf scheitern, ohne die Tests zu blockieren).

    python tools/hotfix_check.py                 Zusammenfassung je Sprache
    python tools/hotfix_check.py --skeleton      zusätzlich das Gerüst der Seite (Tags und Klassen, ohne Text)
    python tools/hotfix_check.py 24315281 …      andere Artikel

Rückgabe 1, wenn ein Artikel keinen einzigen Tag ergab.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("APPDATA", tempfile.mkdtemp(prefix="lz-hotfix-check-"))
sys.path.insert(0, str(ROOT))

from leeroy import hotfixes as H  # noqa: E402


def skeleton(node, lens: dict, depth: int = 0, out: list | None = None, limit: int = 220, max_depth: int = 14) -> list[str]:
    """Gerüst: Tag, Klassen, Zeichen Text darunter – ohne Inhalt."""
    out = [] if out is None else out
    for k in node.elements():
        if len(out) >= limit:
            break
        if k.tag in ("script", "style", "svg", "path", "meta", "link"):
            continue
        total = lens.get(id(k), (0, 0))[0]
        if total == 0 and k.tag not in ("hr", "br"):
            continue
        cls = k.attrs.get("class", "").strip()
        out.append(f"{'  ' * depth}<{k.tag}{('.' + '.'.join(cls.split()[:3])) if cls else ''}> {total}")
        if depth < max_depth and k.tag not in ("p", "li", "a", "strong", "em", "span", "h1", "h2", "h3", "h4"):
            skeleton(k, lens, depth + 1, out, limit, max_depth)
    return out


def path_of(node) -> str:
    parts = []
    while node is not None and node.tag != "#root":
        cls = node.attrs.get("class", "").strip()
        parts.append(node.tag + (("." + ".".join(cls.split()[:2])) if cls else ""))
        node = node.parent
    return " > ".join(reversed(parts))


def check(aid: str, lang: str, show_skeleton: bool) -> bool:
    url = H.article_url(aid, lang)
    print(f"\n=== {aid} [{lang}] {url}")
    try:
        html, final = H.fetch_html(url, lang)
    except Exception as e:  # noqa: BLE001
        print(f"!! Laden fehlgeschlagen: {e}")
        return False
    print(f"   nach Weiterleitung: {final}  ({len(html)} Zeichen HTML)")
    dom = H._Dom()
    dom.feed(html)
    dom.close()
    container = H.find_container(dom.root)
    print(f"   Artikelkasten: {path_of(container) if container is not None else '—'}")
    rec = H.parse_article(html, final)
    print(f"   Titel: {rec['title']!r}")
    print(f"   veröffentlicht: {rec['published']!r}   Autorzeile: {rec['byline'][:60]!r}")
    print(f"   Einleitung: {len(rec['intro'])} Blöcke {[b['t'] for b in rec['intro']][:12]}")
    print(f"   Tage: {len(rec['days'])}  {[d['date'] for d in rec['days']][:12]}")
    for d in rec["days"][:2]:
        cats = [b["text"] for b in d["items"] if b["t"] in ("cat", "h")]
        kinds = {}
        for b in d["items"]:
            kinds[b["t"]] = kinds.get(b["t"], 0) + 1
        print(f"   -- {d['date']} ({d['iso']}): {H.day_entries(d)} Einträge, Blöcke {kinds}")
        print(f"      Bereiche: {cats[:14]}")
        for b in d["items"][:8]:
            print(f"      {b['t']:<4} {b.get('d', '')!s:<2} {'B' if b.get('b') else ' '} {b['text'][:70]}")
    if rec["days"]:
        last = rec["days"][-1]["items"][-3:]
        print("   Ende des letzten Tages:")
        for b in last:
            print(f"      {b['t']:<4} {b.get('d', '')!s:<2} {b['text'][:70]}")
    if show_skeleton or not rec["days"]:
        print("   Gerüst der Seite:")
        for line in skeleton(dom.root, H._lengths(dom.root)):
            print("      " + line)
    return bool(rec["days"])


def main(argv: list[str]) -> int:
    show = "--skeleton" in argv
    ids = [a for a in argv if not a.startswith("--")] or [a["id"] for a in H.BUILTIN]
    ok = True
    for aid in ids:
        for lang in ("de", "en"):
            ok = check(aid, lang, show) and ok
    print("\nOK" if ok else "\nFEHLER: mindestens ein Artikel ergab keine Tage")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
