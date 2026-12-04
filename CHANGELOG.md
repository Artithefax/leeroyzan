# Changelog

The section of a version becomes the text of its GitHub release automatically
(`tools/release_notes.py`, used by the *Build release exe* workflow).

## 2.14.0

### Leeroylink 0.15: the mascot helps on the way
New module *Mascot hints* – every topic can be switched off on its own (right-click the mascot → *Hints*); the important ones go to the chat when the mascot cannot be seen. Several things at once are said one after the other.
- **Next quest step:** after turning in, where the chain goes on (*Next: "Part Two" from Magistrate Solomon – Redridge 29, 44*), or that it goes on right here, or that the chain is done.
- **Waypoints and questions:** *Arrived* and *on to …*; *Where is …?* in the mascot's menu asks the guards for the nearest trainer, vendor or inn and sets the arrow. New lines: the active waypoint with its distance, and **gold per hour**.
- **New level:** new abilities at the class trainer (with the nearest one), talent points from 10, riding at 40, and the zones with the most open quests for your level.
- **Rested XP:** full rested XP, and when you log out outside an inn: where the nearest inn is.
- **Wanted items:** `/lz wanted [item]` (shift-click) – the mascot tells you when it drops, when a vendor sells it, when it shows up in the auction house, and whether an alt already has it.
- **Valuable loot:** what an item is worth in the auction house or at a vendor (from 1 gold, adjustable), epics with a cheer.
- **Repairs and bags:** gear at 25 % and 10 % with the nearest repair vendor, bags full or almost full, gray items and repair costs at a vendor (unless the automation already does it).
- **Professions:** what you can craft with your bags that still gives skill points (`/lz craft` lists everything), recipes for your professions at a vendor (known ones left out), and when it is time for the next rank at the trainer.
- **Checklists, notes, reminders:** open tasks at login; zone and NPC notes; `/lz remind <text>` for the next login, `level 25 <text>` or `here <text>` for this zone.
- **Alts:** which alts have filled their rested XP while you were away.
- **Level race:** who of your race is playing right now and how far ahead or behind, plus a weekly review.
- **Layer switch:** the mascot comments on asking, waiting, joining and the done switch.
- **Deaths and enemies:** a word after a death (a Leeroy moment after a reckless pull), rare and elite kills, a warning when you target an elite far above you, a rare or a world boss.
- **Records:** best XP per hour, longest session, quest and kill milestones per character.
- **Review of the day** when you log out (or from the menu, `/lz review`): time, XP, levels, gold, quests, enemies, deaths.
- **Screenshot** of the cheering mascot on a level-up.
- **Updates and errors:** waiting addon updates and new changelogs, an addon that threw an error, low FPS.

## 2.13.2

### Leeroylink 0.14.2: a calm mascot, numbers in a speech bubble
- **No more wobbling:** the figure's frame now has a fixed size – numbers getting longer or shorter no longer push it sideways – and it is not re-anchored every few seconds. It turns only in real, eased steps (no tiny back-and-forth), has a dead zone in the middle when it follows the mouse, and the bubble fades instead of scaling. A model that takes a moment to load is no longer loaded again and again.
- **Swaying is now its own switch** and off by default; gestures (wave, cheer, bow) are calmer and rarer, and each plays to its end.
- **Where the numbers show** – right-click → *Numbers*:
  - beside the figure: *always*, *on mouse-over* or *not at all*
  - *as a speech bubble on mouse-over* and/or *as a speech bubble on click* (a second click closes it; with mouse-over on, a click keeps it for a while). The bubble also lists the finished quests.
- The old *figure only* look becomes *not beside the figure*; your settings carry over.

## 2.13.1

### Leeroylink 0.14.1: the mascot comes alive
- **No frame any more:** the figure stands freely on the screen, the numbers float beside it in shadowed text (a dark veil behind them can be switched on). Lines no longer run into each other; the width follows the text.
- **It moves:** it sways a little, turns to the mouse, waves when you log in, cheers and glows on a level up, bows or exclaims when a quest is done, and now and then does something by itself. The speech bubble pops in and fades out.
- **More figures (30):** in groups – leaders (Magni, Anduin, Bolvar, Jaina, Tyrande, Mekkatorque, Thrall, Cairne, Vol'jin, Sylvanas, Rexxar), villains (Hogger, VanCleef, Baron Rivendare, Nefarius, Kazzak, Ragnaros, Onyxia, Hakkar, Kel'Thuzad), classics (Mankrik, Gazlowe, a gnome tinkerer, a murloc, Mr. Bigglesworth), critters (chicken, sheep, rabbit, squirrel, toad) – plus your own character, a different one each login, or any NPC ID.
- **Choose what it shows:** every number on its own (level, XP to go, quest XP, rested, XP/h, time to level, enemies to level, session, race).
- **Look:** normal, compact, large, or the figure only (numbers in the tooltip); figure left or right; portrait or whole figure.
- **Size:** 60–200 % in the menu, or Ctrl + mouse wheel over the figure.
- **Showing and hiding:** numbers only on mouse-over, hide in combat (on by default), in dungeons and raids, in groups, at max level; opacity 40–100 %. It fades out and in instead of popping.
- Everything in the right-click menu; submenus open cleanly next to it. *Chatty* gives a tip now and then.

## 2.13.0

