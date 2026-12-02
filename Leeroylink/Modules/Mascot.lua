-- Mascot: a small companion on the screen – a figure from the game (Magni, Thrall, Hogger, a murloc …)
-- shown as the game's own 3D model – with the leveling numbers next to it and a speech bubble when
-- something happens: experience to the next level, experience of finished quests that still wait at
-- the quest giver, rested experience, experience per hour, time to the next level, the session's play
-- time and the place in a level race (Race.lua). Everything the experience bar addons show, without a bar.
local ADDON, LZ = ...
local T, P = LZ.T, LZ.P

local mod = LZ:NewModule("Mascot", {
	title = { "Maskottchen", "Mascot" },
	desc = {
		"Eine Figur aus dem Spiel (Magni, Thrall, Hogger, ein Murloc … oder dein Charakter) mit deinen Levelwerten: EP bis zur nächsten Stufe, offene Quest-EP, erholte EP, EP pro Stunde, Zeit bis zum Level, Sitzungszeit und dein Platz im Levelrennen. Bei Ereignissen spricht sie eine Sprechblase. Rechtsklick: Figur und Einstellungen, /lz maskottchen.",
		"A figure from the game (Magni, Thrall, Hogger, a murloc … or your character) with your leveling numbers: XP to the next level, pending quest XP, rested XP, XP per hour, time to level, session time and your place in the level race. It speaks a bubble when something happens. Right-click: figure and settings, /lz mascot.",
	},
	defaults = {
		window = true, bubbles = true, lock = false, maxLevel = false, hideBlizzard = false,
		lQuest = true, lRested = true, lRate = true, lEta = true, lSession = true, lRace = true,
		figure = "auto", scale = 1,
	},
	options = {
		{ key = "window", label = { "Maskottchen mit Werten zeigen", "Show the mascot with the numbers" } },
		{ key = "bubbles", label = { "Sprechblasen bei Ereignissen", "Speech bubbles when something happens" } },
		{ key = "lock", label = { "Festsetzen (nicht verschiebbar)", "Lock in place" } },
		{ key = "maxLevel", label = { "Auch auf Höchststufe zeigen", "Show at max level too" } },
		{ key = "hideBlizzard", label = { "Blizzards EP-Leiste ausblenden", "Hide Blizzard's experience bar" } },
		{ key = "lQuest", label = { "Zeile: offene Quest-EP", "Line: pending quest XP" } },
		{ key = "lRested", label = { "Zeile: erholte EP", "Line: rested XP" } },
		{ key = "lRate", label = { "Zeile: EP pro Stunde", "Line: XP per hour" } },
		{ key = "lEta", label = { "Zeile: Zeit bis zum Level", "Line: time to level" } },
		{ key = "lSession", label = { "Zeile: Sitzungszeit", "Line: session time" } },
		{ key = "lRace", label = { "Zeile: Levelrennen", "Line: level race" } },
	},
})

-- Figures: NPCs of the game, shown with PlayerModel:SetCreature. A model the client does not know
-- (an NPC from a later expansion) falls back to your own character.
mod.FIGURES = {
	{ key = "auto", name = { "Passend zur Fraktion", "Matching your faction" } },
	{ key = "magni", npc = 2784, name = { "Magni Bronzebart", "Magni Bronzebeard" }, voice = "dwarf" },
	{ key = "thrall", npc = 4949, name = { "Thrall", "Thrall" }, voice = "orc" },
	{ key = "cairne", npc = 3057, name = { "Cairne Bluthuf", "Cairne Bloodhoof" }, voice = "tauren" },
	{ key = "hogger", npc = 448, name = { "Hogger", "Hogger" }, voice = "gnoll" },
	{ key = "murloc", npc = 46, name = { "Murloc", "Murloc" }, voice = "murloc" },
	{ key = "gazlowe", npc = 3391, name = { "Gazlowe", "Gazlowe" }, voice = "goblin" },
	{ key = "gnome", npc = 7944, name = { "Gnomischer Tüftler", "Gnome tinkerer" }, voice = "gnome" },
	{ key = "mankrik", npc = 3432, name = { "Mankrik", "Mankrik" }, voice = "mankrik" },
	{ key = "me", unit = "player", name = { "Dein Charakter", "Your character" } },
}

