-- Hints: what the mascot (Mascot.lua) says besides the leveling numbers. Each topic can be switched on
-- or off (right-click on the mascot → Hints): the next quest step, waypoints, a new level (trainer, riding,
-- zones that fit), rested XP and inns, wanted items, valuable loot, repairs and full bags, professions
-- (what you can craft, recipes at vendors, the next rank), checklists, notes and reminders, rested alts,
-- the level race, layer switches, deaths and rare or elite enemies, records, a review of the day, a
-- screenshot of the cheering mascot, updates, errors and low FPS. The questions "where is the next …?"
-- come from the guards (Guide.lua). When the mascot cannot be seen, the important ones go to the chat.
local ADDON, LZ = ...
local T, P, C = LZ.T, LZ.P, LZ.C

local TOPICS = {
	{ key = "quest", label = { "Nächster Questschritt nach dem Abgeben", "Next quest step after turning in" } },
	{ key = "way", label = { "Wegpunkte: angekommen, hier lang", "Waypoints: arrived, this way" } },
	{ key = "levelup", label = { "Neue Stufe: Lehrer, Reiten, passende Gebiete", "New level: trainer, riding, zones that fit" } },
	{ key = "rest", label = { "Erholung voll, Gasthaus zum Ausloggen", "Rested XP full, an inn to log out" } },
	{ key = "wish", label = { "Wunsch-Gegenstände (Beute, Händler, Auktionshaus)", "Wanted items (loot, vendors, auction house)" } },
	{ key = "loot", label = { "Wertvolle Beute", "Valuable loot" } },
	{ key = "gear", label = { "Reparatur, volle Taschen, Graues verkaufen", "Repairs, full bags, selling gray items" } },
	{ key = "prof", label = { "Berufe: herstellbar, Rezepte beim Händler, nächste Stufe", "Professions: craftable, recipes at vendors, next rank" } },
	{ key = "tasks", label = { "Offene Checklisten beim Einloggen", "Open checklists at login" } },
	{ key = "notes", label = { "Notizen und Erinnerungen", "Notes and reminders" } },
	{ key = "alts", label = { "Twinks mit voller Erholung", "Fully rested alts" } },
	{ key = "race", label = { "Levelrennen: wer spielt, Wochenrückblick", "Level race: who is playing, weekly review" } },
	{ key = "layer", label = { "Layerwechsel", "Layer switch" } },
	{ key = "events", label = { "Tod, Elite- und seltene Gegner", "Deaths, elite and rare enemies" } },
	{ key = "records", label = { "Rekorde und Meilensteine", "Records and milestones" } },
	{ key = "day", label = { "Tagesrückblick beim Ausloggen", "Review of the day when logging out" } },
	{ key = "shot", label = { "Screenshot mit jubelndem Maskottchen beim Stufenaufstieg", "Screenshot of the cheering mascot on a level-up" } },
	{ key = "updates", label = { "Updates von Leeroyzan", "Updates from Leeroyzan" } },
	{ key = "tech", label = { "Addon-Fehler und niedrige FPS", "Addon errors and low FPS" } },
}

