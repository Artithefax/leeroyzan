-- Mascot: a companion on the screen – a figure from the game (Magni, Thrall, Hogger, Ragnaros, a murloc,
-- a chicken …) shown as the game's own 3D model – with the leveling numbers floating next to it and a speech
-- bubble when something happens: experience to the next level, experience of finished quests that still
-- wait at the quest giver, rested experience, experience per hour, time to the next level, enemies to go,
-- the session's play time and the place in a level race (Race.lua). Everything the experience bar addons
-- show, without a bar and without a frame. It moves: it sways, turns to the mouse, waves, cheers, talks.
local ADDON, LZ = ...
local T, P = LZ.T, LZ.P

local LINES = {
	{ key = "lLevel", label = { "Stufe und Prozent", "Level and percent" } },
	{ key = "lNeed", label = { "EP bis zur nächsten Stufe", "XP to the next level" } },
	{ key = "lQuest", label = { "Offene Quest-EP", "Pending quest XP" } },
	{ key = "lRested", label = { "Erholte EP", "Rested XP" } },
	{ key = "lRate", label = { "EP pro Stunde", "XP per hour" } },
	{ key = "lEta", label = { "Zeit bis zur nächsten Stufe", "Time to the next level" } },
	{ key = "lKills", label = { "Gegner bis zur nächsten Stufe", "Enemies to the next level" } },
	{ key = "lGold", label = { "Gold pro Stunde", "Gold per hour" } },
	{ key = "lWay", label = { "Aktiver Wegpunkt mit Entfernung", "Active waypoint with distance" } },
	{ key = "lSession", label = { "Sitzungszeit", "Session time" } },
	{ key = "lRace", label = { "Platz im Levelrennen", "Place in the level race" } },
}