-- a word of their own in front of some lines (written for Leeroylink, not quotes)
local VOICE = {
	dwarf = { "Bei meinem Bart!", "By my beard!" },
	orc = { "Hah!", "Hah!" },
	tauren = { "Ruhig, junger Freund.", "Easy, young one." },
	gnoll = { "Grrr!", "Grrr!" },
	murloc = { "Mrglglgl!", "Mrglglgl!" },
	goblin = { "Zeit ist Geld!", "Time is money!" },
	gnome = { "Faszinierend!", "Fascinating!" },
	mankrik = { "Hast du sie gesehen?", "Have you seen her?" },
}

local RATE_MIN = 300          -- seconds of play before an XP/h is shown

----------------------------------------------------------------------
-- Defensive game access
----------------------------------------------------------------------
local function pass(ok, ...) if ok then return ... end end
local function call(f, ...) if type(f) == "function" then return pass(pcall(f, ...)) end end
local function G(name) return _G[name] end
local function num(v) return type(v) == "number" and v or tonumber(v) or 0 end

function mod:Figure(key)
	key = key or self.opt.figure
	if type(key) == "number" or (type(key) == "string" and key:match("^%d+$")) then
		return { key = tostring(key), npc = tonumber(key), name = { "NPC " .. key, "NPC " .. key } }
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
	else
		st.played, st.gained, st.since = time() - own.start, own.gained, own.start
	end
	st.rate = st.played >= RATE_MIN and st.gained * 3600 / st.played or 0
	st.eta = st.rate > 0 and st.need / st.rate * 3600 or nil
	st.afterQuests = math.max(0, st.need - st.questXP)
	st.etaQuests = st.rate > 0 and st.afterQuests / st.rate * 3600 or nil
	st.kills = st.killAvg and st.killAvg > 0 and math.ceil(st.afterQuests / st.killAvg) or nil
	st.questsLevel = st.questXP > 0 and st.questXP >= st.need
	local R = LZ.modules.Race
	if R and R.enabled and R.MyStanding then st.race = R:MyStanding() end
	return st
end

local function n(v) return LZ.Num and LZ.Num(math.floor(v + 0.5)) or tostring(math.floor(v + 0.5)) end
local function pct(v) return string.format("%.1f %%", v) end

