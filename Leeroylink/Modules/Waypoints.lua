-- Waypoints: points to walk to – set in Leeroyzan (map, quest route, guards) or here with
-- /lz weg x y. Every waypoint gets a pin on the world map, and an arrow on the screen points
-- to the next one (no TomTom needed). Reached waypoints tick themselves off.
--
-- From Leeroyzan (Data.lua, read at login and /reload):
--   LeeroylinkImport.waypoints = { at = <time>, name = "...", list = { { m = uiMapID, x = 0..100, y = 0..100, n = "..." } } }
-- Own ones live in LeeroylinkDB.global.ways.own (x, y 0..1).
local ADDON, LZ = ...
local T, P = LZ.T, LZ.P

local mod = LZ:NewModule("Waypoints", {
	group = "link",
	title = { "Wegpunkte", "Waypoints" },
	desc = {
		"Wegpunkte aus Leeroyzan (Karte, Questroute, Wachposten) oder mit /lz weg x y: ein Pin auf der Weltkarte und ein Pfeil, der zum nächsten zeigt – ohne TomTom.",
		"Waypoints from Leeroyzan (map, quest route, guards) or with /lz way x y: a pin on the world map and an arrow pointing to the next one – no TomTom needed.",
	},
	defaults = { arrow = true, pins = true },
	options = {
		{ key = "arrow", label = { "Pfeil zum nächsten Wegpunkt anzeigen", "Show the arrow to the next waypoint" } },
		{ key = "pins", label = { "Wegpunkte auf der Weltkarte zeigen", "Show waypoints on the world map" } },
	},
})

local REACHED_YARDS = 8       -- this close counts as reached (with world coordinates)
local REACHED_MAP = 0.004     -- ... or this share of the map (without them)
local ZONE_W, ZONE_H = 1500, 1000   -- yards of a typical zone, when the game cannot tell (3 : 2 like the map)
local STAR = "Interface\\TargetingFrame\\UI-RaidTargetingIcon_1"
local DOT = "Interface\\TargetingFrame\\UI-RaidTargetingIcon_2"
local ARROW = "Interface\\Minimap\\MinimapArrow"

local isSecret = _G.issecretvalue or function() return false end
local atan2 = math.atan2 or _G.atan2

local function db()
	local g = LZ.gdb
	if type(g.ways) ~= "table" then g.ways = {} end
	local w = g.ways
	if type(w.own) ~= "table" then w.own = {} end
	if type(w.done) ~= "table" then w.done = {} end
	return w
end

local function key(way)
	return string.format("%d:%d:%d", way.m or 0, math.floor((way.x or 0) * 10000 + 0.5), math.floor((way.y or 0) * 10000 + 0.5))
end

local function mapName(m)
	local M = _G.C_Map
	if M and M.GetMapInfo then
		local ok, info = pcall(M.GetMapInfo, m)
		if ok and type(info) == "table" and info.name then return info.name end
	end
	return T("Karte ", "Map ") .. tostring(m)
end

