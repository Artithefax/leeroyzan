"""Name, Version und feste Adressen von Leeroyzan."""
from __future__ import annotations



APP_NAME = "Leeroyzan"
APP_VERSION = "2.14.0"
USER_AGENT = f"Leeroyzan/{APP_VERSION}"
# Selbst-Update über GitHub-Releases dieses Repos
UPDATE_REPO = "Artithefax/leeroyzan"
EXE_ASSET = "Leeroyzan.exe"
SCRIPT_ASSET = "leeroyzan.py"                     # Quelldatei im Repo (für die Python-Variante)
# GitHub-App für das Testen (Anmeldung per Device Flow, Ergebnisse als Issue-Kommentare im Repo). Die Client-ID ist
# öffentlich, kein Geheimnis; testing/config.json im Repo kann sie ohne neue Version setzen oder ersetzen.
TEST_CLIENT_ID = ""
# Discord-Anwendung für die Anzeige im Profil (Rich Presence). Die ID ist öffentlich, kein Geheimnis.
DISCORD_APP_ID = "1571531308742484099"
# Link-Buttons in der Kopfzeile (Text, Adresse) – hier einfach anpassbar
HEADER_LINKS = [
    ("GitHub", "https://github.com/Artithefax/leeroyzan"),
    ("CurseForge", "https://www.curseforge.com/wow"),
    ("Wowhead", "wowhead"),                   # Startseite der gewählten Wowhead-Ausgabe (siehe wowhead_base)
]