-- the lines of the window
function mod:Lines(st)
	st = st or self:Stats()
	local o, out = self.opt, {}
	if st.atMax then
		out[#out + 1] = string.format(T("Stufe %d – Höchststufe", "Level %d – max level"), st.level)
	else
		out[#out + 1] = string.format(T("Stufe %d: %s  ·  noch %s EP", "Level %d: %s  ·  %s XP to go"), st.level, pct(st.pct), n(st.need))
		if o.lQuest and st.questN > 0 then
			out[#out + 1] = LZ.Color("ffd100", string.format(T("Quests fertig: %d  ·  +%s EP (%s)%s", "Quests done: %d  ·  +%s XP (%s)%s"),
				st.questN, n(st.questXP), pct(st.questPct), st.questUnknown > 0 and " +?" or ""))
		end
		if o.lRested and st.rested > 0 then
			out[#out + 1] = LZ.Color("4da6ff", string.format(T("Erholt: +%s EP (%s)", "Rested: +%s XP (%s)"), n(st.rested), pct(st.restedPct)))
		end
		if o.lRate then
			out[#out + 1] = st.rate > 0 and string.format(T("%s EP/h", "%s XP/h"), n(st.rate))
				or LZ.Color("808080", T("EP/h nach 5 Min. Spielzeit", "XP/h after 5 min of play"))
		end
		if o.lEta and st.eta then
			local line = string.format(T("Nächste Stufe in ~%s", "Next level in ~%s"), LZ.Duration(st.eta))
			if st.questXP > 0 and st.etaQuests then line = line .. string.format(T(" (mit Quests ~%s)", " (with quests ~%s)"), LZ.Duration(st.etaQuests)) end
			out[#out + 1] = line
		end
	end
	if o.lSession then out[#out + 1] = string.format(T("Sitzung: %s", "Session: %s"), LZ.Duration(st.played)) end
	if o.lRace and st.race then
		local r = st.race
		out[#out + 1] = LZ.Color("ff9933", string.format(T("%s: Platz %d von %d", "%s: place %d of %d"), r.name, r.place, r.of))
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
	if st.atMax then return string.format(T("Höchststufe! Seit %s unterwegs.", "Max level! Out here for %s."), LZ.Duration(st.played)) end
	if st.questsLevel then return T("Gib deine fertigen Quests ab – das reicht schon für die nächste Stufe!", "Turn in your finished quests – that is enough for the next level!") end
	if st.questN > 0 then return string.format(T("%d Quests warten beim Questgeber: +%s EP.", "%d quests wait at the quest giver: +%s XP."), st.questN, n(st.questXP)) end
	if st.kills and st.kills < 200 then return string.format(T("Noch etwa %d Gegner bis Stufe %d.", "About %d more enemies to level %d."), st.kills, st.level + 1) end
	if st.eta then return string.format(T("In ~%s bist du Stufe %d.", "In ~%s you reach level %d."), LZ.Duration(st.eta), st.level + 1) end
	return string.format(T("Noch %s EP bis Stufe %d.", "%s XP to level %d."), n(st.need), st.level + 1)
end

----------------------------------------------------------------------
-- The window
----------------------------------------------------------------------
local frame, model, bubble, lines = nil, nil, nil, {}
local BACKDROP_TEMPLATE = _G.BackdropTemplateMixin and "BackdropTemplate" or nil
local TIP_BACKDROP = {
	bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
	edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
	tile = true, tileSize = 16, edgeSize = 14,
	insets = { left = 4, right = 4, top = 4, bottom = 4 },
}
local MAX_LINES, W, MODEL_W = 7, 250, 78
local modelTries = 0

local function backdrop(f, a)
	if f.SetBackdrop then
		f:SetBackdrop(TIP_BACKDROP)
		if f.SetBackdropColor then f:SetBackdropColor(0.05, 0.05, 0.08, a or 0.85) end
		if f.SetBackdropBorderColor then f:SetBackdropBorderColor(0.75, 0.6, 0.25, 1) end
	end
end

local function modelLoaded()
	if not model then return false end
	local id = call(model.GetModelFileID, model) or call(model.GetModel, model)
	return id ~= nil and id ~= 0 and id ~= ""
end

function mod:ApplyFigure()
	if not model then return end
	local fig = self:Figure()
	self.shownFigure = fig
	call(model.ClearModel, model)
	if fig.unit then
		call(model.SetUnit, model, fig.unit)
	else
		call(model.SetCreature, model, fig.npc)
	end
	call(model.SetPortraitZoom, model, 0.55)
	call(model.SetRotation, model, 0.35)
	if frame and frame.name then frame.name:SetText(P(fig.name)) end
	-- the client may need a moment for a creature it has not seen; after that: your own character
	modelTries = 0
	local function check()
		if not model or self.shownFigure ~= fig or fig.unit then return end
		if modelLoaded() then self.modelFallback = nil return end
		modelTries = modelTries + 1
		if modelTries < 5 then
			call(model.SetCreature, model, fig.npc)
			LZ.After(1, function() LZ:Safe(check) end)
		else
			self.modelFallback = true
			call(model.SetUnit, model, "player")
		end
	end
	if not fig.unit then LZ.After(1, function() LZ:Safe(check) end) end
end

local function talk(on)
	if not model then return end
	call(model.SetAnimation, model, on and 60 or 0)   -- 60 = talk
end

local function buildBubble()
	bubble = CreateFrame("Frame", nil, frame, BACKDROP_TEMPLATE)
	backdrop(bubble, 0.95)
	if bubble.SetBackdropColor then bubble:SetBackdropColor(1, 0.97, 0.88, 0.97) end
	bubble:SetPoint("BOTTOMLEFT", frame, "TOPLEFT", 6, 4)
	bubble:SetWidth(W - 12)
	bubble:SetFrameStrata("MEDIUM")
	local text = bubble:CreateFontString(nil, "OVERLAY", "GameFontBlackSmall")
	if not text.SetText then text = bubble:CreateFontString(nil, "OVERLAY") end
	text:SetPoint("TOPLEFT", 10, -9)
	text:SetPoint("TOPRIGHT", -10, -9)
	text:SetJustifyH("LEFT")
	if text.SetTextColor then text:SetTextColor(0.15, 0.1, 0.05) end
	bubble.text = text
	local tail = bubble:CreateTexture(nil, "OVERLAY")
	tail:SetSize(16, 16)
	tail:SetPoint("TOPLEFT", bubble, "BOTTOMLEFT", 28, 4)
	tail:SetTexture("Interface\\Tooltips\\UI-Tooltip-Background")
	if tail.SetVertexColor then tail:SetVertexColor(1, 0.97, 0.88, 0.97) end
	if tail.SetRotation then pcall(tail.SetRotation, tail, math.pi / 4) end
	bubble.tail = tail
	bubble:EnableMouse(true)
	bubble:SetScript("OnMouseUp", function(b) b:Hide(); talk(false) end)
	bubble:Hide()
end

local function build()
	if frame then return frame end
	frame = CreateFrame("Button", "LeeroylinkMascot", UIParent, BACKDROP_TEMPLATE)
	frame:SetSize(W, 100)
	backdrop(frame)
	frame:SetFrameStrata("MEDIUM")
	frame:SetClampedToScreen(true)
	frame:SetMovable(true)
	frame:EnableMouse(true)
	frame:RegisterForDrag("LeftButton")
	frame:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	frame:SetScript("OnDragStart", function(f) if not mod.opt.lock then f:StartMoving() end end)
	frame:SetScript("OnDragStop", function(f)
		f:StopMovingOrSizing()
		local point, _, rel, x, y = f:GetPoint(1)
		mod.opt.pos = { point, rel, x, y }
	end)
	frame:SetScript("OnClick", function(_, btn)
		if btn == "RightButton" then LZ:Safe(mod.OpenMenu, mod, frame)
		else LZ:Safe(mod.Say, mod, mod:Remark(), true) end
	end)
	frame:SetScript("OnEnter", function(f)
		local tip = _G.GameTooltip
		if not tip then return end
		tip:SetOwner(f, "ANCHOR_TOP")
		tip:AddLine(P(mod.title), 1, 0.82, 0)
		local st = mod:Stats()
		for _, t in ipairs(st.questTitles or {}) do tip:AddLine("- " .. t, 0.8, 0.8, 0.8) end
		tip:AddLine(T("Klick: was gibt's? · Rechtsklick: Figur und Einstellungen · Ziehen: verschieben",
			"Click: what's up? · Right-click: figure and settings · Drag: move"), 0.6, 0.6, 0.6, true)
		tip:Show()
	end)
	frame:SetScript("OnLeave", function() if _G.GameTooltip then GameTooltip:Hide() end end)

	model = CreateFrame("PlayerModel", nil, frame)
	model:SetSize(MODEL_W, 92)
	model:SetPoint("BOTTOMLEFT", 4, 4)

	local name = frame:CreateFontString(nil, "OVERLAY", "GameFontNormal")
	name:SetPoint("TOPLEFT", MODEL_W + 8, -8)
	name:SetPoint("TOPRIGHT", -8, -8)
	name:SetJustifyH("LEFT")
	frame.name = name
	for i = 1, MAX_LINES do
		local fs = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
		fs:SetPoint("TOPLEFT", MODEL_W + 8, -8 - 16 - (i - 1) * 13)
		fs:SetPoint("RIGHT", -8, 0)
		fs:SetJustifyH("LEFT")
		lines[i] = fs
	end
	buildBubble()
	mod:Place()
	mod:ApplyFigure()
	return frame
end

function mod:Place()
	if not frame then return end
	frame:ClearAllPoints()
	local pos = self.opt.pos
	if type(pos) == "table" and pos[1] then
		frame:SetPoint(pos[1], UIParent, pos[2] or pos[1], pos[3] or 0, pos[4] or 0)
	else
		frame:SetPoint("BOTTOMRIGHT", UIParent, "BOTTOMRIGHT", -260, 160)
	end
	local sc = tonumber(self.opt.scale) or 1
	call(frame.SetScale, frame, math.max(0.5, math.min(2, sc)))
end

function mod:ShouldShow(st)
	if not (self.enabled and self.opt.window) then return false end
	if st.atMax and not self.opt.maxLevel then return false end
	return true
end

function mod:Refresh()
	local st = self:Stats()
	self.last = st
	if not self:ShouldShow(st) then
		if frame then frame:Hide() end
		return
	end
	build()
	local list = self:Lines(st)
	for i = 1, MAX_LINES do
		lines[i]:SetText(list[i] or "")
		if list[i] then lines[i]:Show() else lines[i]:Hide() end
	end
	frame:SetHeight(math.max(100, 30 + #list * 13))
	frame:Show()
	self:UpdateBlizzardBar()
end

----------------------------------------------------------------------
-- Speech bubble
----------------------------------------------------------------------
local hideAt
function mod:Say(text, force)
	if not text or text == "" then return false end
	if not force and not self.opt.bubbles then return false end
	self.lastSaid = text
	local st = self.last or self:Stats()
	if not self:ShouldShow(st) then
		if force then self:Print(text) end
		return false
	end
	build()
	frame:Show()
	local voice = self:Voice()
	local shown = (voice and math.random(3) == 1) and (voice .. " " .. text) or text
	bubble.text:SetText(shown)
	bubble:SetHeight((bubble.text:GetStringHeight() or 12) + 20)
	bubble:Show()
	talk(true)
	hideAt = GetTime() + math.max(5, math.min(12, #shown / 12))
	LZ.After(hideAt - GetTime() + 0.05, function()
		if bubble and hideAt and GetTime() >= hideAt then bubble:Hide(); talk(false) end
	end)
	return true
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
local dropdown
function mod:MenuTree()
	local figs = {}
	for _, f in ipairs(self.FIGURES) do
		local key = f.key
		figs[#figs + 1] = { text = P(f.name), checked = self.opt.figure == key, fn = function() mod:SetFigure(key) end }
	end
	local function toggle(key, label)
		return { text = P(label), checked = self.opt[key] and true or false, fn = function() mod.opt[key] = not mod.opt[key]; mod:Refresh() end }
	end
	local tree = {
		{ text = T("Figur", "Figure"), children = figs },
		toggle("bubbles", { "Sprechblasen", "Speech bubbles" }),
		toggle("lock", { "Festsetzen", "Lock" }),
		toggle("maxLevel", { "Auch auf Höchststufe", "At max level too" }),
	}
	local R = LZ.modules.Race
	if R and R.enabled and R.ShowWindow then
		tree[#tree + 1] = { text = T("Levelrennen …", "Level races …"), fn = function() R:ShowWindow() end }
	end
	tree[#tree + 1] = { text = T("Ausblenden (/lz maskottchen)", "Hide (/lz mascot)"), fn = function() mod.opt.window = false; mod:Refresh() end }
	return tree
end

function mod:OpenMenu(anchor)
	local tree = self:MenuTree()
	local Init, Add, Toggle = G("UIDropDownMenu_Initialize"), G("UIDropDownMenu_AddButton"), G("ToggleDropDownMenu")
	if not (Init and Add and Toggle) then
		self:Print(T("Figur: /lz maskottchen figur <Name>; Liste: /lz maskottchen figuren", "Figure: /lz mascot figure <name>; list: /lz mascot figures"))
		return false
	end
	if not dropdown then dropdown = CreateFrame("Frame", "LeeroylinkMascotMenu", UIParent, "UIDropDownMenuTemplate") end
	Init(dropdown, function(_, level, menuList)
		if (level or 1) == 1 and not menuList then Add({ text = P(mod.title), isTitle = true, notCheckable = true }, level) end
		for _, e in ipairs(menuList or tree) do
			local info = { text = e.text }
			if e.children then
				info.hasArrow, info.menuList, info.notCheckable = true, e.children, true
			else
				if e.checked == nil then info.notCheckable = true else info.checked = e.checked end
				info.isNotRadio = true
				local fn = e.fn
				info.func = function() call(G("CloseDropDownMenus")); LZ:Safe(fn) end
			end
			Add(info, level)
		end
	end, "MENU")
	Toggle(1, nil, dropdown, anchor or "cursor", 0, 0)
	return true
end

function mod:SetFigure(key)
	self.opt.figure = key
	self:ApplyFigure()
	self:Refresh()
	local fig = self:Figure()
	self:Say(string.format(T("Ich bin jetzt %s.", "I'm %s now."), P(fig.name)), true)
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
		self:Say(string.format(T("Stufe %d! Weiter so.", "Level %d! Keep it up."), st.level))
	elseif st.questN > prev.questN then
		for _, t in ipairs(st.questTitles) do
			if not prev.questTitles[t] then
				self:Say(string.format(T("„%s“ ist fertig – zurück zum Questgeber!", "\"%s\" is done – back to the quest giver!"), t))
				break
			end
		end
	end
	if st.questsLevel and not said["q" .. st.level] then
		said["q" .. st.level] = true
		LZ.After(6, function() mod:Say(T("Deine fertigen Quests reichen für die nächste Stufe!", "Your finished quests are enough for the next level!")) end)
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
mod:Event("PLAYER_LEVEL_UP", function() soon() end)
mod:Event("QUEST_LOG_UPDATE", function() soon() end)
mod:Event("UPDATE_EXHAUSTION", function() soon() end)
mod:Event("PLAYER_UPDATE_RESTING", function() soon() end)

LZ.Listen("RaceNews", function(text) if mod.enabled then mod:Say(text) end end)

function mod:OnEnable()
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
		mod:Say(string.format(T("Willkommen zurück! Noch %s EP bis Stufe %d.", "Welcome back! %s XP to level %d."), n(st.need), st.level + 1))
	end)
end

function mod:OnDisable()
	if frame then frame:Hide() end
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
	for _, l in ipairs(self:Lines(st)) do out[#out + 1] = l end
	if st.kills and not st.atMax then out[#out + 1] = string.format(T("Etwa %d Gegner bis zur nächsten Stufe (nach den Quests)", "About %d enemies to the next level (after the quests)"), st.kills) end
	out[#out + 1] = ""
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
		self.opt.window = true
		self:SetFigure(key)
		return
	elseif cmd:match("^gr") or cmd == "size" or cmd == "scale" then        -- größe; umlauts may not survive lower()
		local v = tonumber(((arg or ""):gsub(",", ".")))
		if not v then self:Print(T("Größe zwischen 0.5 und 2, z. B. /lz maskottchen größe 1.2", "Size between 0.5 and 2, e.g. /lz mascot size 1.2")) return end
		self.opt.scale = math.max(0.5, math.min(2, v))
		self:Place()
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
