-- Guide: what the city guards tell you ("where is the next tailoring trainer?"), on every map.
-- A menu on the world map and /lz wache: class and profession trainers, vendors, services –
-- the nearest first; a click sets a waypoint (pin and arrow, see Waypoints.lua).
--
-- Data: Guide.lua (LeeroylinkGuide) in the load-on-demand addon Leeroylink_Guide, written by
-- Leeroyzan from QuestieDB (in the language of the game, the other language as a search word):
--   groups = { { "Klassenlehrer", { { "class:WARRIOR", "Krieger", "Warrior" }, ... } }, ... }
--   p = { ["class:WARRIOR"] = { "Name|Subtitle|uiMapID|x|y|side", ... } }   (x, y 0..100; side A, H, AH or "")
local ADDON, LZ = ...
local T, P, C = LZ.T, LZ.P, LZ.C

local mod = LZ:NewModule("Guide", {
	group = "link",
	title = { "Wachposten", "Guards" },
	desc = {
		"Wie die Wachen in den Städten, nur auf jeder Karte: wo ist der nächste Lehrer, Händler, Briefkasten …? Menü auf der Weltkarte und /lz wache – ein Klick setzt einen Wegpunkt.",
		"Like the city guards, but on every map: where is the next trainer, vendor, mailbox …? A menu on the world map and /lz guard – one click sets a waypoint.",
	},
	defaults = { mapButton = true },
	options = { { key = "mapButton", label = { "Knopf „Wachposten“ auf der Weltkarte", "\"Guards\" button on the world map" } } },
})

local DATA_ADDON = "Leeroylink_Guide"
local MAX_ITEMS = 12
local parsed = {}

local function data()
	if type(_G.LeeroylinkGuide) ~= "table" and C.LoadAddOn then pcall(C.LoadAddOn, DATA_ADDON) end
	local d = _G.LeeroylinkGuide
	if type(d) ~= "table" or type(d.p) ~= "table" or type(d.groups) ~= "table" then return nil end
	return d
end

local function mySide()
	local f = UnitFactionGroup and UnitFactionGroup("player")
	return f == "Alliance" and "A" or (f == "Horde" and "H" or "")
end

