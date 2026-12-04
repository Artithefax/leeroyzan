# Leeroyzan

A lightweight, **portable** addon manager for **World of Warcraft** – Forever, Classic and Retail – written in Python with a Tkinter GUI for Windows. No installation: unzip, start, done. Because updating addons should take one click, not a raid plan.

> Hobby project – non-commercial, no ads, no telemetry. Not affiliated with Blizzard Entertainment or CurseForge.

## Download

Get **`Leeroyzan-Portable.zip`** from the [Releases page](https://github.com/Artithefax/leeroyzan/releases/latest), unzip it anywhere – a folder in *Documents*, a USB stick – and start `Leeroyzan.exe`. **No installation, no Python, no admin rights.**

- Everything Leeroyzan stores (settings, CurseForge key, sets, logs, backups) lives in the **`Leeroyzan-Data`** folder next to the `.exe`. Copy the whole folder and you have taken everything with you.
- **Don't pass on your own `Leeroyzan-Data` folder** – it contains your CurseForge API key. To share Leeroyzan, share the release ZIP; to share addons, use a download list or a package.
- Coming from version 1.1 or older? On first start, your settings (and backups up to 500 MB) are copied over from `%APPDATA%\Leeroyzan` – the old folder is left untouched.
- The bare `Leeroyzan.exe` on the release page is used by the auto-update; started on its own it creates `Leeroyzan-Data` next to itself.
- Leeroyzan updates itself from then on. Windows SmartScreen may warn the first time because the file is not code-signed – click *More info → Run anyway*.
- If the folder of the `.exe` is not writable (e.g. *Program Files*), Leeroyzan falls back to `%APPDATA%\Leeroyzan` – better put it somewhere writable.

## Languages

Leeroyzan speaks **Deutsch and English**. On first start it uses your Windows display language (German for a German Windows, English for everything else). Switch any time under **Settings → General → Language** – the window changes immediately, no restart needed.

## The interface

One window, no pop-ups. A sidebar with the game version, the pages and a big **Play** button; questions, confirmations and messages appear as a bar at the top of the window instead of separate dialogs.

| Page | What you do there |
|---|---|
| **My addons** | All installed addons as a list or as tiles, with search, grouping and a detail panel (update, undo an update, hold, open source, link with CurseForge, open folder, remove). Addons with an update are yellow with a ⬇ marker. |
| **Discover** | Install directly from a CurseForge link, a GitHub repository or a ZIP from your download folder – and search CurseForge (WoW addons only) with file choice. |
| **Updates** | Check and update all or single addons, read the changes, see which blocked downloads Leeroyzan is waiting for, link manual addons, and keep Leeroyzan itself up to date. |
| **Leeroylink** | Every play session recorded by the companion addon **Leeroylink** – a summary per session, totals, charts, forecast, records, death statistics, farming spots and dungeon history; statistics templates built from 40+ building blocks; posted to Discord after every session, daily or weekly (see [Discord](#discord)). |
| **Characters** | All your characters with level, gold, professions, bags and bank; *Who has what?* search and a shopping list for any stored recipe across all characters. |
| **Quests** | Search the quest database of QuestieDB (read straight from its addon folder): quest chains, quest givers with coordinates, objectives, requirements, XP and reputation – plus the item rewards your characters have seen. |
| **Auction house** | Prices from Auctionator's database (scan the auction house in the game): current minimum price, 14-day average, change, quantity and a price chart per item; filter by name, category, quality and level, find bargains, items below vendor price and what your characters own (with its worth). |
| **Builds** | Talent planner with the original trees from Wowhead (WoW Forever, Classic, TBC, Wrath): plan builds, load and create Wowhead talent calculator links, see the skill order by level, save builds. Save Wowhead guides for offline reading and open their talent builds in the planner. **Find builds:** type a class (*Schamane*, *Druide Tank*, *Krieger Leveling*) and get the Wowhead guides for it, sorted into leveling, dungeons & raids, PvP, gear and more, with their talent builds one click away. |
| **Wowhead** | Search Wowhead while you type and see the details right in Leeroyzan: tooltip, quick facts (price, level, start and end of a quest …) and where it comes from – dropped by (with drop chance), sold by (with price), reward from, reagent for, an NPC's loot and abilities, what a mining node yields. Click an entry to look it up; open it in the browser, keep favorites. |
| **Professions** | A professions wiki from Wowhead: every recipe of a profession (Tailoring, Blacksmithing, Alchemy … also Cooking, First Aid, Mining) with materials, the skill it is learnable at and its orange/yellow/green/grey levels, and where it comes from – trainer (with cost), vendor, drop, quest, with the recipe item. Search recipes, materials and vendors, filter by source, enter your skill to see the colours, ✓ marks what your characters already know. Material cost and profit from your auction house prices. Every name links to Wowhead. |
| **Hotfixes** | Blizzard's hotfixes and patch notes right in Leeroyzan – the running *WoW: Forever* hotfix list is built in. Day by day (newest first) with areas, classes, specs and developer comments; search across everything (*Druid*, *Deadmines*, *Druid Restoration*), new and extended days marked **✦ NEW** / **✦ EXTENDED**, readable offline, copy or share to Discord. Add any other Blizzard article (patch notes) by its link. |
| **Tests** | The test plan for testers: 106 test points for all of Leeroyzan and Leeroylink (function, test, expected result), your result with a description, tester and date – synced between all testers through a Google Form, no account needed (see [Testing](#testing)). |
| **Diagnostics** | Lua errors per addon and version (with one-click rollback), load problems and missing dependencies, memory ranking, wishlist from the game. |
| **Share** | A guided page with four tasks: send addons (Discord, code, `.lzlist`, `.lzpack`), take over addons from a friend, send your AH prices, take over AH prices from friends. |
| **Sets & backups** | Addon sets (switch groups of addons on/off) and WTF backups with restore. |
| **Settings** | WoW folder, WoW update check before *Play*, reporting new hotfixes, **sync between your PCs** (see [Sync between PCs](#sync-between-pcs)), CurseForge API key, download folder, language, update options, log and data folder. |

## Features

- Detects the WoW installation and game versions (`_forever_`, `_classic_beta_`, `_retail_`, …)
- **WoW update before Play:** *Play* checks Blizzard's version server first; if your game version needs an update, Leeroyzan opens the Battle.net app on that game's page instead of WoW, waits until the update is installed and then starts WoW (the download itself is always done by the Battle.net app)
- Lists installed addons from their `.toc` files (title, version, interface, dependencies)
- Checks each addon's interface version against the installed game build (`.build.info`)
- Installs addons from ZIP files or GitHub releases, with a file picker when a release ships several variants (e.g. a `-forever` build)
- Update checks (optionally on start) with release notes, update all or single addons
- **Undo an update:** before an addon is updated, its current version is kept. If the new one breaks something, *↶ Back to …* in the detail panel (or right-click) restores it with one click – the addon is then held so it is not updated again right away
- **Hold addons:** a held addon gets no updates (e.g. when a new version does not work on Forever) until you allow them again; it stays visible as *held* with the newer version shown
- **Required addons are installed automatically:** when a CurseForge addon needs other addons (required dependencies according to CurseForge), Leeroyzan installs the missing ones as well – also their own requirements; optional ones are left out
- Addon sets: save groups of addons and switch between them with one click
- Enable/disable addons, warn when WoW is running
- WTF backups (manual and automatic before updates) with restore
- **Sync between PCs:** playing on a desktop and a laptop? Your addon data, Leeroylink data, sessions, guides, builds and sets travel along through a cloud folder or a private GitHub repository, and missing addons are installed on the other PC (see [Sync between PCs](#sync-between-pcs))
- Share addon selections with friends as `.lzpack` packages (saved straight to your download folder)
- Share **download lists** (`.lzlist` file or a plain-text code that fits into Discord/SMS messages)
- Share **AH prices** with friends: your Auctionator scans as a `.lzprices` file in Discord, every price with the time it was seen; taken-over prices merge by timestamp and stop counting after 7 days (adjustable)
- Drag & drop for ZIP, `.lzpack`, `.lzlist` and `.lzprices` files (optional, via `tkinterdnd2`)
- Log file of all changes
- Remembers window size and position; keyboard shortcuts: **Ctrl+F** search, **F5** rescan (on *Updates*: check for updates), **Del** remove the selected addons (with confirmation), **Ctrl+1 … Ctrl+9** switch pages, **Ctrl+,** settings
- Self-update from GitHub releases

## Play sessions (Leeroylink)

Leeroyzan comes with its own companion addon, **Leeroylink** (folder `Leeroylink` in this repository, also attached to every release as `Leeroylink.zip`). Leeroyzan installs it with one click on the **Leeroylink** page and keeps it up to date by itself (while WoW is closed; with updates set to *ask* or *off* it only offers the update). Up to version 0.3.2 the addon was called *Leeroyzan Link* (folder `LeeroyzanLink`); Leeroyzan 1.5 switches it over with one click and keeps its data. In the game it looks like one of the game's own windows (portrait frame, tabs, quest-log parchment) and shows banners for news, addon errors, completed quest chains and boss kills. It records every session; after you log out, Leeroyzan imports it, keeps it and writes a summary:

- **Time and date:** start and end, play time, time in combat, AFK, resting, in instances, on flight paths, dead
- **Experience and gold:** XP split into kills, quests and exploring, level-ups; gold start → end with income and expenses by source (loot, quests, vendor, mail, auction house, trainer, flight master, trade)
- **Quests:** completed (with XP and money), accepted, abandoned
- **Loot:** every item with quality and vendor value, notable loot (green and better), quest rewards
- **Combat:** damage (by ability, pet included), healing and overhealing, damage and healing taken, biggest hits, melee swings (hits, crits, misses, dodges, parries, blocks), spells cast, buffs and debuffs received, interrupts, dispels, deaths with place and killer
- **Travel:** distance on foot (with an estimated step count), mounted, swimming, by flight path, jumps
- **Professions:** skill-ups (before → after), crafted items, gathered herbs/ore/leather/fish, new recipes
- **Exploration:** discovered areas (with XP), time per zone and visited subzones
- **Dungeons and raids:** every instance with duration, kills, bosses, wipes, deaths, XP
- **Enemies:** kills split into normal, elite, rare and bosses, killing blows, most killed enemies

**Back into the game:** Leeroyzan writes `Data.lua` into the addon folder: pending updates, the changelog of addons it just updated (shown once after login), your addon sets as in-game profiles (`/lz profil laden Raid`), held addons and installed wishlist entries. `/lz neu` shows it in the game.

**Diagnostics:** the addon counts Lua errors per addon *and* version. If an addon has errors since its last update and Leeroyzan kept the previous version, it offers the rollback right away. `/lz problem <addon>` in the game reports and disables an addon – Leeroyzan then offers the rollback too.

**Quest companion:** Leeroylink extends the quest log and the quest giver's window with a tab *Quest chain*; a click opens the companion docked beside that window (it does not open by itself): which quest chain the quest belongs to, what the next quests ask for, where they start and what they give, and the sum until the end of the chain. It works with any quest UI (also DialogueUI) and does not need Questie or QuestieDB to be loaded: Leeroyzan writes the quest data from the installed QuestieDB into the small load-on-demand addon `Leeroylink_Quests` next to Leeroylink – the game loads it only when the companion is used for the first time. Rewards (items, choices, gold, spells) come from three sources, best first: what your characters have seen at quest givers or in the quest log; the open game database of the [cMaNGOS](https://github.com/cmangos/classic-db) project (Classic quests – Leeroyzan downloads it once from GitHub, about 13 MB, and keeps only the rewards in `Leeroyzan-Data\questdata`); and QuestieDB itself, which knows the reward items of WoW Forever's own quests. `/lz quest <name>` looks up any quest; `/lz quest off` (or the switch on Leeroyzan's *Quests* page) turns the companion off – then Leeroyzan leaves the quest data out and it takes no memory in the game.

**Characters and recipes:** opening a profession window stores its recipes with reagents (Leeroylink 0.3). Leeroyzan then tells you, for any recipe and quantity, what you have, which alt has the rest and what is missing.

**Layer switch:** `/lz layer` lists your online Battle.net friends in WoW Forever, friends and guild mates; *Switch* next to a name (or `/lz layer <name>`) asks that player's Leeroylink for an invite, accepts it and leaves the group a few seconds later – you stay on their layer (Leeroylink 0.11; the other player is asked first unless they allow it without asking). WoW Forever has hidden the layer from addons since the hotfix of 20 November 2026, so a numbered layer cannot be chosen any more – joining a group is the game's own way of changing layers. If the other player is in another zone, the group is kept until you arrive there.

**Realm:** since the same hotfix WoW Forever gives addons no realm name. Leeroylink keeps saving each character under the realm it had before (a new character under the realm last played on that account), and moves anything Leeroylink 0.10 saved under *Name-Forever* back to the real character; Leeroyzan renames its archived sessions to match.

How it works: WoW addons cannot open network connections or write files, so the addon keeps its data in its *SavedVariables* (`WTF\Account\<account>\SavedVariables\Leeroylink.lua`, the newest 30 sessions), which WoW writes on logout and on `/reload`. Leeroyzan watches that file, **only reads it** and stores each session as a JSON file in `Leeroyzan-Data\sessions\<game version>`. A `/reload` or logging back in with the same character within 15 minutes continues the same session. If Leeroyzan is open while you play, the summary appears as soon as the game is closed; otherwise on the next start. In the game, `/lz session` shows the current session.

## Sync between PCs

Blizzard keeps your level, gear, gold, quests and talents on its servers – that part follows you anyway. What stays behind on a PC is everything your addons and Leeroyzan saved there. *Settings → Sync between PCs* brings it along:

- **Leeroyzan data:** sessions and statistics, saved guides and builds, friends' auction house prices, addon sets, statistics templates, game waypoints.
- **Leeroylink data:** characters with bags and bank, notes, tasks, loot diary, prices, the explored map. If you played on both PCs without syncing in between, both versions are **merged** – each character from the PC it was played on last, sessions, loot and prices from both, recipes joined.
- **Data of all addons:** every `SavedVariables` file in the `WTF` folder (account and character) and the addon selection per character (`AddOns.txt`); the newer version of a file wins. Graphics settings, key bindings and the WoW folder stay per PC.
- **Missing addons:** what you install on one PC is installed on the other one – from CurseForge or GitHub, addons without a source travel as a package (up to 50 MB). Removing an addon on one PC does not remove it on the others.

**Two ways:** a **cloud folder** (OneDrive, Google Drive, Dropbox or a NAS – Leeroyzan suggests the ones it finds) or a **private GitHub repository** (a token with the `repo` permission; leave the repository empty and Leeroyzan creates `<you>/leeroyzan-sync` as a private repository; public repositories are refused). The token is stored encrypted for your Windows account.

**When:** right after Leeroyzan starts, before *Play* (WoW starts once the newest state is there – or at once with *Start without waiting*), after you quit WoW and otherwise every five minutes. WoW files are only synced while WoW is closed, because WoW rewrites them when you log out; Leeroyzan data also syncs while you play. Start WoW with *Play* and leave Leeroyzan running for a moment after playing, then the other PC always gets the newest state.

**First connection:** when the store already holds another PC's state, Leeroyzan asks how this PC joins: *take over the state from the store* (for a new PC), *merge* (newer file wins) or *upload this PC*. It shows how much data each side has and recommends the matching answer; if this PC has much more data than the store, taking over the store needs a second confirmation.

**Nothing is lost:** whatever a sync overwrites (or a version that lost against a newer one) is kept for 14 days under `Leeroyzan-Data\sync\vorher` (*Previous versions*). Deleting a guide or session on one PC deletes it on the others; WoW files are never deleted by the sync.

**How it works:** the store holds one small file per PC (which files it has, with checksum and time, and its addon list) and the file contents named by their checksum, gzip-compressed. Each PC only writes its own file, so two PCs never overwrite each other even while the cloud service is still busy; a file that has not fully arrived yet is noticed by its checksum and simply comes with the next sync. Per file Leeroyzan compares three states – here, in the store, and at the last sync on this PC – so it knows which side changed. Contents no PC needs any more are removed after three days; a GitHub repository starts its history over every 14 days so it stays small. Copying the portable Leeroyzan folder to another PC is fine: the sync recognises the other PC and asks how it joins.

## Map

The **Map** page shows your sessions on the zone maps: the routes you took (flight paths dashed), places where something happened (deaths, level-ups, bosses and rare enemies, rare loot, gathering, discoveries, quests, screenshots) and – with QuestieDB installed – a quest layer with the open objectives and turn-ins of your active quests and the quests you can pick up nearby. A session can be replayed on the map, the search finds zones, NPCs, objects and quests, and each continent has an overview of its zones. Right click copies a `/way` command. In the zone list, typing a letter goes through the zones starting with it; holding Shift while typing jumps to the zone with that beginning (Shift + `STU` → Sturmwind).

The **Guard** menu works like the guards in the cities, for every map: pick class or profession trainers, vendors or services (inn, bank, mailbox, flight master, transmogrifier …) and the map marks them, lists them with coordinates and names the other zones that have one. It reads the kind and title of every NPC from QuestieDB and only shows NPCs friendly to the selected character.

**Waypoints for the game:** right click on the map (or *Waypoint for the game* on anything you select) sets a waypoint; *Plan → Quest route for this zone* orders the open objectives and turn-ins of the selected character into a short route (every turn-in after its objective) and sends it to the game as a list. After `/reload`, Leeroylink 0.13 shows each waypoint as a pin on the world map and an **arrow** on the screen that points to the next one, with the distance – no TomTom needed – and ticks off the ones you reach. In the game, `/lz way x y [name]` adds one, `/lz way next` skips, `/lz way off` clears.

**Mascot and level races:** Leeroylink 0.14 puts a figure from the game on the screen (Magni, Thrall, Hogger, a murloc … or your character) with your leveling numbers – level and %, pending quest XP, rested XP, XP per hour, time to the next level, session time – and speech bubbles when something happens. `/lz race` creates a level race (target level, optional deadline) that friends join with a code and guild mates find by themselves; everyone counts from joining, and the leaderboard also appears on Leeroyzan's *Sessions → Races*. Since 0.15 the mascot also helps on the way: the next quest step, the nearest trainer or inn, wanted items, valuable loot, repairs and full bags, professions, reminders, rested alts, records and a review of the day – every topic can be switched off.

**Guards in the game:** Leeroyzan writes the trainers, vendors and services from QuestieDB into the load-on-demand addon `Leeroylink_Guide`; the *Guards* button on the world map and `/lz guard [search]` (e.g. `/lz guard tailor`) list the nearest ones and set a waypoint with one click.

**Layers:** the *Heat map* colours the zones of a continent by time, experience or gold and shows inside a zone where you spent your time. The *Fog of exploration* darkens the parts of a zone the selected character has not discovered yet (Leeroylink 0.13 reads the explored pieces when you log out) and marks zones never entered on the overview.

**Plan → Farming planner** ranks zones for herbalism and mining: nodes from QuestieDB × AH prices (Auctionator, prices from friends, Leeroylink's own) × your own pace from your sessions, or an estimate where you have not gathered yet. **Instances** opens the map of a dungeon or raid with its bosses and your kill history (runs, kills, fastest run) – the game does not tell addons your position inside instances, so the map shows the bosses, not you.

Where the data comes from: Leeroylink 0.9 records the position every few seconds (only while it changes) as compact text in the session, plus the quest log, the finished quest IDs and an index of the game's maps. Coordinates are the game's own (percent of the zone map), the same as Questie and Wowhead use; QuestieDB's own tables (`support/<flavor>/Zones`) translate between the game's map IDs and the area IDs of Questie and Wowhead – WoW Forever has its own. Map images are downloaded from Wowhead once per zone into `Leeroyzan-Data\wowhead\img`; zones without an image are drawn as a grid.

## Professions wiki

The **Professions** page (under *In the game*) lists every recipe of a profession, read from Wowhead's profession page for the chosen edition (default *WoW Forever*, in German or English like Leeroyzan). It is kept in `Leeroyzan-Data\professions` – readable offline.

**Getting the page:** since December 2026 Wowhead only lets browsers through (a protection check answers programs with an empty page), and Leeroyzan does not work around that. When it cannot fetch a profession, the page shows *Open in browser ↗*: press **Ctrl+S** there and save the page (*Webpage, HTML only* is enough) to your Downloads folder – Leeroyzan notices it within seconds and reads it, for any profession and edition. *Read page …* picks saved pages by hand. Once per profession is enough; the list then stays.

- **Categories:** a tree on the left sorts the recipes by what they make, adapted to each profession – e.g. *Weapons → Two-hand → Sword/Mace/Axe*, *Armor → Chest → Plate*, *Consumables → Potions/Elixirs/Flasks*, *Trade goods → Parts/Explosives*, *Enchantments → Boots/Bracers/Weapon …* – each with the number of recipes.
- **Character:** pick one of your characters (from Leeroylink, with their skill). The *Status* column shows ✓ for what they already know, *learnable* for what they can learn now and *from 250* for what comes later; *Show* filters: everything, what I can craft, learnable now, still to come, not learned yet. Changing the skill shows "what if".

- **List:** recipes sorted by the skill they are learnable at, with the source (trainer, vendor, drop, quest, fished, pickpocketed) and **✓** for recipes one of your characters already knows (from Leeroylink). Search across recipe names, created items, materials, recipe items and vendors; filter by source.
- **Your skill:** enter it (or pick a character) and the list shows each recipe in the colour it has for you (orange, yellow, green, grey).
- **Recipe:** created item, *learnable from* with the four colour levels, materials with counts and icons, the source with training cost and the recipe item (*Pattern:*, *Plans:* …) with the vendor or quest from the overview. After a moment Leeroyzan fetches the recipe's own Wowhead pages and adds the exact trainers, vendors (with price), drops (with chance), quests and containers – kept for two weeks.
- **Material cost:** every material is priced with your auction house prices (Auctionator, all accounts, plus prices your friends shared) or the vendor price Wowhead lists for trade goods (thread, dye, vials …) – whichever is cheaper. The list has a *Cost* column (click it to sort from the cheapest recipe; *+?* = a material without price), the recipe shows each material's price and source, how many you already have, the total, what the result is worth at the AH or a vendor and the **profit after the 5 % AH cut**. Below a material it says where it comes from: *craft it yourself* (links to that recipe), or *gather, farm or buy at the AH*. With several realms you pick the realm.
- **Everything links to Wowhead:** recipe, item, every material, recipe item, trainer, vendor, mob and quest open their Wowhead page; double-click a recipe or use *Open on Wowhead ↗*. *Copy text* and *Discord ↗* share a recipe with its materials.

Wowhead asks for a human check when a computer requests too much in a short time. Leeroyzan therefore loads details only for the recipe you are looking at and, if Wowhead says no, pauses for ten minutes and shows what it already has.

## Hotfixes

The **Hotfixes** page brings Blizzard's hotfix list into Leeroyzan. Blizzard keeps one running hotfix article per game (for *WoW: Forever*: [news 24315281](https://worldofwarcraft.blizzard.com/de-de/news/24315281)) and adds each day's fixes at the top; Leeroyzan reads it in your language (German or English page), splits it into **days** (newest first), **areas** (classes, dungeons, quests …), **classes and specs** and the **developer comments**, and keeps the last state in `Leeroyzan-Data\hotfixes`, so it is readable offline.

- **German or English:** the page follows the language of Leeroyzan; the box next to the article switches just the article. Blizzard's German translation is often days behind – Leeroyzan compares both quietly and says so (*The English version is further along: …*).
- **Search** across all days or one day: every word has to appear in the entry or in what it belongs to – *Druid* shows everything under Druid, *Druid Restoration* only that spec, *Deadmines* the dungeon's fixes. Hits are highlighted, the day list shows how many entries match per day.
- **What's new:** while Leeroyzan runs it looks every two hours (and a little after the start). New days are announced at the top of the window (*View* opens them), the page marks them **✦ NEW**, days with added entries **✦ EXTENDED**, and the sidebar shows *Hotfixes ✦* until you have looked. Turn it off under *Settings → World of Warcraft*. The very first load only sets the starting point – nothing is "new" then.
- **Copy text** and **Discord ↗** take exactly what the page shows (one day, all days or the search result) – Discord gets it complete in up to three posts, always with the link to the article. *Open at Blizzard ↗* opens the article in the browser.
- **More articles:** *+ Article …* takes the link of any Blizzard article (e.g. patch notes; `worldofwarcraft.blizzard.com/…/news/…` or `news.blizzard.com/…/article/…`); articles without dated sections are shown as one text with their headings. *Remove* takes one off the list. For everybody, without a new release: add it to [`hotfixes/articles.json`](hotfixes/articles.json) in this repository.

Leeroyzan does not depend on the page's layout classes: it looks for the block with the most article text and reads headings, bold paragraphs and lists from it. `python tools/hotfix_check.py` shows what it reads from the live page; the test job on GitHub runs it as an early warning in case Blizzard rebuilds the page.

## Testing

The **Tests** page is for people who test Leeroyzan before or after a release. It lists test points for every part of Leeroyzan and Leeroylink – the function, what to do, what should happen and what it needs. Testers note per point whether the function does what it should, with a short description; their name and the date are added automatically. *Save as table* exports the plan with all results as CSV.

**Sync through a Google Form – testers need no account.** Leeroyzan sends every new or changed result as an answer to a Google Form and reads all answers back from the form's responses sheet; per tester (by name) and test point the newest answer counts. Set it up once (only the person who hands out the tests needs a Google account):

1. Create a Google Form with these questions – short answer, *Beschreibung* as paragraph: **Tester, Testpunkt, Funktion, Ergebnis, Beschreibung, Daten** (only *Testpunkt* and *Daten* are required by Leeroyzan; the others make the sheet readable). In the settings: do not require sign-in, do not collect email addresses.
2. *Responses → Link to Sheets*. In the sheet: *File → Share → Publish to web* → the responses sheet as CSV (or share the sheet as *anyone with the link can view*).
3. In Leeroyzan, *Tests → Set up form …*: paste the link for filling in the form (*Send → link*) and the link of the sheet, *Check and apply*. For all testers, put both links into [`testing/config.json`](testing/config.json) (`"form"`, `"sheet"`) – Leeroyzan reads it from this repository, no new release needed.

Leeroyzan finds the questions of the form by itself (from the form page). A sheet published to the web is updated by Google every few minutes, so other testers' results can take a moment. Anybody who knows the form link could add answers – fine for a circle of friends.

**Without a form** Leeroyzan syncs through an issue *Leeroyzan-Test <round>* in this repository instead: every tester keeps one comment there (readable table plus JSON) and signs in once with GitHub – with a GitHub App with *device flow* (client ID in `testing/config.json` as `"client_id"`) or a classic personal access token with `public_repo`.

`testing/config.json` can also set the round (`"round": "2.9"`, by default the major and minor version), so testers on different patch versions test together.

## Discord

Everything Discord lives in *Settings → Discord*. Leeroyzan needs no bot and no token.

- **Session reports:** paste the webhook address of a channel (*Edit channel → Integrations → Webhooks*). Under *Post automatically* each **post job** says what is posted (a statistics template) and when: after every session, daily (the finished play day, from 04:00) or weekly (Monday to Sunday). Leeroyzan posts while it runs and catches up missed dates at the next start; nothing is posted twice. *Discord ↗* on the **Leeroylink** page sends what you see – a session or the whole selection.
- **Share anything:** the button *Discord ↗* shares a talent build (**Builds**, with points per tree, talents and a link to the Wowhead talent calculator), a saved guide, a Wowhead search result with its tooltip, a quest from QuestieDB (**Quests**), a character (**Characters**, gold only if you tick it) and addon lists (**Share**, or right click in the addon list → *Share on Discord …*). An addon list arrives with links to CurseForge/GitHub *and* the download-list code – friends copy it into *Share → Take over addons*. Before sending you see a preview and can add a comment. Shared posts can go to a channel of their own and carry your name; mentions such as `@everyone` in a comment are never triggered.
- **Profile status (Rich Presence):** *Show in my Discord profile that I am playing* – while WoW runs, Discord shows "Playing Leeroyzan – WoW Forever" with the time played and, optionally, the character played last with level and class. Leeroyzan talks to the Discord app on your PC directly.

## CurseForge integration

Addons can be found and installed from CurseForge right inside the manager (**Discover** page): a search that only covers World of Warcraft addons, sorted by popularity, downloads, last update or name, with a filter for your game version (Classic, TBC, WotLK, Cata, MoP or Retail), paging, and multi-select install. Pasting a project link or ID still works. Installed addons are included in the normal update check. It uses the official CurseForge API and is designed to respect addon authors:

- **No redistribution.** CurseForge files are never rehosted, mirrored or bundled. Every download is fetched directly from CurseForge by the user's own client.
- **Shared packages contain references only.** For CurseForge projects, a `.lzpack` package stores the project and file ID, never the files themselves. The recipient's client downloads the file from CurseForge or opens the project page.
- **`allowModDistribution` is respected.** If an author disables third-party distribution, the tool only links to the CurseForge project page.
- **Attribution.** The project name, author and a link back to the CurseForge project page (where the author's donation options live) are shown in the details and after each install.
- **Own API key per user.** Get a free key at <https://console.curseforge.com/> and paste it into the settings. It is stored only in the user's local config (`Leeroyzan-Data\config.json`), never embedded in the source code or the built executable, and only ever sent to `api.curseforge.com`.
- **Verified downloads.** Files are only fetched from CurseForge's CDN over HTTPS and checked against the SHA-1 hash published by the API.
- **Blocked downloads stay blocked.** If an author disables third-party downloads, the manager does not work around it: it opens the normal CurseForge download page in your browser, you click download, and the manager installs the file from your download folder once it appears.
- Addons with an available update are highlighted in **yellow with a ⬇ marker** in every view.
- **Direct download link for updates.** When a CurseForge update is available, the manager offers a shortcut to that file's download page on CurseForge: right-click an addon, double-click its *Update* column, the button in the detail panel, or *Get in browser* on the Updates page. Once the ZIP lands in your download folder, the manager installs it automatically – also when you download an available update from the CurseForge website yourself. The file is matched by name and verified against the SHA-1 hash published by CurseForge before it is installed.
- **Manually installed addons** can be linked to their CurseForge project (automatically via the `X-Curse-Project-ID` in the `.toc`, or by pasting the project link). Afterwards they are included in update checks like any other addon.
- **Minimal traffic.** Update checks run on app start or on manual request only (one request per installed CurseForge addon).

## Download lists

A download list is the lightweight way to share many addons: it contains **only references** (CurseForge project/file IDs and GitHub `owner/repo` names) – no addon files, no paths, no personal data.

- **Share:** on the **Share** page choose *selected* or *all* addons (or click *Share …* under the addon list). You get a text code that can be split into messages of a chosen size – *Discord/chat* (1800 characters), *Short message* (500) or *SMS* (150) – or saved as a small `.lzlist` file. A *readable list* with links can be copied as well. Optionally the exact CurseForge file versions and your addon sets are included.
- **Import:** paste the code into *Take over addons* on the **Share** page – it accepts (all parts, in any order; surrounding chat text and code-block backticks are ignored) or a `.lzlist` file, also via drag & drop. The manager shows what will be installed, skips addons you already have, and downloads the rest with *your own* CurseForge key. Downloads blocked by the author use the same browser-download flow as everywhere else.
- **Safe by design:** the code is `LZ1:<part>/<total>:<data>` (compressed JSON, Base32 so it survives chat apps). Imported lists are strictly validated; only known CurseForge IDs and valid GitHub repo names are accepted, and the size is capped.
- Addons without a download source (installed manually and not linked to CurseForge) cannot be listed – the Share page tells you which ones; use *Link with CurseForge* or a `.lzpack` package for those.

## Tests

```bat
pip install -r requirements-dev.txt
python -m unittest discover -s tests
ruff check .
```

- `tests/test_sessions.py` drives Leeroylink through a small imitation of the WoW API (a scripted play session with a `/reload` in the middle, the quest companion with real quest data) and checks the import, the summaries, QuestieDB, rewards, the auction house and the self-update.
- `tests/test_layerhop.py` runs two Leeroylink clients side by side and passes their messages, invites and group changes between them: a layer switch with and without asking, another zone, refusals, Battle.net friends – plus the realm handling without a realm name.
- `tests/test_gameupdate.py` checks the WoW update check: reading `.build.info` and `.flavor.info`, Blizzard's version table, the fallback server, opening the Battle.net app and the *Play* flow (waiting for the update, starting WoW, *Start anyway*, *Don't wait*).
- `tests/test_files.py` covers installing, undo, interrupted updates, parked sources, settings, encryption and signatures.
- `tests/test_discordshare.py` checks the Discord posts (builds, guides, Wowhead, quests, characters, addon lists) against Discord's limits and clicks every *Discord ↗* button in the window; `tests/test_presence.py` talks to a stand-in for the Discord app.
- `tests/test_statistics.py` checks the statistics building blocks, templates, play days and calendar weeks and the schedule of the Discord post jobs; `tests/test_ahshare.py` the AH price files, merging by timestamp, the auction house rows and the tooltip in Leeroylink.
- `tests/test_gui.py` opens the window in every layout and language and shows every page (on Linux: `xvfb-run -a python -m unittest tests.test_gui`).
- `tests/test_testing.py` checks the test plan: catalog, results, the CSV table, two testers syncing through a stand-in Google Form and through a stand-in GitHub, the GitHub sign-in with a code, and the page itself (including setting up the form).
- `tests/test_travel.py` runs Leeroylink 0.13 in a stand-in game: waypoints from Leeroyzan's Data.lua with the arrow and world map pins, the guards menu with Leeroyzan's Guide.lua, exploration, the self-check and AH prices with their realm – and reads the saved variables back.
- `tests/test_professions.py` reads a stand-in of Wowhead's profession page (both list notations, German and English names, recipe items by name and by created item, recipes without colours or items), filters, colours, known recipes, the details on click and Wowhead's human check – and drives the page in the window.
- `tests/test_hotfixes.py` reads stand-ins of Blizzard's hotfix page (web components, days in boxes of their own, text only in a script, patch notes without days), checks what is new or extended, the search, copying and the Discord posts – and drives the page in the window (loading, search, a notice for new hotfixes, another article, the language switch).
- `tests/test_mapplus.py` checks the quest route, heat map and fog, the farming planner, instance bosses and kill history, the PNG route picture for Discord, the guards data and own prices when sharing.
- `tests/test_worldmap.py` checks the map: routes and places from the scenario, zone tables, map images, the quest layer (with a small stand-in for QuestieDB), the search and the page itself (zoom, replay, overview, search).
- `tests/test_i18n.py`, `tests/test_static.py` and `tests/test_lua_globals.py` check translations, typical mistakes in the source and stray Lua globals (needs `luac`).
- `tests/test_windows.py` covers what only exists on Windows: encrypted keys (DPAPI), the process list, waiting for a process, replacing the `.exe` and the signature check.

The same runs on GitHub for every push and pull request and before every release build – on Linux and on Windows, where the `.exe` is also built once and started in self-test mode.

## Requirements

- Windows 10/11 – nothing else. Python is only needed if you want to run the source code directly.

## Running from source

```bat
python leeroyzan.py
```

From source, data goes to `%APPDATA%\Leeroyzan` – unless a `Leeroyzan-Data` folder exists next to `leeroyzan.py` (it is git-ignored).

The code lives in the package `leeroy/`: the logic in `leeroy/*.py` (WoW folders, installing, GitHub, CurseForge, Leeroylink, QuestieDB, Auctionator) and the window in `leeroy/ui/*.py` (one module per page, put together in `leeroy/ui/app.py`). `leeroyzan.py` only starts it; `leeroy/api.py` offers all functions in one place for tests and scripts.

## Building the executable

Every GitHub release builds `Leeroyzan.exe` and `Leeroyzan-Portable.zip` automatically (see below), so you normally never build by hand.

To build the portable version from the source, double-click **`setup.bat`**. It asks for the language of its messages, then:

1. builds `dist\Leeroyzan.exe` in an isolated environment with the pinned versions from `requirements-build.txt` and the build plan `leeroyzan.spec` (PyInstaller, `tkinterdnd2` for drag & drop),
2. updates the ready-to-use folder `dist\Leeroyzan-Portable\` (the `.exe` plus `Leeroyzan-Data`; data you already have in there is kept),
3. creates `dist\Leeroyzan-Portable.zip` for sharing – always from a clean folder, so your own settings and API key never end up in it.

Nothing is installed. **Python does not have to be installed either:** if none is found, the script downloads the standalone tool [uv](https://github.com/astral-sh/uv) into `.build_tools`, which fetches a portable Python into its cache – nothing is installed system-wide. With Python 3.10+ present, that one is used.

## Releases and auto-update

The manager checks this repository's latest GitHub release on start. With *Leeroyzan updates: Install automatically* (default) it updates itself without any download by hand: it downloads `Leeroyzan.exe`, verifies it against `Leeroyzan.exe.sha256`, replaces itself and restarts. If a release was just published and the `.exe` is still being built, the manager waits in the background (checking every minute for up to 30 minutes) and installs it as soon as it is ready. Releases without a `Leeroyzan.exe` (e.g. a failed build) are skipped, and if a downloaded update could not be put in place, the manager says so on the next start (details in `update.log`). When run as a Python script, it replaces `leeroyzan.py`, `leeroy/` and `Leeroylink/` with the release's source instead (keeping `.bak` copies); inside a git checkout it leaves the files alone – use `git pull` there. Once releases are code-signed, the updater only accepts a new `.exe` signed by the same publisher.

Publishing a new version:

1. Set `APP_VERSION` in `leeroy/constants.py` (e.g. `2.1.0`), add a `## 2.1.0` section to `CHANGELOG.md` and commit.
2. Actions → *Build release exe* → *Run workflow*, enter `2.1.0`.
3. The workflow runs all tests, creates the release as a draft (text from `CHANGELOG.md`), builds the `.exe` on a Windows runner (with the `Leeroylink` addon inside), runs the finished `.exe` once in self-test mode, attaches it plus its SHA-256 checksum, `Leeroyzan-Portable.zip` and `Leeroylink.zip`, and only then publishes the release – nobody ever sees a release without its `.exe`.

Publishing a release by hand still works: the build then starts after publishing, and an empty release text is filled in from `CHANGELOG.md`.

**Code signing (optional):** the workflow signs the `.exe` through the [SignPath Foundation](https://signpath.org/) (free for open source) as soon as the repository secret `SIGNPATH_API_TOKEN` and the variable `SIGNPATH_ORGANIZATION_ID` are set (project slug `leeroyzan`, signing policy `release-signing`). Signed releases no longer trigger the SmartScreen warning.

## Where data is stored

Configuration, backups, kept previous addon versions (for *undo*), imported play sessions, the sync state and previous versions from syncing (`sync`), caches (Wowhead, professions, Blizzard's hotfixes) and the log file are stored in the `Leeroyzan-Data` folder next to `Leeroyzan.exe` (*Settings → Help → Open data folder*). On Windows, the CurseForge API key, the GitHub tokens and the Discord webhooks are stored encrypted for your Windows account; on another PC Leeroyzan asks for them again. While installing or updating, Leeroyzan briefly uses a work folder `Interface\.leeroyzan-…` next to `AddOns` – that makes swapping folders instant and safe, and it disappears right after. The manager only reads and writes files inside the WoW `Interface\AddOns`, `Interface\AddOns_Disabled` and `WTF` folders – it never modifies the game client.

## License

MIT – see [LICENSE](LICENSE).
