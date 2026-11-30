"""Vorübergehend: zeigt, wie Wowhead Berufsrezepte liefert (Listen, Felder) – nur für die Entwicklung, wird entfernt."""
import json
import re
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from leeroy.wowhead import _js_end, _js_to_json, wowhead_base, wowhead_text  # noqa: E402


def listviews(page):
    out = []
    starts = [m.end() - 1 for m in re.finditer(r"new Listview\(\{", page)]
    for n, start in enumerate(starts):
        end_head = starts[n + 1] if n + 1 < len(starts) else len(page)
        head = page[start:min(start + 6000, end_head)]
        lid = re.search(r"\bid:\s*'([\w-]+)'", head)
        tpl = re.search(r"\btemplate:\s*'(\w+)'", head)
        dm = re.search(r"\bdata:\s*\[", head)
        rows, err = [], ""
        if dm:
            a = start + dm.end() - 1
            b = _js_end(page, a)
            try:
                rows = json.loads(_js_to_json(page[a:b + 1]))
            except ValueError as e:
                err = str(e)[:80]
        found = re.search(r"found\w*_format,\s*(\d+)", head[: dm.start() if dm else 600])
        out.append({"id": lid.group(1) if lid else "?", "tpl": tpl.group(1) if tpl else "?", "rows": rows, "err": err,
                    "found": found.group(1) if found else "", "head": re.sub(r"\s+", " ", head[: dm.start() if dm else 300])[:400]})
    return out


def gatherer(page):
    res = {}
    for m in re.finditer(r"WH\.Gatherer\.addData\(\s*(\d+)\s*,\s*(\d+)\s*,\s*", page):
        try:
            data, _ = json.JSONDecoder(strict=False).raw_decode(page, m.end())
        except ValueError:
            continue
        if isinstance(data, dict):
            res.setdefault(m.group(1), {}).update(data)
    return res


def show(url):
    print(f"\n######## {url}")
    try:
        page = wowhead_text(url, timeout=30)
    except urllib.error.HTTPError as e:
        print("HTTP", e.code)
        return None, []
    except Exception as e:  # noqa: BLE001
        print("ERR", e)
        return None, []
    print("len", len(page), "title", re.search(r"<title>([^<]*)", page).group(1)[:100] if "<title>" in page else "")
    lvs = listviews(page)
    for lv in lvs:
        rows = lv["rows"]
        print(f"-- listview id={lv['id']} tpl={lv['tpl']} rows={len(rows)} found={lv['found']} err={lv['err']}")
        print("   head:", lv["head"][:300])
        if rows:
            keys = {}
            for r in rows:
                for k in r:
                    keys[k] = keys.get(k, 0) + 1
            print("   keys:", keys)
            for r in rows[:3]:
                print("   row:", json.dumps(r, ensure_ascii=False)[:700])
            srcs = {}
            for r in rows:
                s = json.dumps(r.get("source"))
                srcs[s] = srcs.get(s, 0) + 1
            print("   source values:", dict(sorted(srcs.items(), key=lambda x: -x[1])[:15]))
            sm = [r for r in rows if r.get("sourcemore")][:3]
            for r in sm:
                print("   sourcemore:", r.get("name"), json.dumps(r.get("sourcemore"), ensure_ascii=False)[:300])
    g = gatherer(page)
    for t, d in g.items():
        k0 = next(iter(d))
        print(f"-- gatherer type {t}: {len(d)} entries; sample {k0}: {json.dumps(d[k0], ensure_ascii=False)[:300]}")
    for pat in (r"g_items", r"skill_recipes", r"WH\.setPageData", r"var lv_", r"WH\.Wow\.Item"):
        print(f"   pattern {pat}: {len(re.findall(pat, page))}")
    return page, lvs


for ed, lang in (("forever", "de"), ("forever", "en")):
    base = wowhead_base(ed, lang)
    page, lvs = show(f"{base}/skill=197")
    page2, lvs2 = show(f"{base}/spells/professions/tailoring")
    if lang == "en":
        continue
    allrows = [r for lv in lvs + lvs2 if lv["tpl"] == "spell" for r in lv["rows"]]
    picks = [r for r in allrows if r.get("source") and 6 not in (r.get("source") or [])][:2] or allrows[-2:]
    for r in picks:
        p3, lv3 = show(f"{base}/spell={r['id']}")
        items = [x for lv in lv3 if lv["tpl"] == "item" for x in lv["rows"]]
        for it in items[:1]:
            show(f"{base}/item={it['id']}")
    show(f"{base}/spell=2963")
    show(f"{base}/skill=164")
print("\nDONE")