local options = {
	{ key = "window", label = { "Maskottchen zeigen", "Show the mascot" } },
	{ key = "bubbles", label = { "Sprechblasen bei Ereignissen", "Speech bubbles when something happens" } },
	{ key = "chatty", label = { "Gesprächig (ab und zu ein Tipp)", "Chatty (a tip now and then)" } },
	{ key = "anim", label = { "Gesten (winkt, jubelt, verbeugt sich)", "Gestures (waves, cheers, bows)" } },
	{ key = "sway", label = { "Wippt leicht hin und her", "Sways gently" } },
	{ key = "follow", label = { "Dreht sich zur Maus", "Turns to the mouse" } },
	{ key = "backdrop", label = { "Dunkler Schleier hinter den Werten", "Dark veil behind the numbers" } },
	{ key = "bubbleHover", label = { "Werte als Sprechblase beim Drüberfahren", "Numbers as a speech bubble on mouse-over" } },
	{ key = "bubbleClick", label = { "Werte als Sprechblase beim Klick", "Numbers as a speech bubble on click" } },
	{ key = "hideCombat", label = { "Im Kampf ausblenden", "Hide in combat" } },
	{ key = "hideInstance", label = { "In Dungeons und Schlachtzügen ausblenden", "Hide in dungeons and raids" } },
	{ key = "hideGroup", label = { "In Gruppen ausblenden", "Hide in groups" } },
	{ key = "maxLevel", label = { "Auch auf Höchststufe zeigen", "Show at max level too" } },
	{ key = "lock", label = { "Festsetzen (nicht verschiebbar)", "Lock in place" } },
	{ key = "hideBlizzard", label = { "Blizzards EP-Leiste ausblenden", "Hide Blizzard's experience bar" } },
}
for _, l in ipairs(LINES) do
	options[#options + 1] = { key = l.key, label = { "Zeile: " .. l.label[1], "Line: " .. l.label[2] } }
end

local mod = LZ:NewModule("Mascot", {
	title = { "Maskottchen", "Mascot" },
	desc = {
		"Eine Figur aus dem Spiel (Magni, Thrall, Hogger, Ragnaros, ein Murloc, ein Huhn … oder dein Charakter) mit deinen Levelwerten daneben – ohne Leiste, ohne Rahmen: Stufe, EP bis zur nächsten Stufe, offene Quest-EP, erholte EP, EP pro Stunde, Zeit und Gegner bis zum Level, Sitzungszeit, Platz im Levelrennen. Sie bewegt sich und spricht bei Ereignissen. Rechtsklick: Figur, Anzeigen, Größe, Ein- und Ausblenden. Strg+Mausrad: Größe. /lz maskottchen",
		"A figure from the game (Magni, Thrall, Hogger, Ragnaros, a murloc, a chicken … or your character) with your leveling numbers beside it – no bar, no frame: level, XP to the next level, pending quest XP, rested XP, XP per hour, time and enemies to level, session time, place in the level race. It moves and speaks when something happens. Right-click: figure, numbers, size, showing and hiding. Ctrl+mouse wheel: size. /lz mascot",
	},
	defaults = {
		window = true, bubbles = true, chatty = false, anim = true, sway = false, follow = true, backdrop = false,
		textMode = "always", bubbleHover = false, bubbleClick = false,
		hideCombat = true, hideInstance = false, hideGroup = false, maxLevel = false, lock = false, hideBlizzard = false,
		lLevel = true, lNeed = true, lQuest = true, lRested = true, lRate = true, lEta = true, lKills = false,
		lSession = true, lRace = true, lGold = true, lWay = true,
		figure = "auto", scale = 1, alpha = 1, style = "normal", side = "left", view = "portrait",
	},
	options = options,
})
mod.LINES = LINES

-- Figures: NPCs of the game, shown with PlayerModel:SetCreature. A model the client does not know
-- (an NPC from a later expansion) falls back to your own character. zoom: portrait zoom (big creatures
-- need less), cam: camera distance for the whole figure.
mod.GROUPS = {
	{ key = "leader", name = { "Anführer", "Leaders" } },
	{ key = "villain", name = { "Bösewichte", "Villains" } },
	{ key = "classic", name = { "Klassiker", "Classics" } },
	{ key = "critter", name = { "Tiere", "Critters" } },
}
mod.FIGURES = {
	{ key = "auto", name = { "Passend zur Fraktion", "Matching your faction" } },
	{ key = "random", name = { "Bei jedem Login eine andere", "A different one each login" } },
	{ key = "me", unit = "player", name = { "Dein Charakter", "Your character" } },
	-- leaders
	{ key = "magni", group = "leader", npc = 2784, name = { "Magni Bronzebart", "Magni Bronzebeard" }, voice = "dwarf" },
	{ key = "anduin", group = "leader", npc = 1747, name = { "König Anduin Wrynn", "King Anduin Wrynn" }, voice = "noble" },
	{ key = "bolvar", group = "leader", npc = 1748, name = { "Hochlord Bolvar Fordragon", "Highlord Bolvar Fordragon" }, voice = "noble" },
	{ key = "jaina", group = "leader", npc = 4968, name = { "Jaina Prachtmeer", "Jaina Proudmoore" }, voice = "mage" },
	{ key = "tyrande", group = "leader", npc = 7999, name = { "Tyrande Wisperwind", "Tyrande Whisperwind" }, voice = "elf" },
	{ key = "mekkatorque", group = "leader", npc = 7937, name = { "Hochtüftler Mekkatorque", "High Tinker Mekkatorque" }, voice = "gnome" },
	{ key = "thrall", group = "leader", npc = 4949, name = { "Thrall", "Thrall" }, voice = "orc" },
	{ key = "cairne", group = "leader", npc = 3057, name = { "Cairne Bluthuf", "Cairne Bloodhoof" }, voice = "tauren" },
	{ key = "voljin", group = "leader", npc = 10540, name = { "Vol'jin", "Vol'jin" }, voice = "troll" },
	{ key = "sylvanas", group = "leader", npc = 10181, name = { "Lady Sylvanas Windläufer", "Lady Sylvanas Windrunner" }, voice = "undead" },
	{ key = "rexxar", group = "leader", npc = 10182, name = { "Rexxar", "Rexxar" }, voice = "orc" },
	-- villains
	{ key = "hogger", group = "villain", npc = 448, name = { "Hogger", "Hogger" }, voice = "gnoll" },
	{ key = "vancleef", group = "villain", npc = 639, name = { "Edwin van Cleef", "Edwin VanCleef" }, voice = "rogue" },
	{ key = "rivendare", group = "villain", npc = 10440, name = { "Baron Totenschwur", "Baron Rivendare" }, voice = "undead" },
	{ key = "nefarius", group = "villain", npc = 10162, name = { "Lord Victor Nefarius", "Lord Victor Nefarius" }, voice = "dragon" },
	{ key = "kazzak", group = "villain", npc = 12397, name = { "Lord Kazzak", "Lord Kazzak" }, voice = "demon", zoom = 0.25, cam = 1.6 },
	{ key = "ragnaros", group = "villain", npc = 11502, name = { "Ragnaros", "Ragnaros" }, voice = "fire", zoom = 0.2, cam = 2 },
	{ key = "onyxia", group = "villain", npc = 10184, name = { "Onyxia", "Onyxia" }, voice = "dragon", zoom = 0.15, cam = 2 },
	{ key = "hakkar", group = "villain", npc = 14834, name = { "Hakkar", "Hakkar" }, voice = "troll", zoom = 0.2, cam = 1.8 },
	{ key = "kelthuzad", group = "villain", npc = 15990, name = { "Kel'Thuzad", "Kel'Thuzad" }, voice = "undead", zoom = 0.3, cam = 1.4 },
	-- classics
	{ key = "mankrik", group = "classic", npc = 3432, name = { "Mankrik", "Mankrik" }, voice = "mankrik" },
	{ key = "gazlowe", group = "classic", npc = 3391, name = { "Gazlowe", "Gazlowe" }, voice = "goblin" },
	{ key = "gnome", group = "classic", npc = 7944, name = { "Gnomischer Tüftler", "Gnome tinkerer" }, voice = "gnome" },
	{ key = "murloc", group = "classic", npc = 46, name = { "Murloc", "Murloc" }, voice = "murloc" },
	{ key = "bigglesworth", group = "classic", npc = 16998, name = { "Mr. Bigglesworth", "Mr. Bigglesworth" }, voice = "cat" },
	-- critters
	{ key = "chicken", group = "critter", npc = 620, name = { "Huhn", "Chicken" }, voice = "chicken" },
	{ key = "sheep", group = "critter", npc = 1933, name = { "Schaf", "Sheep" }, voice = "sheep" },
	{ key = "rabbit", group = "critter", npc = 721, name = { "Kaninchen", "Rabbit" }, voice = "critter" },
	{ key = "squirrel", group = "critter", npc = 1412, name = { "Eichhörnchen", "Squirrel" }, voice = "critter" },
	{ key = "toad", group = "critter", npc = 1420, name = { "Kröte", "Toad" }, voice = "toad" },
}

-- a word of their own in front of some lines (written for Leeroylink, not quotes)
local VOICE = {
	dwarf = { "Bei meinem Bart!", "By my beard!" },
	noble = { "Für die Allianz!", "For the Alliance!" },
	mage = { "Interessant.", "Interesting." },
	elf = { "Elune sei mit dir.", "Elune be with you." },
	orc = { "Hah!", "Hah!" },
	tauren = { "Ruhig, junger Freund.", "Easy, young one." },
	troll = { "Hey, Mann!", "Hey, mon!" },
	undead = { "Hmpf.", "Hmph." },
	gnoll = { "Grrr!", "Grrr!" },
	rogue = { "Psst!", "Psst!" },
	dragon = { "Sterblicher!", "Mortal!" },
	demon = { "Schwach!", "Weak!" },
	fire = { "Brennt!", "Burn!" },
	murloc = { "Mrglglgl!", "Mrglglgl!" },
	goblin = { "Zeit ist Geld!", "Time is money!" },
	gnome = { "Faszinierend!", "Fascinating!" },
	mankrik = { "Hast du sie gesehen?", "Have you seen her?" },
	cat = { "Miau.", "Meow." },
	chicken = { "Gack!", "Cluck!" },
	sheep = { "Mäh!", "Baa!" },
	critter = { "*schnupper*", "*sniff*" },
	toad = { "Quak.", "Croak." },
}

-- animations of the model (the game's own)
local ANIM = { stand = 0, talk = 60, exclaim = 64, question = 65, bow = 66, wave = 67, cheer = 68, dance = 69, laugh = 70 }

local RATE_MIN = 300          -- seconds of play before an XP/h is shown

----------------------------------------------------------------------
-- Defensive game access
----------------------------------------------------------------------
local function pass(ok, ...) if ok then return ... end end
local function call(f, ...) if type(f) == "function" then return pass(pcall(f, ...)) end end
local function G(name) return _G[name] end
local function num(v) return type(v) == "number" and v or tonumber(v) or 0 end

local randomPick
function mod:Figure(key)
	key = key or self.opt.figure
	if type(key) == "number" or (type(key) == "string" and key:match("^%d+$")) then
		return { key = tostring(key), npc = tonumber(key), name = { "NPC " .. key, "NPC " .. key } }
	end
	if key == "random" then
		if not randomPick then
			local pool = {}
			for _, f in ipairs(self.FIGURES) do if f.npc then pool[#pool + 1] = f end end
			randomPick = pool[math.random(#pool)]
		end
		return randomPick
	end
	for _, f in ipairs(self.FIGURES) do
		if f.key == key then
			if f.key == "auto" then
				local side = call(G("UnitFactionGroup"), "player")
				return self:Figure(side == "Horde" and "thrall" or "magni")
			end
			return f
		end
	end
	return self:Figure("auto")
end

function mod:FindFigure(text)
	text = LZ.Trim(text):lower()
	if text == "" then return nil end
	if text:match("^%d+$") then return text end
	for _, f in ipairs(self.FIGURES) do
		if f.key == text or P(f.name):lower():find(text, 1, true) or f.name[1]:lower():find(text, 1, true)
			or f.name[2]:lower():find(text, 1, true) then
			return f.key
		end
	end
end

----------------------------------------------------------------------
-- Numbers
----------------------------------------------------------------------
local questXPCache = {}

-- XP a quest in the log gives when it is turned in (nil when the client does not tell). The sure way is
-- to select the quest and ask for its reward; while the quest log is open that would change what it
-- shows, so then the quest ID is passed instead (newer clients take it, older ones are asked later).
local function questXP(index, id, lvl)
	local key = id and (id .. ":" .. lvl)
	if key and questXPCache[key] then return questXPCache[key] end
	local reward = G("GetQuestLogRewardXP")
	if not reward then return nil end
	local v
	local ql = G("QuestLogFrame")
	local logOpen = type(ql) == "table" and ql.IsShown and ql:IsShown()
	if not logOpen and G("SelectQuestLogEntry") and G("GetQuestLogSelection") then
		local prev = call(G("GetQuestLogSelection"))
		call(G("SelectQuestLogEntry"), index)
		v = tonumber((call(reward)))
		call(G("SelectQuestLogEntry"), prev or 0)
	elseif id and _G.C_QuestLog then
		v = tonumber((call(reward, id)))
	end
	if v and v > 0 then
		if key then questXPCache[key] = v end
		return v
	end
end

-- finished quests in the log: XP together, how many, how many of them with unknown XP, their titles
function mod:PendingQuests()
	local xp, n, unknown, titles = 0, 0, 0, {}
	local count = num(call(G("GetNumQuestLogEntries")))
	local lvl = num(call(G("UnitLevel"), "player"))
	for i = 1, count do
		local title, _, _, isHeader, _, isComplete, _, id = call(G("GetQuestLogTitle"), i)
		if title and not isHeader and (isComplete == 1 or isComplete == true) then
			n = n + 1
			titles[#titles + 1] = title
			local v = questXP(i, id, lvl)
			if v then xp = xp + v else unknown = unknown + 1 end
		end
	end
	return xp, n, unknown, titles
end

local function maxLevel()
	local m = call(G("GetMaxPlayerLevel"))
	if type(m) == "number" and m > 0 then return m end
	return num(G("MAX_PLAYER_LEVEL")) > 0 and G("MAX_PLAYER_LEVEL") or 60
end

-- XP and time without the session module (it can be switched off)
local own = { start = time(), gained = 0 }

function mod:Stats()
	local st = {}
	st.level = num(call(G("UnitLevel"), "player"))
	st.cur, st.max = num(call(G("UnitXP"), "player")), num(call(G("UnitXPMax"), "player"))
	st.rested = num(call(G("GetXPExhaustion")))
	st.atMax = st.level >= maxLevel() or st.max <= 0
	st.need = math.max(0, st.max - st.cur)
	st.pct = st.max > 0 and st.cur / st.max * 100 or 0
	st.questXP, st.questN, st.questUnknown, st.questTitles = self:PendingQuests()
	st.questPct = st.max > 0 and st.questXP / st.max * 100 or 0
	st.restedPct = st.max > 0 and st.rested / st.max * 100 or 0
	local S = LZ.modules.Session
	local s = S and S.enabled and S.Current and S:Current()
	if s then
		if S.Update then pcall(S.Update, S) end
		st.played, st.gained, st.since = num(s.played), num(s.xp and s.xp.total), s.start
		local kn = s.xp and num(s.xp.killsN) or 0
		st.killAvg = kn > 0 and num(s.xp.kills) / kn or nil
		if s.money then st.money = num(s.money.income) - num(s.money.spent) end
	else
		st.played, st.gained, st.since = time() - own.start, own.gained, own.start
	end
	st.rate = st.played >= RATE_MIN and st.gained * 3600 / st.played or 0
	st.eta = st.rate > 0 and st.need / st.rate * 3600 or nil
	st.afterQuests = math.max(0, st.need - st.questXP)
	st.etaQuests = st.rate > 0 and st.afterQuests / st.rate * 3600 or nil
	st.kills = st.killAvg and st.killAvg > 0 and math.ceil(st.afterQuests / st.killAvg) or nil
	st.questsLevel = st.questXP > 0 and st.questXP >= st.need
	st.goldRate = (st.money and st.played >= RATE_MIN) and st.money * 3600 / st.played or nil
	local W = LZ.modules.Waypoints
	local way = W and W.enabled and W.Active and W:Active()
	if way then
		local ok, d = pcall(W.Vector, W, way)
		st.way = { name = way.n or "?", dist = ok and d or nil }
	end
	local R = LZ.modules.Race
	if R and R.enabled and R.MyStanding then st.race = R:MyStanding() end
	return st
end


local function n(v) return LZ.Num and LZ.Num(math.floor(v + 0.5)) or tostring(math.floor(v + 0.5)) end
local function pct(v)
	local s = string.format("%.1f %%", v)
	return LZ.lang == "de" and (s:gsub("%.", ",")) or s
end
local function dur(sec)
	if (sec or 0) < 60 then return T("gerade begonnen", "just started") end
	return LZ.Duration(sec)
end

-- the same colors, readable on the light speech bubble
local DARK = { ffffff = "2a1a08", d8d8d8 = "3a2e20", ffd100 = "7a5200", ["6fb6ff"] = "1d5c99", a0a0a0 = "5c5045",
	["8a8a8a"] = "6e6458", ff9933 = "9a4a00", ["9fe0a0"] = "2a6a2a", ff6060 = "992020" }

-- the lines next to the figure: { text, color }
function mod:Lines(st)
	st = st or self:Stats()
	local o, out = self.opt, {}
	local function add(key, text, color) if o[key] then out[#out + 1] = { text = text, color = color, key = key } end end
	if st.atMax then
		add("lLevel", string.format(T("Stufe %d · Höchststufe", "Level %d · max level"), st.level))
	else
		add("lLevel", string.format(T("Stufe %d · %s", "Level %d · %s"), st.level, pct(st.pct)), "ffffff")
		add("lNeed", string.format(T("noch %s EP", "%s XP to go"), n(st.need)), "d8d8d8")
		if st.questN > 0 then
			add("lQuest", string.format(T("+%s EP aus %d Quests%s", "+%s XP from %d quests%s"),
				n(st.questXP), st.questN, st.questUnknown > 0 and " +?" or ""), "ffd100")
		end
		if st.rested > 0 then add("lRested", string.format(T("+%s erholt (%s)", "+%s rested (%s)"), n(st.rested), pct(st.restedPct)), "6fb6ff") end
		if st.rate > 0 then
			add("lRate", string.format(T("%s EP/h", "%s XP/h"), n(st.rate)), "d8d8d8")
		else
			add("lRate", T("EP/h ab 5 Min.", "XP/h after 5 min"), "8a8a8a")
		end
		if st.eta then
			local line = string.format(T("Level in ~%s", "Level in ~%s"), LZ.Duration(st.eta))
			if st.questXP > 0 and st.etaQuests then line = line .. string.format(T(" (mit Quests %s)", " (with quests %s)"), LZ.Duration(st.etaQuests)) end
			add("lEta", line, "d8d8d8")
		end
		if st.kills then add("lKills", string.format(T("~%d Gegner bis Stufe %d", "~%d enemies to level %d"), st.kills, st.level + 1), "d8d8d8") end
	end
	if st.goldRate then
		add("lGold", string.format(T("%s Gold/h", "%s gold/h"), LZ.FormatMoney(math.floor(st.goldRate))), st.goldRate >= 0 and "ffd100" or "ff6060")
	end
	if st.way then
		local d = st.way.dist and string.format(T(" · %d m", " · %d yd"), math.floor(st.way.dist + 0.5)) or ""
		add("lWay", string.format(T("Ziel: %s%s", "Target: %s%s"), st.way.name, d), "9fe0a0")
	end
	add("lSession", string.format(T("Sitzung: %s", "Session: %s"), dur(st.played)), "a0a0a0")
	if st.race then
		local r = st.race
		add("lRace", string.format(T("%s: Platz %d/%d", "%s: place %d/%d"), r.name, r.place, r.of), "ff9933")
	end
	for _, l in ipairs(out) do
		l.colored = l.color and LZ.Color(l.color, l.text) or l.text
		l.dark = LZ.Color(DARK[l.color or "ffffff"] or "2a1a08", l.text)
	end
	return out
end

----------------------------------------------------------------------
-- Speech
----------------------------------------------------------------------
local said = {}                  -- once-per-level remarks

function mod:Voice(fig)
	local v = VOICE[(fig or self:Figure()).voice or ""]
	return v and P(v) or nil
end

-- what the mascot says when clicked: the most useful number right now
function mod:Remark(st)
	st = st or self:Stats()
	if st.atMax then return string.format(T("Höchststufe! Seit %s unterwegs.", "Max level! Out here for %s."), dur(st.played)) end
	if st.questsLevel then return T("Gib deine fertigen Quests ab – das reicht schon für die nächste Stufe!", "Turn in your finished quests – that is enough for the next level!") end
	if st.questN > 0 then return string.format(T("%d Quests warten beim Questgeber: +%s EP.", "%d quests wait at the quest giver: +%s XP."), st.questN, n(st.questXP)) end
	if st.kills and st.kills < 200 then return string.format(T("Noch etwa %d Gegner bis Stufe %d.", "About %d more enemies to level %d."), st.kills, st.level + 1) end
	if st.eta then return string.format(T("In ~%s bist du Stufe %d.", "In ~%s you reach level %d."), LZ.Duration(st.eta), st.level + 1) end
	return string.format(T("Noch %s EP bis Stufe %d.", "%s XP to level %d."), n(st.need), st.level + 1)
end

local TIPS = {
	{ "Strg + Mausrad über mir ändert meine Größe.", "Ctrl + mouse wheel over me changes my size." },
	{ "Rechtsklick auf mich: andere Figur, andere Werte, ausblenden im Kampf …", "Right-click me: another figure, other numbers, hide in combat …" },
	{ "Fertige Quests erst abgeben, wenn die Erholung aufgebraucht ist? Erholung gilt nur für Gegner, nicht für Quests.", "Rested XP only counts for enemies, not for quests." },
	{ "/lz rennen – wer ist zuerst auf der nächsten Stufe?", "/lz race – who reaches the next level first?" },
	{ "Ein Klick auf mich und ich sage dir, was gerade am meisten bringt.", "Click me and I tell you what helps most right now." },
}

----------------------------------------------------------------------
-- The figure on the screen: no frame – the model, the numbers in shadowed text, a bubble.
-- The frame that is placed and dragged is the model alone, with a fixed size: numbers that get longer
-- or shorter never move the figure. The text hangs beside it.
----------------------------------------------------------------------
local root, model, textBox, veil, nameFS, bubble, glow
local rows = {}
local MAX_ROWS = #LINES
local STYLE = {
	normal = { model = 96, h = 118, font = "GameFontHighlightSmall", name = "GameFontNormal", row = 13 },
	compact = { model = 70, h = 86, font = "GameFontHighlightSmall", name = "GameFontNormalSmall", row = 12 },
	big = { model = 130, h = 156, font = "GameFontHighlight", name = "GameFontNormalLarge", row = 16 },
}
local BACKDROP_TEMPLATE = _G.BackdropTemplateMixin and "BackdropTemplate" or nil
local BUBBLE_BACKDROP = {
	bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
	edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
	tile = true, tileSize = 16, edgeSize = 12,
	insets = { left = 3, right = 3, top = 3, bottom = 3 },
}
local BASE_ROT = 0.35
-- how long the game's animations take until they are back at rest
local ANIM_TIME = { [60] = 2.0, [64] = 1.8, [65] = 1.8, [66] = 1.9, [67] = 2.4, [68] = 2.6, [69] = 4, [70] = 2.4 }

-- what moves: target alphas, rotation, the current animation, the bubble
local anim = { alpha = 0, textAlpha = 1, t = 0, rot = BASE_ROT, shownRot = nil, animUntil = 0, nextIdle = 0, bubbleT = 0, glowUntil = 0 }

local function style() return STYLE[mod.opt.style] or STYLE.normal end

local function modelLoaded()
	if not model then return false end
	if type(model.GetModelFileID) ~= "function" and type(model.GetModel) ~= "function" then return true end
	local id = call(model.GetModelFileID, model) or call(model.GetModel, model)
	return id ~= nil and id ~= 0 and id ~= ""
end

function mod:Play(name, secs)
	if not model then return end
	local id = ANIM[name] or name
	if anim.current == id and GetTime() < anim.animUntil then return end   -- no restart in the middle
	call(model.SetAnimation, model, id)
	anim.current = id
	anim.animUntil = GetTime() + (secs or ANIM_TIME[id] or 2)
end

local function camera(fig)
	local full = mod.opt.view == "full"
	call(model.SetPortraitZoom, model, full and 0 or (fig.zoom or 0.55))
	call(model.SetCamDistanceScale, model, full and (fig.cam or 1.1) or 1)
	call(model.SetRotation, model, anim.rot)
	anim.shownRot = anim.rot
end

function mod:ApplyFigure()
	if not model then return end
	local fig = self:Figure()
	self.shownFigure = fig
	self.modelFallback = nil
	call(model.ClearModel, model)
	if fig.unit then call(model.SetUnit, model, fig.unit) else call(model.SetCreature, model, fig.npc) end
	camera(fig)
	if nameFS then nameFS:SetText(P(fig.name)) end
	-- the client may need a moment for a creature it has not seen; it is not asked again (that would
	-- reload the model and make it jump) – after 5 seconds without a model: your own character
	if fig.unit then return end
	local waited, wasLoaded = 0, modelLoaded()
	local function check()
		if not model or self.shownFigure ~= fig then return end
		if modelLoaded() then
			if not wasLoaded then camera(fig) end
			return
		end
		waited = waited + 1
		if waited == 3 then call(model.SetCreature, model, fig.npc) end
		if waited < 5 then
			LZ.After(1, function() LZ:Safe(check) end)
		else
			self.modelFallback = true
			call(model.SetUnit, model, "player")
			camera({})
		end
	end
	LZ.After(1, function() LZ:Safe(check) end)
end

local function shadow(fs)
	if fs.SetShadowOffset then fs:SetShadowOffset(1, -1) end
	if fs.SetShadowColor then fs:SetShadowColor(0, 0, 0, 1) end
end

local function buildBubble()
	bubble = CreateFrame("Frame", nil, root, BACKDROP_TEMPLATE)
	if bubble.SetBackdrop then
		bubble:SetBackdrop(BUBBLE_BACKDROP)
		if bubble.SetBackdropColor then bubble:SetBackdropColor(1, 0.97, 0.88, 0.96) end
		if bubble.SetBackdropBorderColor then bubble:SetBackdropBorderColor(0.55, 0.45, 0.3, 1) end
	end
	bubble:SetFrameStrata("MEDIUM")
	bubble:SetWidth(210)
	local text = bubble:CreateFontString(nil, "OVERLAY", "GameFontBlackSmall")
	text:SetPoint("TOPLEFT", 10, -8)
	text:SetPoint("TOPRIGHT", -10, -8)
	text:SetJustifyH("LEFT")
	if text.SetTextColor then text:SetTextColor(0.15, 0.1, 0.05) end
	if text.SetSpacing then text:SetSpacing(2) end
	bubble.text = text
	local tail = bubble:CreateTexture(nil, "ARTWORK")
	tail:SetSize(12, 12)
	tail:SetTexture("Interface\\Tooltips\\UI-Tooltip-Background")
	if tail.SetVertexColor then tail:SetVertexColor(1, 0.97, 0.88, 0.96) end
	if tail.SetRotation then pcall(tail.SetRotation, tail, math.pi / 4) end
	bubble.tail = tail
	bubble:EnableMouse(true)
	bubble:SetScript("OnMouseUp", function() mod:Hush() end)
	bubble:Hide()
end

-- the hint in the tooltip, depending on what a click does
local function hint()
	return mod.opt.bubbleClick
		and T("Klick: Werte · Rechtsklick: Einstellungen · Strg+Mausrad: Größe · Ziehen: verschieben",
			"Click: numbers · Right-click: settings · Ctrl+wheel: size · Drag: move")
		or T("Klick: was gibt's? · Rechtsklick: Einstellungen · Strg+Mausrad: Größe · Ziehen: verschieben",
			"Click: what's up? · Right-click: settings · Ctrl+wheel: size · Drag: move")
end

local function build()
	if root then return root end
	root = CreateFrame("Button", "LeeroylinkMascot", UIParent)
	root:SetSize(STYLE.normal.model, STYLE.normal.h)
	root:SetFrameStrata("MEDIUM")
	root:SetClampedToScreen(true)
	root:SetMovable(true)
	root:EnableMouse(true)
	root:RegisterForDrag("LeftButton")
	root:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	if root.EnableMouseWheel then root:EnableMouseWheel(true) end
	root:SetScript("OnDragStart", function(f) if not mod.opt.lock then f:StartMoving() end end)
	root:SetScript("OnDragStop", function(f)
		f:StopMovingOrSizing()
		local point, _, rel, x, y = f:GetPoint(1)
		mod.opt.pos = { point, rel, x, y }
	end)
	root:SetScript("OnClick", function(_, btn)
		if btn == "RightButton" then LZ:Safe(mod.OpenMenu, mod, root)
		elseif mod.opt.bubbleClick then LZ:Safe(mod.ToggleInfo, mod, "click")
		else LZ:Safe(mod.Say, mod, mod:Remark(), true, "talk") end
	end)
	root:SetScript("OnMouseWheel", function(_, delta)
		if call(G("IsControlKeyDown")) then mod:SetScale((tonumber(mod.opt.scale) or 1) + delta * 0.1) end
	end)
	root:SetScript("OnEnter", function(f)
		anim.hover = true
		if mod.opt.bubbleHover then
			LZ:Safe(mod.ShowInfo, mod, "hover")
			return
		end
		local tip = _G.GameTooltip
		if not tip then return end
		tip:SetOwner(f, "ANCHOR_TOP")
		tip:AddLine(P(mod:Figure().name), 1, 0.82, 0)
		local st = mod.last or mod:Stats()
		if mod.opt.textMode == "never" then
			for _, l in ipairs(mod:Lines(st)) do tip:AddLine(l.colored) end
		end
		for _, t in ipairs(st.questTitles or {}) do tip:AddLine("- " .. t, 0.8, 0.8, 0.8) end
		tip:AddLine(hint(), 0.6, 0.6, 0.6, true)
		tip:Show()
	end)
	root:SetScript("OnLeave", function()
		anim.hover = false
		if _G.GameTooltip then GameTooltip:Hide() end
		if bubble and bubble.kind == "info" and bubble.by == "hover" then mod:FadeBubble() end
	end)

	glow = root:CreateTexture(nil, "BACKGROUND")
	glow:SetTexture("Interface\\Cooldown\\star4")
	if glow.SetBlendMode then glow:SetBlendMode("ADD") end
	glow:SetAlpha(0)

	model = CreateFrame("PlayerModel", nil, root)
	model:SetAllPoints(root)
	glow:SetPoint("CENTER", model, "CENTER", 0, 0)

	textBox = CreateFrame("Frame", nil, root)
	veil = textBox:CreateTexture(nil, "BACKGROUND")
	veil:SetAllPoints()
	veil:SetTexture("Interface\\Buttons\\WHITE8X8")
	if veil.SetVertexColor then veil:SetVertexColor(0, 0, 0, 0.45) end
	nameFS = textBox:CreateFontString(nil, "OVERLAY", "GameFontNormal")
	shadow(nameFS)
	for i = 1, MAX_ROWS do
		local fs = textBox:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
		shadow(fs)
		if fs.SetWordWrap then fs:SetWordWrap(false) end
		rows[i] = fs
	end
	buildBubble()
	root:SetScript("OnUpdate", function(_, elapsed) mod:Animate(elapsed) end)
	mod:Layout()
	mod:Place()
	mod:ApplyFigure()
	return root
end

-- puts model, name, rows and bubble in place. Anchors and sizes only change with the style or the side;
-- every refresh just writes the numbers.
local layoutKey
function mod:Layout(list)
	if not root then return end
	local s = style()
	local right = self.opt.side == "right"
	local key = (self.opt.style or "") .. ":" .. (self.opt.side or "")
	if key ~= layoutKey then
		layoutKey = key
		root:SetSize(s.model, s.h)
		glow:SetSize(s.model * 1.6, s.model * 1.6)
		nameFS:SetFontObject(_G[s.name] or _G.GameFontNormal)
		nameFS:ClearAllPoints()
		nameFS:SetPoint(right and "TOPRIGHT" or "TOPLEFT", textBox, right and "TOPRIGHT" or "TOPLEFT", right and -6 or 6, -4)
		nameFS:SetJustifyH(right and "RIGHT" or "LEFT")
		for i = 1, MAX_ROWS do
			local fs = rows[i]
			fs:SetFontObject(_G[s.font] or _G.GameFontHighlightSmall)
			fs:ClearAllPoints()
			fs:SetPoint(right and "TOPRIGHT" or "TOPLEFT", textBox, right and "TOPRIGHT" or "TOPLEFT", right and -6 or 6, -6 - s.row - (i - 1) * s.row)
			fs:SetJustifyH(right and "RIGHT" or "LEFT")
		end
		bubble:ClearAllPoints()
		bubble:SetPoint(right and "BOTTOMRIGHT" or "BOTTOMLEFT", root, right and "TOPRIGHT" or "TOPLEFT", right and 10 or -10, -10)
		bubble.tail:ClearAllPoints()
		bubble.tail:SetPoint("TOP", bubble, right and "BOTTOMRIGHT" or "BOTTOMLEFT", right and -(s.model / 2 + 10) or (s.model / 2 + 10), 6)
		self.textW = nil
	end
	local widest = nameFS.GetStringWidth and (nameFS:GetStringWidth() or 0) or 0
	list = list or {}
	for i = 1, MAX_ROWS do
		local fs = rows[i]
		if list[i] then
			fs:SetText(list[i].colored)
			fs:Show()
			local w = fs.GetStringWidth and (fs:GetStringWidth() or 0) or 0
			if w > widest then widest = w end
		else
			fs:SetText("")
			fs:Hide()
		end
	end
	-- the box only grows while shown, so the veil does not twitch with every number
	local textW = math.max(110, math.min(320, widest + 14))
	if self.textW and textW < self.textW and textW > self.textW - 30 then textW = self.textW end
	self.textW = textW
	local textH = 10 + s.row * (#list + 1)
	textBox:ClearAllPoints()
	textBox:SetSize(textW, textH)
	textBox:SetPoint(right and "BOTTOMRIGHT" or "BOTTOMLEFT", root, right and "BOTTOMLEFT" or "BOTTOMRIGHT", right and 2 or -2, math.max(4, (s.h - textH) / 2))
	textBox:SetShown(self.opt.textMode ~= "never")
	veil:SetShown(self.opt.backdrop and true or false)
end

function mod:Place()
	if not root then return end
	root:ClearAllPoints()
	local pos = self.opt.pos
	if type(pos) == "table" and pos[1] then
		root:SetPoint(pos[1], UIParent, pos[2] or pos[1], pos[3] or 0, pos[4] or 0)
	else
		root:SetPoint("BOTTOMRIGHT", UIParent, "BOTTOMRIGHT", -340, 150)
	end
	call(root.SetScale, root, math.max(0.5, math.min(2, tonumber(self.opt.scale) or 1)))
end

function mod:SetScale(v)
	self.opt.scale = math.floor(math.max(0.5, math.min(2, v)) * 10 + 0.5) / 10
	self:Place()
	return self.opt.scale
end

-- why it is hidden right now (nil = it shows)
function mod:HiddenBy(st)
	if not (self.enabled and self.opt.window) then return "off" end
	if st.atMax and not self.opt.maxLevel then return "max" end
	if self.opt.hideCombat and (call(G("InCombatLockdown")) or call(G("UnitAffectingCombat"), "player")) then return "combat" end
	if self.opt.hideInstance then
		local inside, kind = call(G("IsInInstance"))
		if inside and (kind == "party" or kind == "raid") then return "instance" end
	end
	if self.opt.hideGroup and (call(G("IsInGroup")) or call(G("IsInRaid"))) then return "group" end
	return nil
end

function mod:ShouldShow(st) return self:HiddenBy(st or self.last or self:Stats()) == nil end

function mod:Refresh()
	local st = self:Stats()
	self.last = st
	self.hiddenBy = self:HiddenBy(st)
	if self.hiddenBy and self.showUntil and GetTime() < self.showUntil then self.hiddenBy = nil end
	if self.hiddenBy then
		if root and root:IsShown() then anim.target = 0 end   -- fades out, then hides
		self:UpdateBlizzardBar()
		return
	end
	build()
	self.rows = self:Lines(st)
	self:Layout(self.rows)
	if bubble.kind == "info" and bubble:IsShown() then self:FillInfo(st) end
	if not root:IsShown() then anim.alpha = 0 end
	anim.target = tonumber(self.opt.alpha) or 1
	root:Show()
	self:UpdateBlizzardBar()
end

-- every frame: fading, the numbers on mouse-over, turning, gestures, the bubble
function mod:Animate(elapsed)
	elapsed = math.min(elapsed or 0, 0.1)
	anim.t = anim.t + elapsed
	local now = GetTime()
	-- fade the whole figure
	local target = anim.target or 1
	if anim.alpha ~= target then
		local step = elapsed * 3
		anim.alpha = anim.alpha < target and math.min(target, anim.alpha + step) or math.max(target, anim.alpha - step)
		root:SetAlpha(anim.alpha)
		if anim.alpha <= 0 and target <= 0 then root:Hide() return end
	end
	-- numbers beside the figure only on mouse-over
	local tt = (self.opt.textMode ~= "hover" or anim.hover) and 1 or 0
	if anim.textAlpha ~= tt then
		anim.textAlpha = tt > anim.textAlpha and math.min(1, anim.textAlpha + elapsed * 4) or math.max(0, anim.textAlpha - elapsed * 2)
		textBox:SetAlpha(anim.textAlpha)
	end
	-- turning: to the mouse while it is over the figure, a slow sway if wanted, else standing still.
	-- Eased and only written when it really changes – no jitter from tiny steps.
	local rot = BASE_ROT
	if self.opt.follow and anim.hover then
		local scale = (root.GetEffectiveScale and root:GetEffectiveScale()) or 1
		local cx = call(G("GetCursorPosition"))
		local mx = root.GetCenter and root:GetCenter()
		if cx and mx then
			local d = cx / scale - mx
			if math.abs(d) < 12 then d = 0 end                 -- dead zone in the middle
			rot = BASE_ROT + math.max(-0.7, math.min(0.7, d / 220))
		end
	elseif self.opt.sway then
		rot = BASE_ROT + math.sin(anim.t * 0.35) * 0.08
	end
	anim.rot = anim.rot + (rot - anim.rot) * math.min(1, elapsed * 2.5)
	if not anim.shownRot or math.abs(anim.rot - anim.shownRot) > 0.004 then
		anim.shownRot = anim.rot
		call(model.SetRotation, model, anim.rot)
	end
	-- gestures: back to standing when done; now and then one by itself
	if anim.current and anim.current ~= 0 and now >= anim.animUntil then
		call(model.SetAnimation, model, 0)
		anim.current = 0
	end
	if self.opt.anim and now >= anim.nextIdle then
		if anim.nextIdle > 0 and (anim.current or 0) == 0 and not (bubble and bubble:IsShown()) then
			self:Play(({ "talk", "laugh", "bow" })[math.random(3)])
		end
		anim.nextIdle = now + 60 + math.random() * 60
	end
	-- level-up glow
	if anim.glowUntil > now then
		anim.glowOn = true
		glow:SetAlpha(0.35 + 0.35 * math.sin(anim.t * 5))
	elseif anim.glowOn then
		anim.glowOn = nil
		glow:SetAlpha(0)
	end
	-- bubble: fades in, stays, fades out (no scaling – that made it wobble)
	if bubble:IsShown() then
		anim.bubbleT = anim.bubbleT + elapsed
		local a = math.min(1, anim.bubbleT * 7)
		if anim.bubbleOut and now >= anim.bubbleOut then a = math.max(0, 1 - (now - anim.bubbleOut) * 3) end
		if a ~= anim.bubbleA then anim.bubbleA = a; bubble:SetAlpha(a) end
		if a <= 0 and anim.bubbleOut and now > anim.bubbleOut then
			bubble:Hide(); bubble.kind = nil
			self:NextInQueue()
		end
	end
end

----------------------------------------------------------------------
-- Speech bubble
----------------------------------------------------------------------
function mod:Hush()
	if bubble then bubble:Hide(); bubble.kind = nil end
	if model and (anim.current or 0) ~= 0 then call(model.SetAnimation, model, 0); anim.current = 0 end
end

function mod:FadeBubble()
	if bubble and bubble:IsShown() then anim.bubbleOut = math.min(anim.bubbleOut or math.huge, GetTime()) end
end

local function openBubble(text, kind, width, secs)
	bubble.kind = kind
	bubble:SetWidth(width or 210)
	bubble.text:SetText(text)
	bubble:SetHeight((bubble.text:GetStringHeight() or 12) + 18)
	local fresh = not bubble:IsShown()
	anim.bubbleOut = secs and (GetTime() + secs) or nil
	if fresh then anim.bubbleT, anim.bubbleA = 0, nil; bubble:SetAlpha(0) else anim.bubbleT = 1 end
	bubble:Show()
end

-- what still waits to be said while a bubble is up (several things at once: one after the other)
local queue = {}
local QUEUE_MAX = 5

function mod:NextInQueue()
	local nxt = table.remove(queue, 1)
	if nxt then self:Speak(nxt.text, nxt.gesture) end
end

function mod:Speak(text, gesture)
	build()
	if not root:IsShown() then self:Refresh() end
	local voice = self:Voice()
	local shown = (voice and math.random(3) == 1) and (voice .. " " .. text) or text
	openBubble(shown, "say", 220, math.max(5, math.min(12, #shown / 12)) * (#queue > 0 and 0.8 or 1))
	self:Play(gesture or "talk")
end

-- is the mascot on the screen right now (so a bubble would be seen)?
function mod:Visible()
	local st = self.last or self:Stats()
	return self.enabled and self:HiddenBy(st) == nil and root ~= nil and root:IsShown() and (anim.target or 1) > 0
end

-- text; force: right away and also when bubbles are off; gesture: an animation name.
-- Returns true when it will be said (now or after what is being said).
function mod:Say(text, force, gesture)
	if not text or text == "" then return false end
	if not force and not self.opt.bubbles then return false end
	self.lastSaid = text
	local st = self.last or self:Stats()
	if self:HiddenBy(st) and not (self.showUntil and GetTime() < self.showUntil) then
		if force then self:Print(text) end
		return false
	end
	build()
	local busy = bubble.kind == "say" and bubble:IsShown() and not (anim.bubbleOut and GetTime() >= anim.bubbleOut)
	if busy and not force then
		for _, q in ipairs(queue) do if q.text == text then return true end end
		if #queue >= QUEUE_MAX then table.remove(queue, 1) end
		queue[#queue + 1] = { text = text, gesture = gesture }
		return true
	end
	self:Speak(text, gesture)
	return true
end

function mod:QueueLength() return #queue end

-- shows the figure for a moment even where it would hide (a screenshot of the level-up)
function mod:ShowFor(secs)
	self.showUntil = GetTime() + (secs or 4)
	build()
	self.rows = self:Lines(self.last or self:Stats())
	self:Layout(self.rows)
	anim.target = tonumber(self.opt.alpha) or 1
	anim.alpha = anim.target
	root:SetAlpha(anim.alpha)
	root:Show()
	LZ.After((secs or 4) + 0.1, function() LZ:Safe(mod.Refresh, mod) end)
end

-- the numbers in the bubble (mouse-over or click)
function mod:FillInfo(st)
	st = st or self.last or self:Stats()
	local out = { LZ.Color("7a5200", P(self:Figure().name)) }
	for _, l in ipairs(self:Lines(st)) do out[#out + 1] = l.dark end
	if #(st.questTitles or {}) > 0 then
		for _, t in ipairs(st.questTitles) do out[#out + 1] = LZ.Color("6e6458", "- " .. t) end
	end
	bubble.text:SetText(table.concat(out, "\n"))
	bubble:SetHeight((bubble.text:GetStringHeight() or 12) + 18)
	self.infoText = table.concat(out, "\n")
end

function mod:ShowInfo(by)
	local st = self.last or self:Stats()
	if self:HiddenBy(st) then return false end
	build()
	if bubble.kind == "say" and bubble:IsShown() and not (anim.bubbleOut and GetTime() >= anim.bubbleOut) then
		if by == "hover" then return false end      -- an event bubble stays; the click asks on purpose
	end
	openBubble("", "info", 230, by == "click" and 12 or nil)
	bubble.by = by
	self:FillInfo(st)
	return true
end

function mod:ToggleInfo(by)
	local open = bubble and bubble.kind == "info" and bubble:IsShown() and not (anim.bubbleOut and GetTime() >= anim.bubbleOut)
	if open then
		if bubble.by == "hover" then
			-- shown by the mouse already: the click keeps it for a while
			bubble.by, anim.bubbleOut = by, GetTime() + 12
			return true
		end
		self:FadeBubble()
		return false
	end
	return self:ShowInfo(by)
end

-- what the bubble shows right now: "say", "info" or nil
function mod:BubbleKind()
	if bubble and bubble:IsShown() then return bubble.kind end
end

function mod:Celebrate()
	anim.glowUntil = GetTime() + 2.5
	self:Play("cheer")
end

----------------------------------------------------------------------
-- Blizzard's experience bar
----------------------------------------------------------------------
local blizzHooked = false
function mod:UpdateBlizzardBar()
	local bar = G("MainMenuExpBar")
	if type(bar) ~= "table" then return end
	if self.enabled and self.opt.hideBlizzard then
		if not blizzHooked and bar.HookScript then
			blizzHooked = true
			bar:HookScript("OnShow", function(b) if mod.enabled and mod.opt.hideBlizzard then b:Hide() end end)
		end
		if bar:IsShown() and not call(G("InCombatLockdown")) then bar:Hide() end
		self.blizzHidden = true
	elseif self.blizzHidden then
		self.blizzHidden = nil
		local st = self.last
		if not (st and st.atMax) and not call(G("InCombatLockdown")) then bar:Show() end
	end
end

----------------------------------------------------------------------
-- Menu (right-click)
----------------------------------------------------------------------
function mod:MenuTree()
	local o = self.opt
	local function refresh() mod:Refresh() end
	local function check(key, label, after)
		return { text = P(label), checked = o[key] and true or false, isOn = function() return mod.opt[key] and true or false end, keep = true,
			fn = function() mod.opt[key] = not mod.opt[key]; LZ:Safe(after or refresh) end }
	end
	local function radio(key, value, label, after)
		return { text = P(label), radio = true, checked = o[key] == value, isOn = function() return mod.opt[key] == value end,
			fn = function() mod.opt[key] = value; LZ:Safe(after or refresh) end }
	end
	local function figure(f)
		local key = f.key
		return { text = P(f.name), radio = true, checked = o.figure == key, isOn = function() return mod.opt.figure == key end,
			fn = function() mod:SetFigure(key) end }
	end
	local figs = {}
	for _, f in ipairs(self.FIGURES) do if not f.group then figs[#figs + 1] = figure(f) end end
	figs[#figs + 1] = { sep = true }
	for _, g in ipairs(self.GROUPS) do
		local kids = {}
		for _, f in ipairs(self.FIGURES) do if f.group == g.key then kids[#kids + 1] = figure(f) end end
		figs[#figs + 1] = { text = P(g.name), children = kids }
	end
	local lines = {
		radio("textMode", "always", { "Neben der Figur: immer", "Beside the figure: always" }),
		radio("textMode", "hover", { "Neben der Figur: beim Drüberfahren", "Beside the figure: on mouse-over" }),
		radio("textMode", "never", { "Nicht neben der Figur", "Not beside the figure" }),
		{ sep = true },
		check("bubbleHover", { "Als Sprechblase beim Drüberfahren", "As a speech bubble on mouse-over" }),
		check("bubbleClick", { "Als Sprechblase beim Klick", "As a speech bubble on click" }),
		{ sep = true },
	}
	for _, l in ipairs(LINES) do lines[#lines + 1] = check(l.key, l.label) end
	local sizes = {}
	for _, v in ipairs({ 0.6, 0.8, 1, 1.2, 1.5, 2 }) do
		sizes[#sizes + 1] = radio("scale", v, { string.format("%d %%", v * 100), string.format("%d %%", v * 100) }, function() mod:Place() end)
	end
	local alphas = {}
	for _, v in ipairs({ 1, 0.8, 0.6, 0.4 }) do
		alphas[#alphas + 1] = radio("alpha", v, { string.format("%d %%", v * 100), string.format("%d %%", v * 100) })
	end
	local function relook() mod:ApplyFigure(); mod:Refresh() end
	local tree = {
		{ text = T("Figur", "Figure"), children = figs },
		{ text = T("Werte", "Numbers"), children = lines },
		{ text = T("Darstellung", "Look"), children = {
			radio("style", "normal", { "Normal", "Normal" }),
			radio("style", "compact", { "Kompakt", "Compact" }),
			radio("style", "big", { "Groß", "Large" }),
			{ sep = true },
			radio("side", "left", { "Figur links", "Figure on the left" }),
			radio("side", "right", { "Figur rechts", "Figure on the right" }),
			{ sep = true },
			radio("view", "portrait", { "Porträt", "Portrait" }, relook),
			radio("view", "full", { "Ganze Figur", "Whole figure" }, relook),
			{ sep = true },
			check("backdrop", { "Dunkler Schleier hinter den Werten", "Dark veil behind the numbers" }),
		} },
		{ text = T("Größe", "Size"), children = sizes },
		{ text = T("Ein- und Ausblenden", "Show and hide"), children = {
			check("hideCombat", { "Im Kampf ausblenden", "Hide in combat" }),
			check("hideInstance", { "In Dungeons und Schlachtzügen ausblenden", "Hide in dungeons and raids" }),
			check("hideGroup", { "In Gruppen ausblenden", "Hide in groups" }),
			check("maxLevel", { "Auch auf Höchststufe zeigen", "Show at max level too" }),
			{ sep = true },
			{ text = T("Deckkraft", "Opacity"), children = alphas },
		} },
		{ text = T("Bewegung und Sprache", "Motion and speech"), children = {
			check("anim", { "Gesten (winkt, jubelt, verbeugt sich)", "Gestures (waves, cheers, bows)" }),
			check("sway", { "Wippt leicht hin und her", "Sways gently" }),
			check("follow", { "Dreht sich zur Maus", "Turns to the mouse" }),
			check("bubbles", { "Sprechblasen bei Ereignissen", "Speech bubbles when something happens" }),
			check("chatty", { "Gesprächig (ab und zu ein Tipp)", "Chatty (a tip now and then)" }),
		} },
		{ sep = true },
	}
	-- other modules add their entries at the top (questions, hints, review …)
	local extra = {}
	for _, fn in ipairs(self.menuParts or {}) do
		local ok, part = pcall(fn)
		if ok and type(part) == "table" then for _, e in ipairs(part) do extra[#extra + 1] = e end end
	end
	if #extra > 0 then
		for i = #extra, 1, -1 do table.insert(tree, 1, extra[i]) end
		table.insert(tree, #extra + 1, { sep = true })
	end
	local R = LZ.modules.Race
	if R and R.enabled and R.ShowWindow then
		tree[#tree + 1] = { text = T("Levelrennen …", "Level races …"), fn = function() R:ShowWindow() end }
	end
	tree[#tree + 1] = check("lock", { "Festsetzen", "Lock" })
	tree[#tree + 1] = { text = T("Position und Größe zurücksetzen", "Reset position and size"), fn = function()
		mod.opt.pos, mod.opt.scale = nil, 1
		mod:Place()
	end }
	tree[#tree + 1] = { text = T("Ausblenden (/lz maskottchen holt es zurück)", "Hide (/lz mascot brings it back)"), fn = function()
		mod.opt.window = false
		mod:Refresh()
	end }
	return tree
end

-- fn() returns menu entries for the top of the menu
function mod:AddMenuPart(fn)
	self.menuParts = self.menuParts or {}
	self.menuParts[#self.menuParts + 1] = fn
end

function mod:OpenMenu(anchor)
	if LZ.Skin.Menu("LeeroylinkMascotMenu", anchor, P(self.title), self:MenuTree()) then return true end
	self:Print(T("Figur: /lz maskottchen figur <Name>; Liste: /lz maskottchen figuren", "Figure: /lz mascot figure <name>; list: /lz mascot figures"))
	return false
end

function mod:SetFigure(key)
	self.opt.figure = key
	if key == "random" then randomPick = nil end
	self.opt.window = true
	self:ApplyFigure()
	self:Refresh()
	self:Say(string.format(T("Ich bin jetzt %s.", "I'm %s now."), P(self:Figure().name)), true, "wave")
end

----------------------------------------------------------------------
-- Events: refresh and remarks
----------------------------------------------------------------------
local ticker
local prev = {}

local function remember(st)
	prev.level, prev.questN, prev.rested, prev.hour = st.level, st.questN, st.rested, math.floor(st.played / 3600)
	prev.questTitles = {}
	for _, t in ipairs(st.questTitles) do prev.questTitles[t] = true end
end

-- what changed since the last look, as remarks
function mod:Notice()
	local st = self:Stats()
	if prev.level == nil then remember(st) return end
	if st.level > prev.level then
		self:Celebrate()
		self:Say(string.format(T("Stufe %d! Weiter so.", "Level %d! Keep it up."), st.level), false, "cheer")
	elseif st.questN > prev.questN then
		for _, t in ipairs(st.questTitles) do
			if not prev.questTitles[t] then
				self:Say(string.format(T("„%s“ ist fertig – zurück zum Questgeber!", "\"%s\" is done – back to the quest giver!"), t), false, "exclaim")
				break
			end
		end
	end
	if st.questsLevel and not said["q" .. st.level] then
		said["q" .. st.level] = true
		LZ.After(6, function() mod:Say(T("Deine fertigen Quests reichen für die nächste Stufe!", "Your finished quests are enough for the next level!"), false, "exclaim") end)
	end
	if prev.rested > 0 and st.rested == 0 and not st.atMax then
		self:Say(T("Die Erholung ist aufgebraucht – ab jetzt gibt's normale EP.", "Rested XP is used up – normal XP from here on."))
	end
	if not st.atMax and st.pct >= 90 and not said["n" .. st.level] then
		said["n" .. st.level] = true
		self:Say(string.format(T("Fast geschafft: noch %s EP bis Stufe %d.", "Almost there: %s XP to level %d."), n(st.need), st.level + 1))
	end
	local hour = math.floor(st.played / 3600)
	if hour > (prev.hour or 0) and hour > 0 then
		self:Say(string.format(T("Schon %d Std. dabei – %s EP pro Stunde.", "%d h in – %s XP per hour."), hour, n(st.rate)))
	end
	if self.opt.chatty and GetTime() >= (self.nextTip or 0) then
		if self.nextTip then
			local tip = math.random(3) == 1 and P(TIPS[math.random(#TIPS)]) or self:Remark(st)
			self:Say(tip)
		end
		self.nextTip = GetTime() + 480 + math.random(240)
	end
	remember(st)
end

local pending = false
local function soon()
	if pending then return end
	pending = true
	LZ.After(0.5, function()
		pending = false
		if mod.enabled then LZ:Safe(mod.Notice, mod); LZ:Safe(mod.Refresh, mod) end
	end)
end

mod:Event("PLAYER_XP_UPDATE", function(_, _, unit)
	if unit and unit ~= "player" then return end
	local cur, max = num(call(G("UnitXP"), "player")), num(call(G("UnitXPMax"), "player"))
	if own.xp then
		own.gained = own.gained + ((max == own.xpMax and cur >= own.xp) and (cur - own.xp) or ((own.xpMax - own.xp) + cur))
	end
	own.xp, own.xpMax = cur, max
	soon()
end)
for _, ev in ipairs({ "PLAYER_LEVEL_UP", "QUEST_LOG_UPDATE", "UPDATE_EXHAUSTION", "PLAYER_UPDATE_RESTING",
	"PLAYER_REGEN_DISABLED", "PLAYER_REGEN_ENABLED", "GROUP_ROSTER_UPDATE", "ZONE_CHANGED_NEW_AREA", "PLAYER_ENTERING_WORLD" }) do
	mod:Event(ev, function() soon() end)
end

LZ.Listen("RaceNews", function(text, gesture) if mod.enabled then mod:Say(text, false, gesture or "exclaim") end end)

function mod:OnEnable()
	local o = self.opt
	if o.hover ~= nil then                       -- 0.14.1: "numbers only on mouse-over"
		if o.hover then o.textMode = "hover" end
		o.hover = nil
	end
	if o.style == "figure" then                  -- 0.14.1: "figure only, numbers in the tooltip"
		o.style, o.textMode = "normal", "never"
	end
	own.xp, own.xpMax = num(call(G("UnitXP"), "player")), num(call(G("UnitXPMax"), "player"))
	self:Refresh()
	if not ticker and _G.C_Timer and C_Timer.NewTicker then
		ticker = C_Timer.NewTicker(5, function() if mod.enabled then LZ:Safe(mod.Refresh, mod); LZ:Safe(mod.Notice, mod) end end)
	end
	LZ.After(6, function()
		if not mod.enabled then return end
		local st = mod:Stats()
		remember(st)
		if st.atMax then return end
		mod:Say(string.format(T("Willkommen zurück! Noch %s EP bis Stufe %d.", "Welcome back! %s XP to level %d."), n(st.need), st.level + 1), false, "wave")
	end)
end

function mod:OnDisable()
	if root then root:Hide() end
	self:UpdateBlizzardBar()
end

----------------------------------------------------------------------
-- Page and command
----------------------------------------------------------------------
function mod:Summary()
	local st = self:Stats()
	if st.atMax then return string.format(T("Stufe %d", "Level %d"), st.level) end
	return string.format(T("Stufe %d · %s · %s EP/h", "Level %d · %s · %s XP/h"), st.level, pct(st.pct), n(st.rate))
end

function mod:Report()
	local st = self:Stats()
	local out = { LZ.Color("ffd100", P(self:Figure().name)) }
	for _, l in ipairs(self:Lines(st)) do out[#out + 1] = l.colored end
	out[#out + 1] = ""
	out[#out + 1] = T("Rechtsklick auf die Figur: Figur, Werte, Darstellung, Größe, Ein- und Ausblenden. Strg+Mausrad: Größe.",
		"Right-click the figure: figure, numbers, look, size, show and hide. Ctrl+mouse wheel: size.")
	out[#out + 1] = T("Befehle: /lz maskottchen [an|aus|figur <Name|NPC-ID>|figuren|größe <0.5–2>|sperren|entsperren|zurücksetzen]",
		"Commands: /lz mascot [on|off|figure <name|NPC ID>|figures|size <0.5–2>|lock|unlock|reset]")
	return table.concat(out, "\n")
end

mod:Command({ "maskottchen", "mascot" }, function(self, rest)
	local cmd, arg = LZ.Trim(rest):match("^(%S*)%s*(.-)$")
	cmd = (cmd or ""):lower()
	if cmd == "" then
		self.opt.window = not self.opt.window
	elseif cmd == "an" or cmd == "on" or cmd == "zeigen" or cmd == "show" then
		self.opt.window = true
	elseif cmd == "aus" or cmd == "off" or cmd == "verstecken" or cmd == "hide" then
		self.opt.window = false
	elseif cmd == "figuren" or cmd == "figures" then
		for _, f in ipairs(self.FIGURES) do self:Print(f.key .. " – " .. P(f.name)) end
		self:Print(T("Oder eine NPC-ID: /lz maskottchen figur 448", "Or an NPC ID: /lz mascot figure 448"))
		return
	elseif cmd == "figur" or cmd == "figure" then
		local key = self:FindFigure(arg)
		if not key then self:Print(T("Unbekannte Figur – /lz maskottchen figuren", "Unknown figure – /lz mascot figures")) return end
		self:SetFigure(key)
		return
	elseif cmd:match("^gr") or cmd == "size" or cmd == "scale" then        -- größe; umlauts may not survive lower()
		local v = tonumber(((arg or ""):gsub(",", ".")))
		if not v then self:Print(T("Größe zwischen 0.5 und 2, z. B. /lz maskottchen größe 1.2", "Size between 0.5 and 2, e.g. /lz mascot size 1.2")) return end
		self:SetScale(v)
	elseif cmd == "sperren" or cmd == "lock" then
		self.opt.lock = true
	elseif cmd == "entsperren" or cmd == "unlock" then
		self.opt.lock = false
	elseif cmd:match("^zur") or cmd == "reset" then
		self.opt.pos, self.opt.scale = nil, 1
		self:Place()
	elseif cmd == "sag" or cmd == "say" then
		self:Say(self:Remark(), true)
		return
	else
		self:Print(self:Report())
		return
	end
	self:Refresh()
end, { "maskottchen", "Maskottchen mit Levelwerten (figur, größe, sperren …)", "mascot with leveling numbers (figure, size, lock …)" })
