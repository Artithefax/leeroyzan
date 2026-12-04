-- QuestGuide: the quest companion. Shows where a quest belongs in its quest chain and what
-- the next quests ask for and give. It does not open by itself: it extends the quest log
-- (the game's classic one, the one attached to the map) and the quest giver's window with a
-- tab "Questreihe"; a click opens the companion docked beside that window, and it closes
-- with it. No other addon is needed.
--
-- Data: Quests.lua (LeeroylinkQuests), written by Leeroyzan from QuestieDB, with the
-- rewards from the cMaNGOS game database (Classic). It lives in the load-on-demand addon
-- Leeroylink_Quests (also written by Leeroyzan) and is only loaded when it is needed for the
-- first time – a session without quest windows does not keep several MB of quest data. What a character actually sees at a
-- quest giver or in the quest log wins (global.questRewards) – for all characters.
local ADDON, LZ = ...
local T, P, C = LZ.T, LZ.P, LZ.C

local mod = LZ:NewModule("QuestGuide", {
	group = "link",
	title = { "Questbegleiter", "Quest companion" },
	desc = {
		"Erweitert das Questlog und das Fenster des Questgebers um den Reiter „Questreihe“: zu welcher Questreihe eine Quest gehört und was die Folgequests verlangen und bringen. Die Questdaten schreibt Leeroyzan aus QuestieDB; Belohnungen merkt sich jeder Charakter, sobald er sie sieht.",
		"Adds a tab \"Quest chain\" to the quest log and the quest giver's window: which quest chain a quest belongs to and what the follow-up quests ask for and give. Leeroyzan writes the quest data from QuestieDB; every character remembers rewards as soon as it sees them.",
	},
	defaults = { tab = true, dock = true, autoGiver = false },
	options = {
		{ key = "tab", label = { "Reiter „Questreihe“ am Questlog und beim Questgeber", "Tab \"Quest chain\" at the quest log and at quest givers" } },
		{ key = "dock", label = { "Fenster am Questlog andocken (schließt mit ihm)", "Dock the window to the quest log (closes with it)" } },
		{ key = "autoGiver", label = { "Beim Questgeber von selbst öffnen", "Open by itself at quest givers" } },
	},
})

local WIDTH, HEIGHT = 400, 500
local MAX_SHOWN_NEXT = 6
local QUALITY = { [0] = "9d9d9d", "ffffff", "1eff00", "0070dd", "a335ee", "ff8000", "e6cc80" }

-- fields of LeeroylinkQuests.q[id]
local NAME, LVL, REQ, ZONE, SIDE, NEXT, PRE, START, FINISH, TEXT, REP, XP = 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12
local ITEMS, CHOICE, MONEY, SPELL, UNSURE = 15, 16, 17, 18, 19

local frame, shownID, autoShown
local hosts = {}          -- windows the companion extends: { kind = "log"|"map"|"giver", frame =, tab = }
local dockedTo            -- the host the window is docked to right now
local TAB_WIDTH = 38
local nextOf, prevOf

local function known(v)
	if _G.issecretvalue and issecretvalue(v) then return nil end
	return v
end

local QUEST_ADDON = "Leeroylink_Quests"
local loadTried, loadReason

-- noLoad: only what is already loaded (does not load the quest data addon)
local function data(noLoad)
	local d = _G.LeeroylinkQuests
	if type(d) ~= "table" and not noLoad and not loadTried then
		loadTried = true
		local ok, reason = C.LoadAddOn(QUEST_ADDON)
		if not ok then loadReason = reason end
		d = _G.LeeroylinkQuests
		if type(d) == "table" then
			LZ.After(2, function() LZ:Safe(mod.CollectNames, mod) end)
		end
	end
	if type(d) == "table" and type(d.q) == "table" then return d end
end

local function quest(id) local d = data(); return d and id and d.q[id] end

local function mySide()
	local f = UnitFactionGroup and known(UnitFactionGroup("player"))
	return f == "Alliance" and "A" or f == "Horde" and "H" or nil
end

local function fits(id)
	local q = quest(id)
	if not q then return false end
	local side, mine = q[SIDE], mySide()
	return not side or not mine or side == mine
end

-- quests unlocked by a quest and quests leading to it (built once from the data)
local function links()
	if nextOf then return end
	nextOf, prevOf = {}, {}
	local d = data()
	if not d then return end
	local function add(map, k, v)
		local l = map[k]
		if not l then l = {}; map[k] = l end
		for _, x in ipairs(l) do if x == v then return end end
		l[#l + 1] = v
	end
	for id, q in pairs(d.q) do
		if type(q[PRE]) == "table" then
			for _, p in ipairs(q[PRE]) do
				if d.q[p] then add(nextOf, p, id); add(prevOf, id, p) end
			end
		end
		local n = q[NEXT]
		if n and d.q[n] then
			local l = nextOf[id]
			if not l then l = {}; nextOf[id] = l end
			local found
			for _, x in ipairs(l) do if x == n then found = true end end
			if not found then table.insert(l, 1, n) end
			add(prevOf, n, id)
		end
	end
end

-- The chain as a list: start … id … end (with branches: the main path)
function mod:Chain(id)
	links()
	if not quest(id) then return { id }, 1 end
	local seen = { [id] = true }
	local back, cur = {}, id
	while #back < 40 do
		local cand, pick = prevOf[cur] or {}, nil
		for _, p in ipairs(cand) do
			if not seen[p] and fits(p) and quest(p)[NEXT] == cur then pick = p; break end
		end
		if not pick then
			for _, p in ipairs(cand) do if not seen[p] and fits(p) then pick = p; break end end
		end
		if not pick then break end
		seen[pick] = true
		back[#back + 1] = pick
		cur = pick
	end
	local list = {}
	for i = #back, 1, -1 do list[#list + 1] = back[i] end
	list[#list + 1] = id
	local pos = #list
	cur = id
	while #list < 80 do
		local pick
		for _, n in ipairs(nextOf[cur] or {}) do
			if not seen[n] and fits(n) then pick = n; break end
		end
		if not pick then break end
		seen[pick] = true
		list[#list + 1] = pick
		cur = pick
	end
	return list, pos
end

-- The next step after a quest: the following quest of its chain (nil when there is none or it is done),
-- and whether the quest closed a chain of two or more.
function mod:NextStep(id)
	local q = quest(id)
	if not q then return nil, false end
	local list, pos = self:Chain(id)
	local nid = list[pos + 1]
	local nq = nid and quest(nid)
	if not nq then return nil, #list > 1 and pos == #list end
	local QL = _G.C_QuestLog
	local isDone = (QL and QL.IsQuestFlaggedCompleted) or _G.IsQuestFlaggedCompleted
	if type(isDone) == "function" then
		local ok, v = pcall(isDone, nid)
		if ok and v == true then return nil, false end
	end
	local g, f = nq[START], q[FINISH]
	local zid = type(g) == "table" and g[2] or nil
	local zname
	if zid and zid > 0 and _G.C_Map and C_Map.GetAreaInfo then
		local ok, nm = pcall(C_Map.GetAreaInfo, zid)
		if ok and type(nm) == "string" and nm ~= "" then zname = nm end
	end
	local d = data()
	zname = zname or (zid and d and d.zones and d.zones[zid]) or nil
	return {
		id = nid, name = nq[NAME], level = nq[LVL], req = nq[REQ],
		giver = type(g) == "table" and g[1] or nil, zone = zname,
		x = type(g) == "table" and g[3] or nil, y = type(g) == "table" and g[4] or nil,
		kind = type(g) == "table" and g[5] or nil,
		sameGiver = type(g) == "table" and type(f) == "table" and g[1] == f[1] or false,
		part = pos + 1, of = #list,
	}, false
end

-- Zones with the most open quests around a level (own faction): { { name, n }, … }
function mod:ZonesFor(level, limit)
	local d = data()
	if not d then return {} end
	local QL = _G.C_QuestLog
	local isDone = (QL and QL.IsQuestFlaggedCompleted) or _G.IsQuestFlaggedCompleted
	local count = {}
	for id, q in pairs(d.q) do
		local lvl, req, z = q[LVL] or 0, q[REQ] or 0, q[ZONE]
		if z and z > 0 and lvl >= level - 1 and lvl <= level + 2 and req <= level and fits(id) then
			local ok, v = true, false
			if type(isDone) == "function" then ok, v = pcall(isDone, id) end
			if not (ok and v == true) then count[z] = (count[z] or 0) + 1 end
		end
	end
	local list = {}
	for z, n in pairs(count) do
		local name
		if _G.C_Map and C_Map.GetAreaInfo then
			local ok, nm = pcall(C_Map.GetAreaInfo, z)
			if ok and type(nm) == "string" and nm ~= "" then name = nm end
		end
		name = name or (d.zones and d.zones[z])
		if name then list[#list + 1] = { name = name, n = n } end
	end
	table.sort(list, function(a, b) if a.n ~= b.n then return a.n > b.n end return a.name < b.name end)
	local out = {}
	for i = 1, math.min(limit or 3, #list) do out[i] = list[i] end
	return out
end

----------------------------------------------------------------------
-- Rewards: remembered by every character, for all of them
----------------------------------------------------------------------
local function call(f, ...)
	if type(f) ~= "function" then return nil end
	local r = { pcall(f, ...) }
	if not r[1] then return nil end
	return unpack(r, 2, 14)
end

local function itemEntry(name, count, quality, link)
	name, count, quality = known(name), known(count), known(quality)
	local id = LZ.ItemID(known(link))
	if not name and not id then return nil end
	if type(quality) ~= "number" or quality < 0 then quality = LZ.QualityFromLink(known(link)) end
	if id then LZ.RememberItem(id, name, quality) end
	return { id = id, n = tonumber(count) or 1, q = tonumber(quality) or 1, name = name }
end

local function store(id, r)
	if not id or id <= 0 then return end
	local all = LZ.gdb.questRewards
	if not all then all = {}; LZ.gdb.questRewards = all end
	r.t = time()
	r.lvl = known(UnitLevel and UnitLevel("player"))
	all[id] = r
end

-- quest giver (QUEST_DETAIL / QUEST_COMPLETE)
local function learnFromGiver(id)
	local r = { items = {}, choice = {} }
	r.m = tonumber(known(call(_G.GetRewardMoney))) or 0
	r.xp = tonumber(known(call(_G.GetRewardXP))) or 0
	for i = 1, tonumber(known(call(_G.GetNumQuestRewards))) or 0 do
		local name, _, count, quality = call(_G.GetQuestItemInfo, "reward", i)
		local e = itemEntry(name, count, quality, call(_G.GetQuestItemLink, "reward", i))
		if e then r.items[#r.items + 1] = e end
	end
	for i = 1, tonumber(known(call(_G.GetNumQuestChoices))) or 0 do
		local name, _, count, quality = call(_G.GetQuestItemInfo, "choice", i)
		local e = itemEntry(name, count, quality, call(_G.GetQuestItemLink, "choice", i))
		if e then r.choice[#r.choice + 1] = e end
	end
	local spell = known(call(_G.GetRewardSpell))
	if type(spell) == "string" and spell ~= "" then r.spell = spell end
	store(id, r)
end

-- quest log (after a quest was selected there)
local function learnFromLog(id)
	if not _G.GetNumQuestLogRewards then return end
	local r = { items = {}, choice = {} }
	r.m = tonumber(known(call(_G.GetQuestLogRewardMoney))) or 0
	r.xp = tonumber(known(call(_G.GetQuestLogRewardXP))) or 0
	for i = 1, tonumber(known(call(_G.GetNumQuestLogRewards))) or 0 do
		local name, _, count, quality = call(_G.GetQuestLogRewardInfo, i)
		local e = itemEntry(name, count, quality, call(_G.GetQuestLogItemLink, "reward", i))
		if e then r.items[#r.items + 1] = e end
	end
	for i = 1, tonumber(known(call(_G.GetNumQuestLogChoices))) or 0 do
		local name, _, count, quality = call(_G.GetQuestLogChoiceInfo, i)
		local e = itemEntry(name, count, quality, call(_G.GetQuestLogItemLink, "choice", i))
		if e then r.choice[#r.choice + 1] = e end
	end
	local old = LZ.gdb.questRewards and LZ.gdb.questRewards[id]
	-- the giver's view is the more exact one (the log has no XP on older clients)
	if old and r.xp == 0 then r.xp = old.xp end
	store(id, r)
end

----------------------------------------------------------------------
-- Text
----------------------------------------------------------------------
local function zoneName(z)
	if not z then return nil end
	if z > 0 and _G.C_Map and C_Map.GetAreaInfo then
		local ok, n = pcall(C_Map.GetAreaInfo, z)
		if ok and type(n) == "string" and n ~= "" then return n end
	end
	local d = data()
	return d and d.zones and d.zones[z] or nil
end

local function factionName(f)
	if _G.GetFactionInfoByID then
		local ok, n = pcall(GetFactionInfoByID, f)
		if ok and type(n) == "string" and n ~= "" then return n end
	end
	local d = data()
	return d and d.factions and d.factions[f] or ("#" .. tostring(f))
end

local function done(id)
	local QL = _G.C_QuestLog
	local f = (QL and QL.IsQuestFlaggedCompleted) or _G.IsQuestFlaggedCompleted
	if type(f) ~= "function" then return false end
	local ok, v = pcall(f, id)
	return ok and known(v) == true
end

local function inLog(id)
	if not (_G.GetNumQuestLogEntries and _G.GetQuestLogTitle) then return false end
	for i = 1, GetNumQuestLogEntries() or 0 do
		local _, _, _, isHeader, _, _, _, qid = GetQuestLogTitle(i)
		if not isHeader and qid == id then return true end
	end
	return false
end

local function where(g)
	if type(g) ~= "table" then return nil end
	local s = tostring(g[1])
	local z = zoneName(g[2])
	if g[5] == "o" then s = s .. " " .. T("(Gegenstand in der Welt)", "(object in the world)")
	elseif g[5] == "i" then s = s .. " " .. T("(Gegenstand)", "(item)") end
	if z then
		s = s .. " – " .. z
		if g[3] and g[4] then s = s .. string.format(" %.0f, %.0f", g[3], g[4]) end
	end
	return s
end

local waitingForItems = false

-- name and quality from the game (in its language); unknown items are requested from the server
local function gameItem(id)
	if not id or not _G.GetItemInfo then return nil end
	local ok, name, _, quality = pcall(GetItemInfo, id)
	if ok and type(known(name)) == "string" then return name, known(quality) end
	waitingForItems = true
end

local function itemText(e)
	local gname, gq = gameItem(e.id)
	local d = data()
	local dd = d and d.items and e.id and d.items[e.id]
	local name = gname or e.name or (dd and dd[1]) or ("#" .. tostring(e.id))
	local q = tonumber(gq) or e.q or (dd and dd[2]) or 1
	local s = LZ.Color(QUALITY[q] or "ffffff", "[" .. name .. "]")
	if (e.n or 1) > 1 then s = s .. " x" .. e.n end
	return s
end

-- {id, n, id, n, …} from the data file → item entries
local function pairsList(flat, withCount)
	local out = {}
	if type(flat) ~= "table" then return out end
	local step = withCount and 2 or 1
	for i = 1, #flat, step do out[#out + 1] = { id = flat[i], n = withCount and flat[i + 1] or 1 } end
	return out
end

local function spellName(id)
	if type(id) ~= "number" then return id end
	local f = (_G.C_Spell and C_Spell.GetSpellName) or _G.GetSpellInfo
	local ok, n = pcall(f, id)
	return ok and type(known(n)) == "string" and n or (T("Zauber ", "spell ") .. id)
end

-- one line with everything a quest gives; sums go into total (optional)
local function rewardLine(id, total)
	local q, parts = quest(id), {}
	local r = LZ.gdb.questRewards and LZ.gdb.questRewards[id]
	local xp = (r and r.xp and r.xp > 0 and r.xp) or (q and q[XP]) or 0
	if xp > 0 then
		parts[#parts + 1] = LZ.Num and LZ.Num(xp) .. " XP" or (xp .. " XP")
		if total then total.xp = total.xp + xp end
	end
	local money = r and r.m or (q and q[MONEY]) or 0
	if money > 0 then
		parts[#parts + 1] = LZ.FormatMoney(money)
		if total then total.m = total.m + money end
	end
	if q and type(q[REP]) == "table" then
		for i = 1, #q[REP], 2 do
			local f, v = q[REP][i], q[REP][i + 1]
			parts[#parts + 1] = factionName(f) .. " " .. (v > 0 and "+" or "") .. v
			if total then total.rep[f] = (total.rep[f] or 0) + v end
		end
	end
	-- seen in the game > data file (cMaNGOS) > data file (QuestieDB: which items, not how)
	local items = r and r.items or (q and pairsList(q[ITEMS], true)) or {}
	local choice = r and r.choice or (q and pairsList(q[CHOICE], true)) or {}
	local unsure = (not r and q and pairsList(q[UNSURE], false)) or {}
	for _, e in ipairs(items) do
		parts[#parts + 1] = itemText(e)
		if total then total.items = total.items + 1 end
	end
	if #choice > 0 then
		local c = {}
		for _, e in ipairs(choice) do c[#c + 1] = itemText(e) end
		parts[#parts + 1] = T("Wahl: ", "choice: ") .. table.concat(c, T(" oder ", " or "))
		if total then total.items = total.items + 1 end
	end
	if #unsure > 0 then
		local c = {}
		for _, e in ipairs(unsure) do c[#c + 1] = itemText(e) end
		parts[#parts + 1] = table.concat(c, ", ")
		if total then total.items = total.items + 1 end
	end
	local spell = r and r.spell or (q and q[SPELL])
	if spell then parts[#parts + 1] = spellName(spell) end
	local unknown = not r and q and not q[ITEMS] and not q[CHOICE] and not q[UNSURE] and not q[MONEY]
	if unknown and total then total.unknown = total.unknown + 1 end
	if #parts == 0 then return nil end
	local s = table.concat(parts, " · ")
	if unknown then s = s .. LZ.Color("808080", "  " .. T("(Gegenstände/Gold unbekannt)", "(items/gold unknown)")) end
	return s
end

local function title(id)
	local q = quest(id)
	if not q then return "#" .. tostring(id) end
	local s = string.format("%s [%d]", q[NAME], q[LVL] or 0)
	if done(id) then return LZ.Color("40c040", s .. " " .. T("(erledigt)", "(done)")) end
	if inLog(id) then return LZ.Color("ffd100", s .. " " .. T("(im Questlog)", "(in quest log)")) end
	return s
end

function mod:Text(id)
	local d = data()
	if not d then
		return T("Noch keine Questdaten. Leeroyzan schreibt sie, sobald QuestieDB installiert ist und Leeroyzan läuft – danach /reload.",
			"No quest data yet. Leeroyzan writes it as soon as QuestieDB is installed and Leeroyzan is running – then /reload.")
	end
	local q = quest(id)
	if not q then
		return T("Diese Quest kennt die Questdatenbank nicht", "The quest database does not know this quest") .. " (#" .. tostring(id) .. ")."
	end
	local lines = {}
	local function add(s) lines[#lines + 1] = s or "" end
	local list, pos = self:Chain(id)
	add(LZ.Color("ffd100", q[NAME]) .. LZ.Color("a0a0a0", string.format("  %s %d", T("Stufe", "level"), q[LVL] or 0)))
	local info = {}
	if #list > 1 then info[#info + 1] = string.format(T("Questreihe: Teil %d von %d", "Quest chain: part %d of %d"), pos, #list) end
	local z = zoneName(q[ZONE])
	if z then info[#info + 1] = z end
	if (q[REQ] or 0) > 1 then info[#info + 1] = string.format(T("ab Stufe %d", "from level %d"), q[REQ]) end
	if #info > 0 then add(LZ.Color("a0a0a0", table.concat(info, " · "))) end
	add()
	if type(q[TEXT]) == "table" and #q[TEXT] > 0 then
		add(LZ.Color("ffd100", T("Aufgabe", "Objective")))
		for _, t in ipairs(q[TEXT]) do add(t) end
		add()
	end
	local rl = rewardLine(id)
	if rl then add(LZ.Color("ffd100", T("Belohnung", "Reward")) .. "  " .. rl) end
	local fin = where(q[FINISH])
	if fin then add(LZ.Color("ffd100", T("Abgabe", "Turn in")) .. "  " .. fin) end

	-- what comes next
	if pos < #list then
		add()
		add(LZ.Color("ffd100", T("Danach", "Next")))
		for i = pos + 1, math.min(#list, pos + MAX_SHOWN_NEXT) do
			local nid, nq = list[i], quest(list[i])
			add(string.format("%d. %s", i, title(nid)))
			local giver = where(nq[START])
			if giver then add("   " .. T("Bei: ", "From: ") .. giver) end
			if type(nq[TEXT]) == "table" and nq[TEXT][1] then add("   " .. LZ.Color("c8c8c8", nq[TEXT][1])) end
			local r = rewardLine(nid)
			if r then add("   " .. r) end
		end
		if #list > pos + MAX_SHOWN_NEXT then
			add(LZ.Color("a0a0a0", string.format(T("… und %d weitere", "… and %d more"), #list - pos - MAX_SHOWN_NEXT)))
		end
	end
	-- other quests this one unlocks (branches)
	links()
	local extra = {}
	for _, n in ipairs(nextOf[id] or {}) do
		if fits(n) and n ~= list[pos + 1] then extra[#extra + 1] = title(n) end
	end
	if #extra > 0 then
		add()
		add(LZ.Color("ffd100", T("Schaltet außerdem frei", "Also unlocks")))
		for _, e in ipairs(extra) do add("• " .. e) end
	end
	if pos > 1 then
		add()
		add(LZ.Color("ffd100", T("Vorher", "Before")))
		for i = 1, pos - 1 do add(string.format("%d. %s", i, title(list[i]))) end
	end
	-- sum of the rest of the chain (this quest and everything after it)
	if pos < #list then
		local total = { xp = 0, m = 0, rep = {}, items = 0, unknown = 0 }
		for i = pos, #list do rewardLine(list[i], total) end
		local parts = {}
		if total.xp > 0 then parts[#parts + 1] = (LZ.Num and LZ.Num(total.xp) or total.xp) .. " XP" end
		if total.m > 0 then parts[#parts + 1] = LZ.FormatMoney(total.m) end
		for f, v in pairs(total.rep) do parts[#parts + 1] = factionName(f) .. " +" .. v end
		if total.items > 0 then parts[#parts + 1] = string.format(T("%d Gegenstandsbelohnungen", "%d item rewards"), total.items) end
		add()
		add(LZ.Color("ffd100", string.format(T("Bis zum Ende der Reihe (%d Quests)", "Until the end of the chain (%d quests)"), #list - pos + 1)))
		add(#parts > 0 and table.concat(parts, " · ") or "–")
		if total.unknown > 0 then
			add(LZ.Color("808080", string.format(T("Von %d Quests sind Gegenstände und Gold unbekannt.", "Items and gold of %d quests are unknown."), total.unknown)))
		end
	end
	return table.concat(lines, "\n")
end

----------------------------------------------------------------------
-- Window (independent of every quest frame)
----------------------------------------------------------------------
local function savePosition()
	if not frame then return end
	local point, _, rel, x, y = frame:GetPoint(1)
	mod.opt.pos = { point, rel, x, y }
end

local function step(dir)
	if not shownID then return end
	local list, pos = mod:Chain(shownID)
	local target = list[pos + dir]
	if target then mod:Show(target) end
end

local function build()
	if frame then return end
	local Skin = LZ.Skin
	frame = Skin.Window("LeeroylinkQuestGuide", P(mod.title), WIDTH, HEIGHT, {
		pos = mod.opt.pos, save = function(p) if not dockedTo then mod.opt.pos = p end end, anchor = "RIGHT", x = -80, y = 40,
		openSound = "IG_QUEST_LOG_OPEN", closeSound = "IG_QUEST_LOG_CLOSE",
	})
	local portrait = Skin.Portrait(frame)
	if portrait then
		portrait:SetTexture("Interface\\QuestFrame\\UI-QuestLog-BookIcon")
		if not portrait:GetTexture() then portrait:SetTexture(Skin.ICON) end
	end
	frame.page = Skin.ParchmentPage(frame.body)
	frame.page.defaultWidth = WIDTH - 50

	local function button(label, fn)
		return Skin.Button(frame, label, 110, fn)
	end
	frame.log = button(T("Questlog", "Quest log"), function() mod:ShowSelected(true) end)
	frame.log:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -8, 4)
	frame.next = button(T("Danach >", "Next >"), function() step(1) end)
	frame.next:SetPoint("RIGHT", frame.log, "LEFT", -4, 0)
	frame.prev = button(T("< Vorher", "< Previous"), function() step(-1) end)
	frame.prev:SetPoint("RIGHT", frame.next, "LEFT", -4, 0)
	frame:HookScript("OnHide", function() autoShown = false end)
end

-- beside the window it extends: right of it, left where the screen ends
local function dock(host)
	if not (host and host.frame and frame) then return end
	local hf = host.frame
	local right = hf.GetRight and hf:GetRight()
	local screen = UIParent.GetRight and UIParent:GetRight()
	frame:ClearAllPoints()
	if type(right) == "number" and type(screen) == "number" and right + WIDTH + 8 > screen then
		frame:SetPoint("TOPRIGHT", hf, "TOPLEFT", -2, 0)
	else
		frame:SetPoint("TOPLEFT", hf, "TOPRIGHT", 2, 0)
	end
	dockedTo = host
end

-- back to its own place (opened by /lz quest or from the Leeroylink window)
local function undock()
	if not (dockedTo and frame) then dockedTo = nil; return end
	dockedTo = nil
	frame:ClearAllPoints()
	local pos = mod.opt.pos
	if type(pos) == "table" and pos[1] then
		frame:SetPoint(pos[1], UIParent, pos[2] or pos[1], pos[3] or 0, pos[4] or 0)
	else
		frame:SetPoint("RIGHT", UIParent, "RIGHT", -80, 40)
	end
end

local function render(id, keepScroll)
	local page = frame.page
	local pos = keepScroll and page.scroll.GetVerticalScroll and page.scroll:GetVerticalScroll() or 0
	page:SetPage("", nil, mod:Text(id))
	if keepScroll and page.scroll.SetVerticalScroll then page.scroll:SetVerticalScroll(pos) end
end

-- host: the window to dock to (a click on its tab); without one the window keeps its own place
function mod:Show(id, auto, host)
	build()
	shownID = id
	if not frame:IsShown() then autoShown = auto and true or false
	elseif not auto then autoShown = false end
	if host and self.opt.dock then dock(host)
	elseif not host and not (auto and frame:IsShown()) then undock() end
	render(id)
	local list, pos = self:Chain(id)
	if pos > 1 then frame.prev:Enable() else frame.prev:Disable() end
	if pos < #list then frame.next:Enable() else frame.next:Disable() end
	frame:Show()
end

function mod:Hide()
	if frame then frame:Hide() end
end

----------------------------------------------------------------------
-- When to show
----------------------------------------------------------------------
local function giverQuestID()
	local id = known(call(_G.GetQuestID))
	return type(id) == "number" and id > 0 and id or nil
end

local function logQuestID(index)
	local QL = _G.C_QuestLog
	if not index and QL and QL.GetSelectedQuest then
		local id = known(call(QL.GetSelectedQuest))
		if type(id) == "number" and id > 0 then return id end
	end
	index = index or known(call(_G.GetQuestLogSelection))
	if not index or index <= 0 then return nil end
	if QL and QL.GetQuestIDForLogIndex then
		local id = known(call(QL.GetQuestIDForLogIndex, index))
		if type(id) == "number" and id > 0 then return id end
	end
	local _, _, _, isHeader, _, _, _, id = call(_G.GetQuestLogTitle, index)
	if not known(isHeader) and type(known(id)) == "number" and id > 0 then return id end
end

local function mapQuestID()
	local qm = _G.QuestMapFrame
	local details = type(qm) == "table" and qm.DetailsFrame
	local id = type(details) == "table" and known(details.questID) or nil
	if type(id) == "number" and id > 0 then return id end
	return logQuestID()
end

local function hostQuestID(host)
	if host.kind == "giver" then return giverQuestID() end
	if host.kind == "map" then return mapQuestID() end
	return logQuestID()
end

local function visible(f)
	return type(f) == "table" and f.IsVisible and f:IsVisible() and true or false
end

-- Self-check: does the tab really sit on the screen next to the game's window? Once per window and login.
local function checkTab(host)
	local tab = host.tab
	if not (tab.IsShown and tab:IsShown()) then host.checkQueued = nil; return end
	local l, r = tab.GetLeft and tab:GetLeft(), tab.GetRight and tab:GetRight()
	local t, b = tab.GetTop and tab:GetTop(), tab.GetBottom and tab:GetBottom()
	local sw, sh = UIParent.GetRight and UIParent:GetRight(), UIParent.GetTop and UIParent:GetTop()
	local kinds = {}
	for _, h in ipairs(hosts) do kinds[#kinds + 1] = h.kind end
	local info = { hosts = table.concat(kinds, ","), ["at_" .. host.kind] = time() }
	if type(l) ~= "number" or type(r) ~= "number" or type(t) ~= "number" or type(b) ~= "number" then
		LZ.Check("questtab", "unknown", 1, info)
		return
	end
	local on = l >= -1 and b >= -1 and (type(sw) ~= "number" or r <= sw + 1) and (type(sh) ~= "number" or t <= sh + 1)
	LZ.Check("questtab", on and "ok" or "off", 1, info)
end

-- the tab is there while its window shows a quest the companion knows
local function refreshTabs()
	for _, host in ipairs(hosts) do
		local id = mod.enabled and mod.opt.tab and visible(host.frame) and hostQuestID(host) or nil
		if id and quest(id) then
			host.tab:Show()
			if not host.checkQueued then             -- the game places it in the next frame
				host.checkQueued = true
				LZ.After(0.3, function() pcall(checkTab, host) end)
			end
		else
			host.tab:Hide()
		end
	end
end

local function placeTab(host)
	local hf, tab = host.frame, host.tab
	local right = hf.GetRight and hf:GetRight()
	local screen = UIParent.GetRight and UIParent:GetRight()
	tab:ClearAllPoints()
	if type(right) == "number" and type(screen) == "number" and right + TAB_WIDTH > screen then
		tab:SetPoint("TOPRIGHT", hf, "TOPRIGHT", -8, -30)         -- no room outside: inside, below the close button
	else
		tab:SetPoint("TOPLEFT", hf, "TOPRIGHT", 0, -64)           -- like a side tab at the window's edge
	end
end

local function clickTab(host)
	if frame and frame:IsShown() and dockedTo == host then return mod:Hide() end
	local id = hostQuestID(host)
	if not (id and quest(id)) then return end
	if host.kind == "giver" then learnFromGiver(id) else learnFromLog(id) end
	mod:Show(id, false, host)
end

local function addHost(kind, hf)
	if type(hf) ~= "table" or not hf.HookScript then return end
	for _, h in ipairs(hosts) do
		if h.frame == hf then return end
	end
	local host = { kind = kind, frame = hf }
	-- a frame of its own that is only anchored to the game's window (not a child of it):
	-- nothing of the addon ends up inside the quest log or the map
	host.tab = LZ.Skin.IconButton(UIParent, { size = TAB_WIDTH, icon = "QuestChain", title = T("Questreihe", "Quest chain"),
		text = T("Zu welcher Questreihe diese Quest gehört und was davor und danach kommt.",
			"Which quest chain this quest belongs to and what comes before and after it."),
		onClick = function() LZ:Safe(clickTab, host) end })
	local strata = hf.GetFrameStrata and hf:GetFrameStrata()
	host.tab:SetFrameStrata(type(strata) == "string" and strata or "HIGH")
	if hf.GetFrameLevel then host.tab:SetFrameLevel((tonumber(hf:GetFrameLevel()) or 1) + 10) end
	host.tab:Hide()
	hf:HookScript("OnShow", function() LZ:Safe(function() placeTab(host); refreshTabs() end) end)
	hf:HookScript("OnHide", function()
		host.tab:Hide()
		if dockedTo == host and frame then frame:Hide() end
	end)
	hosts[#hosts + 1] = host
	placeTab(host)
end

-- the game creates some of these windows late (load on demand): look again when a quest shows up
local hookedDetails = false
local function findHosts()
	if not LZ.Skin then return end
	addHost("log", _G.QuestLogFrame)
	addHost("giver", _G.QuestFrame)
	local qm = _G.QuestMapFrame
	if type(qm) == "table" and type(qm.DetailsFrame) == "table" then addHost("map", qm.DetailsFrame) end
	if not hookedDetails and _G.hooksecurefunc and type(_G.QuestMapFrame_ShowQuestDetails) == "function" then
		hookedDetails = true
		hooksecurefunc("QuestMapFrame_ShowQuestDetails", function()
			if mod.enabled then LZ:Safe(function() mod:ShowSelected(false) end) end
		end)
	end
end

local function hostOf(kind)
	for _, h in ipairs(hosts) do
		if h.kind == kind and visible(h.frame) then return h end
	end
	for _, h in ipairs(hosts) do
		if h.kind == kind then return h end
	end
end

-- a quest was selected in a quest log: remember its rewards; an open companion follows the
-- selection, a closed one stays closed
function mod:ShowSelected(force)
	findHosts()
	local id = mapQuestID()
	if id then
		learnFromLog(id)
		if force then
			self:Show(id)
		elseif frame and frame:IsShown() and quest(id) and not (dockedTo and dockedTo.kind == "giver") then
			self:Show(id, true, dockedTo)
		end
	elseif force then
		self:Print(T("Wähle zuerst eine Quest im Questlog aus – oder /lz quest <Name>.", "Select a quest in the quest log first – or /lz quest <name>."))
	end
	refreshTabs()
end

local function atGiver(self, id, target)
	findHosts()
	local host = hostOf("giver")
	if self.opt.autoGiver and quest(target) then
		self:Show(target, true, host)
	elseif frame and frame:IsShown() and dockedTo and dockedTo.kind == "giver" and quest(target) then
		self:Show(target, autoShown, dockedTo)
	end
	refreshTabs()
	LZ.After(0.25, function() LZ:Safe(refreshTabs) end)     -- the quest ID can arrive a moment after the event
end

mod:Event("QUEST_DETAIL", function(self)
	local id = giverQuestID()
	if not id then return end
	learnFromGiver(id)
	atGiver(self, id, id)
end)

mod:Event("QUEST_PROGRESS", function(self)
	local id = giverQuestID()
	if id then atGiver(self, id, id) end
end)

mod:Event("QUEST_COMPLETE", function(self)
	local id = giverQuestID()
	if not id then return end
	learnFromGiver(id)
	-- on turn-in, show what comes next
	local target = id
	if quest(id) then
		local list, pos = self:Chain(id)
		if list[pos + 1] and quest(list[pos + 1]) then target = list[pos + 1] end
	end
	atGiver(self, id, target)
end)

-- the last quest of a chain handed in: a banner for the whole chain
mod:Event("QUEST_TURNED_IN", function(self, _, questID)
	local q = quest(questID)
	if not q or not LZ.Skin then return end
	local list, pos = self:Chain(questID)
	if #list < 2 or pos ~= #list then return end
	local first = quest(list[1])
	LZ.Skin.Banner({ title = T("Questreihe abgeschlossen", "Quest chain complete"), icon = "Interface\\QuestFrame\\UI-QuestLog-BookIcon",
		text = string.format(T("%s  ·  %d Quests", "%s  ·  %d quests"), (first and first[NAME]) or q[NAME] or "?", #list),
		onClick = function() self:Show(questID) end })
end)

mod:Event("QUEST_FINISHED", function()
	if frame and (autoShown or (dockedTo and dockedTo.kind == "giver")) then frame:Hide() end
	refreshTabs()
end)

local function refresh(self)
	if frame and frame:IsShown() and shownID and not self.refreshing then
		self.refreshing = true
		LZ.After(0.5, function()
			self.refreshing = nil
			if frame:IsShown() and shownID then
				waitingForItems = false
				render(shownID, true)
			end
		end)
	end
end

mod:Event("GET_ITEM_INFO_RECEIVED", function(self)
	if waitingForItems then refresh(self) end
end)

-- completed/accepted quests change the markers in an open window
mod:Event("QUEST_LOG_UPDATE", function(self)
	if frame and frame:IsShown() and shownID and not self.refreshing then
		self.refreshing = true
		LZ.After(0.5, function()
			self.refreshing = nil
			if frame:IsShown() and shownID then
				render(shownID, true)
			end
		end)
	end
	refreshTabs()
end)

-- Leeroyzan can switch the companion on or off (Data.lua); the newer change wins
function mod:OnInit()
	local qg = LZ.import and LZ.import.questGuide
	if not qg then return end
	LZ.settings.toggledAt = LZ.settings.toggledAt or {}
	if qg.at > (LZ.settings.toggledAt[self.name] or 0) then
		LZ.settings.modules[self.name] = qg.on
		LZ.settings.toggledAt[self.name] = qg.at
	end
end

local hooked = false
function mod:OnEnable()
	-- any quest log (the game's or one of an addon) selects through this function
	if not hooked and _G.hooksecurefunc and _G.SelectQuestLogEntry then
		hooked = true
		hooksecurefunc("SelectQuestLogEntry", function()
			if mod.enabled then LZ:Safe(function() mod:ShowSelected(false) end) end
		end)
	end
	if not hooked and _G.hooksecurefunc and _G.C_QuestLog and C_QuestLog.SetSelectedQuest then
		hooked = true
		hooksecurefunc(C_QuestLog, "SetSelectedQuest", function()
			if mod.enabled then LZ:Safe(function() mod:ShowSelected(false) end) end
		end)
	end
	findHosts()
	LZ.After(3, function() LZ:Safe(function() findHosts(); refreshTabs() end) end)
	-- names from the game for Leeroyzan (zones and factions in the language of the game)
	LZ.After(8, function() LZ:Safe(mod.CollectNames, mod) end)
end

function mod:OnDisable()
	self:Hide()
	for _, host in ipairs(hosts) do host.tab:Hide() end
end

-- for tests
function mod:Hosts() return hosts end
function mod:DockedTo() return dockedTo end
function mod:Shown() return frame and frame:IsShown() and shownID or nil end

function mod:CollectNames()
	local names = LZ.gdb.names
	-- the very first time the data is loaded for this (Leeroyzan needs the names in the language of the game);
	-- later only when the quest data is loaded anyway
	local first = not (names and names.zones and next(names.zones))
	local d = data(not first)
	if not d then return end
	if not names then names = {}; LZ.gdb.names = names end
	names.zones, names.factions = names.zones or {}, names.factions or {}
	if _G.C_Map and C_Map.GetAreaInfo then
		for z in pairs(d.zones or {}) do
			if z > 0 and not names.zones[z] then
				local ok, n = pcall(C_Map.GetAreaInfo, z)
				if ok and type(n) == "string" and n ~= "" then names.zones[z] = n end
			end
		end
	end
	if _G.GetFactionInfoByID then
		for f in pairs(d.factions or {}) do
			if not names.factions[f] then
				local ok, n = pcall(GetFactionInfoByID, f)
				if ok and type(n) == "string" and n ~= "" then names.factions[f] = n end
			end
		end
	end
end

----------------------------------------------------------------------
-- Find by name, command, report
----------------------------------------------------------------------
function mod:Find(text)
	local d = data()
	if not d then return nil end
	local id = tonumber(text)
	if id and d.q[id] then return id end
	local low = text:lower()
	local best
	for qid, q in pairs(d.q) do
		local n = tostring(q[NAME]):lower()
		if n == low and fits(qid) then return qid end
		if not best and n:find(low, 1, true) and fits(qid) then best = qid end
	end
	return best
end

local ON = { an = true, on = true, ein = true }
local OFF = { aus = true, off = true }

local function command(self, rest)
	rest = LZ.Trim(rest)
	local word = rest:lower()
	if ON[word] or OFF[word] then
		LZ:SetModuleEnabled(self, ON[word] and true or false)
		self:Print(ON[word] and T("eingeschaltet.", "switched on.") or
			T("ausgeschaltet. Leeroyzan lässt die Questdaten dann beim nächsten Start weg (kein Speicher).",
				"switched off. Leeroyzan then leaves out the quest data next time (no memory)."))
		return
	end
	if not self.enabled then
		self:Print(T("ist ausgeschaltet – einschalten mit /lz quest an", "is switched off – switch it on with /lz quest on"))
		return
	end
	if rest == "" then
		if frame and frame:IsShown() then return self:Hide() end
		if logQuestID() then return self:ShowSelected(true) end
		if shownID then return self:Show(shownID) end
		return LZ.UI:Show(self.name)
	end
	local id = self:Find(rest)
	if id then self:Show(id) else self:Print(T("Keine Quest gefunden: ", "No quest found: ") .. rest) end
end

-- a core command, so that "/lz quest an" also works while the module is switched off
for _, name in ipairs({ "quest", "quests", "questbegleiter" }) do
	LZ.coreCommands[name] = function(rest) LZ:Safe(command, mod, rest) end
end
LZ.helpLines[#LZ.helpLines + 1] = { usage = "quest [Name|ID|an|aus]", de = "Questbegleiter: Questreihe und Folgequests; an/aus schaltet ihn",
	en = "quest companion: quest chain and follow-up quests; on/off switches it" }

function mod:Summary()
	local d = data()
	if not d then return T("keine Questdaten", "no quest data") end
	local n, r = 0, 0
	for _ in pairs(d.q) do n = n + 1 end
	for _ in pairs(LZ.gdb.questRewards or {}) do r = r + 1 end
	return string.format(T("%d Quests, %d Belohnungen gesehen", "%d quests, %d rewards seen"), n, r)
end

function mod:Report()
	local d = data()
	local lines = {}
	if d then
		lines[#lines + 1] = string.format(T("Questdaten: %s (%s), %s", "Quest data: %s (%s), %s"), tostring(d.src), tostring(d.locale), self:Summary())
		if d.rewards and d.rewards ~= "" then
			lines[#lines + 1] = T("Belohnungen: cMaNGOS-Spieldatenbank (Classic), ergänzt um alles, was deine Charaktere sehen.",
				"Rewards: cMaNGOS game database (Classic), completed by everything your characters see.")
		end
	elseif loadReason == "DISABLED" then
		lines[#lines + 1] = T("Das Addon „Leeroylink_Quests“ (die Questdaten) ist in der Addon-Liste ausgeschaltet – dort einschalten und /reload.",
			"The addon \"Leeroylink_Quests\" (the quest data) is switched off in the addon list – switch it on there and /reload.")
	else
		lines[#lines + 1] = T("Noch keine Questdaten. Leeroyzan schreibt sie aus QuestieDB (muss nur installiert sein, nicht geladen) – danach /reload.",
			"No quest data yet. Leeroyzan writes it from QuestieDB (only needs to be installed, not loaded) – then /reload.")
	end
	lines[#lines + 1] = ""
	lines[#lines + 1] = T("Das Fenster öffnet sich beim Questgeber und beim Auswählen einer Quest im Questlog (abschaltbar unter Einstellungen). /lz quest <Name> sucht eine Quest, /lz quest aus schaltet den Questbegleiter ganz ab (auch in Leeroyzan auf der Seite „Quests“).",
		"The window opens at quest givers and when you select a quest in the quest log (can be turned off in the settings). /lz quest <name> looks up a quest, /lz quest off switches the companion off completely (also in Leeroyzan on the \"Quests\" page).")
	return table.concat(lines, "\n")
end

mod.actions = {
	{ label = { "Fenster öffnen", "Open window" }, fn = function(self)
		if logQuestID() then self:ShowSelected(true) elseif shownID then self:Show(shownID) else
			self:Print(T("Wähle zuerst eine Quest im Questlog aus – oder /lz quest <Name>.", "Select a quest in the quest log first – or /lz quest <name>."))
		end
	end },
}
