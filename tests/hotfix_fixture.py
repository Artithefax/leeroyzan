"""Nachgebaute Blizzard-Hotfix-Seiten für die Tests (Aufbau wie die echte Seite im November 2026, Inhalt erfunden).

PAGE_DE: fortlaufender Hotfix-Artikel in Blizzards Web-Komponenten (<blz-…>) mit Kopf- und Fußzeile, Logo-H1,
Autorzeile, H2 „Hotfixes“, je Tag <hr> + fetter Datumsabsatz, fette Bereiche, Klasse → Spezialisierung → Änderung,
Kommentar der Entwickler kursiv. PAGE_DE_NEXT: derselbe Artikel einen Tag später (ein neuer Tag, ein Tag ergänzt).
PAGE_EN_DAYS_IN_DIVS: englisch, jeder Tag in einem eigenen <div class="day">, Bereiche als <h3>.
PAGE_SCRIPT_ONLY: der Text steckt nur als JSON in einem Skript.
"""

HEAD = """<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<title>World of Warcraft: Forever Hotfixes: 13. November 2026 - WoW</title>
<meta property="og:title" content="World of Warcraft: Forever Hotfixes: 13. November 2026">
<meta property="article:published_time" content="2026-11-25T23:16:00Z">
<script>window.dataLayer = [{"page": "news"}];</script>
<style>.blz{color:red}</style>
</head><body>
<blz-header><nav><a href="/de-de/">Spiel</a><a href="/de-de/news">News</a></nav><h1 class="logo">World of Warcraft</h1></blz-header>
"""

FOOT = """
<blz-section class="share"><ul class="social"><li><a href="https://x.com">X</a></li><li><a href="https://facebook.com">Facebook</a></li>
<li><a href="https://youtube.com">YouTube</a></li></ul></blz-section>
<footer><p>Warcraft folgen</p><a href="/impressum">Impressum</a></footer>
</body></html>"""

DAY_13 = """
<hr>
<p><strong>13. November 2026</strong></p>
<p><strong>Klassen</strong></p>
<ul>
<li>Fehler behoben, durch den Zauber in Gruppen manchmal doppelt angezeigt wurden.</li>
<li><strong>Druide</strong>
  <ul><li><strong>Wiederherstellung</strong>
    <ul><li>Die Heilung von Nachwachsen wurde um 5 % erhöht.</li>
        <li>Die Abklingzeit von Rasche Heilung wurde auf 12 Sek. verringert.</li></ul></li></ul></li>
<li><strong>Paladin</strong>
  <ul><li>Richturteil löst jetzt Treffereffekte aus.</li>
      <li><em>Kommentar der Entwickler: Alle anderen Siegel wurden schon so behandelt.</em></li></ul></li>
<li><strong>Schamane</strong>
  <ul><li>Totems haben jetzt 20 % mehr Gesundheit.</li></ul></li>
</ul>
<p><strong>Dungeons</strong></p>
<ul>
<li>Erfahrung für Gegner in Dungeons um 50 % erhöht.</li>
<li><strong>Die Todesminen</strong><ul><li>Kapitän Grünhaut lässt jetzt zuverlässig Beute fallen.</li></ul></li>
</ul>
"""

DAY_11 = """
<hr>
<p><strong>11. November 2026</strong></p>
<p><strong>Quests</strong></p>
<ul><li>„Federn im Flug“: Eulennester können jetzt auch unter Stufe 60 geplündert werden.</li></ul>
<p><strong>Auktionshaus</strong></p>
<ul><li>Die Suche im Auktionshaus berücksichtigt jetzt Umlaute.</li></ul>
"""

DAY_14 = """
<hr>
<p><strong>14. November 2026</strong></p>
<p><strong>Welt</strong></p>
<ul><li>Die Bevölkerungsgrenze in Startgebieten wurde gesenkt.</li></ul>
"""

DAY_13_MORE = DAY_13.replace("</ul>\n<p><strong>Dungeons</strong></p>",
                             "<li><strong>Krieger</strong><ul><li>Spöttischer Schlag kostet jetzt 5 Wut.</li></ul></li>\n"
                             "</ul>\n<p><strong>Dungeons</strong></p>")


def _article(days: str) -> str:
    return (HEAD + """
<main><blz-news-article>
<div class="article-head"><h1>World of Warcraft: Forever Hotfixes: 13. November 2026</h1>
<p>von <a href="/de-de/search/blog?a=Blizzard">Blizzard Entertainment</a> am November 25th um 11:16pm</p></div>
<blz-content class="detail">
<p>Hier findet ihr eine Liste der Hotfixes, die verschiedene Probleme in World of Warcraft: Forever beheben.</p>
<p>Wir werden diese Liste mit möglichen weiteren Hotfixes erweitern.</p>
<h2><strong>Hotfixes</strong></h2>
""" + days + """
</blz-content></blz-news-article></main>""" + FOOT)


PAGE_DE = _article(DAY_13 + DAY_11)
PAGE_DE_NEXT = _article(DAY_14 + DAY_13_MORE + DAY_11)

PAGE_EN_DAYS_IN_DIVS = """<html><head><meta property="og:title" content="WoW Forever Hotfixes - November 6, 2026"></head><body>
<header><a href="/">Blizzard</a></header>
<article><h1>WoW Forever Hotfixes - November 6, 2026</h1>
<p>Here you will find a list of hotfixes that address various issues related to World of Warcraft: Forever.</p>
<div class="day"><h2>November 6, 2026</h2><h3>Professions</h3>
<ul><li>The skill required to use the tanning rack is now 125.</li></ul>
<h3>Classes</h3><ul><li><b>Warlock</b><ul><li>The Voidwalker now has more health at every level.</li>
<li><i>Developers' notes: This should help with its durability.</i></li></ul></li></ul></div>
<div class="day"><h2>November 5, 2026</h2><h3>Enemies and NPCs</h3>
<ul><li>Durotar - Fixed an issue where a rare enemy respawned more slowly than intended.</li></ul></div>
</article>
<footer><ul><li><a href="/a">Legal</a></li><li><a href="/b">Privacy</a></li></ul></footer></body></html>"""

# Englisch und schon weiter als die deutsche Fassung (wie bei Blizzard oft)
PAGE_EN_AHEAD = PAGE_EN_DAYS_IN_DIVS.replace("November 6, 2026", "November 25, 2026")

PAGE_SCRIPT_ONLY = """<html><head><title>Hotfixes - WoW</title></head><body><div id="app"></div>
<script>window.__STATE__ = {"article": {"title": "Hotfixes", "content": "<p>Here you will find a list of hotfixes.</p><hr><p><strong>November 5, 2026</strong></p><p><strong>Dungeons</strong></p><ul><li>Fixed an issue where a boss in the Deadmines did not drop loot for every player in the group.</li><li>Experience for every enemy in dungeons was increased by 50%.</li></ul>"}};</script>
</body></html>"""