### Leeroylink 0.14: a mascot with your leveling numbers
- A **figure from the game** stands on the screen (bottom right, can be moved): Magni Bronzebeard or Thrall to match your faction, or Cairne, Hogger, a murloc, Gazlowe, a gnome tinkerer, Mankrik – or your own character. It is the game's own 3D model; a figure the client does not know falls back to your character, and `/lz mascot figure <NPC ID>` takes any NPC.
- Next to it: **level and %**, XP to go, **pending quest XP** (finished quests not turned in yet, with %), **rested XP**, **XP per hour**, **time to the next level** (also with the quests turned in), **session time** and your **place in a level race**. Each line can be switched off.
- **Speech bubbles** when something happens: welcome back, a quest is finished, your finished quests are enough for the next level, almost there, level up, rested XP used up, every hour played, someone overtook you. A click asks for the most useful number right now (e.g. *about 40 enemies to the next level*).
- Right-click: figure, bubbles, lock, show at max level, level races. Options: hide Blizzard's experience bar, keep the mascot at max level. `/lz mascot [on|off|figure|figures|size|lock|unlock|reset]`.

### Leeroylink 0.14: level races
- **Create a race** – name, target level, deadline if you like – and send the **code** to friends; **guild mates find it** by themselves (*Ask guild*). Everyone counts from the moment they joined.
- **Leaderboard** with level, progress, XP since joining, XP per hour, time played and who is playing right now; finishers first. The mascot tells you when you pass someone, when someone passes you, who finishes and who wins when the deadline is reached.
- Runs over hidden addon messages – guild channel and whispers to members who are online, who pass on what they know of the others. No website, no account. `/lz race [new|join|guild|leave]` or the window.
- **In Leeroyzan:** *Sessions → Races* shows every race with its leaderboard and statistics after you log out; syncing between PCs keeps the newest report of every runner.

### Leeroylink 0.14: a tidier Guards menu, and *Show all* works
- **Submenus open next to the menu** instead of covering its arrows – each level sits cleanly to the right of the one before (or to the left at the screen edge).
- Thin **dividers** set *Show all on the world map* apart from the NPCs and *Hide the dots* apart from the groups.
- **Show all on the world map** did nothing when the trainers were not on the map you were looking at (cities like Ironforge or Stormwind on a continent map, or another zone). The dots now also show on the zone and continent maps above a city; if none would be visible, the map turns to the nearest one and opens if it was closed. The chat says how many were marked; the dots are a little larger.

## 2.12.3

### No more doubled characters in sessions and statistics
- A session recorded on a second PC before its first sync could carry the placeholder realm (*Name-Forever* – WoW Forever hides the realm from addons). After syncing, the character showed up twice, e.g. in the forecast. Leeroyzan now assigns such sessions to the character's real realm by itself whenever that realm is unambiguous – from Leeroylink's characters and sessions and from the archived sessions – and renames the file on every PC.
- Sessions that arrive from another PC are sorted in right after the sync.

## 2.12.2

### Leeroylink 0.13.2: the Guards button has its own place
- The **Guards** button no longer sits in the map's title bar (where it could slip behind the map). It now hangs as a side tab on the **left edge of the world map**, like the Quest chain tab on the quest window – a bit larger and always above the map frame.
- With the big (maximised) map or a map at the screen edge it moves **inside the map, bottom left**. It follows when the map changes size.

## 2.12.1

### Professions wiki: categories, your character, and pages from the browser
- **Wowhead only lets browsers through now** (a protection check answers programs with an empty page – that was the message *no recipe list on the Wowhead page*). Leeroyzan does not work around it: a box explains the way – *Open in browser ↗*, **Ctrl+S**, save to the Downloads folder – and Leeroyzan reads the saved page by itself within seconds (*Read page …* picks one by hand). Once per profession is enough, the list stays offline.
- **Category tree** on the left, built for each profession from what its recipes make: *Weapons → Two-hand → Sword/Mace/Axe*, *Armor → Chest → Plate*, *Consumables → Potions/Elixirs*, *Trade goods → Parts*, *Enchantments → Boots/Bracers …*, each with its count.
- **Character:** pick one of your characters – their skill fills in, the *Status* column shows ✓ known, *learnable* now or *from 250*; *Show* filters everything / I can craft / learnable now / still to come / not learned yet.
- **Where materials come from:** *craft it yourself* with a link to that recipe, or *gather, farm or buy at the AH*.
- Other Wowhead lookups (search, guides, builds) get a clear message instead of an empty result while Wowhead blocks programs.

### Leeroylink 0.13.1: Guards and Quest chain buttons in the game's style
- **Guards** on the world map is now a round button with a city guard's helmet in the title bar, next to the map's own buttons, instead of a red text button. The tooltip says what it does.
- **Quest chain** at the quest log and the quest giver is now a small side tab with a question mark and arrows to the left and right.
- Both carry the little Leeroyzan shield, light up under the mouse and sink in when clicked. Leeroyzan updates Leeroylink by itself the next time WoW is closed.

### Sync between PCs: a PC full of data is no longer overwritten by a nearly empty one
- When a PC joins the sync, the question now shows **how much data each side has** (files, size, last change) and recommends the right answer: *Upload this PC* if this PC has much more, *Take over the store* for a new or empty PC, *Merge* if both have about the same.
- Choosing *Take over the store* although this PC has much more data asks once more before anything is replaced.
- If this already happened to you: your previous files are kept under *Settings → Sync between PCs → Previous versions* (`Leeroyzan-Data\sync\vorher\<time>`). Close WoW, copy the `Account` folder from `wtf\<game version>` there back into the game's `WTF` folder, then press *Sync now*.

## 2.12.0

