"""Testkatalog: was Tester in Leeroyzan und Leeroylink ausprobieren – je Testpunkt Funktion, Test (Schritte) und
erwartetes Ergebnis, auf Deutsch und Englisch. Die IDs bleiben fest, damit Ergebnisse über Versionen hinweg passen;
neue Punkte bekommen neue IDs, gestrichene werden nicht wiederverwendet.

Voraussetzungen (needs): wow = WoW installiert, game = im Spiel testen, questie = QuestieDB installiert,
cf = CurseForge-API-Key, discord = Discord-Webhook, auctionator = Auctionator im Spiel, friend = ein zweiter Spieler,
github = GitHub-Konto, pc2 = ein zweiter PC (oder ein zweites Windows-Konto) mit Leeroyzan.
"""
from __future__ import annotations

CATALOG_VERSION = 1

AREAS = {
    "start": ("Start und Grundlagen", "Start and basics"),
    "play": ("Spielen", "Play"),
    "addons": ("Meine Addons", "My addons"),
    "discover": ("Entdecken", "Discover"),
    "updates": ("Updates", "Updates"),
    "share": ("Teilen", "Share"),
    "sets": ("Sets und Backups", "Sets and backups"),
    "settings": ("Einstellungen", "Settings"),
    "link": ("Leeroylink im Spiel", "Leeroylink in the game"),
    "sessions": ("Sitzungen und Statistik", "Sessions and statistics"),
    "discord": ("Discord", "Discord"),
    "chars": ("Charaktere", "Characters"),
    "quests": ("Quests", "Quests"),
    "auction": ("Auktionshaus", "Auction house"),
    "builds": ("Builds", "Builds"),
    "wowhead": ("Wowhead", "Wowhead"),
    "professions": ("Berufe-Wiki", "Professions wiki"),
    "hotfixes": ("Hotfixes von Blizzard", "Hotfixes from Blizzard"),
    "map": ("Karte", "Map"),
    "travel": ("Unterwegs im Spiel", "Travel in the game"),
    "diagnose": ("Diagnose", "Diagnostics"),
    "layer": ("Layerwechsel", "Layer switch"),
    "sync": ("Sync zwischen PCs", "Sync between PCs"),
}

NEEDS = {
    "wow": ("WoW installiert", "WoW installed"),
    "game": ("im Spiel", "in the game"),
    "questie": ("QuestieDB", "QuestieDB"),
    "cf": ("CurseForge-Key", "CurseForge key"),
    "discord": ("Discord-Webhook", "Discord webhook"),
    "auctionator": ("Auctionator", "Auctionator"),
    "friend": ("zweiter Spieler", "second player"),
    "github": ("GitHub-Konto", "GitHub account"),
    "pc2": ("zweiter PC", "second PC"),
}


def _c(cid: str, area: str, needs: str, de: tuple[str, str, str], en: tuple[str, str, str]) -> dict:
    return {"id": cid, "area": area, "needs": needs.split() if needs else [], "de": de, "en": en}