local defaults, options = { chat = true, lootMin = 10000 }, {}
for _, t in ipairs(TOPICS) do
	defaults[t.key] = true
	options[#options + 1] = { key = t.key, label = t.label }
end
options[#options + 1] = { key = "chat", label = { "Wichtiges im Chat, wenn das Maskottchen nicht zu sehen ist", "Important ones in the chat when the mascot cannot be seen" } }

local mod = LZ:NewModule("Hints", {
	title = { "Maskottchen-Hinweise", "Mascot hints" },
	desc = {
		"Was das Maskottchen dir unterwegs sagt: nächster Questschritt, Wegpunkte, neue Stufe, Erholung, Wunsch-Gegenstände, wertvolle Beute, Reparatur und Taschen, Berufe, Checklisten, Erinnerungen, Twinks, Levelrennen, Layerwechsel, Tod und seltene Gegner, Rekorde, Tagesrückblick, Updates und Fehler. Jedes Thema einzeln abschaltbar (Rechtsklick auf das Maskottchen → Hinweise).",
		"What the mascot tells you on the way: next quest step, waypoints, new level, rested XP, wanted items, valuable loot, repairs and bags, professions, checklists, reminders, alts, level race, layer switches, deaths and rare enemies, records, review of the day, updates and errors. Every topic can be switched off (right-click the mascot → Hints).",
	},
	defaults = defaults,
	options = options,
})
mod.TOPICS = TOPICS

----------------------------------------------------------------------
-- Helpers
----------------------------------------------------------------------
local function pass(ok, ...) if ok then return ... end end
local function call(f, ...) if type(f) == "function" then return pass(pcall(f, ...)) end end
local function G(name) return _G[name] end
local function num(v) return tonumber(v) or 0 end
local function n(v) return LZ.Num and LZ.Num(math.floor(v + 0.5)) or tostring(math.floor(v + 0.5)) end
local function q(s) return T("„", "\"") .. tostring(s) .. T("“", "\"") end

local RECIPE_PROF         -- recipe item subclass -> profession (below)
local told = {}            -- key -> GetTime() when last said (this session)
local function once(key, secs)
	local now = GetTime()
	if told[key] and (not secs or now - told[key] < secs) then return false end
	told[key] = now
	return true
end
mod.told = told

-- says it through the mascot; important ones go to the chat when the mascot is not to be seen
function mod:Say(topic, text, gesture, important)
	if not self.enabled or not text or (topic and not self.opt[topic]) then return false end
	self.last = text
	local M = LZ.modules.Mascot
	if M and M.enabled and M.opt.window and M.opt.bubbles and M:Say(text, false, gesture) then return true end
	if important and self.opt.chat then self:Print(text) return true end
	return false
end

local function myLevel() return num(call(G("UnitLevel"), "player")) end
local function maxLevel()
	local m = call(G("GetMaxPlayerLevel"))
	return (type(m) == "number" and m > 0) and m or 60
end
local function inCombat() return call(G("InCombatLockdown")) or call(G("UnitAffectingCombat"), "player") end

local function mapName(m)
	if not (m and _G.C_Map and C_Map.GetMapInfo) then return nil end
	local ok, info = pcall(C_Map.GetMapInfo, m)
	return ok and type(info) == "table" and info.name or nil
end

-- the nearest guard place of a category as text: "Name (Zone)"
local function nearest(cat)
	local Gd = LZ.modules.Guide
	if not (Gd and Gd.enabled and Gd.Nearest) then return nil end
	local ok, list = pcall(Gd.Nearest, Gd, cat, 1)
	local p = ok and type(list) == "table" and list[1]
	if not p then return nil end
	local z = mapName(p.m)
	return p.n .. (z and (" (" .. z .. ")") or ""), p
end

local function itemName(id, link)
	if type(link) == "string" then return link end
	return C.GetItemName(id) or ("#" .. tostring(id))
end

local function zoneText()
	local z = call(G("GetRealZoneText")) or call(G("GetZoneText"))
	return (type(z) == "string" and z ~= "") and z or nil
end

----------------------------------------------------------------------
-- 1 Next quest step
----------------------------------------------------------------------
mod:Event("QUEST_TURNED_IN", function(self, _, questID)
	LZ.After(1.2, function()
		local QG = LZ.modules.QuestGuide
		if not (QG and QG.NextStep) then return end
		local ok, step, chainDone = pcall(QG.NextStep, QG, questID)
		if not ok then return end
		if step then
			local text
			if step.sameGiver then
				text = string.format(T("Gleich hier geht's weiter: %s (Teil %d von %d).", "It goes on right here: %s (part %d of %d)."), q(step.name), step.part, step.of)
			else
				local whereText = step.giver or "?"
				if step.zone then
					whereText = whereText .. " – " .. step.zone
					if step.x and step.y then whereText = whereText .. string.format(" %.0f, %.0f", step.x, step.y) end
				end
				text = string.format(T("Weiter geht's: %s bei %s.", "Next: %s from %s."), q(step.name), whereText)
			end
			if num(step.req) > myLevel() then text = text .. string.format(T(" (ab Stufe %d)", " (from level %d)"), step.req) end
			mod:Say("quest", text, "exclaim")
		elseif chainDone then
			mod:Say("quest", T("Questreihe geschafft!", "Quest chain complete!"), "cheer")
		end
		mod:CountQuest()
	end)
end)

----------------------------------------------------------------------
-- 2 Waypoints and 3 the guards
----------------------------------------------------------------------
LZ.Listen("WaypointReached", function(a, nxt)
	local text = string.format(T("Angekommen: %s.", "Arrived: %s."), a and a.n or "?")
	if nxt then text = text .. " " .. string.format(T("Weiter zu %s.", "On to %s."), nxt.n or "?") end
	mod:Say("way", text, "wave")
end)

LZ.Listen("GuideGo", function(p, _, zone)
	mod:Say("way", string.format(T("Hier lang zu %s%s – folge dem Pfeil.", "This way to %s%s – follow the arrow."),
		p.n or "?", zone and (" (" .. zone .. ")") or ""), "talk")
end)

----------------------------------------------------------------------
-- 4 A new level
----------------------------------------------------------------------
local CLASS_TRAINER_LEVELS = {}       -- classic: new ranks on every even level
local PROF_TIERS = { [75] = 10, [150] = 20, [225] = 35 }   -- rank cap -> level for the next rank

function mod:LevelUp(level)
	level = level or myLevel()
	if level >= maxLevel() then
		self:Say("levelup", T("Höchststufe! Jetzt beginnt das Abenteuer erst richtig.", "Max level! Now the adventure really begins."), "dance")
		return
	end
	if level % 2 == 0 or CLASS_TRAINER_LEVELS[level] then
		local _, class = call(G("UnitClass"), "player")
		local where = class and nearest("class:" .. class)
		self:Say("levelup", T("Neue Fähigkeiten warten beim Klassenlehrer", "New abilities wait at your class trainer")
			.. (where and (T(" – nächster: ", " – nearest: ") .. where) or "") .. ".", "exclaim")
	end
	if level == 10 then self:Say("levelup", T("Ab jetzt gibt es Talentpunkte – Taste N.", "Talent points from now on – key N."), "exclaim") end
	if level == 40 then
		self:Say("levelup", T("Stufe 40: Du kannst reiten lernen! Reitlehrer und Reittiere findest du bei deinem Volk.",
			"Level 40: you can learn to ride! Riding trainers and mounts are with your race."), "cheer")
	end
	local QG = LZ.modules.QuestGuide
	if QG and QG.ZonesFor then
		local ok, zones = pcall(QG.ZonesFor, QG, level, 3)
		if ok and type(zones) == "table" and #zones > 0 then
			local parts = {}
			for _, z in ipairs(zones) do parts[#parts + 1] = string.format(T("%s (%d Quests)", "%s (%d quests)"), z.name, z.n) end
			self:Say("levelup", T("Gebiete für deine Stufe: ", "Zones for your level: ") .. table.concat(parts, ", ") .. ".")
		end
	end
	self:CheckSkills(true)
end

mod:Event("PLAYER_LEVEL_UP", function(self, _, level)
	level = tonumber(level)
	LZ.After(3, function() LZ:Safe(mod.LevelUp, mod, level) end)
	if self.opt.notes then LZ.After(5, function() self:FireReminders("level", level or myLevel()) end) end
	-- 21: the cheering mascot on a screenshot
	if self.opt.shot then
		local M = LZ.modules.Mascot
		if M and M.enabled and M.opt.window and M.ShowFor then M:ShowFor(5) end
		local S = LZ.modules.Screenshots
		local shotAnyway = S and S.enabled and S.opt.level
		if not shotAnyway and G("Screenshot") then LZ.After(1.6, function() pcall(_G.Screenshot) end) end
	end
end)

----------------------------------------------------------------------
-- 5 Rested XP
----------------------------------------------------------------------
function mod:CheckRested()
	local rested, max = num(call(G("GetXPExhaustion"))), num(call(G("UnitXPMax"), "player"))
	if max <= 0 or myLevel() >= maxLevel() then return end
	if rested >= max * 1.5 * 0.99 and once("restfull", 3600) then
		self:Say("rest", T("Deine Erholung ist voll (150 %) – die nächsten Gegner geben doppelte EP.", "Your rested XP is full (150 %) – the next enemies give double XP."), "cheer")
	end
end

local function camping()
	if call(G("IsResting")) or myLevel() >= maxLevel() then return end
	local where = nearest("service:inn")
	if where then
		mod:Say("rest", string.format(T("Im Gasthaus auszuloggen gibt mehr Erholung – nächstes: %s.", "Logging out at an inn gives more rested XP – nearest: %s."), where))
	end
end

----------------------------------------------------------------------
-- 7 Wanted items
----------------------------------------------------------------------
local function wishes()
	LZ.gdb.itemWishes = LZ.gdb.itemWishes or {}
	return LZ.gdb.itemWishes
end

function mod:WishFind(text)
	text = LZ.Trim(text or "")
	local id = LZ.ItemID(text) or tonumber(text)
	if id then return id, text:match("%[(.-)%]") end
	local want = text:lower()
	if want == "" then return nil end
	for wid, w in pairs(wishes()) do
		if (w.name or ""):lower():find(want, 1, true) then return wid, w.name end
	end
end

function mod:WishAdd(text)
	local id, name = self:WishFind(text)
	if not id then return nil, T("Gegenstand fehlt – Shift-Klick auf den Gegenstand fügt ihn hinter dem Befehl ein.", "Item missing – shift-click the item to put it after the command.") end
	name = name or C.GetItemName(id) or ("#" .. id)
	wishes()[id] = { name = name, added = time(), by = LZ.charKey }
	local out = { string.format(T("Auf der Wunschliste: %s. Ich melde mich, wenn er droppt, ein Händler ihn hat oder er im Auktionshaus auftaucht.",
		"On the wish list: %s. I tell you when it drops, a vendor has it or it shows up in the auction house."), name) }
	local A = LZ.modules.Alts
	if A and A.Search then
		local ok, found = pcall(A.Search, A, tostring(id))
		if ok and type(found) == "table" then
			for _, f in ipairs(found) do
				if f.char ~= LZ.charKey then
					out[#out + 1] = string.format(T("Übrigens: %s hat schon %d davon (%s).", "By the way: %s already has %d (%s)."),
						(f.char:match("^([^%-]+)") or f.char), f.n or 1, f.where == "bank" and T("Bank", "bank") or T("Taschen", "bags"))
				end
			end
		end
	end
	return id, table.concat(out, " ")
end

function mod:WishRemove(text)
	local id, name = self:WishFind(text)
	if id and wishes()[id] then
		name = wishes()[id].name or name
		wishes()[id] = nil
		return name
	end
end

function mod:WishList()
	local list = {}
	for id, w in pairs(wishes()) do list[#list + 1] = { id = id, name = w.name or ("#" .. id), added = w.added } end
	table.sort(list, function(a, b) return (a.added or 0) < (b.added or 0) end)
	return list
end

LZ.Listen("LootSelf", function(itemID, link, count, quality)
	if not mod.enabled then return end
	local w = itemID and wishes()[itemID]
	if w then
		wishes()[itemID] = nil
		mod:Say("wish", string.format(T("Da ist er: %s! Von der Wunschliste gestrichen.", "There it is: %s! Struck off the wish list."), itemName(itemID, link)), "cheer", true)
		return
	end
	mod:Loot(itemID, link, count, quality)
end)

LZ.Listen("PriceRecorded", function(itemID, price)
	local w = mod.enabled and wishes()[itemID]
	if not w or not once("ah" .. itemID, 3600) then return end
	mod:Say("wish", string.format(T("%s ist im Auktionshaus – ab %s.", "%s is in the auction house – from %s."), w.name or itemName(itemID), LZ.FormatMoney(price)), "exclaim", true)
end)

----------------------------------------------------------------------
-- 8 Valuable loot
----------------------------------------------------------------------
function mod:Value(itemID)
	local Pr = LZ.modules.Prices
	local ah
	if Pr and Pr.Average then ah = Pr:Average(itemID, 30) end
	if not ah and LZ.gdb.prices and LZ.gdb.prices[itemID] then ah = LZ.gdb.prices[itemID].last end
	return ah, C.GetSellPrice(itemID)
end

function mod:Loot(itemID, link, count, quality)
	if not itemID or not self.opt.loot then return end
	count = count or 1
	if num(quality) >= 4 then
		self:Say("loot", string.format(T("Wow, %s!", "Wow, %s!"), itemName(itemID, link)), "cheer")
		return
	end
	local ah, vendor = self:Value(itemID)
	local min = num(self.opt.lootMin)
	if min <= 0 or not once("loot" .. itemID, 60) then return end
	if ah and ah * count >= min then
		self:Say("loot", string.format(T("%s bringt etwa %s im Auktionshaus.", "%s is worth about %s in the auction house."), itemName(itemID, link), LZ.FormatMoney(ah * count)), "exclaim")
	elseif vendor and vendor * count >= min then
		self:Say("loot", string.format(T("%s bringt %s beim Händler.", "%s sells for %s at a vendor."), itemName(itemID, link), LZ.FormatMoney(vendor * count)))
	elseif num(quality) == 3 then
		self:Say("loot", string.format(T("Ein seltener Fund: %s.", "A rare find: %s."), itemName(itemID, link)), "exclaim")
	end
end

----------------------------------------------------------------------
-- 10 Repairs, bags, gray items
----------------------------------------------------------------------
local function lowestDurability()
	local low
	for slot = 1, 19 do
		local cur, max = call(G("GetInventoryItemDurability"), slot)
		if cur and max and max > 0 then
			local p = cur / max * 100
			if not low or p < low then low = p end
		end
	end
	return low
end
mod.LowestDurability = lowestDurability

function mod:CheckDurability()
	local low = lowestDurability()
	if not low then return end
	local stage = low <= 10 and 2 or (low <= 25 and 1 or 0)
	if stage == 0 then self.durStage = 0 return end
	if stage <= (self.durStage or 0) then return end
	self.durStage = stage
	local where = nearest("vendor:repair")
	self:Say("gear", string.format(stage == 2 and T("Deine Ausrüstung ist fast kaputt (%d %%) – dringend reparieren!", "Your gear is almost broken (%d %%) – repair it soon!")
		or T("Ausrüstung bei %d %% – bald reparieren.", "Gear at %d %% – repair it soon."), math.floor(low))
		.. (where and (T(" Nächster Reparatur-Händler: ", " Nearest repair vendor: ") .. where .. ".") or ""), "exclaim", true)
end

local function freeSlots()
	local CC = _G.C_Container
	local f = (type(CC) == "table" and CC.GetContainerNumFreeSlots) or G("GetContainerNumFreeSlots")
	local free, total = 0, 0
	for _, bag in ipairs(C.BagIDs()) do
		local slots = C.NumSlots(bag)
		if slots > 0 then
			local fr, kind = call(f, bag)
			if kind == nil or kind == 0 then
				total = total + slots
				if fr then free = free + fr
				else for s = 1, slots do if not C.ItemAt(bag, s) then free = free + 1 end end end
			end
		end
	end
	return free, total
end
mod.FreeSlots = freeSlots

function mod:CheckBags()
	local free, total = freeSlots()
	if total == 0 then return end
	local before = self.freeBefore
	self.freeBefore = free
	if not before then return end
	if free == 0 and before > 0 then
		self:Say("gear", T("Deine Taschen sind voll!", "Your bags are full!"), "exclaim", true)
	elseif free <= 2 and before > 2 then
		self:Say("gear", string.format(T("Nur noch %d Taschenplätze frei.", "Only %d bag slots left."), free))
	end
end

function mod:AtMerchant()
	local A = LZ.modules.Automation
	local autoGrey = A and A.enabled and A.opt.sellGrey
	local autoRepair = A and A.enabled and A.opt.repair
	if self.opt.gear and not autoGrey then
		local n, value = 0, 0
		for _, bag in ipairs(C.BagIDs()) do
			for s = 1, C.NumSlots(bag) do
				local id, count, quality, _, noValue = C.ItemAt(bag, s)
				if id and quality == 0 and not noValue then
					n = n + 1
					value = value + C.GetSellPrice(id) * (count or 1)
				end
			end
		end
		if n > 0 and value > 0 then
			self:Say("gear", string.format(T("Du hast %d graue Gegenstände für %s dabei – Rechtsklick verkauft sie.", "You carry %d gray items worth %s – right-click sells them."), n, LZ.FormatMoney(value)))
		end
	end
	if self.opt.gear and not autoRepair and call(G("CanMerchantRepair")) then
		local cost = num(call(G("GetRepairAllCost")))
		if cost > 0 then self:Say("gear", string.format(T("Reparieren kostet hier %s.", "Repairs cost %s here."), LZ.FormatMoney(cost))) end
	end
	-- 7 and 11: what this vendor sells
	local wanted, recipes = {}, {}
	local mine = self:MyProfessions()
	for i = 1, num(call(G("GetMerchantNumItems"))) do
		local link = call(G("GetMerchantItemLink"), i)
		local id = LZ.ItemID(link)
		if id and wishes()[id] then
			local _, _, price = call(G("GetMerchantItemInfo"), i)
			wanted[#wanted + 1] = link .. (num(price) > 0 and (" (" .. LZ.FormatMoney(price) .. ")") or "")
		end
		if id and self.opt.prof then
			local _, _, _, _, _, classID, subID = call(G("GetItemInfoInstant"), link)
			local prof = classID == 9 and RECIPE_PROF[subID]
			if prof and mine[prof] and not self:KnownAtMerchant(i) then recipes[#recipes + 1] = link end
		end
	end
	if #wanted > 0 then
		self:Say("wish", T("Dieser Händler hat etwas von deiner Wunschliste: ", "This vendor has something from your wish list: ") .. table.concat(wanted, ", "), "exclaim", true)
	end
	if #recipes > 0 then
		self:Say("prof", T("Rezepte für dich hier: ", "Recipes for you here: ") .. table.concat(recipes, ", ", 1, math.min(#recipes, 4))
			.. (#recipes > 4 and string.format(T(" und %d weitere", " and %d more"), #recipes - 4) or ""), "exclaim")
	end
end

----------------------------------------------------------------------
-- 11 Professions
----------------------------------------------------------------------
-- skill line names (both languages) -> guard key
local PROF_KEYS = {
	["alchemie"] = "alchemy", ["alchemy"] = "alchemy",
	["schmiedekunst"] = "blacksmithing", ["blacksmithing"] = "blacksmithing",
	["verzauberkunst"] = "enchanting", ["enchanting"] = "enchanting",
	["ingenieurskunst"] = "engineering", ["engineering"] = "engineering",
	["kräuterkunde"] = "herbalism", ["herbalism"] = "herbalism",
	["lederverarbeitung"] = "leatherworking", ["leatherworking"] = "leatherworking",
	["bergbau"] = "mining", ["mining"] = "mining",
	["kürschnerei"] = "skinning", ["skinning"] = "skinning",
	["schneiderei"] = "tailoring", ["tailoring"] = "tailoring",
	["kochkunst"] = "cooking", ["cooking"] = "cooking",
	["erste hilfe"] = "firstaid", ["first aid"] = "firstaid",
	["angeln"] = "fishing", ["fishing"] = "fishing",
}
RECIPE_PROF = { [1] = "leatherworking", [2] = "tailoring", [3] = "engineering", [4] = "blacksmithing", [5] = "cooking",
	[6] = "alchemy", [7] = "firstaid", [8] = "enchanting", [9] = "fishing" }
mod.PROF_KEYS = PROF_KEYS

function mod:Skills()
	local out = {}
	local num_ = num(call(G("GetNumSkillLines")))
	for i = 1, num_ do
		local name, header, _, rank, _, _, max = call(G("GetSkillLineInfo"), i)
		local key = type(name) == "string" and PROF_KEYS[name:lower()]
		if key and not header then out[#out + 1] = { name = name, key = key, rank = num(rank), max = num(max) } end
	end
	return out
end

function mod:MyProfessions()
	local out = {}
	for _, s in ipairs(self:Skills()) do out[s.key] = s end
	return out
end

-- "Already known" in the tooltip of a vendor's item
local scanTip
function mod:KnownAtMerchant(i)
	local known = G("ITEM_SPELL_KNOWN")
	if type(known) ~= "string" then return false end
	if not scanTip then
		scanTip = CreateFrame("GameTooltip", "LeeroylinkScanTip", nil, "GameTooltipTemplate")
	end
	if not (scanTip.SetOwner and scanTip.SetMerchantItem) then return false end
	scanTip:SetOwner(_G.WorldFrame or UIParent, "ANCHOR_NONE")
	pcall(scanTip.SetMerchantItem, scanTip, i)
	for l = 1, num(call(scanTip.NumLines, scanTip)) do
		local fs = _G["LeeroylinkScanTipTextLeft" .. l]
		local t = fs and fs.GetText and fs:GetText()
		if t == known then return true end
	end
	return false
end

-- the rank cap reached and the level for the next rank there: tell (once per rank)
function mod:CheckSkills(force)
	local lvl = myLevel()
	for _, s in ipairs(self:Skills()) do
		local need = PROF_TIERS[s.max]
		if need and s.rank >= s.max - 5 and lvl >= need and once("tier" .. s.key .. s.max, force and 0 or nil) then
			local where = nearest("prof:" .. s.key)
			self:Say("prof", string.format(T("%s steht bei %d/%d – beim Lehrer die nächste Stufe lernen.", "%s is at %d/%d – learn the next rank at the trainer."), s.name, s.rank, s.max)
				.. (where and (T(" Nächster: ", " Nearest: ") .. where .. ".") or ""), "exclaim")
		end
	end
end

-- recipes the bags have everything for: { name, n, d (optimal/medium/easy/trivial), prof }
function mod:Craftable()
	local out = {}
	local count = G("GetItemCount")
	for prof, book in pairs(LZ.char.recipes or {}) do
		for name, e in pairs(book.list or {}) do
			if type(e.r) == "table" and #e.r > 0 then
				local can
				for _, r in ipairs(e.r) do
					if not r.id then can = 0 break end
					local have = num(call(count, r.id))
					local times = math.floor(have / math.max(1, r.n or 1))
					can = can and math.min(can, times) or times
				end
				if can and can > 0 then out[#out + 1] = { name = name, n = can, d = e.d, prof = prof } end
			end
		end
	end
	local rank = { optimal = 1, medium = 2, easy = 3, trivial = 4 }
	table.sort(out, function(a, b)
		local ra, rb = rank[a.d or ""] or 5, rank[b.d or ""] or 5
		if ra ~= rb then return ra < rb end
		return a.name < b.name
	end)
	return out
end

-- new things to craft that still give skill points
function mod:CheckCraftable()
	local list = self:Craftable()
	local fresh = {}
	self.craftSeen = self.craftSeen or {}
	for _, c in ipairs(list) do
		if (c.d == "optimal" or c.d == "medium") and not self.craftSeen[c.name] then fresh[#fresh + 1] = c end
		self.craftSeen[c.name] = true
	end
	if #fresh == 0 or not self.craftReady then self.craftReady = true return end
	if not once("craft", 300) then return end
	local parts = {}
	for i = 1, math.min(2, #fresh) do parts[i] = string.format("%s (%dx)", fresh[i].name, fresh[i].n) end
	self:Say("prof", T("Du kannst jetzt herstellen: ", "You can craft now: ") .. table.concat(parts, ", ") .. T(" – das bringt noch Skillpunkte.", " – that still gives skill points."))
end

function mod:CraftReport()
	local list = self:Craftable()
	if #list == 0 then return T("Mit deinen Taschen kannst du gerade nichts herstellen (bekannt sind nur Rezepte, deren Berufsfenster du einmal geöffnet hast).",
		"Nothing to craft with your bags right now (known are only recipes whose profession window you opened once).") end
	local colors = { optimal = "ff8040", medium = "ffff00", easy = "40c040", trivial = "808080" }
	local lines = { LZ.Color("ffd100", T("Das kannst du jetzt herstellen:", "You can craft now:")) }
	for i = 1, math.min(15, #list) do
		local c = list[i]
		lines[#lines + 1] = LZ.Color(colors[c.d or ""] or "ffffff", string.format("%s  %dx", c.name, c.n)) .. LZ.Color("808080", "  " .. c.prof)
	end
	if #list > 15 then lines[#lines + 1] = string.format(T("… und %d weitere", "… and %d more"), #list - 15) end
	return table.concat(lines, "\n")
end

----------------------------------------------------------------------
-- 12 Checklists, 13 notes and reminders, 14 alts
----------------------------------------------------------------------
function mod:OpenTasks()
	local open = {}
	for _, t in ipairs(LZ.char.tasks or {}) do if not t.done then open[#open + 1] = t.text end end
	return open
end

local function reminders()
	LZ.char.reminders = LZ.char.reminders or {}
	return LZ.char.reminders
end

-- "text" (next login), "stufe 25 text", "hier text" (this zone)
function mod:Remind(text)
	text = LZ.Trim(text or "")
	if text == "" then return nil end
	local r = { made = time() }
	local lvl, rest = text:match("^[Ss]tufe%s+(%d+)%s+(.+)$")
	if not lvl then lvl, rest = text:match("^[Ll]evel%s+(%d+)%s+(.+)$") end
	if lvl then
		r.level, r.text = tonumber(lvl), rest
	else
		local here = text:match("^[Hh]ier%s+(.+)$") or text:match("^[Hh]ere%s+(.+)$")
		if here then r.zone, r.text = zoneText(), here else r.text = text end
	end
	r.text = r.text:sub(1, 200)
	table.insert(reminders(), r)
	return r
end

function mod:FireReminders(kind, value)
	local list = reminders()
	for i = #list, 1, -1 do
		local r = list[i]
		local due = (kind == "login" and not r.level and not r.zone and num(r.made) < (mod.loginAt or 0))
			or (kind == "level" and r.level and value >= r.level)
			or (kind == "zone" and r.zone and value == r.zone)
		if due then
			table.remove(list, i)
			self:Say("notes", T("Erinnerung: ", "Reminder: ") .. r.text, "exclaim", true)
		end
	end
end

local function zoneNote()
	local z = zoneText()
	if not z then return end
	mod:FireReminders("zone", z)
	local notes = LZ.gdb.notes and LZ.gdb.notes.zones
	local note = notes and notes[z]
	if note and note.text and once("zn" .. z, 600) then mod:Say("notes", string.format("%s: %s", z, note.text)) end
end

local function targetNote()
	if not call(G("UnitExists"), "target") then return end
	local guid = call(G("UnitGUID"), "target")
	local key
	if type(guid) == "string" then
		local kind, npcID = guid:match("^(%a+)%-%d+%-%d+%-%d+%-%d+%-(%d+)")
		if (kind == "Creature" or kind == "Vehicle") and npcID then key = "npc:" .. npcID end
	end
	local name = call(G("UnitName"), "target")
	if not key and call(G("UnitIsPlayer"), "target") and name then key = "player:" .. name end
	local notes = LZ.gdb.notes and LZ.gdb.notes.units
	local note = key and notes and notes[key]
	if note and note.text and once("tn" .. key, 300) then mod:Say("notes", string.format(T("Notiz zu %s: %s", "Note on %s: %s"), name or "?", note.text)) end
end

-- alts whose rested XP has filled up while they were away (estimate: 5 % of a level per 8 hours at an inn,
-- a quarter of that elsewhere, at most 150 %)
function mod:RestedAlts()
	local out, now, max = {}, time(), maxLevel()
	for key, c in pairs(LZ.db.chars or {}) do
		local info = c.info
		if key ~= LZ.charKey and type(info) == "table" and num(info.xpMax) > 0 and num(info.level) > 0 and num(info.level) < max and info.updated then
			local cap = num(info.xpMax) * 1.5
			local gained = (now - num(info.updated)) / 28800 * 0.05 * num(info.xpMax) * (info.resting and 1 or 0.25)
			if num(info.rested) + gained >= cap * 0.98 then
				out[#out + 1] = { key = key, name = key:match("^([^%-]+)") or key, level = num(info.level), updated = info.updated }
			end
		end
	end
	table.sort(out, function(a, b) return a.level > b.level end)
	return out
end

function mod:CheckAlts()
	local list = self:RestedAlts()
	LZ.gdb.altRestTold = LZ.gdb.altRestTold or {}
	local fresh = {}
	for _, a in ipairs(list) do
		if LZ.gdb.altRestTold[a.key] ~= a.updated then
			LZ.gdb.altRestTold[a.key] = a.updated
			fresh[#fresh + 1] = string.format("%s (%d)", a.name, a.level)
		end
	end
	if #fresh > 0 then
		self:Say("alts", T("Voll erholt: ", "Fully rested: ") .. table.concat(fresh, ", ") .. ".")
	end
end

----------------------------------------------------------------------
-- 15 Level race, 16 layer switch
----------------------------------------------------------------------
function mod:CheckRace()
	local R = LZ.modules.Race
	if not (R and R.enabled and R.MyRaces) then return end
	local me = myLevel()
	for _, r in ipairs(R:MyRaces()) do
		if not R:Ended(r) then
			for key, m in pairs(r.members or {}) do
				local online = m.got and time() - m.got < 6 * 60
				if online and m.name and once("online" .. r.id .. key, 3 * 3600) then
					local diff = num(m.lvl) - me
					local rel = diff > 0 and string.format(T("%d Stufen vor dir", "%d levels ahead of you"), diff)
						or diff < 0 and string.format(T("%d Stufen hinter dir", "%d levels behind you"), -diff)
						or T("gleichauf mit dir", "level with you")
					if diff == 1 then rel = T("1 Stufe vor dir", "1 level ahead of you") elseif diff == -1 then rel = T("1 Stufe hinter dir", "1 level behind you") end
					self:Say("race", string.format(T("%s spielt gerade – Stufe %d, %s.", "%s is playing – level %d, %s."), m.name, num(m.lvl), rel))
				end
			end
		end
	end
end

-- once a week: how far you got in each race
function mod:RaceWeek()
	local R = LZ.modules.Race
	if not (R and R.enabled and R.MyRaces) then return end
	local week = date("%Y-%W")
	local c = LZ.char
	c.raceWeekAt = c.raceWeekAt or {}
	local said = false
	for _, r in ipairs(R:MyRaces()) do
		local m = r.members and r.members[(call(G("UnitName"), "player") or ""):lower()]
		if m then
			local snap = c.raceWeekAt[r.id]
			if snap and snap.week ~= week and not R:Ended(r) then
				local place, of = R:PlaceOf(r)
				local first = R:Standings(r)[1]
				self:Say("race", string.format(T("Wochenrückblick %s: +%s EP, Platz %d von %d%s.", "Weekly review %s: +%s XP, place %d of %d%s."),
					q(r.name), n(num(m.gained) - num(snap.gained)), place or 0, of or 0,
					(first and first.m.name and place ~= 1) and string.format(T(" – vorne: %s", " – ahead: %s"), first.m.name) or ""))
				said = true
			end
			if not snap or snap.week ~= week then c.raceWeekAt[r.id] = { week = week, gained = num(m.gained) } end
		end
	end
	return said
end

LZ.Listen("LayerState", function(state, name)
	name = name or "?"
	local text = state == "asking" and string.format(T("Ich frage %s nach einer Einladung …", "Asking %s for an invite …"), name)
		or state == "waiting" and string.format(T("Warte auf die Einladung von %s.", "Waiting for %s's invite."), name)
		or state == "joined" and string.format(T("In der Gruppe von %s – gleich bist du auf dem neuen Layer.", "In %s's group – you move to the new layer in a moment."), name)
		or state == "done" and string.format(T("Geschafft – du bist jetzt auf dem Layer von %s.", "Done – you are on %s's layer now."), name)
	if text then mod:Say("layer", text, state == "done" and "cheer" or "talk") end
end)

----------------------------------------------------------------------
-- 17 Deaths, elite and rare enemies
----------------------------------------------------------------------
local DEATH = {
	{ "Autsch. Der Geistheiler wartet schon.", "Ouch. The spirit healer is waiting." },
	{ "Kopf hoch – das war Tod Nr. %d.", "Chin up – that was death no. %d." },
	{ "Das zählt nicht. Na gut, ein bisschen.", "That doesn't count. Well, a little." },
	{ "Beim nächsten Mal ziehen wir einen weniger.", "Next time we pull one less." },
}

LZ.Listen("PlayerDied", function(reckless, deaths)
	if reckless then
		mod:Say("events", string.format(T("Das war wohl ein Leeroy-Moment. (Tod Nr. %d)", "That was a Leeroy moment. (death no. %d)"), num(deaths)), "laugh")
	else
		mod:Say("events", string.format(P(DEATH[math.random(#DEATH)]), num(deaths)), "question")
	end
end)

LZ.Listen("Kill", function(name, c)
	if c == "rare" or c == "rareelite" then
		mod:Say("events", string.format(T("Seltener Gegner besiegt: %s!", "Rare enemy defeated: %s!"), name or "?"), "cheer")
	elseif c == "boss" then
		mod:Say("events", string.format(T("%s ist gefallen!", "%s has fallen!"), name or "?"), "cheer")
	elseif c == "elite" and once("elitekill", 120) then
		mod:Say("events", string.format(T("Elite geschafft: %s.", "Elite down: %s."), name or "?"), "cheer")
	end
	mod:CountKill()
end)

local function targetCheck()
	if not call(G("UnitExists"), "target") or call(G("UnitIsDead"), "target") or not call(G("UnitCanAttack"), "player", "target") then return end
	if call(G("UnitIsPlayer"), "target") then return end
	local c = call(G("UnitClassification"), "target")
	local name = call(G("UnitName"), "target") or "?"
	if (c == "rare" or c == "rareelite") and once("rare" .. name, 1800) then
		mod:Say("events", string.format(T("Ein seltener Gegner: %s!", "A rare enemy: %s!"), name), "exclaim")
	elseif c == "worldboss" and once("wb" .. name, 1800) then
		mod:Say("events", string.format(T("Ein Weltboss: %s – lieber mit Verstärkung!", "A world boss: %s – better bring friends!"), name), "exclaim")
	elseif c == "elite" then
		local lvl = num(call(G("UnitLevel"), "target"))
		if (lvl < 0 or lvl >= myLevel() + 2) and once("elite" .. name, 600) then
			mod:Say("events", string.format(T("Vorsicht: %s ist Elite%s.", "Careful: %s is elite%s."), name,
				lvl > 0 and string.format(T(" und Stufe %d", " and level %d"), lvl) or T(" und viel stärker", " and much stronger")), "exclaim")
		end
	end
end

----------------------------------------------------------------------
-- 18 Records and milestones
----------------------------------------------------------------------
local QUEST_STEPS = { 10, 25, 50, 100, 200, 300, 500, 750, 1000, 1500, 2000, 3000 }
local KILL_STEPS = { 100, 250, 500, 1000, 2500, 5000, 10000, 25000, 50000 }

local function records()
	LZ.char.records = LZ.char.records or { quests = 0, kills = 0, bestRate = 0, longest = 0 }
	return LZ.char.records
end
mod.Records = records

local function milestone(steps, before, after)
	for _, s in ipairs(steps) do if before < s and after >= s then return s end end
end

function mod:CountQuest()
	local r = records()
	local before = num(r.quests)
	r.quests = before + 1
	local s = milestone(QUEST_STEPS, before, r.quests)
	if s then self:Say("records", string.format(T("Das war deine %d. Quest mit diesem Charakter!", "That was your %dth quest with this character!"), s), "cheer") end
end

function mod:CountKill()
	local r = records()
	local before = num(r.kills)
	r.kills = before + 1
	local s = milestone(KILL_STEPS, before, r.kills)
	if s then self:Say("records", string.format(T("%s Gegner besiegt mit diesem Charakter!", "%s enemies defeated with this character!"), n(s)), "cheer") end
end

-- best XP per hour (a session of at least half an hour) and the longest session
function mod:CheckRecords()
	local M = LZ.modules.Mascot
	if not (M and M.Stats) then return end
	local st = M:Stats()
	local r = records()
	if st.played >= 1800 and st.rate > num(r.bestRate) then
		if num(r.bestRate) > 0 and not self.rateTold then
			self.rateTold = true
			self:Say("records", string.format(T("Neuer Rekord: %s EP pro Stunde!", "New record: %s XP per hour!"), n(st.rate)), "cheer")
		end
		r.bestRate, r.bestRateAt = st.rate, time()
	end
	if st.played > num(r.longest) then
		if num(r.longest) >= 3600 and not self.longTold then
			self.longTold = true
			self:Say("records", string.format(T("Deine längste Sitzung bisher: %s.", "Your longest session so far: %s."), LZ.Duration(st.played)))
		end
		r.longest = st.played
	end
end

----------------------------------------------------------------------
-- 19 Review of the day
----------------------------------------------------------------------
local function countOf(t)
	if type(t) ~= "table" then return 0 end
	local k = 0
	for _ in pairs(t) do k = k + 1 end
	return k
end

function mod:Today()
	local d = date("*t")
	local midnight = time() - ((d.hour or 0) * 3600 + (d.min or 0) * 60 + (d.sec or 0))
	local sum = { played = 0, xp = 0, money = 0, quests = 0, kills = 0, levels = 0, deaths = 0 }
	local function add(s)
		if type(s) ~= "table" or num(s.start) < midnight or (s.char and s.char ~= LZ.charKey) then return end
		sum.played = sum.played + num(s.played)
		sum.xp = sum.xp + num(s.xp and s.xp.total)
		sum.money = sum.money + num(s.money and s.money.income) - num(s.money and s.money.spent)
		sum.quests = sum.quests + countOf(s.quests and s.quests.done)
		sum.kills = sum.kills + num(s.kills and s.kills.n)
		sum.levels = sum.levels + math.max(0, num(s.level and s.level.to) - num(s.level and s.level.from))
		sum.deaths = sum.deaths + num(s.deathN)
	end
	local S = LZ.modules.Session
	local cur = S and S.enabled and S.Current and S:Current()
	for _, s in ipairs(LZ.gdb.sessionLog or {}) do if s ~= cur then add(s) end end
	if cur then
		if S.Update then pcall(S.Update, S) end
		add(cur)
	end
	return sum
end

function mod:Review()
	local t = self:Today()
	if t.played < 60 then return T("Heute ist noch nicht viel passiert.", "Not much happened today yet.") end
	local parts = { string.format(T("%s gespielt", "%s played"), LZ.Duration(t.played)) }
	if t.xp > 0 then parts[#parts + 1] = string.format(T("+%s EP", "+%s XP"), n(t.xp)) end
	if t.levels > 0 then parts[#parts + 1] = string.format(t.levels == 1 and T("1 Stufe", "1 level") or T("%d Stufen", "%d levels"), t.levels) end
	if t.money ~= 0 then parts[#parts + 1] = (t.money > 0 and "+" or "-") .. LZ.FormatMoney(math.abs(t.money)) end
	if t.quests > 0 then parts[#parts + 1] = string.format(T("%d Quests", "%d quests"), t.quests) end
	if t.kills > 0 then parts[#parts + 1] = string.format(T("%s Gegner", "%s enemies"), n(t.kills)) end
	if t.deaths > 0 then parts[#parts + 1] = string.format(t.deaths == 1 and T("1 Tod", "1 death") or T("%d Tode", "%d deaths"), t.deaths) end
	return T("Heute: ", "Today: ") .. table.concat(parts, " · ") .. "."
end

local function loggingOut()
	if mod.opt.day then
		local M = LZ.modules.Mascot
		local text = mod:Review()
		if M and M.enabled and M.opt.window then M:Say(text, true, "wave") else mod:Print(text) end
	end
	if mod.opt.rest then camping() end
end

----------------------------------------------------------------------
-- 22 Updates, 23 errors and FPS
----------------------------------------------------------------------
function mod:CheckUpdates()
	local imp = LZ.import
	if not imp then return end
	local nUp = type(imp.updates) == "table" and #imp.updates or 0
	if nUp > 0 then
		self:Say("updates", string.format(nUp == 1 and T("1 Addon-Update wartet – Leeroyzan installiert es beim nächsten Start.", "1 addon update is waiting – Leeroyzan installs it next time it starts.")
			or T("%d Addon-Updates warten – Leeroyzan installiert sie beim nächsten Start.", "%d addon updates are waiting – Leeroyzan installs them next time it starts."), nUp))
	end
	local U = LZ.modules.Updates
	local news = U and U.UnseenNews and #U:UnseenNews() or 0
	if news > 0 then self:Say("updates", string.format(T("Es gibt %d neue Changelogs – /lz neu.", "There are %d new changelogs – /lz news."), news)) end
end

LZ.Listen("AddonError", function(addon)
	if once("err" .. tostring(addon), 600) then
		local who = (addon == nil or addon == "?") and T("ein Addon", "an addon") or tostring(addon)
		mod:Say("tech", string.format(T("Hoppla, %s hat einen Fehler geworfen – Details mit /lz fehler.", "Oops, %s threw an error – details with /lz errors."), who), "question")
	end
end)

local lowFPS = 0
local function checkFPS()
	if inCombat() then lowFPS = 0 return end
	local fps = num(call(G("GetFramerate")))
	if fps > 0 and fps < 15 then lowFPS = lowFPS + 1 else lowFPS = 0 end
	if lowFPS >= 3 and once("fps", 1800) then
		mod:Say("tech", string.format(T("Die FPS sind niedrig (%d). /lz speicher zeigt die schwersten Addons.", "FPS are low (%d). /lz memory shows the heaviest addons."), math.floor(fps)))
	end
end

----------------------------------------------------------------------
-- Events and timers
----------------------------------------------------------------------
mod:Event("UPDATE_INVENTORY_DURABILITY", function(self) if self.opt.gear then self:CheckDurability() end end)
local bagsQueued
mod:Event("BAG_UPDATE_DELAYED", function(self)
	if bagsQueued then return end
	bagsQueued = true
	LZ.After(1, function()
		bagsQueued = nil
		if not self.enabled then return end
		if self.opt.gear then LZ:Safe(self.CheckBags, self) end
		if self.opt.prof then LZ:Safe(self.CheckCraftable, self) end
	end)
end)
mod:Event("MERCHANT_SHOW", function(self) LZ.After(0.3, function() LZ:Safe(self.AtMerchant, self) end) end)
mod:Event("PLAYER_TARGET_CHANGED", function(self)
	if self.opt.events then targetCheck() end
	if self.opt.notes then targetNote() end
end)
mod:Event("ZONE_CHANGED_NEW_AREA", function(self) if self.opt.notes then LZ.After(2, zoneNote) end end)
mod:Event("SKILL_LINES_CHANGED", function(self) if self.opt.prof then self:CheckSkills() end end)
mod:Event("PLAYER_CAMPING", function() LZ:Safe(loggingOut) end)
mod:Event("PLAYER_QUITING", function() LZ:Safe(loggingOut) end)
mod:Event("UPDATE_EXHAUSTION", function(self) if self.opt.rest then self:CheckRested() end end)

-- a while after logging in: open tasks, rested alts, updates, the race week, professions, gear
function mod:LoginHints()
	if not self.enabled then return end
	if self.opt.tasks then
		local open = self:OpenTasks()
		if #open > 0 then
			self:Say("tasks", T("Heute noch offen: ", "Still open today: ") .. table.concat(open, ", ", 1, math.min(3, #open))
				.. (#open > 3 and string.format(T(" (+%d)", " (+%d)"), #open - 3) or "") .. ".")
		end
	end
	if self.opt.alts then LZ:Safe(self.CheckAlts, self) end
	if self.opt.updates then LZ:Safe(self.CheckUpdates, self) end
	if self.opt.race then LZ:Safe(self.RaceWeek, self) end
	if self.opt.prof then LZ:Safe(self.CheckSkills, self) end
	self.freeBefore = (freeSlots())
	if self.opt.gear then LZ:Safe(self.CheckDurability, self) end
	LZ:Safe(self.CheckCraftable, self)
end

local ticker
function mod:OnEnable()
	self.loginAt = self.loginAt or time()
	LZ.After(8, function()
		if not self.enabled then return end
		if self.opt.rest then LZ:Safe(self.CheckRested, self) end
		if self.opt.notes then LZ:Safe(self.FireReminders, self, "login") end
	end)
	LZ.After(12, function() LZ:Safe(self.LoginHints, self) end)
	if not ticker and _G.C_Timer and C_Timer.NewTicker then
		local tick = 0
		ticker = C_Timer.NewTicker(10, function()
			if not mod.enabled then return end
			tick = tick + 1
			if mod.opt.tech then LZ:Safe(checkFPS) end
			if tick % 30 == 0 then                     -- every 5 minutes
				if mod.opt.records then LZ:Safe(mod.CheckRecords, mod) end
				if mod.opt.race then LZ:Safe(mod.CheckRace, mod) end
			end
		end)
	end
	local M = LZ.modules.Mascot
	if M and M.AddMenuPart and not self.menuAdded then
		self.menuAdded = true
		M:AddMenuPart(function() return mod:MenuPart() end)
	end
end

----------------------------------------------------------------------
-- The mascot's menu: questions, craft, review, wish list, hints
----------------------------------------------------------------------
function mod:MenuPart()
	if not self.enabled then return nil end
	local out = {}
	local Gd = LZ.modules.Guide
	if Gd and Gd.enabled and Gd.MenuTree then
		local ok, tree = pcall(Gd.MenuTree, Gd)
		if ok and type(tree) == "table" then out[#out + 1] = { text = T("Wo ist …?", "Where is …?"), children = tree } end
	end
	out[#out + 1] = { text = T("Was kann ich herstellen?", "What can I craft?"), fn = function()
		mod:Print(mod:CraftReport())
		local list = mod:Craftable()
		local M = LZ.modules.Mascot
		if M then M:Say(#list > 0 and string.format(T("%d Rezepte gehen gerade – die Liste steht im Chat.", "%d recipes work right now – the list is in the chat."), #list)
			or T("Gerade lässt sich nichts herstellen.", "Nothing to craft right now."), true, "talk") end
	end }
	out[#out + 1] = { text = T("Tagesrückblick", "Review of the day"), fn = function()
		local M = LZ.modules.Mascot
		if M then M:Say(mod:Review(), true, "talk") else mod:Print(mod:Review()) end
	end }
	local wl = {}
	for _, w in ipairs(self:WishList()) do
		local id = w.id
		wl[#wl + 1] = { text = w.name, fn = function()
			local name = mod:WishRemove(tostring(id))
			if name then mod:Print(string.format(T("Von der Wunschliste genommen: %s", "Removed from the wish list: %s"), name)) end
		end }
	end
	if #wl > 0 then wl[#wl + 1] = { sep = true } end
	wl[#wl + 1] = { text = T("Hinzufügen: /lz gesucht [Gegenstand] (Klick entfernt)", "Add: /lz wanted [item] (click removes)"), fn = function()
		mod:Print(T("Tippe /lz gesucht und Shift-Klicke den Gegenstand dahinter.", "Type /lz wanted and shift-click the item after it."))
	end }
	out[#out + 1] = { text = string.format(T("Wunsch-Gegenstände (%d)", "Wanted items (%d)"), #self:WishList()), children = wl }
	local topics = {}
	for _, t in ipairs(TOPICS) do
		local key = t.key
		topics[#topics + 1] = { text = P(t.label), checked = self.opt[key] and true or false, keep = true,
			isOn = function() return mod.opt[key] and true or false end, fn = function() mod.opt[key] = not mod.opt[key] end }
	end
	topics[#topics + 1] = { sep = true }
	topics[#topics + 1] = { text = T("Wichtiges im Chat, wenn das Maskottchen nicht zu sehen ist", "Important ones in the chat when the mascot cannot be seen"),
		checked = self.opt.chat and true or false, keep = true, isOn = function() return mod.opt.chat and true or false end,
		fn = function() mod.opt.chat = not mod.opt.chat end }
	local mins = {}
	for _, v in ipairs({ 2000, 5000, 10000, 50000, 100000 }) do
		mins[#mins + 1] = { text = LZ.FormatMoney(v), radio = true, checked = num(self.opt.lootMin) == v,
			isOn = function() return num(mod.opt.lootMin) == v end, fn = function() mod.opt.lootMin = v end }
	end
	topics[#topics + 1] = { text = T("Wertvolle Beute ab", "Valuable loot from"), children = mins }
	out[#out + 1] = { text = T("Hinweise", "Hints"), children = topics }
	return out
end

----------------------------------------------------------------------
-- Page and commands
----------------------------------------------------------------------
function mod:Summary()
	local on = 0
	for _, t in ipairs(TOPICS) do if self.opt[t.key] then on = on + 1 end end
	return string.format(T("%d von %d Themen an", "%d of %d topics on"), on, #TOPICS)
end

function mod:Report()
	local lines = { LZ.Color("ffd100", T("Heute", "Today")), self:Review(), "" }
	local wl = self:WishList()
	lines[#lines + 1] = LZ.Color("ffd100", string.format(T("Wunsch-Gegenstände (%d)", "Wanted items (%d)"), #wl))
	for _, w in ipairs(wl) do lines[#lines + 1] = w.name end
	lines[#lines + 1] = ""
	local rem = reminders()
	lines[#lines + 1] = LZ.Color("ffd100", string.format(T("Erinnerungen (%d)", "Reminders (%d)"), #rem))
	for i, r in ipairs(rem) do
		local when = r.level and string.format(T("bei Stufe %d", "at level %d"), r.level) or r.zone and string.format(T("in %s", "in %s"), r.zone) or T("beim nächsten Einloggen", "at the next login")
		lines[#lines + 1] = string.format("%d. %s  %s", i, r.text, LZ.Color("a0a0a0", when))
	end
	lines[#lines + 1] = ""
	local r = records()
	lines[#lines + 1] = LZ.Color("ffd100", T("Rekorde", "Records"))
	lines[#lines + 1] = string.format(T("Bestes EP/h: %s · längste Sitzung: %s · Quests: %d · Gegner: %s", "Best XP/h: %s · longest session: %s · quests: %d · enemies: %s"),
		n(num(r.bestRate)), LZ.Duration(num(r.longest)), num(r.quests), n(num(r.kills)))
	lines[#lines + 1] = ""
	lines[#lines + 1] = T("Befehle: /lz gesucht [Gegenstand] · /lz gesucht weg <Name> · /lz erinnern <Text> | stufe 25 <Text> | hier <Text> · /lz erinnern weg <Nr> · /lz herstellen · /lz rueckblick",
		"Commands: /lz wanted [item] · /lz wanted remove <name> · /lz remind <text> | level 25 <text> | here <text> · /lz remind remove <no> · /lz craft · /lz review")
	return table.concat(lines, "\n")
end

mod:Command({ "gesucht", "wanted", "wunschitem" }, function(self, rest)
	rest = LZ.Trim(rest or "")
	if rest == "" then self:Print(self:Report()) return end
	local sub, arg = rest:match("^(%S+)%s+(.+)$")
	if sub and (sub:lower() == "weg" or sub:lower() == "remove" or sub:lower() == "entfernen") then
		local name = self:WishRemove(arg)
		self:Print(name and string.format(T("Von der Wunschliste genommen: %s", "Removed from the wish list: %s"), name) or T("Nicht auf der Wunschliste.", "Not on the wish list."))
		return
	end
	local id, msg = self:WishAdd(rest)
	self:Print(msg)
	if id then
		local M = LZ.modules.Mascot
		if M and M.enabled then M:Say(T("Notiert – ich halte die Augen offen!", "Noted – I'll keep my eyes open!"), true, "bow") end
	end
end, { "gesucht [Gegenstand]", "Gegenstand auf die Wunschliste des Maskottchens", "put an item on the mascot's wish list" })

mod:Command({ "erinnern", "remind" }, function(self, rest)
	rest = LZ.Trim(rest or "")
	if rest == "" then self:Print(self:Report()) return end
	local sub, arg = rest:match("^(%S+)%s+(%d+)$")
	if sub and (sub:lower() == "weg" or sub:lower() == "remove") then
		local list = reminders()
		local i = tonumber(arg)
		if list[i] then
			local r = table.remove(list, i)
			self:Print(T("Erinnerung gelöscht: ", "Reminder removed: ") .. r.text)
		else
			self:Print(T("Keine Erinnerung mit dieser Nummer.", "No reminder with that number."))
		end
		return
	end
	local r = self:Remind(rest)
	if not r then return end
	local when = r.level and string.format(T("bei Stufe %d", "at level %d"), r.level) or r.zone and string.format(T("wenn du nach %s kommst", "when you get to %s"), r.zone) or T("beim nächsten Einloggen", "at the next login")
	self:Print(string.format(T("Ich erinnere dich %s: %s", "I'll remind you %s: %s"), when, r.text))
end, { "erinnern <Text>", "Erinnerung fürs nächste Einloggen, eine Stufe oder diese Zone", "reminder for the next login, a level or this zone" })

mod:Command({ "herstellen", "craft" }, function(self) self:Print(self:CraftReport()) end,
	{ "herstellen", "was du mit deinen Taschen herstellen kannst", "what you can craft with your bags" })

mod:Command({ "rueckblick", "review", "tag" }, function(self)
	local text = self:Review()
	local M = LZ.modules.Mascot
	if not (M and M.enabled and M:Say(text, true, "talk")) then self:Print(text) end
end, { "rueckblick", "Tagesrückblick", "review of the day" })