### New: Sync between PCs – your addon data and Leeroyzan data on every PC
Playing on a desktop and a laptop? Blizzard keeps level, gear, gold and quests anyway – **Settings → Sync between PCs** now brings along everything your addons and Leeroyzan saved on a PC.
- **What travels along** (each can be switched off): Leeroyzan data (sessions and statistics, guides, builds, friends' AH prices, sets, statistics templates, game waypoints), **Leeroylink data** (characters with bags and bank, notes, tasks, loot diary, map), the **data of all addons** (every *SavedVariables* file in the WTF folder and the addon selection per character) and **missing addons** – installed on the other PC from CurseForge or GitHub, addons without a source as a package.
- **Two ways:** a **cloud folder** (OneDrive, Google Drive, Dropbox, NAS – Leeroyzan suggests the ones it finds) or a **private GitHub repository** (Leeroyzan creates `<you>/leeroyzan-sync` as a private repository; the token stays encrypted on your PC).
- **Automatic:** after Leeroyzan starts, **before *Play*** (WoW starts once the newest state is there, or at once with *Start without waiting*), **after you quit WoW** and every five minutes; *Sync now* any time. WoW files only while WoW is closed; graphics settings and key bindings stay per PC.
- **Played on both PCs without syncing?** Leeroylink data is merged (each character from the PC it was played on last, sessions, loot and prices of both, recipes joined); for other addons the newer file wins and you are told which files that were.
- **Nothing is lost:** anything a sync overwrites is kept for 14 days (*Previous versions*). A new PC is asked once how it joins – take over the store (recommended), merge, or upload this PC. Copying the portable Leeroyzan folder to another PC is recognised.
- Six new test points on the **Tests** page (area *Sync between PCs*).

## 2.11.0

### New: Professions – a professions wiki from Wowhead
A new page **Professions** (under *In the game*) shows every recipe of a profession – Alchemy, Blacksmithing, Enchanting, Engineering, Leatherworking, Tailoring, Cooking, First Aid, Mining, Herbalism, Fishing (Jewelcrafting and Inscription in the editions that have them).
- **Every recipe** with the skill it is learnable at, its orange/yellow/green/grey levels, the created item and all **materials** with counts and icons.
- **Where from:** trainer (with training cost), vendor, drop, quest, fished, pickpocketed – with the recipe item (*Pattern:*, *Plans:*, *Recipe:* …) and, after a moment, the exact trainers, vendors with price, drops with chance and quests from the recipe's own Wowhead pages.
- **Everything links to Wowhead:** recipe, item, materials, recipe item, trainers, vendors, mobs and quests open their Wowhead page.
- **Material cost from your auction house prices:** each material at your Auctionator price (all accounts, plus prices friends shared) or the vendor price for trade goods – whichever is cheaper; a sortable *Cost* column, per-material prices with source and how many you have, the total, the AH and vendor value of the result and the profit after the 5 % AH cut. Realm selectable when you have several.
- **Search** recipes, materials and vendors; **filter** by source; enter **your skill** to see each recipe in its colour for you and hide what you cannot craft yet; **✓** marks recipes your characters already know (Leeroylink).
- Edition selectable (default *WoW Forever*); one request per profession, kept for a week and readable offline. If Wowhead asks for a human check, Leeroyzan pauses ten minutes instead of asking again and again.
- *Copy text* and *Discord ↗* share a recipe with its materials and link.
- The Wowhead page now also shows *Taught by* (trainers and recipe items) for spells and *Teaches* for recipe items.
- Four new test points on the **Tests** page (area *Professions wiki*).

## 2.10.0

### New: Hotfixes – Blizzard's hotfixes and patch notes in Leeroyzan
A new page **Hotfixes** (under *In the game*) shows Blizzard's running hotfix list for **WoW: Forever** – in German or English, like the rest of Leeroyzan.
- **By day**, newest first, with the areas (classes, dungeons, quests, auction house …), classes and specs and the **developer comments** set apart. *All days* shows everything; the list on the left says how many entries each day has.
- **German or English:** the box next to the article switches its language without changing Leeroyzan's. Blizzard's German translation is often days behind the English one – the page says so when it is (*The English version is further along: …*).
- **Search:** *Druid*, *Druid Restoration*, *Deadmines* or *auction house* – only the matching entries stay, together with their area and class; hits are highlighted and the day list counts the matches per day.
- **What's new:** Leeroyzan looks every two hours while it runs. New hotfixes are announced at the top of the window; new days carry **✦ NEW**, days Blizzard added to **✦ EXTENDED**, and the sidebar shows *Hotfixes ✦* until you have looked. Off under *Settings → World of Warcraft → Report new hotfixes from Blizzard*.
- **Offline:** the last state stays readable without internet (`Leeroyzan-Data\hotfixes`).
- **Copy text** and **Discord ↗** share exactly what the page shows, with the link to the article; long days go out complete in up to three posts. *Open at Blizzard ↗* opens the article.
- **More articles:** *+ Article …* with the link of any Blizzard article (e.g. patch notes); *Remove* takes one off the list. New articles for everybody, without a new release: `hotfixes/articles.json` in the repository.
- Three new test points on the **Tests** page (area *Hotfixes from Blizzard*).

## 2.9.1

### Fixed: auction house prices from Auctionator 357 were not read
- Auctionator 357 saves the prices of a realm in several parts (up to 5,000 items each) instead of one block. Leeroyzan could not read that, so the *Auction house* page only showed prices shared by friends, never your own new scans, and *Send AH prices* had nothing new to send.
- Leeroyzan now reads the new format and the old one. Nothing is lost: everything Auctionator has saved shows up again – open the *Auction house* page or click *Rescan*.

## 2.9.0

### New: Tests – a test plan for testers, synced automatically
A new page **Tests** (under *Tools*) lists **88 test points** for all of Leeroyzan and Leeroylink – start, Play, addons, Discover, updates, sharing, sets, settings, Leeroylink in the game, sessions, Discord, characters, quests, auction house, builds, Wowhead, the map, travel in the game, diagnostics and the layer switch.
- Every test point says **which function** it is about, **what to do** and **what should happen**, and what it needs (WoW, QuestieDB, a CurseForge key, a Discord webhook, Auctionator, a second player).
- Per test point you note **whether it works** (works, partly, does not work, not tested) and **describe what happened**; your name and the date are added by themselves. *Save and next* moves on to the next point.
- Filter by area, by what you have not tested yet, by points with errors or by points nobody has tested.
- **Synced automatically – testers need no account:** Leeroyzan sends every result as an answer to a Google Form and reads everybody's answers from its responses sheet – when you open the page, every 10 minutes while it is open and a few seconds after you save. Your name is what identifies you, so two PCs of the same tester fit together. The form is set up once by whoever hands out the tests (*Set up form …*, then the links go into `testing/config.json` in the repository – no new version needed); Leeroyzan finds the form's questions by itself.
- Without a form, Leeroyzan can sync through an issue in the Leeroyzan repository instead (sign in once with GitHub).
- *Save as table* writes the whole plan with all results as a CSV file for Excel (ID, area, function, test, expected, needs, tester, date, result, description).
- Your results are also kept locally (`Leeroyzan-Data\testing`), so testing works offline; a tester on two PCs keeps the newer result per point.

## 2.8.0

This release also brings what was planned as 2.6.1 and 2.7.0 (auction house tooltips, WoW update before *Play*) – see the end of this section. Leeroylink is now **0.13**; Leeroyzan updates it by itself when WoW is closed.

### New: waypoints in the game – pin and arrow, no TomTom
- On the **Map** page, right click → *Set waypoint for the game*, or *Waypoint for the game* on anything you select (a place from your sessions, a guard, a quest objective, a coordinate). The card *Waypoints for the game* lists them.
- After `/reload`, **Leeroylink** shows every waypoint as a pin on the world map (also on the continent map) and an **arrow** on the screen that points to the next one, with the distance. Reached waypoints tick themselves off and the arrow moves on to the next one.
- Arrow: drag to move, right click = next waypoint, Shift + right click = clear all. Without world coordinates from the game the arrow estimates the direction from the map and leaves out the distance.
- In the game: `/lz way x y [name]` adds one on the current map, `/lz way next`, `/lz way off`, `/lz way arrow on|off`. New tab **Travel** in the Leeroylink window.

### New: quest route
*Plan → Quest route for this zone* (needs QuestieDB and a character): the open objectives of every quest – at the spot where most of its targets are – and the turn-ins, in a short order that starts where your character was last. A turn-in never comes before its objective; stops at the same NPC become one. *Send to the game as waypoints* hands the route to the arrow.

### New: guards in the game
The guards menu now works in the game, too: Leeroyzan writes trainers, vendors and services from QuestieDB into the small load-on-demand addon **Leeroylink_Guide** (loaded only when you open the menu). The **Guards** button on the world map and `/lz guard` list class trainers (your own class first), profession trainers, vendors and services – the nearest in your zone first, else on your continent. One click sets a waypoint; *Show all on the world map* marks every one as a dot. `/lz guard tailor` goes straight to the nearest tailoring trainer.

### New: heat map and fog of exploration
- **Heat map** (map layer): on a continent the zones are coloured by **time**, **experience** or **gold farmed** (switch below the layers); inside a zone it shows where you spent your time.
- **Fog of exploration** (map layer): darkens what the selected character has not discovered yet, says how much of the map is explored and which places you visited. On the overview, zones never entered stay in the fog. Leeroylink 0.13 reads the explored pieces of every zone when you log out.

### New: farming planner
*Plan → Farming planner* ranks zones for herbalism and mining: nodes from QuestieDB × AH prices × your pace. Prices come from Auctionator, prices from friends and Leeroylink's own. Where you have gathered before, it uses your own nodes per hour and what you really got there; elsewhere your average, or 25 nodes per hour. Filter by profession and by what your character can gather; *Show on the map* marks the nodes.

### New: instance maps with bosses and kill history
*Instances* opens every dungeon and raid: the bosses from QuestieDB on the map (gold = defeated by you, grey = not yet) and your history from the sessions – runs, kills per boss, first and last kill, the fastest fight and the fastest run. The game does not tell addons your position inside instances, so the map shows the bosses, not you.

### New: map picture in Discord session reports
Session reports (after every session and *Discord ↗* for one session) now carry a picture of the route on the zone where you were out most: start, end, deaths, level-ups, bosses. Switch it off in *Settings → Discord*. Without a map image from Wowhead the route is drawn on a grid.

### New: own Leeroylink prices when sharing AH prices
*Share → Send AH prices* now also sends the prices Leeroylink's *AH price history* saw – for each item the newer one wins. Leeroylink 0.13 notes the realm and faction of every price; realms that only Leeroylink knows appear in the realm list, too.

### New: self-check (Diagnose → Self-check)
Leeroylink 0.13 checks in the real game whether it gets what it needs and Leeroyzan shows the result: whether **AH mail** is recognised (by invoice or subject – and the sender and subject of mails that look like the AH but were not), whether the game gives **positions** for routes and places, whether the **Quest chain** tab sits on screen next to the quest log, whether **exploration** can be read and whether the **arrow** gets world coordinates and your facing. In the game: `/lz selfcheck`.

### From 2.7.0: WoW update before *Play*
On patch day, *Play* no longer starts a WoW that cannot log in:
- **Play** first asks Blizzard's version server (usually well under a second) whether a newer build of your game version is out. Leeroyzan compares it with the build in `.build.info` in your WoW folder.
- If WoW needs an update, Leeroyzan opens the **Battle.net app on the page of your game version** instead of WoW. The app downloads the update – automatically if *automatic updates* are on in its download settings, otherwise with one click on *Update*.
- Leeroyzan **waits until the new build is installed** and the app has finished writing, then starts WoW by itself (or only tells you, if you switch that off). *Start anyway* and *Don't wait* are on the bar at the top.
- At start and every two hours, Leeroyzan also checks in the background and shows a bar when an update is out, with *Open Battle.net*.
- *Settings → World of Warcraft*: switch the check and the automatic start on or off, see the installed version and *Check now*.
- Offline, or when the server does not know your game version, *Play* starts WoW as before.

Leeroyzan does not download game files itself; that is always the Battle.net app's job.

### Fixed (from 2.7.0)
- *Browse…* next to the WoW folder could be cut off in a narrow settings column.
- Bars at the top with two buttons cut off the second button when the text was long.

### From 2.6.1: item tooltips in the auction house
Hover over an item on the **Auction house** page and its tooltip appears next to the pointer, the way the game shows it: the name in its quality colour, item level, binding, armour or damage and speed, stats, *Equip:* and *Use:* effects, set pieces and set bonuses, the required level and the sell price.
- The tooltip comes from Wowhead – for WoW Forever from Wowhead Forever – in the language Leeroyzan runs in. Every item is loaded once and kept until you close Leeroyzan.
- While it loads, or when Wowhead cannot be reached, the tooltip shows what Leeroyzan knows itself: name, item level, category, required level and sell price.
- *Open on Wowhead* on the Auction house page now opens the edition that matches your game, too (Forever prices → Wowhead Forever).

## 2.6.0

### Fixed: gold in the Leeroylink statistics
The gold numbers were off in several places. **Leeroylink 0.12** books every change of gold to the right source:
- **Auction house sales** arrive by mail and were counted as *Mail*. Leeroylink now reads the mail when you take the gold: AH sales count as *Auction house*, refunds for outbid or cancelled auctions are set off against your AH spending, gold from your own characters is a **transfer**, gold from other players too.
- **Quest gold and your share of the group loot** often landed in *Other*, because the game sends the gold before the message that explains it. Every change now waits a moment for that message.
- **Repairs** are separate from purchases at the vendor; **postage** is separate from gold you send.
- **Farming spots** no longer count vendor sales: selling grey items in Stormwind made it the "best gold zone". A zone now counts its coins, quest gold and the vendor value of the loot from there.
- A **check** after every session: if income minus spending does not match the balance, the report says how much could not be assigned.
- If the game had not told addons the balance at login yet, the first jump from 0 is no longer counted as income.

In Leeroyzan the gold of a session is now **farmed** (loot, quests, vendor sales, AH sales) instead of the change of the balance. Spending is shown by kind, **transfers** (alts, mail from and to players, trade) get a line of their own and count neither as income nor as spending. The record *Best gold per hour*, the chart and Discord use farmed gold. Sessions recorded before 0.12 keep their numbers and are marked as older recordings.

### New: statistics from building blocks
- More than 40 **building blocks** – play time, time split, level, experience by source, next level, reputation, gold farmed, net, income, expenses, transfers, balance, best gold zones, quests, loot, kills, deaths, damage and healing with DPS/HPS, dungeons and bosses, distance, discoveries, professions, summary, new records and a ranking of your characters.
- **Templates** put them together: *Compact* (the Discord post so far), *Leveling*, *Gold*, *Dungeons*, *Everything* – and your own. Per block: *per hour*, *compare with the period before*, *only if > 0*, *how many*.
- **Templates …** on the Leeroylink page opens the editor with a live preview; the box at the top of the page shows the sessions with a template instead of the standard view. *Discord ↗* sends what you see – a session or the whole selection.
- Periods follow the **play day** (it ends at 04:00, so a session at 1 am still belongs to the evening) and **calendar weeks** (Monday to Sunday): *Today, Yesterday, This week, Last week, Last 30 days*.

### New: automatic Discord posts with a schedule
*Settings → Discord → Post automatically* lists **post jobs**: after every session, **daily** or **weekly** – each with its own template, characters (all together or one entry per character), channel, minimum play time, balance on or off.
- Daily and weekly reports cover a **finished** play day or week and go out from 04:00 (on Monday for the week), or later at a time you choose.
- Leeroyzan posts while it is running; a missed date is **caught up** at the next start (optional). While WoW is still running, the report waits until you log out. Nothing is posted twice.
- *Preview* and *Send now (test)* for every job. The old tick *Send automatically after every session* became the job *After every session*.

### New: share AH prices
- **Share → Send AH prices** posts your Auctionator prices to Discord as a `.lzprices` file – **every price with the time it was seen**.
- **Share → Take over AH prices**: open the file, drag it into the window, or copy its link in Discord and paste it. For each item the **newest** price wins, in whatever order files arrive; older prices only go into the history.
- Shared prices count for **7 days** after the scan (adjustable). Older ones count nowhere – not as the current price, not for *Bargains*, not in the tooltip.
- The **Auction house** page shows prices from friends (⇄ and who saw it when); **Leeroylink** shows them in item tooltips when they are newer than your own.

### Changed: the Share page
The page is a guided flow now: four tasks at the top – *Send addons*, *Take over addons*, *Send AH prices*, *Take over AH prices* – and below only the numbered steps for the chosen one, each with a sentence what happens. If no Discord channel is set up yet, the page says so and takes the webhook address right there. The preview shows the readable list your friend gets; the code is one click away. In the sidebar, **Share** now sits right below *Updates* (Ctrl+4).

## 2.5.1

### Leeroylink 0.11.0: switch to a friend's layer
WoW Forever no longer lets addons see which layer you are on: since the hotfix of 20 November Blizzard scrambles the realm in NPC IDs and hides the realm name, on purpose, so that nobody can pick "layer 3" any more. Leeroylink does not try to get around that. What still works is the game's own rule – whoever joins a group moves to the layer of its members and keeps it after leaving – and that is what the new **Layer switch** does for you:
- `/lz layer` (or *Characters → Layer switch → Open window*) lists your online Battle.net friends in WoW Forever, friends and guild mates – with zone, who is here, and who has Leeroylink. A click on **Switch** next to a name, or `/lz layer <name>`, asks that player's Leeroylink for an invite.
- Their Leeroylink asks them first (*Invite / Decline*); with the option *invite them without asking* it invites right away. Only friends, Battle.net friends and guild mates can ask, and nobody can while you are in combat, in an instance or in a group you do not lead.
- Your Leeroylink accepts that one invite by itself, waits a few seconds (`/lz layer wait <sec>`, default 6) and leaves the group again – you stay on their layer. If they are in another zone, it keeps the group until you get there, because the layer only changes in their zone. It only ever leaves a group it joined for a switch.
- Both players need Leeroylink 0.11 or newer; without it the other player can simply invite you by hand. If nothing changes, Blizzard does not allow another switch right now – wait a few minutes.
- Options under *Settings*: accept automatically, leave automatically, let friends and guild switch to your layer, invite them without asking.

### Fixed: characters split in two since the Forever hotfix
- Since 20 November WoW Forever gives addons an empty realm name, and Leeroylink 0.10 saved everything new under *Name-Forever* – a second character next to the real one (alts, checklists, recipes, sessions).
- Leeroylink 0.11 takes the realm the character was saved under before (a new character gets the realm last played on this account), moves what was saved under *Name-Forever* back to it once and says so in the chat. Counters add up, lists are joined, newer values win.
- Leeroyzan renames the sessions it had already archived under *Name-Forever* the same way after the next logout – without counting them as new or posting them to Discord again.

## 2.5.0

### New: find builds
The **Builds** page has a new view **Find builds** and the field at the top now searches as well: type a class – *Schamane*, *shaman*, even *scharmane* – and Leeroyzan lists the Wowhead guides for it, sorted into **Leveling, Dungeons & Raids, PvP, Talents & builds, Gear, Playstyle** and **Overview**, each with its specialization and role.
- Add what you are looking for: a specialization (*Verstärkung*, *resto*, *Tierherrschaft*), a purpose (*Leveling*, *Dungeon*, *Raid*, *PvP*, *BiS*) or a role (*Tank*, *Heiler*, *DPS*) – in German or English. *Schamane Leveling*, *Druide Tank*, *Priester Heiler Dungeon* all work. The buttons above the list switch between the purposes.
- Typing a class name starts the search by itself after a short pause; links still work as before (talent calculator → planner, guide → saved).
- Selecting a guide loads it as a preview: its summary and all **talent builds in it, each with its heading** (e.g. *Leveling – Level 10-20*) and its points (*0/31/20*). A click opens a build in the talent planner; *Save guide* keeps the guide for offline reading.
- Follows the edition chosen in the talent planner (WoW Forever, Classic …). Season of Discovery guides only show up when the search contains *sod*.
- Wowhead has no public interface for guides, so Leeroyzan reads them from the class's guide overview, the Wowhead search and – if that yields little – the navigation inside the guides. Results are kept for a day; without internet the last result is shown. If Wowhead returns nothing, *Search on Wowhead ↗* opens the page in the browser.

### Other
- Disabled main buttons are greyed out now instead of looking clickable.

## 2.4.0

### Fixed: the map stayed empty
- Routes and places were missing because the game was still running **Leeroylink 0.8.1** – the map needs 0.9 or newer, and the update of the addon had to be clicked by hand. **Leeroyzan now updates Leeroylink itself** when a newer version comes with it: at startup and before *Play* starts WoW, only while WoW is closed, and only if updates are set to *Install automatically* (otherwise the hint with the button stays).
- The map page now says so when the installed Leeroylink is too old (with an *Update Leeroylink* button) or when nothing has been recorded yet.

### New: Guard – where do I find …?
Like the guards in the cities, but for every map: the **Guard** menu on the map page lists class trainers, profession trainers, vendors (repair, general goods, reagents, food and drink, trade supplies, weapons, armor, bags, poisons) and services (inn, bank, auction house, flight master, stable master, mailbox, transmogrifier, barber, guild master, tabards, battlemaster, weapon master).
- Pick an entry and the map marks everyone on the current map; the list on the right has names, titles and coordinates (nearest to your character's last position first) and the other zones that have one. If the current zone has none, the map switches to the continent overview and shows where they are.
- Only NPCs friendly to the selected character's faction. A click gives `/way` and the Wowhead page. The choice stays while you change maps until you pick *Hide*.
- The data comes from QuestieDB (what kind of NPC it is and its title).

### Map
- The layer list is more compact (two columns), so the *Selection* box has room for lists.

### Leeroylink 0.10.0: the quest companion extends the quest log
- The quest companion **no longer opens by itself**. Instead the quest log (the classic one and the one attached to the map) and the quest giver's window get a tab **Quest chain** whenever the shown quest is known. A click opens the companion docked beside that window; it follows the quest you select and closes together with the window. A second click closes it.
- Options in the Leeroylink window: show the tab, dock the window, and – off by default – open by itself at quest givers. `/lz quest` still opens it as a free window.

## 2.3.1

- **Map: type to pick a zone.** In the zone list (closed or open) a letter jumps to the next zone starting with it – press it again to go through all of them, e.g. `S` → Silithus, Steinkrallengebirge, Schlingendorntal … Hold **Shift** and type the beginning of a name to go straight there, e.g. Shift + `S` `T` `U` → Sturmwind. In the closed field the map opens after a short pause; in the open list Enter or a click picks the zone.

## 2.3.0

### New: the map
A new page **Map** (in the sidebar under *Leeroylink*) shows where you went and what happened there.
- **Your routes:** Leeroylink 0.9 records your position every few seconds while you play. Each session is a line in its own colour with an arrow at the end; flight paths are dashed, walking as a ghost is dotted. Choose a character and a period (last session, today, 7 or 30 days, everything).
- **Places:** deaths (with killer and level), level-ups, bosses and rare enemies, rare loot (blue and better), gathering spots (herbs, ore, skinning, fishing), discovered areas, accepted and turned-in quests and screenshots – each with its own symbol. Click a place for details; a screenshot place opens the picture from your *Screenshots* folder.
- **Replay a route:** *▶ Play* draws a session on the map again, with the places appearing as you reach them. Drag the slider to jump.
- **Quest layer (with QuestieDB):** your active quests with where their open objectives are (enemies, objects, the mobs that drop quest items, places to explore) and where to turn them in – a grey **?** until all objectives are done, then a golden one. Plus the quests you can pick up here, coloured by difficulty like the quest log. Leeroylink 0.9 sends your quest log and the quests you have already done when you log out. *View quest* opens the quest on the *Quests* page.
- **Search:** zones, NPCs, objects and quests – the map jumps to the zone with the most spots and marks them; other zones with spots are listed and clickable.
- **Overview:** each continent shows its zones where they lie in the game (the layout comes from Leeroylink), with your routes on top. Click a zone to open it, click the continent name above the map to go back.
- **Coordinates** under the mouse, right click copies `/way 42.5 63.1` for TomTom and similar addons. Mouse wheel zooms, dragging moves the map.
- **Map images** are downloaded from Wowhead once per zone and kept in the data folder. If Wowhead has no image for a zone (for example WoW Forever's new zones), the map shows a grid instead – routes, places and quests still sit where they belong.

### Leeroylink 0.9.0
- New module **Map** (tab *Session*): records the route and the places of each session, the quest log with objectives, the finished quests and where you logged out, and once a week an index of the game's maps (names in your game language and where each zone lies on its continent). `/lz karte` shows your position and what was recorded this session.
- Only the newest 15 sessions in the saved variables keep their route (Leeroyzan has imported the older ones long ago), so the file stays small.

## 2.2.4

### Leeroylink 0.8.1: better contrast on parchment
- **Item names were bright green and blue on the parchment.** Item links in WoW Forever name their colour by item quality (a newer format) – Leeroylink now darkens those as well. All colours are noticeably darker on parchment; gold headings (*Overview*, *Latest* …) use the brown of quest titles, poor items a lighter ink.
- **The game's thin scroll bar** next to the pages instead of the old one with round buttons on the parchment.
- The strip under the window title shows the state of the data from Leeroyzan.

### Updating several addons
- **First everything is downloaded, then installed one after another.** Leeroyzan now downloads all updates first (four at a time) and installs them afterwards in order, with progress in the status bar ("Downloading 3 of 8 …", "Installing 2 of 8: Questie …"). A failed download or a broken archive no longer holds up the others.
- **Addons whose author blocks downloads by programs:** Leeroyzan used to open only the first download page in the browser – the others waited silently in the list, so it looked as if it stopped after one addon. Now it opens the pages one after another: as soon as a file is in your download folder and installed, the next page opens by itself. The notice says which file is next ("File 2 of 5 …") and offers *Next page* (don't wait for this one) and *Open all pages*. *Stop waiting* in the list moves on to the next page as well.
- If your browser asks where to save a download, choose the download folder shown in the notice – Leeroyzan watches that folder.

## 2.2.3

### Leeroylink 0.8.0: a new look in the game
- **The window looks like the game's own.** Leeroylink now uses Blizzard's window templates as WoW Forever draws them: portrait frame with the Leeroylink emblem, tabs at the bottom, quest-log parchment for the pages, the game's list style on the left. Text is set in dark ink on the parchment.
- **Tabs instead of one long list:** *Overview*, *Session* (session log, loot log, screenshots), *Quests* (quest companion, checklists, notes), *Characters* (alts, recipes, AH prices), *Addons* (updates, error log, load status, profiles, wishlist, resources) and *Settings*. The overview shows what every part knows right now, grouped like the tabs.
- **The quest companion** has the same look: portrait frame, parchment, buttons in the button bar.
- **Banners:** a golden bar at the top of the screen with icon and sound – for news from Leeroyzan after login (updates, changelogs), the first error of an addon in a session, a completed quest chain and every boss kill. Click a banner to open the matching page. *Settings → Display* switches banners and sounds off; `/lz banner` shows a test banner.
- **Own minimap button** with the Leeroylink emblem; window sounds like the game's (open, close, tabs, checkboxes).
- The window remembers its position. `/lz ui` tells which Blizzard templates were used – if a future client lacks one, Leeroylink falls back to the classic dialog look.
- After updating, restart the game once (not just `/reload`): WoW only finds the new emblem image after a restart.

## 2.2.2

### Wowhead: much more in the preview
- Besides the tooltip, the preview now shows what the Wowhead page knows: **quick facts** (price, level, classification, start and end of a quest, patch …) and **where it comes from or what it is for** – *dropped by* (with drop chance, level and zone), *sold by* (with price), *reward from*, *contained in*, *reagent for*, *objective of*, an NPC's *loot* and *abilities*, what a node *yields*, and more. Up to five entries per list, sorted by drop chance; chances from very few observations are marked and come last.
- **Click an entry** (a vendor, a mob, a quest …) to look it up – it is put at the top of the results.
- Zone names come from QuestieDB and your characters (Leeroylink) when available.
- *Discord ↗* on the Wowhead page now also sends the quick facts and the top sources.

## 2.2.1

### New: share on Discord
- **A *Discord ↗* button wherever there is something to share:** talent builds (points per tree, every talent with its rank, the start of the skill order, link to the Wowhead talent calculator), saved guides (with links to the builds inside), Wowhead search results with their tooltip and icon, quests from QuestieDB, characters (gold only if you tick it) and addon lists.
- **Addon lists** arrive with links to CurseForge and GitHub *and* the download-list code. Friends copy the code into *Share → Receive* in their Leeroyzan to install everything. Long lists are split into several messages. Single addons: right click in the addon list → *Share on Discord …*.
- **Preview and comment:** before anything is sent you see what will appear in Discord and can add a line of your own.
- **Settings → Discord:** an optional channel of its own for shared posts (otherwise the session channel) and your name under shared posts. `@everyone`, `@here` and other mentions in a comment are never triggered.

### Fixed
- On the *Builds* page a long status text no longer pushes the buttons out of view.

## 2.2.0

### Discord
- **Every new session is posted, not only the last one.** If several sessions were saved at once (two characters, or Leeroyzan was closed while you played), they are sent oldest first – at most the five newest, and never the same session twice.
- **Milestones in the message:** visited dungeons and raids, discovered areas and **new personal records** of the character (most experience, biggest hit, longest session …; shown once a character has three earlier sessions). A level-up is marked in the title.
- The message has the colour of the character's class.
- **New: your Discord profile shows that you are playing** (Rich Presence, *Settings → Discord*, off by default). While WoW runs, Discord shows "Playing Leeroyzan – WoW Forever" with the time played and, if you like, the character played last with level and class. Leeroyzan talks to the Discord app on your PC directly – no bot, no token, nothing is sent by Leeroyzan over the internet. The status disappears when the game or Leeroyzan closes. Character and level are as fresh as the last time the game saved Leeroylink's data (logout or `/reload`).
- If Discord asks to slow down (HTTP 429), Leeroyzan waits as long as Discord says and tries again. A deleted webhook is explained in plain words.

## 2.1.0

### New: Builds – talent planner and guides
- **Talent planner with the original trees from Wowhead.** The new *Builds* page shows the three talent trees of a class the way Wowhead's talent calculator does – icons, backgrounds, arrows and rank counters – for WoW Forever (with its changed talents), Classic, Burning Crusade and Wrath. Left click spends a point, right click takes it back, Shift does all ranks at once; the rules of the game (points per row, required talents, point limit) are checked.
- **Builds from Wowhead and back.** Paste a talent calculator link (`…/talent-calc/shaman/…`) and the build opens in the planner, including the order in which the points are spent. *Copy link* and *Open on Wowhead* produce the same link again.
- **Skill order.** Next to the trees you see at which level each point is spent – handy for leveling builds.
- **Saved builds.** Give a build a name and pick it again later; the last build per game version is remembered.
- **Guides, saved for offline reading.** Paste the link of a Wowhead guide and Leeroyzan stores it in the data folder and shows it as text with headings, lists, tables and links to spells, items and quests. Talent builds embedded in a guide open in the planner with one click. *Refresh* fetches the current version.
- Talent data, icons and backgrounds are downloaded from Wowhead once and kept in the data folder (`wowhead`), so the planner also works offline afterwards.

### Wowhead
- The Wowhead search has a *WoW Forever* database now.

## 2.0.1

### Fixed
- `setup.bat` works again with an installed Python ("Das Sprungziel - with_python wurde nicht gefunden"). It now prefers Python 3.12, the version the releases are built with.

### Crash diagnostics
- If Leeroyzan closes unexpectedly, the cause is now recorded: hard crashes go to `crash.log` in the data folder (with the state of every thread), errors in the window and in background tasks go to `manager.log`.
- On the next start Leeroyzan tells you that the last session ended unexpectedly and opens the data folder on request.

## 2.0.0

**The big performance and stability update.** Leeroyzan 2.0 comes with Leeroylink 0.7.0.

### Faster
- Refreshing the addon list takes a few milliseconds instead of a quarter second: `.toc` files are cached by size and date (also across restarts), and the huge data `.toc` of QuestieDB is read only after it changed.
- The window opens faster and stays responsive: the first addon scan, the quest database, the reward index and the auction house rows are prepared in the background.
- Update checks run six requests at once. CurseForge addons are checked with a single batch request first; only projects that changed since the last check need their own request. GitHub answers are cached with ETags.
- The game process list is read directly from Windows instead of starting `tasklist`.
- The `.exe` unpacks about 700 fewer files on every start (unused Tcl time zone and date data).

### Safer
- **Updates swap folders instead of deleting first.** The new version is unpacked next to the AddOns folder and swapped in; if anything fails (a locked file, a full disk), the old version stays. Leftovers of an interrupted update are restored on the next start.
- **Undo keeps the old version by moving it, not copying it** – updates of large addons no longer copy hundreds of megabytes. The settings show how much space undo versions take; versions of removed addons and those older than 60 days are cleaned up automatically.
- **Your CurseForge and GitHub links are no longer lost** when the WoW drive is briefly unavailable: links without a folder are parked and come back when the folder does.
- API key, GitHub token and Discord webhook are stored encrypted (Windows data protection, bound to your Windows account). On another PC Leeroyzan asks you to enter them again.
- Tokens and keys are never sent along when a download is redirected to another server.
- Prepared for code signing: once the release is signed, the updater only accepts a new version from the same publisher.

### Easier to use
- Checking for updates or searching no longer blocks other actions – you can start the game while Leeroyzan checks. Running background tasks are shown in the status bar.
- If WoW closes right after starting (Battle.net is updating or repairing the game – "container locked"), Leeroyzan explains why and offers to open Battle.net.
- The sidebar is grouped and adapts to small windows, so all pages and the Play button always fit.
- New shortcuts: F5 refreshes, Ctrl+F jumps to the search of the current page, Del removes the selected addons (after asking), Ctrl+1 … Ctrl+9 switch pages, Ctrl+, opens the settings.

### Leeroylink 0.7.0
- The quest data now lives in its own load-on-demand addon **Leeroylink_Quests** (written by Leeroyzan) and is loaded only when the quest companion is used for the first time.
- Target, nameplates and boss frames are only checked in and right after combat.
- On clients without a readable combat log, Leeroylink stops listening to it.

### Under the hood
- The code is split into the package `leeroy/` (logic) and `leeroy/ui/` (window); `leeroyzan.py` is just the starter.
- Every release is built only after all tests pass (logic, Leeroylink scenario, window smoke test, translations, code check), with pinned build tools, and the finished `.exe` runs a self-test before it is uploaded. "Run workflow" creates the release as a draft and publishes it only when everything is attached.