----------------------------------------------------------------------
-- The list: your own first (a guard's target, /lz weg), then the ones from Leeroyzan
-- (until you clear them) – so a detour to a trainer does not lose the quest route.
----------------------------------------------------------------------
local function imported()
	local w = LZ.import and LZ.import.waypoints
	if type(w) ~= "table" or type(w.list) ~= "table" or #w.list == 0 then return nil end
	local d = db()
	if d.importAt ~= w.at then                  -- a new list from Leeroyzan: start over
		d.importAt, d.dismissed, d.done = w.at, nil, {}
	end
	if d.dismissed then return nil end
	return w
end

function mod:List()
	local out = {}
	for _, e in ipairs(db().own) do
		if type(e) == "table" and type(e.m) == "number" then out[#out + 1] = { m = e.m, x = e.x, y = e.y, n = e.n, src = "own" } end
	end
	local w = imported()
	if w then
		for _, e in ipairs(w.list) do out[#out + 1] = { m = e.m, x = e.x, y = e.y, n = e.n, src = "lz" } end
	end
	local done = db().done
	for i, e in ipairs(out) do e.i, e.done = i, done[key(e)] and true or nil end
	return out, w and w.name or nil
end

function mod:Active()
	for _, e in ipairs((self:List())) do
		if not e.done then return e end
	end
end

local function changed()
	mod:UpdatePins()
	mod:UpdateArrow(true)
	if LZ.UI and LZ.UI.frame and LZ.UI.frame:IsShown() then LZ.UI:Refresh() end
end

-- Replaces your own waypoints (the guards use this: one target, before the route from Leeroyzan).
function mod:Set(list)
	local d = db()
	d.own = {}
	for _, e in ipairs(list or {}) do
		if type(e) == "table" and type(e.m) == "number" and type(e.x) == "number" and type(e.y) == "number" then
			d.own[#d.own + 1] = { m = e.m, x = e.x, y = e.y, n = e.n }
			d.done[key(e)] = nil
		end
	end
	changed()
end

function mod:Add(m, x, y, n)
	local d = db()
	local e = { m = m, x = x, y = y, n = n }
	d.own[#d.own + 1] = e
	d.done[key(e)] = nil
	changed()
	return e
end

function mod:Clear()
	local d = db()
	d.own, d.done = {}, {}
	if LZ.import and LZ.import.waypoints then d.dismissed = true end
	self:Marks(nil)
	changed()
end

function mod:Skip()
	local a = self:Active()
	if not a then return nil end
	db().done[key(a)] = true
	changed()
	return a
end

function mod:Activate(i)
	local list = self:List()
	local d = db()
	for k, e in ipairs(list) do
		if k < i then d.done[key(e)] = true else d.done[key(e)] = nil end
	end
	changed()
end

function mod:Remove(i)
	local list = self:List()
	local e = list[i]
	if not e then return end
	if e.src == "own" then
		local d = db()
		for k, o in ipairs(d.own) do
			if key(o) == key(e) then table.remove(d.own, k); break end
		end
	else
		db().done[key(e)] = true
	end
	changed()
end

----------------------------------------------------------------------
-- Where is the player, and where is the waypoint from here?
----------------------------------------------------------------------
local function playerPos()
	local M = _G.C_Map
	if not (M and M.GetBestMapForUnit and M.GetPlayerMapPosition) then return nil end
	local ok, m = pcall(M.GetBestMapForUnit, "player")
	if not ok or type(m) ~= "number" or isSecret(m) then return nil end
	local ok2, pos = pcall(M.GetPlayerMapPosition, m, "player")
	if not ok2 or type(pos) ~= "table" then return m end
	local x, y
	if pos.GetXY then x, y = pos:GetXY() else x, y = pos.x, pos.y end
	if type(x) ~= "number" or type(y) ~= "number" or isSecret(x) or isSecret(y) or (x <= 0 and y <= 0) then return m end
	return m, x, y
end

-- World coordinates (yards; x = north, y = west) of a point on a map, if the game tells them.
local function toWorld(m, x, y)
	local M = _G.C_Map
	if not (M and M.GetWorldPosFromMapPos and _G.CreateVector2D) then return nil end
	local ok, cont, v = pcall(M.GetWorldPosFromMapPos, m, _G.CreateVector2D(x, y))
	if not ok or type(v) ~= "table" then return nil end
	local wx, wy
	if v.GetXY then wx, wy = v:GetXY() else wx, wy = v.x, v.y end
	if type(wx) ~= "number" or type(wy) ~= "number" or isSecret(wx) then return nil end
	return cont, wx, wy
end

-- Distance (yards, nil when only estimated), angle (radians, 0 = north, counter-clockwise like the
-- player's facing) and whether the waypoint is reached. nil, reason when there is no direction.
function mod:Vector(way)
	local pm, px, py = playerPos()
	if not px then return nil, nil, false, "nopos" end
	if not atan2 then return nil, nil, false, "nomath" end
	local c1, wx1, wy1 = toWorld(pm, px, py)
	local c2, wx2, wy2 = toWorld(way.m, way.x, way.y)
	if c1 and c2 and c1 == c2 then
		local north, west = wx2 - wx1, wy2 - wy1
		local d = math.sqrt(north * north + west * west)
		return d, atan2(west, north), d <= REACHED_YARDS, nil, true
	end
	if pm == way.m then
		local north, west = -(way.y - py) * ZONE_H, -(way.x - px) * ZONE_W
		local dx, dy = (way.x - px) * 1.5, way.y - py
		return nil, atan2(west, north), math.sqrt(dx * dx + dy * dy) <= REACHED_MAP, nil, false
	end
	return nil, nil, false, "elsewhere"
end

----------------------------------------------------------------------
-- The arrow
----------------------------------------------------------------------
local arrow
local checkedArrow = false

local function rotate(tex, a)
	if tex.SetRotation then tex:SetRotation(a); return end
	local c, s = math.cos(a), math.sin(a)
	local function at(x, y) return 0.5 + (x - 0.5) * c + (y - 0.5) * s, 0.5 - (x - 0.5) * s + (y - 0.5) * c end
	local ulx, uly = at(0, 0)
	local llx, lly = at(0, 1)
	local urx, ury = at(1, 0)
	local lrx, lry = at(1, 1)
	tex:SetTexCoord(ulx, uly, llx, lly, urx, ury, lrx, lry)
end

local function savePos(f)
	local p, _, rp, x, y = f:GetPoint()
	if p then db().pos = { p, rp, x, y } end
end

local function buildArrow()
	if arrow then return arrow end
	local f = CreateFrame("Button", "LeeroylinkArrow", UIParent)
	f:SetSize(120, 78)
	f:SetFrameStrata("MEDIUM")
	local pos = db().pos
	if type(pos) == "table" and pos[1] then
		f:SetPoint(pos[1], UIParent, pos[2] or pos[1], tonumber(pos[3]) or 0, tonumber(pos[4]) or 0)
	else
		f:SetPoint("TOP", UIParent, "TOP", 0, -140)
	end
	f:SetMovable(true)
	f:EnableMouse(true)
	f:RegisterForDrag("LeftButton")
	f:RegisterForClicks("RightButtonUp", "LeftButtonUp")
	f:SetScript("OnDragStart", function(self) self:StartMoving() end)
	f:SetScript("OnDragStop", function(self) self:StopMovingOrSizing(); savePos(self) end)
	local tex = f:CreateTexture(nil, "ARTWORK")
	tex:SetSize(46, 46)
	tex:SetPoint("TOP", 0, 0)
	tex:SetTexture(ARROW)
	f.tex = tex
	local title = f:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
	title:SetPoint("TOP", tex, "BOTTOM", 0, -1)
	title:SetWidth(200)
	f.title = title
	local dist = f:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
	dist:SetPoint("TOP", title, "BOTTOM", 0, -1)
	f.dist = dist
	f:SetScript("OnClick", function(_, btn)
		if btn ~= "RightButton" then return end
		if IsShiftKeyDown and IsShiftKeyDown() then mod:Clear() else
			local a = mod:Skip()
			if a then mod:Print(T("Übersprungen: ", "Skipped: ") .. (a.n or "?")) end
		end
	end)
	f:SetScript("OnEnter", function(self)
		local a = mod:Active()
		if not a or not GameTooltip then return end
		GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
		GameTooltip:AddLine(a.n or T("Wegpunkt", "Waypoint"), 1, 0.82, 0)
		GameTooltip:AddLine(string.format("%s  %.1f, %.1f", mapName(a.m), a.x * 100, a.y * 100), 1, 1, 1)
		GameTooltip:AddLine(T("Rechtsklick: nächster Wegpunkt · Umschalt+Rechtsklick: alle löschen · Ziehen: verschieben",
			"Right-click: next waypoint · Shift+right-click: clear all · Drag: move"), 0.6, 0.6, 0.6, true)
		GameTooltip:Show()
	end)
	f:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
	local elapsed = 0
	f:SetScript("OnUpdate", function(_, dt)
		elapsed = elapsed + (dt or 0)
		if elapsed < 0.05 then return end
		elapsed = 0
		LZ:Safe(mod.UpdateArrow, mod)
	end)
	f:Hide()
	arrow = f
	return f
end

local function arrived(a)
	db().done[key(a)] = true
	LZ.Skin.Sound("MAP_PING")
	local nxt = mod:Active()
	mod:Print(T("Wegpunkt erreicht: ", "Waypoint reached: ") .. (a.n or "?") .. (nxt and (T(" – weiter zu ", " – on to ") .. (nxt.n or "?")) or ""))
	LZ.Emit("WaypointReached", a, nxt)
	mod:UpdatePins()
end

function mod:UpdateArrow(rebuild)
	local a = self.enabled and self.opt.arrow and self:Active()
	if not a then
		if arrow then arrow:Hide() end
		return
	end
	local f = buildArrow()
	if rebuild or not f:IsShown() then f:Show() end
	local d, angle, reached, why, world = self:Vector(a)
	if not checkedArrow and why == nil then
		checkedArrow = true
		local facing = _G.GetPlayerFacing and _G.GetPlayerFacing()
		LZ.Check("arrow", nil, nil, { world = world and true or false, facing = type(facing) == "number" and not isSecret(facing) })
	end
	if reached then return arrived(a) end
	local facing = _G.GetPlayerFacing and _G.GetPlayerFacing()
	f.title:SetText(a.n or T("Wegpunkt", "Waypoint"))
	if angle and type(facing) == "number" and not isSecret(facing) then
		f.tex:Show()
		rotate(f.tex, angle - facing)
		f.dist:SetText(d and string.format(T("%d m", "%d yd"), math.floor(d + 0.5)) or T("Richtung geschätzt", "direction estimated"))
	elseif why == "elsewhere" then
		f.tex:Hide()
		f.dist:SetText(T("in ", "in ") .. mapName(a.m))
	else
		f.tex:Hide()
		f.dist:SetText(T("keine Richtung hier", "no direction here"))
	end
end

----------------------------------------------------------------------
-- Pins on the world map
----------------------------------------------------------------------
local pins, markPins = {}, {}
local marks
local hooked = false

local function canvas()
	local wm = _G.WorldMapFrame
	if type(wm) ~= "table" then return nil end
	if wm.GetCanvas then
		local ok, c = pcall(wm.GetCanvas, wm)
		if ok and type(c) == "table" then return c, wm end
	end
	local sc = wm.ScrollContainer
	if type(sc) == "table" and type(sc.Child) == "table" then return sc.Child, wm end
end

local function shownMap(wm)
	if wm.GetMapID then
		local ok, id = pcall(wm.GetMapID, wm)
		if ok and type(id) == "number" then return id end
	end
end

local function rectOn(child, parent)
	local ok, x1, x2, y1, y2 = pcall(_G.C_Map.GetMapRectOnMap, child, parent)
	if ok and type(x1) == "number" and type(y2) == "number" and x2 > x1 and y2 > y1 then return x1, x2, y1, y2 end
end

-- Where a waypoint lies on the map that is shown (0..1), or nil when it is not on it. A city
-- (Ironforge in Dun Morogh, say) is not always found on the continent at once, so the way goes
-- up through the parent maps one by one.
local function placeOn(shown, way)
	if way.m == shown then return way.x, way.y end
	local M = _G.C_Map
	if not (shown and M and M.GetMapRectOnMap) then return nil end
	local x1, x2, y1, y2 = rectOn(way.m, shown)
	if x1 then return x1 + way.x * (x2 - x1), y1 + way.y * (y2 - y1) end
	if not M.GetMapInfo then return nil end
	local m, x, y = way.m, way.x, way.y
	for _ = 1, 6 do
		local ok, info = pcall(M.GetMapInfo, m)
		local parent = ok and type(info) == "table" and info.parentMapID
		if not parent or parent == 0 then return nil end
		x1, x2, y1, y2 = rectOn(m, parent)
		if not x1 then return nil end
		m, x, y = parent, x1 + x * (x2 - x1), y1 + y * (y2 - y1)
		if m == shown then return x, y end
	end
end
mod.PlaceOn = function(_, shown, way) return placeOn(shown, way) end

local function makePin(c, big)
	local p = CreateFrame("Button", nil, c)
	p:SetSize(big and 20 or 14, big and 20 or 14)
	local tex = p:CreateTexture(nil, "OVERLAY")
	tex:SetAllPoints()
	tex:SetTexture(big and STAR or DOT)
	p.tex = tex
	if big then
		local num = p:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
		num:SetPoint("TOP", p, "BOTTOM", 0, 0)
		p.num = num
		p:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	end
	p:SetScript("OnEnter", function(self)
		local e = self.way
		if not e or not GameTooltip then return end
		GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
		GameTooltip:AddLine(e.n or T("Wegpunkt", "Waypoint"), 1, 0.82, 0)
		GameTooltip:AddLine(string.format("%s  %.1f, %.1f", mapName(e.m), e.x * 100, e.y * 100), 1, 1, 1)
		if e.sub then GameTooltip:AddLine(e.sub, 0.8, 0.8, 0.8) end
		if self.num then
			GameTooltip:AddLine(T("Linksklick: als nächster · Rechtsklick: entfernen", "Left-click: go here next · Right-click: remove"), 0.6, 0.6, 0.6)
		else
			GameTooltip:AddLine(T("Klick: hierhin", "Click: go here"), 0.6, 0.6, 0.6)
		end
		GameTooltip:Show()
	end)
	p:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
	p:SetScript("OnClick", function(self, btn)
		local e = self.way
		if not e then return end
		if not self.num then
			mod:Set({ { m = e.m, x = e.x, y = e.y, n = e.n } })
		elseif btn == "RightButton" then
			mod:Remove(e.i)
		else
			mod:Activate(e.i)
		end
	end)
	return p
end

local function placePin(p, c, wm, x, y)
	p:SetParent(c)
	p:ClearAllPoints()
	p:SetPoint("CENTER", c, "TOPLEFT", x * (c:GetWidth() or 0), -y * (c:GetHeight() or 0))
	if wm.GetFrameStrata then p:SetFrameStrata(wm:GetFrameStrata() or "HIGH") end
	local lvl = c.GetFrameLevel and tonumber(c:GetFrameLevel()) or 1
	p:SetFrameLevel(math.min(9000, lvl + 2000))
	p:Show()
end

function mod:UpdatePins()
	local c, wm = canvas()
	local show = c and self.enabled and self.opt.pins and wm.IsShown and wm:IsShown()
	local shown = show and shownMap(wm)
	local n = 0
	if shown then
		local list = self:List()
		local active = self:Active()
		for _, e in ipairs(list) do
			local x, y = placeOn(shown, e)
			if x and not e.done then
				n = n + 1
				local p = pins[n] or makePin(c, true)
				pins[n] = p
				p.way = e
				p.num:SetText(tostring(e.i))
				p:SetAlpha(active and e.i == active.i and 1 or 0.75)
				placePin(p, c, wm, x, y)
			end
		end
	end
	for i = n + 1, #pins do pins[i]:Hide() end
	local m = 0
	if shown and marks then
		for _, e in ipairs(marks) do
			local x, y = placeOn(shown, e)
			if x then
				m = m + 1
				local p = markPins[m] or makePin(c, false)
				markPins[m] = p
				p.way = e
				placePin(p, c, wm, x, y)
			end
		end
	end
	for i = m + 1, #markPins do markPins[i]:Hide() end
	self.shownPins, self.shownMarks = n, m        -- for /lz weg and the tests
end

-- Grey dots on the world map (all trainers of a kind, say); a click makes one the waypoint.
function mod:Marks(list)
	marks = (type(list) == "table" and #list > 0) and list or nil
	self:UpdatePins()
end

-- Opens the world map so the dots can be seen: when none lies on the map that is shown,
-- it turns to the map of `prefer` (the nearest place), else to the map with the most dots.
-- Returns how many dots are on the map now.
function mod:FocusMarks(prefer)
	local c, wm = canvas()
	if not (marks and wm) then return 0 end
	if wm.IsShown and not wm:IsShown() then
		if _G.InCombatLockdown and _G.InCombatLockdown() then return 0 end
		if type(_G.ToggleWorldMap) == "function" then pcall(_G.ToggleWorldMap)
		elseif wm.Show then wm:Show() end
	end
	self:UpdatePins()
	if (self.shownMarks or 0) > 0 or not wm.SetMapID then return self.shownMarks or 0 end
	local target = prefer
	if not target then
		local count, best = {}, 0
		for _, e in ipairs(marks) do
			count[e.m] = (count[e.m] or 0) + 1
			if count[e.m] > best then best, target = count[e.m], e.m end
		end
	end
	if target then pcall(wm.SetMapID, wm, target) end
	self:UpdatePins()
	return self.shownMarks or 0
end

local function hookMap()
	local c, wm = canvas()
	if hooked or not wm then return end
	hooked = true
	local function upd() LZ:Safe(mod.UpdatePins, mod) end
	if wm.HookScript then wm:HookScript("OnShow", upd) end
	if _G.hooksecurefunc and type(wm.OnMapChanged) == "function" then hooksecurefunc(wm, "OnMapChanged", upd) end
	if c and c.HookScript then c:HookScript("OnSizeChanged", upd) end
end

mod:Event("ADDON_LOADED", function(_, _, name)
	if name == "Blizzard_WorldMap" then hookMap() end
end)
mod:Event("ZONE_CHANGED_NEW_AREA", function(self) self:UpdateArrow(true) end)
mod:Event("PLAYER_ENTERING_WORLD", function(self) self:UpdateArrow(true) end)

function mod:OnEnable()
	hookMap()
	if _G.hooksecurefunc and type(_G.ToggleWorldMap) == "function" and not self.toggleHooked then
		self.toggleHooked = true
		hooksecurefunc("ToggleWorldMap", function() hookMap(); LZ:Safe(mod.UpdatePins, mod) end)
	end
	self:UpdateArrow(true)
end

function mod:OnDisable()
	if arrow then arrow:Hide() end
	for _, p in ipairs(pins) do p:Hide() end
	for _, p in ipairs(markPins) do p:Hide() end
end

----------------------------------------------------------------------
-- /lz weg, page, minimap tooltip
----------------------------------------------------------------------
mod:Command({ "weg", "way", "wegpunkt" }, function(self, rest)
	rest = LZ.Trim(rest)
	local low = rest:lower()
	if low == "" then
		for _, line in ipairs(self:Lines()) do self:Print(line) end
		return
	end
	if low == "aus" or low == "off" or low == "clear" or low == "löschen" or low == "loeschen" then
		self:Clear()
		self:Print(T("Alle Wegpunkte gelöscht.", "All waypoints cleared."))
		return
	end
	if low == "weiter" or low == "next" or low == "skip" then
		local a = self:Skip()
		self:Print(a and (T("Übersprungen: ", "Skipped: ") .. (a.n or "?")) or T("Kein Wegpunkt offen.", "No waypoint left."))
		return
	end
	local state = low:match("^pfeil%s*(%S*)$") or low:match("^arrow%s*(%S*)$")
	if state then
		local want = LZ.ParseState(state)
		if want == nil then want = not self.opt.arrow end
		self.opt.arrow = want
		self:UpdateArrow(true)
		self:Print(T("Pfeil: ", "Arrow: ") .. (want and T("an", "on") or T("aus", "off")))
		return
	end
	local x, y, name = rest:match("^([%d%.,]+)[%s,]+([%d%.]+)%s*(.-)$")
	x, y = tonumber(x and x:gsub(",", ".") or nil), tonumber(y)
	local m = playerPos()
	if x and y and m and x >= 0 and x <= 100 and y >= 0 and y <= 100 then
		local e = self:Add(m, x / 100, y / 100, name ~= "" and name or string.format("%.1f, %.1f", x, y))
		self:Print(string.format(T("Wegpunkt gesetzt: %s (%s)", "Waypoint set: %s (%s)"), e.n, mapName(m)))
		return
	end
	self:Print(T("Benutzung: /lz weg x y [Name] · /lz weg weiter · /lz weg aus · /lz weg pfeil an|aus",
		"Usage: /lz way x y [name] · /lz way next · /lz way off · /lz way arrow on|off"))
end, { "weg x y [Name]", "Wegpunkt setzen (weiter, aus, pfeil)", "set a waypoint (next, off, arrow)" })

function mod:Lines()
	local list, name = self:List()
	local out = {}
	if #list == 0 then
		out[1] = T("Keine Wegpunkte. In Leeroyzan auf der Karte setzen (dann /reload) oder hier mit /lz weg x y.",
			"No waypoints. Set them on the map in Leeroyzan (then /reload) or here with /lz way x y.")
		return out
	end
	if name then out[#out + 1] = LZ.Color("ffd100", name) end
	local active = self:Active()
	for _, e in ipairs(list) do
		local mark = e.done and LZ.Color("40c040", "✓") or (active and e.i == active.i and LZ.Color("ffd100", "▶") or "·")
		out[#out + 1] = string.format("%s %d. %s  %s %.1f, %.1f%s", mark, e.i, e.n or "?", mapName(e.m), e.x * 100, e.y * 100,
			e.src == "own" and LZ.Color("808080", T("  (eigener)", "  (own)")) or "")
	end
	if active then
		local d, _, _, why = self:Vector(active)
		if d then out[#out + 1] = string.format(T("Bis zum nächsten: %d m", "To the next one: %d yd"), math.floor(d + 0.5))
		elseif why == "elsewhere" then out[#out + 1] = T("Der nächste liegt in ", "The next one is in ") .. mapName(active.m) end
	else
		out[#out + 1] = LZ.Color("40c040", T("Alle erreicht.", "All reached."))
	end
	return out
end

function mod:Report()
	local lines = self:Lines()
	lines[#lines + 1] = ""
	lines[#lines + 1] = LZ.Color("808080", T("Neue Wegpunkte aus Leeroyzan kommen nach /reload an. Pfeil: Rechtsklick = nächster, Umschalt+Rechtsklick = alle löschen.",
		"New waypoints from Leeroyzan arrive after /reload. Arrow: right-click = next, Shift+right-click = clear all."))
	return table.concat(lines, "\n")
end

function mod:Summary()
	local list = self:List()
	if #list == 0 then return T("keine", "none") end
	local open = 0
	for _, e in ipairs(list) do if not e.done then open = open + 1 end end
	return string.format(T("%d offen von %d", "%d open of %d"), open, #list)
end

function mod:TooltipLines()
	local a = self:Active()
	if not a then return nil end
	local d = self:Vector(a)
	return { T("Wegpunkt: ", "Waypoint: ") .. (a.n or "?") .. (d and string.format(T(" (%d m)", " (%d yd)"), math.floor(d + 0.5)) or "") }
end

mod.actions = {
	{ label = { "Nächster", "Next" }, fn = function(m) m:Skip() end },
	{ label = { "Alle löschen", "Clear all" }, fn = function(m) m:Clear() end },
	{ label = { "Pfeil an/aus", "Arrow on/off" }, fn = function(m) m.opt.arrow = not m.opt.arrow; m:UpdateArrow(true) end },
}