CASES = [
    # ----- Start und Grundlagen ---------------------------------------------------------------- #
    _c("start-01", "start", "",
       ("Portabler Start", "Leeroyzan-Portable.zip in einen leeren Ordner entpacken und Leeroyzan.exe starten.",
        "Leeroyzan startet ohne Installation; neben der .exe entsteht der Ordner Leeroyzan-Data."),
       ("Portable start", "Unzip Leeroyzan-Portable.zip into an empty folder and start Leeroyzan.exe.",
        "Leeroyzan starts without installing; a Leeroyzan-Data folder appears next to the .exe.")),
    _c("start-02", "start", "wow",
       ("WoW-Ordner und Spielversion", "Beim ersten Start den WoW-Ordner wählen (oder erkennen lassen) und in der Seitenleiste die Spielversion wechseln.",
        "Der Ordner wird erkannt; je Spielversion erscheinen deren Addons."),
       ("WoW folder and game version", "On the first start pick the WoW folder (or let Leeroyzan find it) and switch the game version in the sidebar.",
        "The folder is found; each game version shows its own addons.")),
    _c("start-03", "start", "",
       ("Sprache", "Einstellungen → Allgemein → Sprache auf Englisch und zurück auf Deutsch stellen.",
        "Das Fenster wechselt sofort die Sprache, ohne Neustart; nichts bleibt in der alten Sprache stehen."),
       ("Language", "Settings → General → Language: switch to German and back to English.",
        "The window changes language at once, no restart; nothing stays in the old language.")),
    _c("start-04", "start", "",
       ("Fenster und Tastenkürzel", "Fenster verschieben und in der Größe ändern, Leeroyzan neu starten; dann Strg+1 … Strg+9, Strg+F und Strg+, ausprobieren.",
        "Größe und Lage bleiben erhalten; die Kürzel wechseln die Seiten, springen in die Suche und öffnen die Einstellungen."),
       ("Window and shortcuts", "Move and resize the window, restart Leeroyzan; then try Ctrl+1 … Ctrl+9, Ctrl+F and Ctrl+,.",
        "Size and position are kept; the shortcuts switch pages, jump to the search and open the settings.")),
    _c("start-05", "start", "",
       ("Selbst-Update", "Mit einer älteren Version starten (oder Einstellungen → nach Updates suchen).",
        "Leeroyzan meldet die neue Version, lädt sie und startet neu – Einstellungen und Daten bleiben."),
       ("Self-update", "Start an older version (or Settings → check for updates).",
        "Leeroyzan reports the new version, downloads it and restarts – settings and data are kept.")),
    _c("start-06", "start", "",
       ("Hinweise statt Fenster", "Etwas tun, das eine Rückfrage auslöst (z. B. ein Addon entfernen).",
        "Die Frage erscheint als Leiste oben im Fenster, nicht als eigenes Fenster; Ja/Nein funktionieren."),
       ("Bars instead of dialogs", "Do something that asks first (e.g. remove an addon).",
        "The question appears as a bar at the top of the window, not as a separate dialog; yes/no work.")),
    # ----- Spielen ----------------------------------------------------------------------------- #
    _c("play-01", "play", "wow",
       ("Spielen", "In der Seitenleiste auf „Spielen“ klicken.", "WoW der gewählten Spielversion startet."),
       ("Play", "Click Play in the sidebar.", "WoW of the chosen game version starts.")),
    _c("play-02", "play", "wow",
       ("WoW-Update vor „Spielen“", "Am Patchtag (oder wenn die Battle.net-App ein Update zeigt) auf „Spielen“ klicken.",
        "Statt WoW öffnet sich die Battle.net-App auf der Seite der Spielversion; nach dem Update startet Leeroyzan WoW selbst. „Trotzdem starten“ und „Nicht warten“ funktionieren."),
       ("WoW update before Play", "On patch day (or when the Battle.net app shows an update) click Play.",
        "Instead of WoW the Battle.net app opens on that game's page; after the update Leeroyzan starts WoW by itself. Start anyway and Don't wait work.")),
    _c("play-03", "play", "wow",
       ("Version prüfen", "Einstellungen → World of Warcraft → „Jetzt prüfen“.",
        "Die installierte Version steht da und ob ein Update verfügbar ist (oder ein klarer Hinweis, wenn es nicht prüfbar ist)."),
       ("Check the version", "Settings → World of Warcraft → Check now.",
        "The installed version is shown and whether an update is out (or a clear note when it cannot be checked).")),
    # ----- Meine Addons ------------------------------------------------------------------------ #
    _c("addons-01", "addons", "wow",
       ("Addon-Liste", "Seite „Meine Addons“ öffnen, zwischen Liste und Kacheln wechseln, Gruppierung an/aus.",
        "Alle installierten Addons mit Titel, Version und Quelle; beide Ansichten zeigen dasselbe."),
       ("Addon list", "Open My addons, switch between list and tiles, grouping on/off.",
        "All installed addons with title, version and source; both views show the same.")),
    _c("addons-02", "addons", "wow",
       ("Suche", "Strg+F drücken und einen Teil eines Addon-Namens tippen.", "Die Liste filtert beim Tippen."),
       ("Search", "Press Ctrl+F and type part of an addon name.", "The list filters while you type.")),
    _c("addons-03", "addons", "wow",
       ("Details", "Ein Addon anklicken, im Detailbereich „Ordner öffnen“ und „Quelle öffnen“ probieren.",
        "Version, Interface, Abhängigkeiten stimmen; Ordner und Quelle öffnen sich."),
       ("Details", "Click an addon, try Open folder and Open source in the detail panel.",
        "Version, interface and dependencies are right; folder and source open.")),
    _c("addons-04", "addons", "wow",
       ("Ein- und ausschalten", "Ein Addon deaktivieren, WoW starten und die Addon-Liste im Spiel ansehen; wieder aktivieren.",
        "Im Spiel ist das Addon aus bzw. wieder an. Läuft WoW, warnt Leeroyzan vorher."),
       ("Enable and disable", "Disable an addon, start WoW and look at the in-game addon list; enable it again.",
        "In the game the addon is off, then on again. While WoW runs, Leeroyzan warns first.")),
    _c("addons-05", "addons", "wow",
       ("Entfernen", "Ein unwichtiges Addon markieren und Entf drücken, bestätigen.",
        "Nach der Rückfrage ist der Ordner weg und das Addon aus der Liste verschwunden."),
       ("Remove", "Select an unimportant addon, press Del, confirm.",
        "After the question the folder is gone and the addon left the list.")),
    _c("addons-06", "addons", "wow",
       ("Veraltete Interface-Version", "Ein Addon mit alter Interface-Nummer in der .toc ansehen.",
        "Leeroyzan markiert es als veraltet."),
       ("Out-of-date interface", "Look at an addon with an old interface number in its .toc.",
        "Leeroyzan marks it as out of date.")),
    # ----- Entdecken --------------------------------------------------------------------------- #
    _c("discover-01", "discover", "cf",
       ("CurseForge-Suche", "Entdecken → nach einem bekannten Addon suchen, sortieren, nach Spielversion filtern.",
        "Nur WoW-Addons; Sortierung und Filter wirken; Seiten blättern geht."),
       ("CurseForge search", "Discover → search for a well-known addon, sort, filter by game version.",
        "WoW addons only; sorting and filter work; paging works.")),
    _c("discover-02", "discover", "cf",
       ("Von CurseForge installieren", "Ein Addon aus der Suche (oder per Projekt-Link) installieren, Datei wählen.",
        "Das Addon ist danach installiert; benötigte Addons kommen automatisch mit."),
       ("Install from CurseForge", "Install an addon from the search (or by project link), pick a file.",
        "The addon is installed; required addons come along by themselves.")),
    _c("discover-03", "discover", "wow",
       ("Von GitHub installieren", "Den Link eines GitHub-Repos mit Releases einfügen und installieren.",
        "Leeroyzan lädt das Release; bei mehreren ZIPs fragt es, welches."),
       ("Install from GitHub", "Paste the link of a GitHub repository with releases and install.",
        "Leeroyzan downloads the release; with several ZIPs it asks which one.")),
    _c("discover-04", "discover", "wow",
       ("ZIP und Ziehen & Ablegen", "Eine Addon-ZIP aus dem Download-Ordner wählen – und eine ZIP ins Fenster ziehen.",
        "Beide Wege installieren das Addon."),
       ("ZIP and drag & drop", "Pick an addon ZIP from the download folder – and drag a ZIP into the window.",
        "Both ways install the addon.")),
    _c("discover-05", "discover", "cf",
       ("Gesperrter Download", "Ein Addon installieren, dessen Autor Downloads über andere Programme sperrt.",
        "Leeroyzan öffnet die CurseForge-Seite im Browser; nach dem Herunterladen installiert es die Datei aus dem Download-Ordner von selbst."),
       ("Blocked download", "Install an addon whose author blocks downloads by other programs.",
        "Leeroyzan opens the CurseForge page in the browser; after the download it installs the file from the download folder by itself.")),
    # ----- Updates ----------------------------------------------------------------------------- #
    _c("updates-01", "updates", "wow",
       ("Updates prüfen", "Seite Updates → F5.", "Addons mit neuer Version erscheinen gelb mit ⬇; die Änderungen lassen sich lesen."),
       ("Check for updates", "Updates page → F5.", "Addons with a new version show yellow with ⬇; the changes can be read.")),
    _c("updates-02", "updates", "wow",
       ("Aktualisieren", "Ein Addon einzeln aktualisieren, dann „Alle aktualisieren“.",
        "Neue Versionen sind installiert; vorher wurde (wenn eingeschaltet) ein WTF-Backup gemacht."),
       ("Update", "Update one addon, then Update all.", "New versions are installed; a WTF backup was made first (if switched on).")),
    _c("updates-03", "updates", "wow",
       ("Update rückgängig", "Nach einem Update im Detailbereich „↶ Zurück auf …“ klicken.",
        "Die vorige Version ist wieder da und das Addon ist festgehalten."),
       ("Undo an update", "After an update click ↶ Back to … in the detail panel.",
        "The previous version is back and the addon is held.")),
    _c("updates-04", "updates", "wow",
       ("Festhalten", "Ein Addon festhalten und Updates prüfen; dann freigeben.",
        "Festgehalten bekommt es kein Update, bleibt aber als „festgehalten“ sichtbar; nach dem Freigeben wieder."),
       ("Hold", "Hold an addon and check for updates; then release it.",
        "While held it gets no update but stays visible as held; after releasing it does again.")),
    _c("updates-05", "updates", "cf",
       ("Manuelle Addons verknüpfen", "Ein von Hand installiertes Addon mit seinem CurseForge-Projekt verknüpfen.",
        "Es nimmt danach an der Update-Prüfung teil."),
       ("Link manual addons", "Link a hand-installed addon with its CurseForge project.",
        "It takes part in the update check afterwards.")),
    # ----- Teilen ------------------------------------------------------------------------------ #
    _c("share-01", "share", "wow",
       ("Addons als Code schicken", "Teilen → Addons schicken → Code für Discord/Chat erzeugen und kopieren.",
        "Ein Code (ggf. in Teilen); die lesbare Liste zeigt Links zu CurseForge/GitHub."),
       ("Send addons as a code", "Share → Send addons → create the code for Discord/chat and copy it.",
        "A code (in parts if needed); the readable list shows links to CurseForge/GitHub.")),
    _c("share-02", "share", "wow friend",
       ("Addons übernehmen", "Den Code eines Freundes bei „Addons übernehmen“ einfügen.",
        "Leeroyzan zeigt, was installiert wird, überspringt Vorhandenes und installiert den Rest."),
       ("Take over addons", "Paste a friend's code into Take over addons.",
        "Leeroyzan shows what will be installed, skips what you have and installs the rest.")),
    _c("share-03", "share", "wow",
       ("Dateien .lzlist und .lzpack", "Eine Downloadliste (.lzlist) und ein Paket (.lzpack) speichern und wieder öffnen bzw. ins Fenster ziehen.",
        "Beide Dateien lassen sich öffnen; der Inhalt stimmt."),
       (".lzlist and .lzpack files", "Save a download list (.lzlist) and a package (.lzpack) and open them again or drag them into the window.",
        "Both files open; the content is right.")),
    _c("share-04", "share", "auctionator discord",
       ("AH-Preise schicken", "Im Spiel mit Auctionator scannen, ausloggen; Teilen → AH-Preise schicken → In Discord posten.",
        "In Discord kommt eine .lzprices-Datei an; die Anzahl stimmt ungefähr mit dem Scan überein (inkl. eigener Leeroylink-Preise)."),
       ("Send AH prices", "Scan with Auctionator in the game, log out; Share → Send AH prices → Post on Discord.",
        "A .lzprices file arrives on Discord; the count roughly matches the scan (Leeroylink's own prices included).")),
    _c("share-05", "share", "friend",
       ("AH-Preise übernehmen", "Bei „AH-Preise übernehmen“ den Link der Discord-Datei einfügen (oder die Datei öffnen).",
        "Die Preise kommen an; ältere Preise überschreiben keine neueren; auf der Seite Auktionshaus steht ⇄ mit dem Namen des Freundes."),
       ("Take over AH prices", "In Take over AH prices paste the link of the Discord file (or open the file).",
        "The prices arrive; older prices never replace newer ones; the Auction house page shows ⇄ with the friend's name.")),
    # ----- Sets und Backups -------------------------------------------------------------------- #
    _c("sets-01", "sets", "wow",
       ("Addon-Sets", "Ein Set speichern (z. B. „Raid“), Addons ändern, Set wieder laden.",
        "Das Set schaltet genau seine Addons an bzw. aus."),
       ("Addon sets", "Save a set (e.g. Raid), change addons, load the set again.",
        "The set switches exactly its addons on or off.")),
    _c("sets-02", "sets", "wow",
       ("WTF-Backup", "Ein Backup von Hand anlegen und wiederherstellen.", "Die WTF-Einstellungen sind danach wie zum Zeitpunkt des Backups."),
       ("WTF backup", "Create a backup by hand and restore it.", "The WTF settings are as they were when the backup was made.")),
    # ----- Einstellungen ----------------------------------------------------------------------- #
    _c("settings-01", "settings", "cf",
       ("CurseForge-Key", "Den Key eintragen, Leeroyzan neu starten; die Datei config.json ansehen.",
        "Der Key funktioniert nach dem Neustart; in config.json steht er nicht im Klartext (Windows)."),
       ("CurseForge key", "Enter the key, restart Leeroyzan; look at config.json.",
        "The key works after the restart; config.json does not show it in plain text (Windows).")),
    _c("settings-02", "settings", "",
       ("Download-Ordner, Protokoll, Datenordner", "Download-Ordner ändern; „Protokoll öffnen“ und „Datenordner öffnen“ klicken.",
        "Der neue Ordner wird benutzt; Protokoll und Datenordner öffnen sich."),
       ("Download folder, log, data folder", "Change the download folder; click Open log and Open data folder.",
        "The new folder is used; log and data folder open.")),
    # ----- Leeroylink im Spiel ----------------------------------------------------------------- #
    _c("link-01", "link", "wow",
       ("Leeroylink installieren", "Seite Leeroylink → Leeroylink installieren (WoW geschlossen).",
        "Leeroylink und seine Daten-Addons liegen im AddOns-Ordner; im Spiel ist es aktiv."),
       ("Install Leeroylink", "Leeroylink page → install Leeroylink (WoW closed).",
        "Leeroylink and its data addons are in the AddOns folder; it is active in the game.")),
    _c("link-02", "link", "wow",
       ("Leeroylink aktualisiert sich", "Mit einer älteren Leeroylink-Version Leeroyzan starten (WoW geschlossen, Updates „automatisch“).",
        "Leeroyzan spielt die neue Version von selbst auf."),
       ("Leeroylink updates itself", "Start Leeroyzan with an older Leeroylink (WoW closed, updates automatic).",
        "Leeroyzan installs the new version by itself.")),
    _c("link-03", "link", "game",
       ("Fenster im Spiel", "/lz eingeben, alle Reiter durchklicken; Minimap-Knopf links und rechts klicken.",
        "Fenster im Blizzard-Look; jede Seite füllt sich ohne Lua-Fehler; Minimap-Knopf öffnet Fenster bzw. Einstellungen."),
       ("Window in the game", "Type /lz, click through all tabs; left and right click the minimap button.",
        "Window in Blizzard look; every page fills without Lua errors; the minimap button opens the window or the settings.")),
    _c("link-04", "link", "game wow",
       ("Updates und Neuigkeiten im Spiel", "Ein Addon in Leeroyzan aktualisieren, dann im Spiel einloggen; /lz neu.",
        "Nach dem Login zeigt Leeroylink, was sich geändert hat; offene Updates stehen in der Übersicht."),
       ("Updates and news in the game", "Update an addon in Leeroyzan, then log in; /lz neu.",
        "After login Leeroylink shows what changed; pending updates are in the overview.")),
    _c("link-05", "link", "game wow",
       ("Profile im Spiel", "Ein Set in Leeroyzan anlegen; im Spiel /lz profil laden <Name>.", "Die Addons des Sets werden nach dem Neuladen aktiv."),
       ("Profiles in the game", "Create a set in Leeroyzan; in the game /lz profil laden <name>.", "The set's addons are active after the reload.")),
    _c("link-06", "link", "game",
       ("Einblendungen", "/lz banner; einen Boss besiegen oder eine Questreihe beenden.", "Oben erscheint eine Einblendung im Spiel-Stil."),
       ("Banners", "/lz banner; defeat a boss or finish a quest chain.", "A banner in the game's style appears at the top.")),
    _c("link-07", "link", "game",
       ("Selbsttest", "Eine Weile spielen, AH-Post abholen, Questlog öffnen; dann /lz selbsttest und in Leeroyzan Diagnose → Selbsttest.",
        "Beide zeigen dieselben Ergebnisse; Punkte mit ⚠ bitte hier beschreiben."),
       ("Self-check", "Play for a while, take AH mail, open the quest log; then /lz selfcheck and in Leeroyzan Diagnostics → Self-check.",
        "Both show the same results; please describe points marked ⚠ here.")),
    # ----- Sitzungen und Statistik ------------------------------------------------------------- #
    _c("sessions-01", "sessions", "game",
       ("Sitzung aufzeichnen", "Spielen (Quests, Kämpfe, Beute), ausloggen; Seite Leeroylink ansehen.",
        "Die Sitzung erscheint mit Spielzeit, XP, Gold, Quests, Beute, Kämpfen und Wegstrecke – die Werte sind plausibel."),
       ("Record a session", "Play (quests, fights, loot), log out; look at the Leeroylink page.",
        "The session appears with play time, XP, gold, quests, loot, combat and distance – the numbers are plausible.")),
    _c("sessions-02", "sessions", "game",
       ("Sitzung über /reload", "Während des Spielens /reload, weiterspielen, ausloggen.", "Es bleibt eine Sitzung; nichts zählt doppelt."),
       ("Session across /reload", "/reload while playing, play on, log out.", "It stays one session; nothing counts twice.")),
    _c("sessions-03", "sessions", "game auctionator",
       ("Gold richtig zugeordnet", "AH-Erlös abholen, Twink Gold schicken, reparieren, Quest mit Gold abgeben; ausloggen.",
        "AH-Erlöse stehen unter „Auktionshaus“, Twink-Gold unter „Transfers“, Reparatur getrennt, Questgold unter „Quests“; Abgleich ohne Fehlbetrag."),
       ("Gold booked right", "Take an AH sale, send gold to an alt, repair, turn in a quest with gold; log out.",
        "AH sales under Auction house, alt gold under Transfers, repairs separate, quest gold under Quests; the check shows no difference.")),
    _c("sessions-04", "sessions", "",
       ("Statistik-Vorlagen", "Vorlagen … öffnen, eine eigene Vorlage aus Bausteinen bauen, anwenden.",
        "Die Vorschau stimmt mit der Ansicht überein; die Vorlage bleibt gespeichert."),
       ("Statistics templates", "Open Templates …, build an own template from blocks, apply it.",
        "The preview matches the view; the template stays saved.")),
    _c("sessions-05", "sessions", "",
       ("Zeiträume", "Heute, Gestern, Diese Woche, Letzte Woche, 30 Tage durchschalten.",
        "Eine Sitzung um 1 Uhr nachts zählt noch zum Vortag; die Woche läuft Montag bis Sonntag."),
       ("Periods", "Switch through Today, Yesterday, This week, Last week, 30 days.",
        "A session at 1 am still counts for the day before; the week runs Monday to Sunday.")),
    _c("sessions-06", "sessions", "",
       ("Rekorde, Diagramm, Prognose", "Mehrere Sitzungen ansehen: Rekorde, Stufen-Diagramm, Prognose bis zur nächsten Stufe.",
        "Werte und Diagramm passen zu den Sitzungen."),
       ("Records, chart, forecast", "Look at several sessions: records, level chart, forecast to the next level.",
        "Numbers and chart match the sessions.")),
    _c("sessions-07", "sessions", "game",
       ("Maskottchen im Spiel", "Einloggen (nicht Höchststufe), eine Quest fertig machen, ein paar Gegner besiegen; "
        "Rechtsklick auf das Maskottchen → Figur → Klassiker → Murloc; Werte → EP/h aus; Darstellung → Figur rechts; "
        "Strg+Mausrad über der Figur; einen Kampf beginnen; Werte → „Als Sprechblase beim Klick“ und auf die Figur klicken.",
        "Unten rechts steht eine Figur ohne Rahmen, die Werte schweben daneben, ohne sich zu überlappen; sie steht ruhig "
        "(kein Zittern, kein Springen, wenn sich die Zahlen ändern), dreht sich weich zur Maus und winkt zur Begrüßung. "
        "Ein Klick zeigt die Werte in einer Sprechblase, ein zweiter schließt sie. Sprechblasen bei fertiger Quest und Stufenaufstieg (Jubel, Leuchten); "
        "Figur, Zeilen, Seite und Größe ändern sich sofort; im Kampf blendet sie aus und danach wieder ein; nach /reload "
        "bleibt alles."),
       ("Mascot in the game", "Log in (not max level), finish a quest, defeat a few enemies; right-click the mascot → "
        "Figure → Classics → Murloc; Numbers → XP/h off; Look → figure on the right; Ctrl+wheel over it; start a "
        "fight; Numbers → \"As a speech bubble on click\" and click the figure.",
        "Bottom right a figure without a frame, the numbers float beside it without overlapping; it stands calm (no "
        "jitter, no jumping when the numbers change), turns smoothly to the mouse and waves hello. A click shows the "
        "numbers in a speech bubble, a second one closes it. Bubbles on a finished quest and a level up (cheer, glow); figure, lines, side and "
        "size change at once; it fades out in combat and back in after; everything stays after /reload.")),
    _c("sessions-09", "sessions", "game",
       ("Maskottchen-Hinweise unterwegs", "Eine Quest einer Questreihe abgeben; Rechtsklick auf das Maskottchen → Wo ist …? → "
        "Dienste → Gasthaus; /lz gesucht und einen Gegenstand mit Shift-Klick anhängen; einen Händler ansprechen; /lz erinnern "
        "hier Test, Zone verlassen und wiederkommen; /camp außerhalb eines Gasthauses.",
        "Nach dem Abgeben nennt das Maskottchen die nächste Quest und wo es weitergeht; der Pfeil zeigt zum Gasthaus und es sagt "
        "„Hier lang …“; beim Händler meldet es graue Gegenstände und Reparaturkosten; die Erinnerung kommt beim Zurückkommen; beim "
        "Ausloggen kommen Tagesrückblick und das nächste Gasthaus. Mehrere Hinweise kommen nacheinander, nicht übereinander."),
       ("Mascot hints on the way", "Turn in a quest of a quest chain; right-click the mascot → Where is …? → Services → Inn; "
        "/lz wanted and shift-click an item after it; talk to a vendor; /lz remind here Test, leave the zone and come back; "
        "/camp outside an inn.",
        "After turning in the mascot names the next quest and where it goes on; the arrow points to the inn and it says "
        "\"This way …\"; at the vendor it mentions gray items and repair costs; the reminder comes when you return; when "
        "logging out the review of the day and the nearest inn. Several hints come one after the other, not on top of each other.")),
    _c("sessions-08", "sessions", "game friend",
       ("Levelrennen mit einem Freund", "/lz rennen → „Neues Rennen“ (Ziel ein paar Stufen höher); den Code an einen "
        "Freund schicken, der „Beitreten“ wählt und ihn einfügt; beide spielen; danach ausloggen und in Leeroyzan "
        "Sitzungen → Rennen öffnen.",
        "Beide sehen beide Teilnehmer mit Stufe, EP seit dem Beitritt und EP/h; wer vorbeizieht, bekommt eine "
        "Sprechblase. In der Gilde findet „Gilde fragen“ das Rennen ohne Code. Leeroyzan zeigt die Rangliste."),
       ("Level race with a friend", "/lz race → \"New race\" (target a few levels up); send the code to a friend who "
        "picks \"Join\" and pastes it; both play; then log out and open Sessions → Races in Leeroyzan.",
        "Both see both runners with level, XP since joining and XP/h; whoever passes gets a bubble. In a guild, "
        "\"Ask guild\" finds the race without a code. Leeroyzan shows the leaderboard.")),
    # ----- Discord ----------------------------------------------------------------------------- #
    _c("discord-01", "discord", "discord game",
       ("Bericht nach jeder Sitzung", "Webhook eintragen, Auftrag „Nach jeder Sitzung“ an; spielen und ausloggen.",
        "In Discord kommt der Bericht an – mit Kartenbild des Wegs; nichts kommt doppelt."),
       ("Report after every session", "Enter the webhook, job After every session on; play and log out.",
        "The report arrives on Discord – with a map picture of the route; nothing twice.")),
    _c("discord-02", "discord", "discord",
       ("Tages- und Wochenbericht", "Tagesbericht einschalten, Vorschau und „Jetzt senden (Test)“.",
        "Die Vorschau zeigt den letzten abgeschlossenen Tag; der Test kommt in Discord an."),
       ("Daily and weekly report", "Switch on the daily report, Preview and Send now (test).",
        "The preview shows the last finished day; the test arrives on Discord.")),
    _c("discord-03", "discord", "discord",
       ("Teilen in Discord", "Einen Build, eine Quest, einen Charakter und eine Addon-Liste mit „Discord ↗“ teilen.",
        "Vor dem Senden kommt eine Vorschau; die Nachrichten sehen in Discord ordentlich aus; @everyone löst nichts aus."),
       ("Share on Discord", "Share a build, a quest, a character and an addon list with Discord ↗.",
        "A preview comes before sending; the posts look tidy on Discord; @everyone triggers nothing.")),
    _c("discord-04", "discord", "game",
       ("Anzeige im Discord-Profil", "„Im Discord-Profil anzeigen, dass ich spiele“ an; WoW starten.",
        "Discord zeigt „Spielt Leeroyzan – WoW Forever“ mit Zeit und (wenn gewählt) Charakter; nach dem Beenden verschwindet es."),
       ("Discord profile status", "Switch on Show in my Discord profile that I am playing; start WoW.",
        "Discord shows Playing Leeroyzan – WoW Forever with the time and (if chosen) the character; it goes away after quitting.")),
    # ----- Charaktere -------------------------------------------------------------------------- #
    _c("chars-01", "chars", "game",
       ("Charakterübersicht", "Mit zwei Charakteren einloggen; Seite Charaktere.", "Stufe, Gold, Berufe, Taschen und (nach Bankbesuch) Bank stimmen."),
       ("Character overview", "Log in with two characters; Characters page.", "Level, gold, professions, bags and (after a bank visit) bank are right.")),
    _c("chars-02", "chars", "game",
       ("Wer hat was?", "Nach einem Gegenstand suchen, den ein Twink hat.", "Der richtige Charakter mit Anzahl (Taschen/Bank) erscheint."),
       ("Who has what?", "Search for an item an alt has.", "The right character with the count (bags/bank) appears.")),
    _c("chars-03", "chars", "game",
       ("Einkaufsliste", "Im Spiel ein Berufsfenster öffnen; in Leeroyzan ein Rezept und eine Menge wählen.",
        "Leeroyzan zeigt, was da ist, welcher Twink den Rest hat und was fehlt."),
       ("Shopping list", "Open a profession window in the game; in Leeroyzan pick a recipe and a quantity.",
        "Leeroyzan shows what you have, which alt has the rest and what is missing.")),
    # ----- Quests ------------------------------------------------------------------------------ #
    _c("quests-01", "quests", "questie",
       ("Quest-Datenbank", "Seite Quests: eine Quest suchen und öffnen.", "Questreihe, Questgeber mit Koordinaten, Ziele, Voraussetzungen, XP und Belohnungen werden angezeigt."),
       ("Quest database", "Quests page: search and open a quest.", "Quest chain, quest givers with coordinates, objectives, requirements, XP and rewards are shown.")),
    _c("quests-02", "quests", "questie game",
       ("Questbegleiter im Spiel", "Questlog öffnen und eine Quest wählen; am Fenster auf den Reiter „Questreihe“ klicken.",
        "Der Begleiter öffnet sich angedockt neben dem Fenster (nicht von selbst) und zeigt die Reihe mit Belohnungen."),
       ("Quest companion in the game", "Open the quest log and pick a quest; click the Quest chain tab at the window.",
        "The companion opens docked beside the window (not by itself) and shows the chain with rewards.")),
    _c("quests-03", "quests", "questie game",
       ("Begleiter beim Questgeber und /lz quest", "Mit einem Questgeber sprechen; /lz quest <Name>.", "Der Reiter ist auch am Questgeber da; die Suche findet die Quest."),
       ("Companion at the quest giver and /lz quest", "Talk to a quest giver; /lz quest <name>.", "The tab is at the quest giver, too; the search finds the quest.")),
    _c("quests-04", "quests", "questie",
       ("Begleiter ausschalten", "Auf der Seite Quests den Begleiter aus- und wieder einschalten.", "Im Spiel ist er nach /reload aus bzw. wieder da."),
       ("Switch the companion off", "On the Quests page switch the companion off and on again.", "After /reload it is off in the game, then back.")),
    # ----- Auktionshaus ------------------------------------------------------------------------ #
    _c("auction-01", "auction", "auctionator",
       ("Preise aus Auctionator", "Im Spiel scannen, ausloggen; Seite Auktionshaus.", "Aktuelle Preise, 14-Tage-Schnitt, Änderung und Preisverlauf je Gegenstand."),
       ("Prices from Auctionator", "Scan in the game, log out; Auction house page.", "Current prices, 14-day average, change and price chart per item.")),
    _c("auction-02", "auction", "auctionator",
       ("Filter und Schnäppchen", "Nach Name, Kategorie, Qualität, Stufe filtern; Schnäppchen und „unter Händlerpreis“ ansehen.", "Die Filter wirken; die Listen sind plausibel."),
       ("Filters and bargains", "Filter by name, category, quality, level; look at bargains and below vendor price.", "Filters work; the lists are plausible.")),
    _c("auction-03", "auction", "auctionator",
       ("Tooltip wie im Spiel", "Mit der Maus über eine Waffe und über ein Set-Teil fahren.",
        "Nach kurzem Warten erscheint der Tooltip: Name in Qualitätsfarbe, Werte, grüne Effekte, Set-Teile und -Boni, Verkaufspreis."),
       ("Tooltip like in the game", "Hover over a weapon and over a set piece.",
        "After a moment the tooltip appears: name in quality colour, stats, green effects, set pieces and bonuses, sell price.")),
    _c("auction-04", "auction", "game friend",
       ("Preise von Freunden im Spiel", "Geteilte Preise übernehmen, WoW starten, über einen Gegenstand fahren.",
        "Der Tooltip zeigt „AH: … (vor …, von <Freund>)“, wenn der geteilte Preis neuer ist als der eigene."),
       ("Friends' prices in the game", "Take over shared prices, start WoW, hover over an item.",
        "The tooltip shows AH: … (… ago, from <friend>) when the shared price is newer than your own.")),
    # ----- Builds ------------------------------------------------------------------------------ #
    _c("builds-01", "builds", "",
       ("Talentplaner", "Seite Builds: Klasse wählen, Punkte verteilen, als Wowhead-Link kopieren.", "Original-Bäume; der Link öffnet bei Wowhead denselben Build."),
       ("Talent planner", "Builds page: pick a class, spend points, copy as Wowhead link.", "Original trees; the link opens the same build on Wowhead.")),
    _c("builds-02", "builds", "",
       ("Wowhead-Link laden", "Einen Wowhead-Talentrechner-Link einfügen.", "Der Planer zeigt genau diesen Build mit Skill-Reihenfolge."),
       ("Load a Wowhead link", "Paste a Wowhead talent calculator link.", "The planner shows exactly that build with the skill order.")),
    _c("builds-03", "builds", "",
       ("Builds finden", "In das Suchfeld „Schamane Leveling“ und „Druide Tank“ tippen.", "Passende Wowhead-Guides erscheinen, nach Zweck sortiert; ein Klick öffnet den Build."),
       ("Find builds", "Type shaman leveling and druid tank into the search field.", "Matching Wowhead guides appear, sorted by purpose; one click opens the build.")),
    _c("builds-04", "builds", "",
       ("Guides speichern", "Einen Wowhead-Guide speichern und offline öffnen.", "Der Guide ist lesbar, auch ohne Internet."),
       ("Save guides", "Save a Wowhead guide and open it offline.", "The guide is readable without internet.")),
    # ----- Wowhead ----------------------------------------------------------------------------- #
    _c("wowhead-01", "wowhead", "",
       ("Wowhead-Suche", "Seite Wowhead: einen Gegenstand, einen NPC und eine Quest suchen.",
        "Vorschläge beim Tippen; Details mit Tooltip, Quelle (gedroppt von, verkauft von …) und Belohnungen."),
       ("Wowhead search", "Wowhead page: search for an item, an NPC and a quest.",
        "Suggestions while typing; details with tooltip, source (dropped by, sold by …) and rewards.")),
    _c("wowhead-02", "wowhead", "",
       ("Favoriten und Browser", "Einen Eintrag zu den Favoriten und im Browser öffnen.", "Der Favorit bleibt nach dem Neustart; der Browser öffnet die richtige Seite."),
       ("Favorites and browser", "Add an entry to favorites and open it in the browser.", "The favorite stays after a restart; the browser opens the right page.")),
    # ----- Berufe-Wiki ------------------------------------------------------------------------ #
    _c("prof-01", "professions", "",
       ("Rezepte finden", "Seite Berufe öffnen, Schneiderei wählen, nach „Mondstoff“ suchen, dann Quelle „Händler“ wählen.",
        "Alle Rezepte des Berufs erscheinen nach Fertigkeit sortiert mit Stufe und Quelle; die Suche findet Rezepte, "
        "Materialien und Händler, der Filter zeigt nur Händlerrezepte."),
       ("Find recipes", "Open the Professions page, pick Tailoring, search for mooncloth, then pick the source vendor.",
        "All recipes of the profession appear sorted by skill with level and source; the search finds recipes, "
        "materials and vendors, the filter shows vendor recipes only.")),
    _c("prof-02", "professions", "",
       ("Rezept nachschlagen", "Ein Rezept mit Rezeptgegenstand anklicken (z. B. Rote Leinenrobe), kurz warten, auf Namen im Text klicken.",
        "Rechts: hergestellter Gegenstand, Fertigkeit mit Farbstufen, Materialien mit Anzahl, Rezeptgegenstand und "
        "nach kurzem Laden Lehrer, Händler, Drops oder Quests. Jeder Name öffnet die passende Wowhead-Seite."),
       ("Look up a recipe", "Click a recipe that has a recipe item (e.g. Red Linen Robe), wait a moment, click names in the text.",
        "Right side: created item, skill with colour levels, materials with counts, recipe item and, after a short "
        "load, trainers, vendors, drops or quests. Every name opens the matching Wowhead page.")),
    _c("prof-03", "professions", "game",
       ("Charakter und Status", "Im Spiel einmal das Berufsfenster öffnen; dann auf der Seite Berufe den Charakter wählen und "
        "unter „Zeigen“ nacheinander „Kann ich herstellen“, „Jetzt lernbar“ und „Kommt noch“ wählen.",
        "Die Fertigkeit des Charakters steht von selbst im Feld; die Spalte Status zeigt ✓, „lernbar“ oder „ab 250“, "
        "die Filter zeigen genau diese Rezepte, in der Farbe, die sie bei der Fertigkeit haben."),
       ("Character and status", "Open the profession window once in the game; then pick the character on the "
        "Professions page and choose “I can craft”, “Learnable now” and “Still to come” under “Show”.",
        "The character's skill fills in by itself; the Status column shows ✓, “learnable” or “from 250”, the filters "
        "show exactly those recipes, in the colour they have at that skill.")),
    _c("prof-04", "professions", "auctionator",
       ("Materialkosten", "Im Spiel das Auktionshaus mit Auctionator scannen, ausloggen; Seite Berufe öffnen, Spalte „Kosten“ anklicken, ein Rezept wählen.",
        "Jedes Rezept zeigt seine Materialkosten (AH-Preis oder Händlerpreis, was günstiger ist); rechts steht der Preis "
        "je Material mit Quelle, die Summe, der AH-Wert des Hergestellten und der Gewinn nach 5 % Gebühr. Die Spalte "
        "sortiert vom günstigsten Rezept an."),
       ("Material cost", "Scan the auction house with Auctionator in the game, log out; open Professions, click the column Cost, pick a recipe.",
        "Every recipe shows its material cost (AH or vendor price, whichever is cheaper); on the right each material's "
        "price with its source, the total, the AH value of the result and the profit after the 5 % cut. The column sorts "
        "from the cheapest recipe.")),
    _c("prof-05", "professions", "",
       ("Seite aus dem Browser", "Einen Beruf wählen, den Leeroyzan noch nicht hat (z. B. Schmiedekunst); „Im Browser "
        "öffnen ↗“, dort Strg+S → in den Download-Ordner speichern; zu Leeroyzan zurück.",
        "Ohne Abruf erscheint der Kasten „Rezepte aus dem Browser holen“; wenige Sekunden nach dem Speichern meldet "
        "Leeroyzan „Von Wowhead eingelesen“, die Liste ist da und der Kasten verschwindet."),
       ("Page from the browser", "Pick a profession Leeroyzan does not have yet (e.g. Blacksmithing); “Open in browser ↗”, "
        "press Ctrl+S there → save to the Downloads folder; go back to Leeroyzan.",
        "Without a fetch the box “Get the recipes through your browser” shows; a few seconds after saving Leeroyzan "
        "says “Read from Wowhead”, the list is there and the box disappears.")),
    _c("prof-06", "professions", "",
       ("Kategorien", "Schmiedekunst: links im Baum „Waffen → Zweihand → Schwert“ wählen, dann „Rüstung → Brust“; bei "
        "Verzauberkunst „Verzauberungen“ aufklappen.",
        "Die Liste zeigt nur, was in die Kategorie gehört; jede Kategorie nennt ihre Anzahl. Verzauberungen sind nach "
        "dem verzauberten Teil sortiert (Stiefel, Armschiene, Waffe …)."),
       ("Categories", "Blacksmithing: pick “Weapons → Two-hand → Sword” in the tree on the left, then “Armor → Chest”; "
        "for Enchanting open “Enchantments”.",
        "The list shows only what belongs to the category; every category names its count. Enchantments are sorted by "
        "the part they enchant (boots, bracers, weapon …).")),
    # ----- Hotfixes von Blizzard ------------------------------------------------------------- #
    _c("hotfix-01", "hotfixes", "",
       ("Hotfixes lesen und suchen", "Seite Hotfixes öffnen, links einen Tag wählen, dann „Druide“ und „Todesminen“ suchen.",
        "Die WoW-Forever-Hotfixes erscheinen nach Tagen (neuester oben) mit Bereichen, Klassen und Kommentaren der "
        "Entwickler; die Suche zeigt nur passende Einträge mit Bereich und Klasse, Treffer sind markiert."),
       ("Read and search hotfixes", "Open the Hotfixes page, pick a day on the left, then search for druid and Deadmines.",
        "The WoW Forever hotfixes appear by day (newest first) with areas, classes and developer comments; the search "
        "shows only matching entries with their area and class, hits are highlighted.")),
    _c("hotfix-02", "hotfixes", "",
       ("Offline und Neues", "Leeroyzan ohne Internet starten und die Seite öffnen; später mit Internet, nachdem Blizzard neue Hotfixes eingetragen hat.",
        "Offline ist der letzte Stand lesbar. Neue oder ergänzte Tage melden sich oben im Fenster, tragen ✦ NEU bzw. "
        "✦ ERGÄNZT und „Hotfixes ✦“ in der Seitenleiste, bis man sie angesehen hat."),
       ("Offline and what's new", "Start Leeroyzan without internet and open the page; later online, after Blizzard has added new hotfixes.",
        "Offline the last state is readable. New or extended days are announced at the top of the window and carry "
        "✦ NEW or ✦ EXTENDED and “Hotfixes ✦” in the sidebar until viewed.")),
    _c("hotfix-03", "hotfixes", "discord",
       ("Weitere Artikel und teilen", "„+ Artikel …“ mit einem Link zu Blizzard-Patchnotes; einen Tag mit „Text kopieren“ und „Discord ↗“ teilen.",
        "Der Artikel erscheint in der Auswahl mit seinem Titel; kopiert und in Discord geteilt wird genau das, was die "
        "Seite gerade zeigt, mit Link zum Artikel."),
       ("More articles and sharing", "“+ Article …” with a link to Blizzard patch notes; share a day with “Copy text” and “Discord ↗”.",
        "The article appears in the list with its title; copied and shared to Discord is exactly what the page shows, "
        "with a link to the article.")),
    # ----- Karte ------------------------------------------------------------------------------- #
    _c("map-01", "map", "game",
       ("Wege und Orte", "Nach einer Sitzung die Seite Karte öffnen.",
        "Die Karte der letzten Zone mit deinem Weg (Flug gestrichelt) und Orten (Tod, Stufe, Beute, Sammeln …); Klick zeigt Details."),
       ("Routes and places", "After a session open the Map page.",
        "The map of your last zone with your route (flights dashed) and places (death, level, loot, gathering …); a click shows details.")),
    _c("map-02", "map", "game",
       ("Weg abspielen", "Bei „Weg abspielen“ eine Sitzung wählen und abspielen, Schieberegler ziehen.", "Der Weg läuft ab; der Regler springt."),
       ("Replay a route", "In Replay route pick a session and play it, drag the slider.", "The route plays; the slider jumps.")),
    _c("map-03", "map", "",
       ("Kartenwahl und Suche", "In der Kartenauswahl „s“ mehrmals tippen, mit Umschalt „STU“; im Suchfeld eine Zone oder einen NPC suchen.",
        "Buchstaben springen reihum, Umschalt + Wortanfang direkt zu Sturmwind; die Suche zeigt die Fundorte."),
       ("Map choice and search", "In the map list type s several times, with Shift STU; search for a zone or an NPC.",
        "Letters cycle, Shift + beginning jumps straight to Stormwind; the search shows the spots.")),
    _c("map-04", "map", "questie game",
       ("Quest-Ebene", "Ebenen „Questziele“ und „Neue Quests“ an, Charakter wählen.", "Offene Ziele, Abgaben (?) und verfügbare Quests (!) in der Schwierigkeitsfarbe."),
       ("Quest layer", "Layers Quest objectives and New quests on, pick a character.", "Open objectives, turn-ins (?) and available quests (!) in their difficulty colour.")),
    _c("map-05", "map", "questie",
       ("Wachposten auf der Karte", "Wachposten → Berufslehrer → Schneiderei.", "Die Lehrer der eigenen Fraktion auf dieser Karte, nächster zuerst; andere Zonen sind anklickbar."),
       ("Guards on the map", "Guard → Profession trainers → Tailoring.", "The trainers of your faction on this map, nearest first; other zones are clickable.")),
    _c("map-06", "map", "questie game",
       ("Questroute", "Planen → Questroute für diese Zone (Charakter mit offenen Quests).",
        "Nummerierte Stopps auf der Karte; jede Abgabe kommt nach ihrem Ziel; die Reihenfolge ist sinnvoll."),
       ("Quest route", "Plan → Quest route for this zone (character with open quests).",
        "Numbered stops on the map; every turn-in comes after its objective; the order makes sense.")),
    _c("map-07", "map", "game",
       ("Heatmap", "Ebene Heatmap an; in der Übersicht Zeit, Erfahrung und Gold durchschalten; dann eine Zone öffnen.",
        "Zonen sind nach dem gewählten Wert gefärbt; in der Zone ist es dort warm, wo du lange warst."),
       ("Heat map", "Heat map layer on; on the overview switch time, experience and gold; then open a zone.",
        "Zones are coloured by the chosen value; inside a zone it is warm where you spent long.")),
    _c("map-08", "map", "game",
       ("Erkundungsnebel", "Ebene Erkundungsnebel an, Charakter wählen (nach dem Ausloggen mit Leeroylink 0.13).",
        "Unentdeckte Teile sind dunkel, entdeckte frei; unten steht der erkundete Anteil; nie betretene Zonen sind in der Übersicht dunkel."),
       ("Fog of exploration", "Fog of exploration layer on, pick a character (after logging out with Leeroylink 0.13).",
        "Undiscovered parts are dark, discovered ones clear; the share explored is shown below; zones never entered are dark on the overview.")),
    _c("map-09", "map", "",
       ("Farm-Planer", "Planen → Farm-Planer; nach Beruf filtern, eine Zeile doppelklicken.",
        "Zonen nach Gold pro Stunde; die Grundlage steht dabei; die Vorkommen erscheinen auf der Karte."),
       ("Farming planner", "Plan → Farming planner; filter by profession, double-click a row.",
        "Zones by gold per hour; the basis is shown; the nodes appear on the map.")),
    _c("map-10", "map", "",
       ("Instanzkarten", "Instanzen → einen Dungeon wählen, in dem du schon warst.", "Bosse auf der Karte (gold = besiegt), rechts Läufe, Kills je Boss und schnellster Lauf."),
       ("Instance maps", "Instances → pick a dungeon you have been to.", "Bosses on the map (gold = defeated), on the right runs, kills per boss and the fastest run.")),
    # ----- Unterwegs im Spiel ------------------------------------------------------------------ #
    _c("travel-01", "travel", "game",
       ("Wegpunkt aus Leeroyzan", "Auf der Karte Rechtsklick → „Wegpunkt fürs Spiel setzen“; im Spiel /reload.",
        "Auf der Weltkarte ist ein Pin an der Stelle; ein Pfeil zeigt dorthin mit Entfernung."),
       ("Waypoint from Leeroyzan", "On the map right click → Set waypoint for the game; /reload in the game.",
        "The world map shows a pin at that spot; an arrow points there with the distance.")),
    _c("travel-02", "travel", "game",
       ("Pfeil folgt", "Zum Wegpunkt laufen, unterwegs drehen.", "Der Pfeil dreht sich richtig mit; am Ziel meldet Leeroylink „Wegpunkt erreicht“ und zeigt zum nächsten."),
       ("Arrow follows", "Walk to the waypoint, turn on the way.", "The arrow turns correctly; at the target Leeroylink says Waypoint reached and points to the next one.")),
    _c("travel-03", "travel", "game",
       ("Pfeil bedienen", "Pfeil ziehen, Rechtsklick, Umschalt+Rechtsklick; /lz weg 50 50 Test; /lz weg pfeil aus.",
        "Ziehen verschiebt (bleibt nach /reload), Rechtsklick = nächster, Umschalt+Rechtsklick = alle löschen; die Befehle wirken."),
       ("Use the arrow", "Drag the arrow, right click, Shift+right click; /lz way 50 50 Test; /lz way arrow off.",
        "Dragging moves it (kept after /reload), right click = next, Shift+right click = clear all; the commands work.")),
    _c("travel-04", "travel", "game questie",
       ("Questroute im Spiel", "In Leeroyzan eine Questroute „Als Wegpunkte ins Spiel“ schicken; /reload; die Route ablaufen.",
        "Die Stopps sind nummeriert auf der Weltkarte; der Pfeil führt der Reihe nach."),
       ("Quest route in the game", "Send a quest route to the game as waypoints in Leeroyzan; /reload; walk the route.",
        "The stops are numbered on the world map; the arrow leads in order.")),
    _c("travel-05", "travel", "game questie",
       ("Wachposten im Spiel", "Weltkarte öffnen → Helm-Knopf links an der Karte → Berufslehrer → Eintrag wählen; "
        "Karte groß machen; außerdem /lz wache schneider.",
        "Der Knopf hängt links am Kartenrand, bei großer Karte unten links in der Karte, nie dahinter. Das Menü zeigt "
        "die nächsten Orte; Untermenüs gehen sauber rechts daneben auf, ohne die Pfeile zu verdecken; ein Klick setzt "
        "Pin und Pfeil; „Alle auf der Weltkarte zeigen“ setzt Punkte – auch auf der Kontinentkarte, sonst springt die "
        "Karte zum nächsten, und der Chat nennt die Anzahl."),
       ("Guards in the game", "Open the world map → helmet button on the map's left edge → Profession trainers → pick an "
        "entry; maximise the map; also /lz guard tailor.",
        "The button hangs on the map's left edge, with the big map bottom left inside it, never behind it. The menu "
        "shows the nearest places; submenus open cleanly beside it without covering the arrows; a click sets pin and "
        "arrow; Show all on the world map sets dots – on the continent map too, else the map turns to the nearest, "
        "and the chat names the count.")),
    _c("travel-06", "travel", "game",
       ("Wegpunkte in Städten und Instanzen", "Einen Wegpunkt in einer Hauptstadt setzen; eine Instanz betreten.",
        "In der Stadt passt die Lage; in der Instanz sagt der Pfeil „keine Richtung hier“ statt falsch zu zeigen."),
       ("Waypoints in cities and instances", "Set a waypoint in a capital; enter an instance.",
        "In the city the position is right; in the instance the arrow says no direction here instead of pointing wrong.")),
    # ----- Diagnose ---------------------------------------------------------------------------- #
    _c("diagnose-01", "diagnose", "game",
       ("Lua-Fehler", "Ein Addon mit Fehlern im Spiel benutzen, ausloggen; Diagnose → Fehler.",
        "Fehler je Addon und Version; bei einem frischen Update bietet Leeroyzan das Zurücksetzen an."),
       ("Lua errors", "Use an addon with errors in the game, log out; Diagnostics → Errors.",
        "Errors per addon and version; after a fresh update Leeroyzan offers the rollback.")),
    _c("diagnose-02", "diagnose", "game",
       ("/lz problem", "Im Spiel /lz problem <Addon>.", "Das Addon ist aus; Leeroyzan bietet nach dem Ausloggen das Zurücksetzen an."),
       ("/lz problem", "In the game /lz problem <addon>.", "The addon is off; after logout Leeroyzan offers the rollback.")),
    _c("diagnose-03", "diagnose", "game",
       ("Ladeprobleme, Speicher, Wunschliste", "Ein Addon ohne seine Abhängigkeit laden; im Spiel etwas auf die Wunschliste setzen; ausloggen.",
        "Diagnose zeigt die fehlende Abhängigkeit, die Speicher-Rangliste und den Wunsch."),
       ("Load problems, memory, wishlist", "Load an addon without its dependency; put something on the wishlist in the game; log out.",
        "Diagnostics shows the missing dependency, the memory ranking and the wish.")),
    # ----- Layerwechsel ------------------------------------------------------------------------ #
    _c("layer-01", "layer", "game friend",
       ("Zu einem Freund wechseln", "Beide mit Leeroylink 0.11 oder neuer; /lz layer, beim Freund „Wechseln“.",
        "Der Freund wird gefragt, lädt ein; du landest auf seinem Layer und verlässt die Gruppe nach ein paar Sekunden."),
       ("Switch to a friend", "Both with Leeroylink 0.11 or newer; /lz layer, Switch next to the friend.",
        "The friend is asked and invites; you land on their layer and leave the group after a few seconds.")),
    # ----- Sync zwischen PCs ------------------------------------------------------------------- #
    _c("sync-01", "sync", "pc2",
       ("Einrichten mit Cloud-Ordner", "Einstellungen → Sync zwischen PCs: einschalten, „Cloud-Ordner“, einen Ordner von "
        "OneDrive/Google Drive/Dropbox wählen (oder einen der gefundenen Knöpfe).",
        "Im Ordner entsteht „Leeroyzan-Sync“; der Status zeigt „Abgeglichen: …“."),
       ("Set up with a cloud folder", "Settings → Sync between PCs: switch on, Cloud folder, pick a OneDrive/Google Drive/"
        "Dropbox folder (or one of the buttons for found folders).",
        "A Leeroyzan-Sync folder appears in it; the status says Synced: …")),
    _c("sync-02", "sync", "wow pc2",
       ("Zweiter PC steigt ein", "Auf dem zweiten PC denselben Ordner wählen und auf die Frage „Stand der Ablage "
        "übernehmen“ antworten.",
        "Addon-Daten, Leeroylink-Daten, Sitzungen, Guides, Builds und Sets vom ersten PC sind da; was überschrieben wurde, "
        "liegt unter „Vorherige Stände“; Grafikeinstellungen bleiben, wie sie waren."),
       ("Second PC joins", "On the second PC pick the same folder and answer the question with Take over the state from "
        "the store.",
        "Addon data, Leeroylink data, sessions, guides, builds and sets of the first PC are there; anything overwritten is "
        "under Previous versions; graphics settings stay as they were.")),
    _c("sync-03", "sync", "wow game pc2",
       ("Nach dem Spielen, vor dem Spielen", "Auf PC A spielen, WoW beenden, Leeroyzan kurz laufen lassen; auf PC B "
        "„Spielen“ drücken.",
        "B zeigt „Hole vor dem Start den neuesten Stand …“ und startet danach WoW; im Spiel sind die Addon-Einstellungen, "
        "Notizen, Aufgaben und Charaktere von A da, die Sitzung von A steht unter Sitzungen."),
       ("After playing, before playing", "Play on PC A, quit WoW, leave Leeroyzan running for a moment; press Play on PC B.",
        "B shows Getting the latest state … and then starts WoW; in the game the addon settings, notes, tasks and "
        "characters of A are there, A's session is listed under Sessions.")),
    _c("sync-04", "sync", "wow pc2 cf",
       ("Fehlende Addons", "Auf PC A ein Addon von CurseForge und ein Addon ohne Quelle (aus einer ZIP) installieren; "
        "dann auf PC B abgleichen. Danach eines davon auf B entfernen und erneut abgleichen.",
        "B installiert beide von selbst (das ohne Quelle aus dem mitgeschickten Paket); das auf B entfernte kommt nicht "
        "wieder, auf A bleibt es."),
       ("Missing addons", "On PC A install an addon from CurseForge and one without a source (from a ZIP); then sync on "
        "PC B. Then remove one of them on B and sync again.",
        "B installs both by itself (the one without a source from the package sent along); the one removed on B does not "
        "come back, on A it stays.")),
    _c("sync-05", "sync", "wow game pc2",
       ("Auf beiden PCs gespielt", "Sync auf einem PC kurz aus (oder offline): auf beiden PCs spielen, dann auf beiden "
        "abgleichen.",
        "Leeroylink-Daten werden zusammengeführt (Charaktere und Sitzungen beider PCs); bei anderen Addons gilt die neuere "
        "Datei, Hinweis „Auf beiden PCs geändert“ mit dem Ordner der älteren."),
       ("Played on both PCs", "Turn sync off on one PC for a while (or go offline): play on both PCs, then sync on both.",
        "Leeroylink data is merged (characters and sessions of both PCs); for other addons the newer file wins, with the "
        "note Changed on both PCs and the folder of the older one.")),
    _c("sync-06", "sync", "pc2 github",
       ("Über GitHub statt Ordner", "„Privates GitHub-Repo“ wählen, „Token erstellen ↗“ (Berechtigung „repo“), Token "
        "eintragen, Repo leer lassen; auf dem zweiten PC dasselbe.",
        "Leeroyzan legt <Name>/leeroyzan-sync als privates Repo an und gleicht darüber ab; ein öffentliches Repo lehnt es ab."),
       ("Through GitHub instead of a folder", "Choose Private GitHub repository, Create token ↗ (repo permission), enter "
        "the token, leave the repository empty; the same on the second PC.",
        "Leeroyzan creates <name>/leeroyzan-sync as a private repository and syncs through it; a public repository is "
        "refused.")),
]


def case_text(case: dict, lang: str) -> tuple[str, str, str]:
    """(Funktion, Test, Erwartet) in der Sprache der Oberfläche."""
    return case["de"] if lang == "de" else case["en"]


def area_name(area: str, lang: str) -> str:
    names = AREAS.get(area, (area, area))
    return names[0] if lang == "de" else names[1]


def needs_text(needs: list[str], lang: str) -> str:
    return ", ".join((NEEDS[n][0] if lang == "de" else NEEDS[n][1]) for n in needs if n in NEEDS)