-- places of a category (parsed once): { n, sub, m, x, y } for the own faction
function mod:Places(cat)
	if parsed[cat] then return parsed[cat] end
	local d = data()
	local raw = d and d.p[cat]
	local side, out = mySide(), {}
	for _, s in ipairs(type(raw) == "table" and raw or {}) do
		if type(s) == "string" then
			local n, sub, m, x, y, sd = s:match("^(.-)|(.-)|(%d+)|([%d%.]+)|([%d%.]+)|(%a*)$")
			if n and (sd == "" or side == "" or sd:find(side, 1, true)) then
				out[#out + 1] = { n = n, sub = sub ~= "" and sub or nil, m = tonumber(m), x = tonumber(x) / 100, y = tonumber(y) / 100 }
			end
		end
	end
	parsed[cat] = out
	return out
end

local function here()
	local M = _G.C_Map
	if not (M and M.GetBestMapForUnit) then return nil end
	local ok, m = pcall(M.GetBestMapForUnit, "player")
	if not ok or type(m) ~= "number" then return nil end
	local x, y
	if M.GetPlayerMapPosition then
		local ok2, pos = pcall(M.GetPlayerMapPosition, m, "player")
		if ok2 and type(pos) == "table" then
			if pos.GetXY then x, y = pos:GetXY() else x, y = pos.x, pos.y end
		end
	end
	return m, x, y
end

-- The continent of a zone (and the zone's rectangle on it), from the game's map tree.
local function continentOf(m)
	local M = _G.C_Map
	local cur, guard = m, 0
	while cur and guard < 8 do
		local ok, info = pcall(M.GetMapInfo, cur)
		if not ok or type(info) ~= "table" then return nil end
		if info.mapType == 2 then return cur end
		cur, guard = info.parentMapID, guard + 1
	end
end

local function onContinent(m, x, y, cont)
	local M = _G.C_Map
	if not (cont and M.GetMapRectOnMap) then return nil end
	local ok, x1, x2, y1, y2 = pcall(M.GetMapRectOnMap, m, cont)
	if not ok or type(x1) ~= "number" or x2 <= x1 then return nil end
	return x1 + x * (x2 - x1), y1 + y * (y2 - y1)
end

-- The nearest places of a category: in this zone first, else on this continent.
function mod:Nearest(cat, limit)
	local list = self:Places(cat)
	local m, px, py = here()
	local zone, cont = {}, {}
	local myCont = m and continentOf(m)
	local hx, hy
	if myCont and px then hx, hy = onContinent(m, px, py, myCont) end
	for _, p in ipairs(list) do
		if p.m == m then
			local d = (px and ((p.x - px) * 1.5) ^ 2 + (p.y - py) ^ 2) or 0
			zone[#zone + 1] = { p = p, d = d }
		elseif myCont then
			local cx, cy = onContinent(p.m, p.x, p.y, myCont)
			if cx then cont[#cont + 1] = { p = p, d = hx and ((cx - hx) * 1.5) ^ 2 + (cy - hy) ^ 2 or 1 } end
		end
	end
	local pick = #zone > 0 and zone or cont
	table.sort(pick, function(a, b) return a.d < b.d end)
	local out = {}
	for i = 1, math.min(limit or MAX_ITEMS, #pick) do out[i] = pick[i].p end
	return out, #zone > 0
end

local function mapName(m)
	local ok, info = pcall(C_Map.GetMapInfo, m)
	return ok and type(info) == "table" and info.name or tostring(m)
end

function mod:Go(p, cat)
	local W = LZ.modules.Waypoints
	if not (W and W.enabled) then
		self:Print(T("Das Modul „Wegpunkte“ ist aus – /lz modul Wegpunkte an.", "The \"Waypoints\" module is off – /lz module Waypoints on."))
		return
	end
	W:Set({ { m = p.m, x = p.x, y = p.y, n = p.n .. (p.sub and (" – " .. p.sub) or "") } })
	self:Print(string.format(T("Wegpunkt: %s (%s %.1f, %.1f)", "Waypoint: %s (%s %.1f, %.1f)"), p.n, mapName(p.m), p.x * 100, p.y * 100))
end

function mod:ShowAll(cat, label)
	local W = LZ.modules.Waypoints
	if not (W and W.enabled) then
		self:Print(T("Das Modul „Wegpunkte“ ist aus – /lz modul Wegpunkte an.", "The \"Waypoints\" module is off – /lz module Waypoints on."))
		return 0
	end
	local marks = {}
	for _, p in ipairs(self:Places(cat)) do marks[#marks + 1] = { m = p.m, x = p.x, y = p.y, n = p.n, sub = p.sub } end
	W:Marks(marks)
	local near = self:Nearest(cat, 1)[1]
	local shown = W:FocusMarks(near and near.m)
	self:Print(string.format(T("%s: %d auf der Weltkarte markiert (%d auf dieser Karte) – ein Klick auf einen Punkt setzt den Wegpunkt, „Punkte ausblenden“ im Menü nimmt sie weg.",
		"%s: %d marked on the world map (%d on this map) – click a dot to set the waypoint, \"Hide the dots\" in the menu removes them."),
		label or cat, #marks, shown))
	return shown
end

----------------------------------------------------------------------
-- The menu (new menu API where the client has it, else the classic drop-down)
----------------------------------------------------------------------
local function myClassFirst(items)
	local _, token = UnitClass and UnitClass("player")
	if type(token) ~= "string" then return items end
	local out = {}
	for _, it in ipairs(items) do
		if it[1] == "class:" .. token then table.insert(out, 1, it) else out[#out + 1] = it end
	end
	return out
end

-- { text, children | fn } entries
function mod:MenuTree()
	local d = data()
	if not d then return nil end
	local tree = {}
	for gi, g in ipairs(d.groups) do
		local items = (gi == 1) and myClassFirst(g[2] or {}) or (g[2] or {})
		local kids = {}
		for _, it in ipairs(items) do
			local cat, label = it[1], it[2]
			if #self:Places(cat) > 0 then
				local places, inZone = self:Nearest(cat)
				local sub = {}
				for _, p in ipairs(places) do
					local text = p.n .. (p.sub and ("  |cff808080" .. p.sub .. "|r") or "") .. (inZone and "" or ("  |cff808080" .. mapName(p.m) .. "|r"))
					sub[#sub + 1] = { text = text, fn = function() mod:Go(p, cat) end }
				end
				sub[#sub + 1] = { sep = true }
				sub[#sub + 1] = { text = T("Alle auf der Weltkarte zeigen", "Show all on the world map"), fn = function() mod:ShowAll(cat, label) end }
				kids[#kids + 1] = { text = label, children = sub }
			end
		end
		if #kids > 0 then tree[#tree + 1] = { text = g[1], children = kids } end
	end
	tree[#tree + 1] = { sep = true }
	tree[#tree + 1] = { text = T("Punkte ausblenden", "Hide the dots"), fn = function()
		local W = LZ.modules.Waypoints
		if W then W:Marks(nil) end
	end }
	return tree
end

-- The classic drop-down opens a submenu at the right edge of the row it came from, which lies
-- inside its own list – so the submenu covers the arrows. This moves it next to the list.
local dropdown
local SUB_GAP = 2
local function tidySubmenu(level)
	level = tonumber(level)
	if not level or level < 2 or not dropdown or _G.UIDROPDOWNMENU_OPEN_MENU ~= dropdown then return end
	local list, parent = _G["DropDownList" .. level], _G["DropDownList" .. (level - 1)]
	if not (list and parent and list.GetPoint) then return end
	local point, rel, relPoint, _, y = list:GetPoint(1)
	if type(rel) ~= "table" or type(relPoint) ~= "string" or not (rel.GetRight and parent.GetRight) then return end
	local x
	if relPoint:find("RIGHT") then
		local pr, rr = parent:GetRight(), rel:GetRight()
		if pr and rr then x = pr - rr + SUB_GAP end
	else
		local pl, rl = parent:GetLeft(), rel:GetLeft()
		if pl and rl then x = pl - rl - SUB_GAP end
	end
	if not x then return end
	list:ClearAllPoints()
	list:SetPoint(point, rel, relPoint, x, y or 0)
end
mod.TidySubmenu = function(_, level) tidySubmenu(level) end

function mod:OpenMenu(anchor)
	local tree = self:MenuTree()
	if not tree then
		self:Print(T("Noch keine Daten – Leeroyzan schreibt sie, sobald QuestieDB installiert ist. Danach /reload.",
			"No data yet – Leeroyzan writes it once QuestieDB is installed. Then /reload."))
		return false
	end
	local MU = _G.MenuUtil
	if MU and MU.CreateContextMenu then
		local function fill(root, list)
			for _, e in ipairs(list) do
				if e.sep then
					if root.CreateDivider then root:CreateDivider() end
				elseif e.children then
					local sub = root:CreateButton(e.text)
					fill(sub, e.children)
				else
					root:CreateButton(e.text, function() LZ:Safe(e.fn) end)
				end
			end
		end
		MU.CreateContextMenu(anchor or UIParent, function(_, root)
			root:CreateTitle(P(mod.title))
			fill(root, tree)
		end)
		return true
	end
	local Init, Add, Toggle = _G.UIDropDownMenu_Initialize, _G.UIDropDownMenu_AddButton, _G.ToggleDropDownMenu
	if not (Init and Add and Toggle) then
		for _, line in ipairs(self:TextMenu(tree)) do self:Print(line) end
		return false
	end
	if not dropdown then
		dropdown = CreateFrame("Frame", "LeeroylinkGuideMenu", UIParent, "UIDropDownMenuTemplate")
		if _G.hooksecurefunc then
			hooksecurefunc("ToggleDropDownMenu", function(level) LZ:Safe(tidySubmenu, level) end)
		end
	end
	Init(dropdown, function(_, level, menuList)
		local list = menuList or tree
		if (level or 1) == 1 and not menuList then
			Add({ text = P(mod.title), isTitle = true, notCheckable = true }, level)
		end
		for _, e in ipairs(list) do
			if e.sep then
				if _G.UIDropDownMenu_AddSeparator then _G.UIDropDownMenu_AddSeparator(level) end
			else
				local info = { text = e.text, notCheckable = true }
				if e.children then
					info.hasArrow, info.menuList = true, e.children
				else
					local fn = e.fn
					-- run after the menu is closed (closing it in its own click handler can swallow the click)
					info.func = function()
						if _G.CloseDropDownMenus then _G.CloseDropDownMenus() end
						if _G.C_Timer and _G.C_Timer.After then _G.C_Timer.After(0, function() LZ:Safe(fn) end) else LZ:Safe(fn) end
					end
				end
				Add(info, level)
			end
		end
	end, "MENU")
	Toggle(1, nil, dropdown, anchor or "cursor", 0, 0)
	return true
end

-- the same as text (for the window and clients without menus)
function mod:TextMenu(tree)
	local out = {}
	for _, g in ipairs(tree or {}) do
		if g.children and not g.sep then
			local names = {}
			for _, k in ipairs(g.children) do names[#names + 1] = k.text end
			out[#out + 1] = LZ.Color("ffd100", g.text) .. ": " .. table.concat(names, ", ")
		end
	end
	return out
end

----------------------------------------------------------------------
-- Button on the world map
----------------------------------------------------------------------
local mapButton
local BUTTON_SIZE = 34

-- above everything the map draws itself (title bar, canvas, pins) – the map raises its parts
-- when it opens or changes size, so this runs again each time
local function raiseButton()
	local wm = _G.WorldMapFrame
	if not (mapButton and type(wm) == "table" and wm.GetFrameLevel) then return end
	local level = tonumber(wm:GetFrameLevel()) or 1
	for _, key in ipairs({ "BorderFrame", "ScrollContainer", "NavBar", "SidePanelToggle" }) do
		local f = rawget(wm, key)
		if type(f) == "table" and f.GetFrameLevel then level = math.max(level, tonumber(f:GetFrameLevel()) or 0) end
	end
	local strata = wm.GetFrameStrata and wm:GetFrameStrata()
	if type(strata) == "string" then mapButton:SetFrameStrata(strata) end
	mapButton:SetFrameLevel(level + 15)
end

local function isMaximized(wm)
	if type(wm.IsMaximized) == "function" then
		local ok, res = pcall(wm.IsMaximized, wm)
		if ok then return res and true or false end
	end
	return wm.isMaximized and true or false
end

-- like the quest chain tab: a side tab hanging off the map's left edge, below the title bar;
-- no room there (big map, window at the screen edge): inside the map, bottom left
local function placeButton()
	local wm = _G.WorldMapFrame
	if not (mapButton and type(wm) == "table") then return end
	mapButton:ClearAllPoints()
	local left = wm.GetLeft and wm:GetLeft()
	if type(left) == "number" and left > BUTTON_SIZE + 2 and not isMaximized(wm) then
		mapButton:SetPoint("TOPRIGHT", wm, "TOPLEFT", 0, -64)
		mapButton.where = "side"
	else
		local canvas = rawget(wm, "ScrollContainer")
		canvas = (type(canvas) == "table" and canvas.GetLeft) and canvas or wm
		mapButton:SetPoint("BOTTOMLEFT", canvas, "BOTTOMLEFT", 8, 8)
		mapButton.where = "inside"
	end
	raiseButton()
end

local function buildButton()
	local wm = _G.WorldMapFrame
	if mapButton or type(wm) ~= "table" or not LZ.Skin then return end
	mapButton = LZ.Skin.IconButton(wm, { size = BUTTON_SIZE, icon = "Guard", title = T("Wachposten", "Guards"),
		text = T("Wo finde ich … – Lehrer, Händler, Briefkasten, Gasthaus, Flugmeister und mehr in diesem Gebiet.",
			"Where do I find … – trainers, vendors, mailbox, inn, flight master and more in this zone."),
		onClick = function(self) LZ:Safe(mod.OpenMenu, mod, self) end })
	if wm.HookScript then
		wm:HookScript("OnShow", function() LZ:Safe(placeButton) end)
		wm:HookScript("OnSizeChanged", function() LZ:Safe(placeButton) end)
	end
	for _, fn in ipairs({ "Maximize", "Minimize" }) do
		if type(wm[fn]) == "function" and _G.hooksecurefunc then
			hooksecurefunc(wm, fn, function() LZ:Safe(placeButton) end)
		end
	end
	placeButton()
end

function mod:ButtonPlace() return mapButton and mapButton.where end

function mod:UpdateButton()
	if self.enabled and self.opt.mapButton then
		buildButton()
		if mapButton then mapButton:Show() end
	elseif mapButton then
		mapButton:Hide()
	end
end

mod:Event("ADDON_LOADED", function(self, _, name)
	if name == "Blizzard_WorldMap" then self:UpdateButton() end
end)

function mod:OnEnable() self:UpdateButton() end
function mod:OnDisable() if mapButton then mapButton:Hide() end end

----------------------------------------------------------------------
-- /lz wache [Suche], page
----------------------------------------------------------------------
local function norm(s) return (tostring(s or ""):lower():gsub("[%s%-]", "")) end

-- The category that matches a search word (label in de or en, or the key), else nil.
function mod:FindCategory(text)
	local d = data()
	if not d then return nil end
	local want = norm(text)
	if want == "" then return nil end
	for _, g in ipairs(d.groups) do
		for _, it in ipairs(g[2] or {}) do
			if norm(it[2]):find(want, 1, true) or norm(it[3] or ""):find(want, 1, true) or norm(it[1]):find(want, 1, true) then
				return it[1], it[2]
			end
		end
	end
end

mod:Command({ "wache", "guard", "wachposten" }, function(self, rest)
	rest = LZ.Trim(rest)
	if rest == "" then
		if not self:OpenMenu("cursor") then return end
		return
	end
	local cat, label = self:FindCategory(rest)
	if not cat then
		self:Print(string.format(T("Nichts zu „%s“ gefunden.", "Nothing found for \"%s\"."), rest))
		return
	end
	local list = self:Nearest(cat, 1)
	if not list[1] then
		self:Print(string.format(T("%s: auf diesem Kontinent nicht zu finden.", "%s: not on this continent."), label))
		return
	end
	self:Go(list[1], cat)
end, { "wache [Suche]", "Wachposten-Menü oder der nächste Lehrer/Händler (z. B. /lz wache schneider)", "guards menu or the nearest trainer/vendor (e.g. /lz guard tailor)" })

function mod:Report()
	local d = data()
	if not d then
		return T("Noch keine Daten. Leeroyzan schreibt sie aus QuestieDB (unter „Entdecken“ installieren), danach /reload.",
			"No data yet. Leeroyzan writes it from QuestieDB (install it under \"Discover\"), then /reload.")
	end
	local lines = { T("Weltkarte: Knopf „Wachposten“ · Chat: /lz wache oder /lz wache <Suche>", "World map: \"Guards\" button · chat: /lz guard or /lz guard <search>"), "" }
	local m = here()
	for _, g in ipairs(d.groups) do
		local parts = {}
		for _, it in ipairs(g[2] or {}) do
			local n = 0
			for _, p in ipairs(self:Places(it[1])) do if p.m == m then n = n + 1 end end
			if n > 0 then parts[#parts + 1] = string.format("%s (%d)", it[2], n) end
		end
		if #parts > 0 then lines[#lines + 1] = LZ.Color("4a2a08", g[1]) .. ": " .. table.concat(parts, ", ") end
	end
	if #lines == 2 then lines[#lines + 1] = T("In dieser Zone gibt es nichts davon – das Menü zeigt den Kontinent.", "Nothing of it in this zone – the menu shows the continent.") end
	lines[#lines + 1] = ""
	lines[#lines + 1] = LZ.Color("808080", (d.src or "") .. "")
	return table.concat(lines, "\n")
end

mod.actions = {
	{ label = { "Menü öffnen", "Open menu" }, fn = function(m) m:OpenMenu("cursor") end },
}
