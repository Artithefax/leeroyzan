-- Auction: the auction house in the game, with the prices Leeroyzan knows – Auctionator does not have to
-- be loaded in the game. What it offers:
--   * LZ.AH:Info(itemID): price, Ø of 14 days, trend, vendor price, where it comes from (used by the tooltip)
--   * a price list (/lz ah [search]): search, filters (category, quality, level), price history,
--     bargains, below vendor price and what your characters own and what it is worth
--   * help at the auction house: bargains of the current search (marked in the list too) and a price
--     suggestion when you sell something
--   * help at vendors: which bag items bring more at the auction house and which at the vendor
--
-- Data: Prices.lua (LeeroylinkAH) in the load-on-demand addon Leeroylink_Prices, written by Leeroyzan from
-- Auctionator's saved prices and the prices friends shared (see leeroy/ahgame.py):
--   realms = { [realm] = { [itemID] = "price:avg14:trend%:day:count:by:low1,...,low14" } }
--   items  = { [itemID] = "name|quality|class|reqLevel|itemLevel|vendor" }
-- On top come the prices Leeroylink records itself while you browse (Prices.lua); the newer one counts.
local ADDON, LZ = ...
local T, P, C = LZ.T, LZ.P, LZ.C
local Skin = LZ.Skin

local mod = LZ:NewModule("Auction", {
	title = { "Auktionshaus", "Auction house" },
	desc = {
		"Preise aus Leeroyzan im Spiel (Auctionator muss dafür nicht geladen sein): Preisliste mit Suche und Filtern, Schnäppchen, Hilfe am Auktionshaus und beim Händler.",
		"Prices from Leeroyzan in the game (Auctionator does not have to be loaded): a price list with search and filters, bargains, help at the auction house and at vendors.",
	},
	defaults = { ahPanel = true, highlight = true, merchantPanel = true },
	options = {
		{ key = "ahPanel", label = { "Hilfe am Auktionshaus (Schnäppchen, Preisvorschlag)", "Help at the auction house (bargains, price suggestion)" } },
		{ key = "highlight", label = { "Schnäppchen in der Liste des Auktionshauses markieren", "Mark bargains in the auction house list" } },
		{ key = "merchantPanel", label = { "Verkaufshilfe beim Händler", "Selling help at vendors" } },
	},
})

local AH = {}
LZ.AH = AH

local DATA_ADDON = "Leeroylink_Prices"
local DAY = 86400
AH.CUT = 0.05           -- the auction house keeps 5 % of the sale
AH.BARGAIN = -20        -- this many percent under the Ø of 14 days counts as a bargain
local FRESH_DAYS = 3    -- bargains only from prices this new
local LIVE = 2 * 3600   -- an own scan this new is "what the auction house offers right now"

----------------------------------------------------------------------
-- Data
----------------------------------------------------------------------
local tried, realmKey, rowCache, metaCache, nameIndex = false, nil, {}, {}, nil

local function data()
	if type(_G.LeeroylinkAH) ~= "table" and not tried then
		tried = true
		if C.LoadAddOn then
			local ok, loaded, reason = pcall(C.LoadAddOn, DATA_ADDON)
			LZ.Check("ah", loaded and "loaded" or "notLoaded", 1, { reason = (ok and not loaded) and tostring(reason or "") or nil })
		end
	end
	local d = _G.LeeroylinkAH
	if type(d) ~= "table" or type(d.realms) ~= "table" then return nil end
	return d
end
AH.Data = data

local function myFaction()
	local ok, f = pcall(UnitFactionGroup, "player")
	return (ok and type(f) == "string") and f or ""
end

-- Which realm table fits this character: the only one, else the one naming this faction or realm, else the biggest.
function AH.PickRealm(realms)
	if type(realms) ~= "table" then return nil end
	local faction = myFaction():lower()
	local realm = (LZ.realm or ""):lower()
	if realm == tostring(LZ.NO_REALM or ""):lower() then realm = "" end
	local best, bestScore
	for key, items in pairs(realms) do
		local n = 0
		if type(items) == "table" then for _ in pairs(items) do n = n + 1 end end
		local k = tostring(key):lower()
		local score = n
		if faction ~= "" and k:find(faction, 1, true) then score = score + 1e7 end
		if realm ~= "" and k:find(realm, 1, true) then score = score + 1e6 end
		if not bestScore or score > bestScore then best, bestScore = key, score end
	end
	return best
end

function AH:Realm()
	local d = data()
	if not d then return nil end
	if realmKey == nil then realmKey = AH.PickRealm(d.realms) or false end
	return realmKey or nil, realmKey and d.realms[realmKey] or nil
end

local function parseRow(s)
	if type(s) ~= "string" then return nil end
	local p, a, c, day, n, by, h = s:match("^(%d+):(%d*):(%-?%d*):(%d*):(%d*):(%d*):?(.*)$")
	if not p then return nil end
	return { price = tonumber(p), avg = tonumber(a), trend = tonumber(c), day = tonumber(day) or 0,
		count = tonumber(n) or 0, by = tonumber(by) or 0, hist = h }
end

-- the row from Leeroyzan (nil if it has none)
function AH:Row(id)
	local r = rowCache[id]
	if r ~= nil then return r or nil end
	local _, rows = AH:Realm()
	r = rows and parseRow(rows[id]) or false
	rowCache[id] = r
	return r or nil
end

local function parseMeta(s)
	if type(s) ~= "string" then return nil end
	local name, q, cls, req, ilvl, sell = s:match("^(.-)|(%-?%d+)|(%-?%d+)|(%d+)|(%d+)|(%d+)$")
	if not name then return nil end
	return { name = name, q = tonumber(q), cls = tonumber(cls), req = tonumber(req), ilvl = tonumber(ilvl), sell = tonumber(sell) }
end

-- name, quality, class, required level, item level, vendor price
function AH:Meta(id)
	local m = metaCache[id]
	if m then return m end
	local d = data()
	m = d and type(d.items) == "table" and parseMeta(d.items[id])
	if not m then
		local name = C.GetItemName(id)
		if not name then return nil end              -- not known to the game yet: ask again later
		m = { name = name, q = C.GetQuality(id) or 1, cls = -1, req = 0, ilvl = 0, sell = 0 }
	end
	metaCache[id] = m
	return m
end

-- itemID by name (for clients whose sell slot tells only the name)
function AH:FindByName(name)
	if type(name) ~= "string" or name == "" then return nil end
	if not nameIndex then
		nameIndex = {}
		local d = data()
		for id, s in pairs(d and d.items or {}) do
			local n = type(s) == "string" and s:match("^(.-)|")
			if n then nameIndex[n] = id end
		end
	end
	return nameIndex[name]
end

-- the end of an Auctionator day as a time stamp, never later than when Leeroyzan wrote the file
local function dayTime(d, day)
	if not (d.day0 and day and day > 0) then return d.at end
	local t = d.day0 + (day + 1) * DAY - 1
	if d.at and t > d.at then t = d.at end
	return t
end

local function today(d)
	if not (d and d.day0) then return 0 end
	return math.floor(((d.at or time()) - d.day0) / DAY)
end

-- Everything known about an item's price. Fields: price, t, src ("Auctionator", a friend's name or nil for
-- your own scan), own, shared, avg (Ø 14 days), trend (percent against the days before), count (on offer),
-- hist (14 lows as text), vendor. nil when nothing at all is known.
-- bulk (the price list): parse without caching and never ask the game (GetItemInfo would request every
-- unknown item from the server) – the vendor price then comes from Leeroyzan only.
local function infoFor(id, d, r, meta, bulk)
	local info = { id = id }
	if r then
		info.price, info.trend, info.count, info.hist = r.price, r.trend, r.count, r.hist
		info.avg = (r.avg and r.avg > 0) and r.avg or nil
		info.t = dayTime(d, r.day)
		info.day = r.day
		if r.by > 0 then
			info.src, info.shared = (type(d.by) == "table" and d.by[r.by]) or T("geteilt", "shared"), true
		else
			info.src = "Auctionator"
		end
	end
	local prices = LZ.gdb and LZ.gdb.prices
	local own = prices and prices[id]
	if own and own.f and own.f ~= "" and own.f ~= myFaction() and myFaction() ~= "" then own = nil end
	if own and own.last and (not info.t or (own.t or 0) > info.t) then
		info.price, info.t, info.src, info.own, info.shared = own.last, own.t, nil, true, nil
		info.count = nil
		local Prices = LZ.modules.Prices
		if not info.avg and Prices then
			local avg, n = Prices:Average(id, 14)
			if avg and n > 1 then info.avg = avg end
		end
		info.trend = info.avg and math.floor((own.last / info.avg - 1) * 100 + 0.5) or nil
	end
	local sell = meta and meta.sell or 0
	if sell <= 0 and not bulk then sell = C.GetSellPrice(id) or 0 end
	info.vendor = sell > 0 and sell or nil
	if not info.price and not info.vendor then return nil end
	return info
end

function AH:Info(id)
	id = tonumber(id)
	if not id then return nil end
	local d = data()
	local meta = d and type(d.items) == "table" and d.items[id] and AH:Meta(id)
	local info = infoFor(id, d, d and AH:Row(id), meta)
	if info and not meta then                      -- not from Leeroyzan: the game knows the vendor price
		local sell = C.GetSellPrice(id) or 0
		if sell > 0 then info.vendor = sell end
	end
	return info
end

function AH:IsBargain(info)
	return info and info.price and info.trend and info.trend <= AH.BARGAIN and info.t
		and (time() - info.t) <= FRESH_DAYS * DAY or false
end

function AH:BelowVendor(info)
	return info and info.price and info.vendor and info.price < info.vendor or false
end

-- what all your characters carry (bags and bank): { [id] = { n = total, who = { [name] = n } } }
function AH:Owned()
	local out = {}
	for key, ch in pairs(LZ.db and LZ.db.chars or {}) do
		local name = tostring(key):match("^(.-)%-") or tostring(key)
		for _, where in ipairs({ "bags", "bank" }) do
			for id, n in pairs(type(ch) == "table" and type(ch[where]) == "table" and ch[where] or {}) do
				id, n = tonumber(id), tonumber(n) or 0
				if id and n > 0 then
					local e = out[id]
					if not e then e = { n = 0, who = {} }; out[id] = e end
					e.n = e.n + n
					e.who[name] = (e.who[name] or 0) + n
				end
			end
		end
	end
	return out
end

-- Price that Leeroylink suggests for selling one: undercut the cheapest offer of the last two hours by 1
-- copper, else the Ø of 14 days, else the last price – never under 70 % of the Ø.
function AH:Suggest(id)
	local info = AH:Info(id)
	if not info or not info.price then return nil, info end
	local base, why
	if info.own and info.t and (time() - info.t) <= LIVE then
		base, why = info.price - 1, T("1c unter dem günstigsten Angebot", "1c under the cheapest offer")
	elseif info.avg then
		base, why = info.avg, T("Ø der letzten 14 Tage", "Ø of the last 14 days")
	else
		base, why = info.price, T("letzter bekannter Preis", "last known price")
	end
	if info.avg and base < info.avg * 0.7 then
		base, why = info.avg * 0.7, T("nicht unter 70 % vom Ø", "not under 70 % of the Ø")
	end
	base = math.max(1, math.floor(base))
	local net = base * (1 - AH.CUT)
	return { price = base, why = why, net = net, vendorBetter = info.vendor and net <= info.vendor or false }, info
end

----------------------------------------------------------------------
-- Formatting
----------------------------------------------------------------------
function AH.Money(c)
	c = math.floor(tonumber(c) or 0)
	if c <= 0 then return "–" end
	local g, s, k = math.floor(c / 10000), math.floor((c % 10000) / 100), c % 100
	if g >= 100 then return string.format("%dg", g) end
	if g > 0 then return s > 0 and string.format("%dg %ds", g, s) or string.format("%dg", g) end
	if s > 0 then return k > 0 and string.format("%ds %dc", s, k) or string.format("%ds", s) end
	return string.format("%dc", k)
end

function AH.Trend(p)
	if not p then return "" end
	if p <= AH.BARGAIN then return LZ.Color("40d040", string.format("%d %%", p)) end
	if p < 0 then return LZ.Color("a0d0a0", string.format("%d %%", p)) end
	if p >= 20 then return LZ.Color("ff7050", string.format("+%d %%", p)) end
	return LZ.Color("d0c090", string.format("+%d %%", p))
end

local QCOLOR = { [0] = "9d9d9d", "ffffff", "1eff00", "0070dd", "a335ee", "ff8000", "e6cc80" }
function AH.QualityHex(q) return QCOLOR[q or 1] or "ffffff" end

local QNAMES = { [0] = { "Schlecht", "Poor" }, { "Verbreitet", "Common" }, { "Selten", "Uncommon" }, { "Rar", "Rare" },
	{ "Episch", "Epic" }, { "Legendär", "Legendary" } }
local function qualityName(q)
	local g = _G["ITEM_QUALITY" .. tostring(q) .. "_DESC"]
	if type(g) == "string" and g ~= "" then return g end
	return QNAMES[q] and P(QNAMES[q]) or tostring(q)
end

local CNAMES = { [0] = { "Verbrauchbar", "Consumable" }, [1] = { "Behälter", "Container" }, [2] = { "Waffe", "Weapon" },
	[3] = { "Edelstein", "Gem" }, [4] = { "Rüstung", "Armor" }, [5] = { "Reagenz", "Reagent" }, [6] = { "Projektil", "Projectile" },
	[7] = { "Handwerkswaren", "Trade goods" }, [9] = { "Rezept", "Recipe" }, [11] = { "Köcher", "Quiver" },
	[12] = { "Quest", "Quest" }, [13] = { "Schlüssel", "Key" }, [15] = { "Verschiedenes", "Miscellaneous" } }
local function className(cls)
	local f = (_G.C_Item and C_Item.GetItemClassInfo) or _G.GetItemClassInfo
	if f then
		local ok, n = pcall(f, cls)
		if ok and type(n) == "string" and n ~= "" then return n end
	end
	return CNAMES[cls] and P(CNAMES[cls]) or (T("Klasse ", "Class ") .. tostring(cls))
end
AH.ClassName = className

local function icon(id)
	local f = (_G.C_Item and C_Item.GetItemIconByID) or _G.GetItemIcon
	if f then
		local ok, tex = pcall(f, id)
		if ok and tex then return tex end
	end
	return "Interface\\Icons\\INV_Misc_QuestionMark"
end

local function lower(s)
	return (tostring(s or ""):lower():gsub("Ä", "ä"):gsub("Ö", "ö"):gsub("Ü", "ü"))
end

local function itemLink(id)
	local ok, _, link = pcall(GetItemInfo, id)
	return ok and link or ("item:" .. id)
end

local function where(info)
	if not info then return "" end
	local who = info.own and T("eigener Scan", "own scan") or info.src or ""
	if info.shared then who = string.format(T("von %s", "by %s"), who) end
	return string.format("%s, %s", info.t and LZ.Ago(info.t) or "?", who)
end
AH.Where = where

----------------------------------------------------------------------
-- Tooltip lines (Prices.lua calls these)
----------------------------------------------------------------------
local function merchantOpen()
	local f = _G.MerchantFrame
	return f and f.IsShown and f:IsShown() or false
end

function AH:TooltipLines(info)
	local lines = {}
	if info.price then
		local l = string.format("AH: %s  (%s)", LZ.FormatMoney(info.price), where(info))
		if info.avg then l = l .. string.format("   Ø14: %s", LZ.FormatMoney(info.avg)) end
		if info.trend then l = l .. "  " .. AH.Trend(info.trend) end
		lines[#lines + 1] = l
	end
	if info.vendor and not merchantOpen() then
		local l = string.format(T("Händler: %s", "Vendor: %s"), LZ.FormatMoney(info.vendor))
		if AH:BelowVendor(info) then l = l .. "  " .. LZ.Color("40d040", T("(AH billiger!)", "(AH cheaper!)")) end
		lines[#lines + 1] = l
	end
	return lines
end

function AH:StackLine(info, n)
	if not (info and n and n > 1) then return nil end
	local parts = {}
	if info.price then parts[#parts + 1] = "AH " .. AH.Money(info.price * n) end
	if info.vendor then parts[#parts + 1] = T("Händler ", "vendor ") .. AH.Money(info.vendor * n) end
	if #parts == 0 then return nil end
	return string.format(T("Stapel ×%d: %s", "Stack ×%d: %s"), n, table.concat(parts, ", "))
end

local function addStack(tooltip, id, n)
	local Prices = LZ.modules.Prices
	if not (Prices and Prices.enabled and Prices.opt.tooltip and mod.enabled) then return end
	local line = AH:StackLine(AH:Info(id), n)
	if line then
		tooltip:AddLine(line, 0.75, 0.75, 0.75)
		if tooltip.Show then tooltip:Show() end
	end
end

local hookedTooltip = false
local function hookStackTooltips()
	if hookedTooltip or not (_G.GameTooltip and hooksecurefunc) then return end
	hookedTooltip = true
	if GameTooltip.SetBagItem then
		hooksecurefunc(GameTooltip, "SetBagItem", function(tt, bag, slot)
			local id, n = C.ItemAt(bag, slot)
			if id then addStack(tt, id, n) end
		end)
	end
	if GameTooltip.SetAuctionItem then
		hooksecurefunc(GameTooltip, "SetAuctionItem", function(tt, kind, index)
			local ok, _, _, n, _, _, _, _, _, _, _, _, _, _, _, _, _, id = pcall(GetAuctionItemInfo, kind, index)
			if ok and id then addStack(tt, id, n) end
		end)
	end
end

----------------------------------------------------------------------
-- Searching: the rows of the price list
----------------------------------------------------------------------
AH.VIEWS = {
	{ key = "all", label = { "Alle", "All" } },
	{ key = "bargain", label = { "Schnäppchen", "Bargains" } },
	{ key = "vendor", label = { "Unter Händlerpreis", "Below vendor" } },
	{ key = "owned", label = { "Mein Besitz", "My items" } },
}
AH.SORTS = {
	{ key = "auto", label = { "passend", "best fit" } },
	{ key = "name", label = { "Name", "name" } },
	{ key = "price", label = { "Preis", "price" } },
	{ key = "trend", label = { "Trend", "trend" } },
	{ key = "value", label = { "Wert", "value" } },
}
local AUTO_SORT = { all = "name", bargain = "trend", vendor = "gain", owned = "value" }

-- q = { view, text, cls, minQ, maxReq, sort } → list of { id, name, q, cls, req, info, own (count), value, gain }
-- and a summary { n, ahValue, vendorValue }
local lowerNames = {}
local nameOrder, orderOwn, orderRows

-- every item ID with a price, sorted by name – sorted once, the price list then only filters
local function sortedIds(rows, items)
	local nOwn = 0
	for _ in pairs(LZ.gdb and LZ.gdb.prices or {}) do nOwn = nOwn + 1 end
	if nameOrder and orderOwn == nOwn and orderRows == rows then return nameOrder end
	local ids, names = {}, {}
	for id, s in pairs(rows) do
		id = tonumber(id)
		if id then ids[#ids + 1] = id; names[id] = type(items[id]) == "string" and items[id]:match("^(.-)|") or "" end
	end
	for id in pairs(LZ.gdb and LZ.gdb.prices or {}) do
		id = tonumber(id)
		if id and not names[id] then
			local m = AH:Meta(id)
			ids[#ids + 1] = id
			names[id] = m and m.name or ""
		end
	end
	table.sort(ids, function(a, b)
		local x, y = names[a], names[b]
		if x ~= y then return x < y end
		return a < b
	end)
	nameOrder, orderOwn, orderRows = ids, nOwn, rows
	return ids
end

function AH:Query(q)
	q = q or {}
	local view = q.view or "all"
	local d = data()
	local _, rows = AH:Realm()
	rows = rows or {}
	local items = d and type(d.items) == "table" and d.items or {}
	local owned = AH:Owned()
	local text = q.text and q.text ~= "" and lower(q.text) or nil
	local ids, sorted = {}, false
	if view == "owned" then
		for id in pairs(owned) do ids[#ids + 1] = id end
	else
		ids, sorted = sortedIds(rows, items), true
	end
	local bulk = view ~= "owned"
	local sort = (not q.sort or q.sort == "auto") and AUTO_SORT[view] or q.sort
	local lazy = view == "all" and sort == "name"     -- all by name: prices only for the rows on screen
	local prices = LZ.gdb and LZ.gdb.prices or {}
	local oldest = d and ((d.at or time()) - FRESH_DAYS * DAY) or 0
	local out, sum = {}, { n = 0, ahValue = 0, vendorValue = 0 }
	for pos, id in ipairs(ids) do
		local fromLZ = items[id] ~= nil
		local ok = true
		local rs = rows[id]
		if rs and not prices[id] then              -- quick look at the row before anything is parsed
			if view == "bargain" then
				local tr, day = rs:match("^%d+:%d*:(%-?%d+):(%d+)")
				ok = tr and tonumber(tr) <= AH.BARGAIN and dayTime(d, tonumber(day)) >= oldest or false
			elseif view == "vendor" then
				local sell = fromLZ and tonumber(items[id]:match("|(%d+)$")) or 0
				ok = sell > 0 and tonumber(rs:match("^(%d+)")) < sell
			end
		end
		local m = ok and (fromLZ and parseMeta(items[id]) or AH:Meta(id))
		ok = ok and m ~= nil
		if ok and text then
			local ln = lowerNames[id]
			if not ln then ln = lower(m.name); lowerNames[id] = ln end
			if not ln:find(text, 1, true) then ok = false end
		end
		if ok and q.cls and m.cls ~= q.cls then ok = false end
		if ok and q.minQ and (m.q or 1) < q.minQ then ok = false end
		if ok and q.maxReq and (m.req or 0) > q.maxReq then ok = false end
		local info
		if ok and lazy then
			info = nil
		elseif ok then
			info = (fromLZ and bulk) and infoFor(id, d, parseRow(rows[id]), m, true) or AH:Info(id)
			if view == "bargain" and not AH:IsBargain(info) then ok = false
			elseif view == "vendor" and not AH:BelowVendor(info) then ok = false
			elseif view ~= "owned" and not (info and info.price) then ok = false end
		end
		if ok then
			local n = owned[id] and owned[id].n or 0
			local e = { id = id, name = m.name, q = m.q or 1, cls = m.cls, req = m.req, info = info, own = n, who = owned[id] and owned[id].who, pos = pos }
			local unit = info and (info.price or info.vendor) or 0
			e.value = n > 0 and unit * n or unit
			e.price = info and info.price or 0
			e.trend = info and info.trend or 999
			e.gain = info and info.vendor and info.price and (info.vendor - info.price) or 0
			if n > 0 then
				sum.ahValue = sum.ahValue + ((info and info.price) or 0) * n
				sum.vendorValue = sum.vendorValue + ((info and info.vendor) or 0) * n
			end
			out[#out + 1] = e
		end
	end
	sum.n = #out
	local field, desc = nil, true
	if sort == "price" then field = "price"
	elseif sort == "trend" then field, desc = "trend", false
	elseif sort == "value" then field = "value"
	elseif sort == "gain" then field = "gain" end
	if not sorted then                              -- by name first: the tie-break of every other order
		table.sort(out, function(a, b)
			if a.name ~= b.name then return a.name < b.name end
			return a.id < b.id
		end)
		for i, e in ipairs(out) do e.pos = i end
	end
	if field then
		table.sort(out, function(a, b)
			local x, y = a[field], b[field]
			if x ~= y then if desc then return x > y end return x < y end
			return a.pos < b.pos
		end)
	end
	return out, sum
end

-- categories that occur in the data (for the filter)
function AH:Classes()
	local d = data()
	local set, out = {}, {}
	for _, s in pairs(d and d.items or {}) do
		local cls = type(s) == "string" and tonumber(s:match("^.-|%-?%d+|(%-?%d+)|"))
		if cls and cls >= 0 and not set[cls] then set[cls] = true; out[#out + 1] = cls end
	end
	table.sort(out)
	return out
end

----------------------------------------------------------------------
-- Building blocks: a scrolling list that only draws the visible rows
----------------------------------------------------------------------
local function newList(parent, nRows, rowH, make, render)
	local list = CreateFrame("Frame", nil, parent)
	list.rows, list.data, list.offset, list.nRows = {}, {}, 0, nRows
	for i = 1, nRows do
		local r = make(list, i)
		r:SetPoint("TOPLEFT", list, "TOPLEFT", 0, -(i - 1) * rowH)
		r:SetPoint("RIGHT", list, "RIGHT", -16, 0)
		r:SetHeight(rowH)
		list.rows[i] = r
	end
	local bar = CreateFrame("Slider", nil, list)
	bar:SetPoint("TOPRIGHT", list, "TOPRIGHT", 0, 0)
	bar:SetPoint("BOTTOMRIGHT", list, "BOTTOMRIGHT", 0, 0)
	bar:SetWidth(12)
	if bar.SetOrientation then bar:SetOrientation("VERTICAL") end
	local bg = bar:CreateTexture(nil, "BACKGROUND")
	bg:SetAllPoints()
	if bg.SetColorTexture then bg:SetColorTexture(0, 0, 0, 0.3) end
	local thumb = bar:CreateTexture(nil, "OVERLAY")
	thumb:SetTexture("Interface\\Buttons\\UI-ScrollBar-Knob")
	thumb:SetSize(18, 24)
	if bar.SetThumbTexture then bar:SetThumbTexture(thumb) end
	bar:SetMinMaxValues(0, 0)
	if bar.SetValueStep then bar:SetValueStep(1) end
	bar:SetScript("OnValueChanged", function(_, v)
		v = math.floor((v or 0) + 0.5)
		if v ~= list.offset then list.offset = v; list:Render() end
	end)
	list.bar = bar
	list:EnableMouseWheel(true)
	list:SetScript("OnMouseWheel", function(_, delta) list:Scroll(-(delta or 0) * 3) end)
	function list:Max() return math.max(0, #self.data - self.nRows) end
	function list:Scroll(dy)
		self.offset = math.max(0, math.min(self:Max(), self.offset + dy))
		bar:SetValue(self.offset)
		self:Render()
	end
	function list:SetData(rows, keep)
		self.data = rows or {}
		if not keep then self.offset = 0 end
		self.offset = math.min(self.offset, self:Max())
		bar:SetMinMaxValues(0, self:Max())
		bar:SetValue(self.offset)
		if self:Max() == 0 then bar:Hide() else bar:Show() end
		self:Render()
	end
	function list:Render()
		for i, r in ipairs(self.rows) do
			local item = self.data[self.offset + i]
			if item then render(r, item, self.offset + i); r:Show() else r:Hide() end
		end
	end
	return list
end

local function font(parent, kind, justify)
	local fs = parent:CreateFontString(nil, "ARTWORK", kind or "GameFontHighlightSmall")
	fs:SetJustifyH(justify or "LEFT")
	if fs.SetWordWrap then fs:SetWordWrap(false) end
	return fs
end

local function showItemTip(owner, id)
	if not (id and GameTooltip and GameTooltip.SetOwner) then return end
	GameTooltip:SetOwner(owner, "ANCHOR_RIGHT")
	if GameTooltip.SetItemByID then GameTooltip:SetItemByID(id) else GameTooltip:SetHyperlink("item:" .. id) end
	GameTooltip:Show()
end
local function hideTip() if GameTooltip and GameTooltip.Hide then GameTooltip:Hide() end end

local function cycleButton(parent, w, values, getIndex, setIndex, labelFn)
	local b = Skin.Button(parent, "", w, nil)
	if b.RegisterForClicks then b:RegisterForClicks("LeftButtonUp", "RightButtonUp") end
	function b:Update() self:SetText(labelFn(values()[getIndex()] , getIndex())) end
	b:SetScript("OnClick", function(self, button)
		local n = #values()
		local i = getIndex() + (button == "RightButton" and -1 or 1)
		if i < 1 then i = n elseif i > n then i = 1 end
		setIndex(i)
		self:Update()
	end)
	return b
end

----------------------------------------------------------------------
-- The price list window
----------------------------------------------------------------------
local W, H, ROWS, ROW_H = 680, 540, 12, 20
local win, selected
local filter = { view = "all", text = "", sort = "auto" }

local function auctionOpen()
	local f = _G.AuctionFrame or _G.AuctionHouseFrame
	return f and f.IsShown and f:IsShown() or false
end

-- search for a name in the auction house (classic list or the modern search bar)
function AH:SearchInAH(name)
	if not name or not auctionOpen() then return false end
	if _G.BrowseName and _G.AuctionFrameBrowse_Search then
		if _G.AuctionFrameTab1 and _G.AuctionFrameTab_OnClick then pcall(_G.AuctionFrameTab_OnClick, _G.AuctionFrameTab1) end
		pcall(_G.BrowseName.SetText, _G.BrowseName, name)
		pcall(_G.AuctionFrameBrowse_Search)
		return true
	end
	local f = _G.AuctionHouseFrame
	local bar = f and f.SearchBar
	if bar and bar.SearchBox then
		pcall(bar.SearchBox.SetText, bar.SearchBox, name)
		if bar.StartSearch then pcall(bar.StartSearch, bar) end
		return true
	end
	return false
end

local function viewIndex()
	for i, v in ipairs(AH.VIEWS) do if v.key == filter.view then return i end end
	return 1
end

function mod:RefreshWindow(keep)
	if not win then return end
	local d = data()
	local rows, sum = AH:Query(filter)
	win.results = rows
	win.list:SetData(rows, keep)
	for i, b in ipairs(win.viewButtons) do
		if AH.VIEWS[i].key == filter.view then b:LockHighlight() else b:UnlockHighlight() end
	end
	win.extraHead:SetText(filter.view == "owned" and T("Besitz · Wert", "Owned · value") or T("Händler", "Vendor"))
	local count = string.format(T("%d Gegenstände", "%d items"), sum.n)
	if filter.view == "owned" then
		count = count .. "  ·  " .. string.format(T("Wert im AH %s, beim Händler %s", "worth %s at the AH, %s at vendors"),
			AH.Money(sum.ahValue), AH.Money(sum.vendorValue))
	end
	win.count:SetText(count)
	if d then
		win.status:SetText(string.format(T("Preise von Leeroyzan: %s, Stand %s  ·  Realm: %s", "Prices from Leeroyzan: %s, as of %s  ·  realm: %s"),
			tostring(d.src or "Auctionator"), LZ.Ago(d.at or 0), tostring((AH:Realm()) or "?")))
	else
		win.status:SetText(LZ.Color("ff8060", T("Noch keine Preise von Leeroyzan – nur eigene Scans. Leeroyzan schreibt sie, sobald es Auctionator-Daten oder geteilte Preise gibt (danach /reload).",
			"No prices from Leeroyzan yet – only your own scans. Leeroyzan writes them as soon as there is Auctionator data or shared prices (then /reload).")))
	end
	win.empty:SetText(#rows == 0 and T("Nichts gefunden.", "Nothing found.") or "")
	for _, b in ipairs(win.cycles) do b:Update() end
	self:ShowDetail(selected)
end

function mod:ShowDetail(id)
	if not win then return end
	local dt = win.detail
	selected = id
	local info = id and AH:Info(id)
	local m = id and AH:Meta(id)
	if not (id and m) then
		dt.title:SetText(T("Wähle einen Gegenstand aus der Liste.", "Pick an item from the list."))
		dt.text:SetText(T("Umschalt+Klick: Link in den Chat. Mausrad: blättern.", "Shift+click: link into chat. Mouse wheel: scroll."))
		for _, bar in ipairs(dt.bars) do bar:Hide() end
		dt.range:SetText("")
		dt.search:Hide()
		dt.chat:Hide()
		return
	end
	local about = {}
	if (m.cls or -1) >= 0 then about[#about + 1] = className(m.cls) end
	if (m.req or 0) > 1 then about[#about + 1] = string.format(T("ab Stufe %d", "level %d"), m.req) end
	if (m.ilvl or 0) > 1 then about[#about + 1] = string.format(T("Gegenstandsstufe %d", "item level %d"), m.ilvl) end
	dt.title:SetText(LZ.Color(AH.QualityHex(m.q), m.name) .. (#about > 0 and LZ.Color("a0a0a0", "  (" .. table.concat(about, ", ") .. ")") or ""))
	local lines = {}
	if info and info.price then
		local l = string.format("AH: %s (%s)", LZ.FormatMoney(info.price), where(info))
		if info.avg then l = l .. string.format("  ·  Ø14: %s", LZ.FormatMoney(info.avg)) end
		if info.trend then l = l .. "  ·  " .. AH.Trend(info.trend) end
		lines[#lines + 1] = l
	else
		lines[#lines + 1] = T("Kein AH-Preis bekannt.", "No auction price known.")
	end
	local l2 = {}
	if info and info.vendor then l2[#l2 + 1] = string.format(T("Händler: %s", "Vendor: %s"), LZ.FormatMoney(info.vendor)) end
	if info and info.count and info.count > 0 then l2[#l2 + 1] = string.format(T("zuletzt %d im Angebot", "%d on offer last time"), info.count) end
	if AH:BelowVendor(info) then l2[#l2 + 1] = LZ.Color("40d040", T("billiger als beim Händler!", "cheaper than the vendor pays!")) end
	if #l2 > 0 then lines[#lines + 1] = table.concat(l2, "  ·  ") end
	local own = AH:Owned()[id]
	if own then
		local who = {}
		for name, n in pairs(own.who) do who[#who + 1] = string.format("%s %d", name, n) end
		table.sort(who)
		local unit = info and (info.price or info.vendor) or 0
		lines[#lines + 1] = string.format(T("Deine Charaktere: %s (Wert %s)", "Your characters: %s (worth %s)"), table.concat(who, ", "), AH.Money(unit * own.n))
	end
	dt.text:SetText(table.concat(lines, "\n"))
	-- price history: the lows of the last 14 days
	local vals, hi, lo = {}, 0, nil
	for v in tostring(info and info.hist or ""):gmatch("(%d+)") do
		v = tonumber(v)
		vals[#vals + 1] = v
		if v > hi then hi = v end
		if v > 0 and (not lo or v < lo) then lo = v end
	end
	for i, bar in ipairs(dt.bars) do
		local v = vals[i]
		if v and hi > 0 then
			bar:SetHeight(math.max(2, math.floor(40 * v / hi + 0.5)))
			if bar.SetColorTexture then
				if v == 0 then bar:SetColorTexture(0.4, 0.4, 0.4, 0.5)
				elseif i == #vals then bar:SetColorTexture(1, 0.82, 0, 0.9)
				else bar:SetColorTexture(0.55, 0.75, 1, 0.8) end
			end
			bar:Show()
		else
			bar:Hide()
		end
	end
	dt.range:SetText(#vals > 0 and lo and string.format(T("14 Tage: %s – %s", "14 days: %s – %s"), AH.Money(lo), AH.Money(hi))
		or LZ.Color("a0a0a0", T("kein Verlauf", "no history")))
	if auctionOpen() then dt.search:Show() else dt.search:Hide() end
	dt.chat:Show()
end

local function renderRow(r, e)
	r.id = e.id
	r.icon:SetTexture(icon(e.id))
	r.name:SetText(LZ.Color(AH.QualityHex(e.q), e.name))
	local info = e.info
	if info == nil then                                -- the full list fills in prices only for shown rows
		info = AH:Info(e.id) or false
		e.info = info
	end
	info = info or nil
	r.price:SetText(info and info.price and AH.Money(info.price) or "–")
	r.avg:SetText(info and info.avg and AH.Money(info.avg) or "–")
	r.trend:SetText(info and AH.Trend(info.trend) or "")
	if filter.view == "owned" then
		r.extra:SetText(string.format("×%d  %s", e.own, AH.Money(e.value)))
	else
		r.extra:SetText(info and info.vendor and AH.Money(info.vendor) or "–")
	end
	if selected == e.id then r.sel:Show() else r.sel:Hide() end
end

local function makeRow(list)
	local r = CreateFrame("Button", nil, list)
	if r.RegisterForClicks then r:RegisterForClicks("LeftButtonUp", "RightButtonUp") end
	local hl = r:CreateTexture(nil, "HIGHLIGHT")
	hl:SetAllPoints()
	if hl.SetColorTexture then hl:SetColorTexture(1, 1, 1, 0.08) end
	r.sel = r:CreateTexture(nil, "BACKGROUND")
	r.sel:SetAllPoints()
	if r.sel.SetColorTexture then r.sel:SetColorTexture(1, 0.82, 0, 0.15) end
	r.sel:Hide()
	r.icon = r:CreateTexture(nil, "ARTWORK")
	r.icon:SetSize(16, 16)
	r.icon:SetPoint("LEFT", 4, 0)
	r.name = font(r)
	r.name:SetPoint("LEFT", 24, 0)
	r.name:SetWidth(250)
	r.price = font(r, nil, "RIGHT")
	r.price:SetPoint("LEFT", 278, 0)
	r.price:SetWidth(84)
	r.avg = font(r, nil, "RIGHT")
	r.avg:SetPoint("LEFT", 366, 0)
	r.avg:SetWidth(84)
	r.trend = font(r, nil, "RIGHT")
	r.trend:SetPoint("LEFT", 452, 0)
	r.trend:SetWidth(50)
	r.extra = font(r, nil, "RIGHT")
	r.extra:SetPoint("LEFT", 506, 0)
	r.extra:SetWidth(120)
	r:SetScript("OnEnter", function(self) showItemTip(self, self.id) end)
	r:SetScript("OnLeave", hideTip)
	r:SetScript("OnClick", function(self)
		if IsShiftKeyDown() and _G.ChatEdit_InsertLink then
			pcall(_G.ChatEdit_InsertLink, itemLink(self.id))
			return
		end
		mod:ShowDetail(self.id)
		if win then win.list:Render() end
	end)
	return r
end

function mod:BuildWindow()
	if win then return win end
	local s = Skin.UISettings()
	local f = Skin.Window("LeeroylinkAuction", T("Leeroylink – Auktionshaus", "Leeroylink – Auction house"), W, H, {
		pos = s.ahPos, save = function(p) s.ahPos = p end, strata = "HIGH", buttonBar = false,
	})
	win = f
	local body = f.body

	local status = f:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
	status:SetPoint("TOPLEFT", f, "TOPLEFT", 64, -34)
	status:SetPoint("RIGHT", f, "RIGHT", -12, 0)
	status:SetJustifyH("LEFT")
	if status.SetWordWrap then status:SetWordWrap(false) end
	f.status = status

	-- row 1: search, category, quality, level
	local search = CreateFrame("EditBox", "LeeroylinkAuctionSearch", body, "InputBoxTemplate")
	search:SetSize(170, 20)
	search:SetPoint("TOPLEFT", body, "TOPLEFT", 14, -8)
	search:SetAutoFocus(false)
	local hint = font(search, "GameFontDisableSmall")
	hint:SetPoint("LEFT", 4, 0)
	hint:SetText(T("Suchen …", "Search …"))
	search:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
	search:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
	local pending = false
	search:SetScript("OnTextChanged", function(self)
		local t = self:GetText() or ""
		if t == "" then hint:Show() else hint:Hide() end
		if t == filter.text then return end
		filter.text = t
		if pending then return end
		pending = true
		LZ.After(0.25, function() pending = false; mod:RefreshWindow() end)
	end)
	f.search = search

	local classes = { false }
	local function classValues() return classes end
	local function classIndex()
		for i, c in ipairs(classes) do if c == (filter.cls or false) then return i end end
		return 1
	end
	local catBtn = cycleButton(body, 150, classValues, classIndex, function(i)
		filter.cls = classes[i] or nil
		mod:RefreshWindow()
	end, function(c) return T("Kategorie: ", "Category: ") .. (c and className(c) or T("alle", "all")) end)
	catBtn:SetPoint("LEFT", search, "RIGHT", 10, 0)
	f.loadClasses = function()
		classes = { false }
		for _, c in ipairs(AH:Classes()) do classes[#classes + 1] = c end
	end

	local quals = { 0, 1, 2, 3, 4 }
	local qualBtn = cycleButton(body, 150, function() return quals end, function()
		for i, q in ipairs(quals) do if q == (filter.minQ or 0) then return i end end
		return 1
	end, function(i)
		filter.minQ = quals[i] > 0 and quals[i] or nil
		mod:RefreshWindow()
	end, function(q) return T("Qualität: ", "Quality: ") .. (q == 0 and T("alle", "all") or (T("ab ", "from ") .. qualityName(q))) end)
	qualBtn:SetPoint("LEFT", catBtn, "RIGHT", 6, 0)

	local lvlLabel = font(body, "GameFontNormalSmall")
	lvlLabel:SetPoint("LEFT", qualBtn, "RIGHT", 10, 0)
	lvlLabel:SetText(T("bis Stufe", "up to level"))
	local lvl = CreateFrame("EditBox", "LeeroylinkAuctionLevel", body, "InputBoxTemplate")
	lvl:SetSize(32, 20)
	lvl:SetPoint("LEFT", lvlLabel, "RIGHT", 8, 0)
	lvl:SetAutoFocus(false)
	if lvl.SetNumeric then lvl:SetNumeric(true) end
	if lvl.SetMaxLetters then lvl:SetMaxLetters(2) end
	lvl:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
	lvl:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
	lvl:SetScript("OnTextChanged", function(self)
		local n = tonumber(self:GetText() or "")
		if n == filter.maxReq then return end
		filter.maxReq = n
		mod:RefreshWindow()
	end)

	-- row 2: views and sorting
	f.viewButtons = {}
	for i, v in ipairs(AH.VIEWS) do
		local b = Skin.Button(body, P(v.label), 120, function()
			filter.view = v.key
			filter.sort = "auto"
			mod:RefreshWindow()
		end)
		b:SetPoint("TOPLEFT", body, "TOPLEFT", 10 + (i - 1) * 124, -34)
		f.viewButtons[i] = b
	end
	local sortBtn = cycleButton(body, 140, function() return AH.SORTS end, function()
		for i, so in ipairs(AH.SORTS) do if so.key == filter.sort then return i end end
		return 1
	end, function(i)
		filter.sort = AH.SORTS[i].key
		mod:RefreshWindow(true)
	end, function(so) return T("Sortierung: ", "Sort: ") .. P(so.label) end)
	sortBtn:SetPoint("TOPLEFT", body, "TOPLEFT", 10 + #AH.VIEWS * 124 + 4, -34)
	f.cycles = { catBtn, qualBtn, sortBtn }

	-- column heads and the list
	local function head(text, x, w, justify)
		local fs = font(body, "GameFontNormalSmall", justify)
		fs:SetPoint("TOPLEFT", body, "TOPLEFT", 10 + x, -64)
		fs:SetWidth(w)
		fs:SetText(text)
		return fs
	end
	head(T("Gegenstand", "Item"), 24, 200)
	head(T("Preis", "Price"), 278, 84, "RIGHT")
	head("Ø 14", 366, 84, "RIGHT")
	head("Trend", 452, 50, "RIGHT")
	f.extraHead = head(T("Händler", "Vendor"), 506, 120, "RIGHT")

	local list = newList(body, ROWS, ROW_H, makeRow, renderRow)
	list:SetPoint("TOPLEFT", body, "TOPLEFT", 10, -80)
	list:SetPoint("RIGHT", body, "RIGHT", -8, 0)
	list:SetHeight(ROWS * ROW_H)
	f.list = list
	f.empty = font(body, "GameFontDisable")
	f.empty:SetPoint("TOP", list, "TOP", 0, -40)
	f.count = font(body, "GameFontHighlightSmall")
	f.count:SetPoint("TOPLEFT", list, "BOTTOMLEFT", 4, -4)

	-- detail of the selected item
	local dt = CreateFrame("Frame", nil, body)
	dt:SetPoint("TOPLEFT", list, "BOTTOMLEFT", 0, -22)
	dt:SetPoint("BOTTOMRIGHT", body, "BOTTOMRIGHT", -8, 6)
	local dbg = dt:CreateTexture(nil, "BACKGROUND")
	dbg:SetAllPoints()
	if dbg.SetColorTexture then dbg:SetColorTexture(0, 0, 0, 0.3) end
	dt.title = font(dt, "GameFontNormal")
	dt.title:SetPoint("TOPLEFT", 8, -6)
	dt.title:SetWidth(440)
	dt.text = dt:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
	dt.text:SetPoint("TOPLEFT", dt.title, "BOTTOMLEFT", 0, -6)
	dt.text:SetWidth(440)
	dt.text:SetJustifyH("LEFT")
	dt.text:SetJustifyV("TOP")
	if dt.text.SetSpacing then dt.text:SetSpacing(2) end
	dt.bars = {}
	for i = 1, 14 do
		local bar = dt:CreateTexture(nil, "ARTWORK")
		bar:SetWidth(9)
		bar:SetPoint("BOTTOMLEFT", dt, "BOTTOMLEFT", 470 + (i - 1) * 11, 34)
		bar:Hide()
		dt.bars[i] = bar
	end
	dt.range = font(dt)
	dt.range:SetPoint("BOTTOMLEFT", dt, "BOTTOMLEFT", 470, 20)
	dt.search = Skin.Button(dt, T("Im AH suchen", "Search the AH"), 120, function()
		local m = selected and AH:Meta(selected)
		if m then AH:SearchInAH(m.name) end
	end)
	dt.search:SetPoint("BOTTOMRIGHT", dt, "BOTTOMRIGHT", -130, 4)
	dt.chat = Skin.Button(dt, T("Link in den Chat", "Link into chat"), 120, function()
		if selected and _G.ChatEdit_InsertLink then pcall(_G.ChatEdit_InsertLink, itemLink(selected)) end
	end)
	dt.chat:SetPoint("BOTTOMRIGHT", dt, "BOTTOMRIGHT", -6, 4)
	f.detail = dt

	f:HookScript("OnShow", function()
		f.loadClasses()
		mod:RefreshWindow(true)
	end)
	return f
end

function mod:OpenWindow(view, text)
	self:BuildWindow()
	if view then filter.view, filter.sort = view, "auto" end
	if text then
		filter.text = text
		win.search:SetText(text)
	end
	win:Show()
	win.loadClasses()
	self:RefreshWindow()
	LZ.Check("ah", "window")
end

function mod:ToggleWindow()
	if win and win:IsShown() then win:Hide() else self:OpenWindow() end
end

----------------------------------------------------------------------
-- At the auction house: bargains of the current search, price suggestion when selling
----------------------------------------------------------------------
local panel
local deals, dealAt = {}, {}
local sellItem   -- { id, count, name, kind = "legacy" | frame }

-- an offer of the current search, compared with the Ø of 14 days and the vendor price
local function judge(id, unit)
	local info = AH:Info(id)
	if not (info and unit and unit > 0) then return nil end
	local avg = info.avg
	local pct = avg and math.floor((unit / avg - 1) * 100 + 0.5) or nil
	local vendor = info.vendor and unit < info.vendor
	if vendor or (pct and pct <= AH.BARGAIN) then
		return { id = id, unit = unit, avg = avg, pct = pct, vendor = vendor and info.vendor or nil }
	end
end

function mod:SetDeals(list)
	table.sort(list, function(a, b)
		if (a.vendor ~= nil) ~= (b.vendor ~= nil) then return a.vendor ~= nil end
		return (a.pct or 0) < (b.pct or 0)
	end)
	deals = list
	self.deals = list
	LZ.Check("ah", "searches", 1, { deals = #list })
	self:UpdatePanel()
end

-- classic list API: every offer on the shown page
function mod:ScanLegacyList()
	if not (_G.GetNumAuctionItems and GetAuctionItemInfo) then return end
	local found = {}
	dealAt = {}
	local n = GetNumAuctionItems("list") or 0
	for i = 1, n do
		local ok, _, _, count, _, _, _, _, _, _, buyout, _, _, _, _, _, _, id = pcall(GetAuctionItemInfo, "list", i)
		if ok and id and buyout and buyout > 0 and count and count > 0 then
			local deal = judge(id, buyout / count)
			if deal then
				deal.index, deal.count = i, count
				dealAt[i] = deal
				found[#found + 1] = deal
			end
		end
	end
	self:SetDeals(found)
	self:MarkBrowseList()
end

-- modern browse results: the cheapest offer per item
function mod:ScanBrowseResults()
	local A = _G.C_AuctionHouse
	if not (A and A.GetBrowseResults) then return end
	local ok, results = pcall(A.GetBrowseResults)
	if not ok or type(results) ~= "table" then return end
	local found = {}
	for i = 1, math.min(#results, 500) do
		local r = results[i]
		local id = r and r.itemKey and r.itemKey.itemID
		local deal = id and judge(id, r.minPrice)
		if deal then found[#found + 1] = deal end
	end
	dealAt = {}
	self:SetDeals(found)
end

-- mark bargains in the classic browse list (BrowseButton1..n)
function mod:MarkBrowseList()
	local n = _G.NUM_BROWSE_TO_DISPLAY or 8
	local offset = 0
	if _G.FauxScrollFrame_GetOffset and _G.BrowseScrollFrame then
		local ok, o = pcall(_G.FauxScrollFrame_GetOffset, _G.BrowseScrollFrame)
		if ok and o then offset = o end
	end
	for i = 1, n do
		local b = _G["BrowseButton" .. i]
		if b then
			local deal = self.enabled and self.opt.highlight and dealAt[offset + i]
			local mark, label = rawget(b, "lzMark"), rawget(b, "lzText")
			if deal and not mark then
				mark = b:CreateTexture(nil, "BACKGROUND")
				mark:SetAllPoints()
				if mark.SetColorTexture then mark:SetColorTexture(0.1, 0.9, 0.2, 0.18) end
				label = b:CreateFontString(nil, "OVERLAY", "GameFontGreenSmall")
				label:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", -6, 2)
				b.lzMark, b.lzText = mark, label
			end
			if mark then
				if deal then
					mark:Show()
					label:SetText(deal.vendor and T("unter Händlerpreis", "below vendor") or string.format("%d %%", deal.pct or 0))
					label:Show()
				else
					mark:Hide()
					label:Hide()
				end
			end
		end
	end
end

-- what is in the sell slot (classic: _G.GetAuctionSellItemInfo; modern: the sell frames)
function mod:UpdateSellItem()
	if _G.GetAuctionSellItemInfo then
		local ok, name, _, count, _, _, _, _, _, _, id = pcall(_G.GetAuctionSellItemInfo)
		if ok and name then
			id = tonumber(id) or AH:FindByName(name)
			sellItem = { id = id, count = count or 1, name = name, kind = "legacy" }
		else
			sellItem = nil
		end
	end
	self:UpdatePanel()
end

-- Enter the suggested price. Classic: start and buyout (per unit or per stack, as the window shows it).
function mod:ApplySuggestion()
	if not (sellItem and sellItem.id) then return false end
	local sug = AH:Suggest(sellItem.id)
	if not sug then return false end
	if sellItem.kind == "legacy" then
		if not (_G.MoneyInputFrame_SetCopper and _G.BuyoutPrice and _G.StartPrice) then return false end
		local perUnit = _G.AuctionFrameAuctions and _G.AuctionFrameAuctions.priceType == 1
		local mult = perUnit and 1 or (sellItem.count or 1)
		local buyout = sug.price * mult
		pcall(_G.MoneyInputFrame_SetCopper, _G.StartPrice, math.max(1, math.floor(buyout * 0.95)))
		pcall(_G.MoneyInputFrame_SetCopper, _G.BuyoutPrice, buyout)
		LZ.Check("ah", "applied")
		return true
	end
	local frame = sellItem.kind
	local input = type(frame) == "table" and frame.PriceInput
	if input and input.SetAmount then
		pcall(input.SetAmount, input, sug.price)
		LZ.Check("ah", "applied")
		return true
	end
	return false
end

local function hookModernSell()
	local f = _G.AuctionHouseFrame
	if not (f and hooksecurefunc) or f.lzHooked then return end
	f.lzHooked = true
	for _, key in ipairs({ "ItemSellFrame", "CommoditiesSellFrame" }) do
		local sf = f[key]
		if type(sf) == "table" and sf.SetItem then
			hooksecurefunc(sf, "SetItem", function(self, loc)
				local id
				if loc and _G.C_Item and C_Item.GetItemID then
					local ok, x = pcall(C_Item.GetItemID, loc)
					if ok then id = x end
				end
				sellItem = id and { id = id, count = 1, name = C.GetItemName(id), kind = self } or nil
				mod:UpdatePanel()
			end)
		end
	end
end

local function renderDeal(r, deal)
	r.id = deal.id
	r.deal = deal
	local m = AH:Meta(deal.id)
	r.icon:SetTexture(icon(deal.id))
	r.name:SetText(m and LZ.Color(AH.QualityHex(m.q), m.name) or ("#" .. deal.id))
	if deal.vendor then
		r.sub:SetText(string.format(T("%s – Händler zahlt %s", "%s – vendor pays %s"), AH.Money(deal.unit), AH.Money(deal.vendor)))
	else
		r.sub:SetText(string.format(T("%s – %s unter Ø14 (%s)", "%s – %s under Ø14 (%s)"), AH.Money(deal.unit),
			LZ.Color("40d040", string.format("%d %%", -(deal.pct or 0))), AH.Money(deal.avg)))
	end
end

local function makeDealRow(list)
	local r = CreateFrame("Button", nil, list)
	local hl = r:CreateTexture(nil, "HIGHLIGHT")
	hl:SetAllPoints()
	if hl.SetColorTexture then hl:SetColorTexture(1, 1, 1, 0.08) end
	r.icon = r:CreateTexture(nil, "ARTWORK")
	r.icon:SetSize(22, 22)
	r.icon:SetPoint("LEFT", 2, 0)
	r.name = font(r)
	r.name:SetPoint("TOPLEFT", 28, -2)
	r.name:SetPoint("RIGHT", -2, 0)
	r.sub = font(r, "GameFontDisableSmall")
	r.sub:SetPoint("TOPLEFT", r.name, "BOTTOMLEFT", 0, -2)
	r.sub:SetPoint("RIGHT", -2, 0)
	r:SetScript("OnEnter", function(self) showItemTip(self, self.id) end)
	r:SetScript("OnLeave", hideTip)
	r:SetScript("OnClick", function(self)               -- select the offer in the classic list
		local deal = self.deal
		if deal and deal.index and _G.SetSelectedAuctionItem then
			pcall(_G.SetSelectedAuctionItem, "list", deal.index)
			if _G.AuctionFrameBrowse_Update then pcall(_G.AuctionFrameBrowse_Update) end
		end
	end)
	return r
end

function mod:BuildPanel()
	if panel then return panel end
	local f = Skin.Window("LeeroylinkAuctionHelp", "Leeroylink", 270, 430, { buttonBar = false, sounds = false, strata = "HIGH" })
	panel = f
	local body = f.body
	local h1 = font(body, "GameFontNormal")
	h1:SetPoint("TOPLEFT", 8, -8)
	h1:SetText(T("Schnäppchen in dieser Suche", "Bargains in this search"))
	f.dealList = newList(body, 6, 30, makeDealRow, renderDeal)
	f.dealList:SetPoint("TOPLEFT", body, "TOPLEFT", 6, -26)
	f.dealList:SetPoint("RIGHT", body, "RIGHT", -4, 0)
	f.dealList:SetHeight(6 * 30)
	f.noDeals = body:CreateFontString(nil, "ARTWORK", "GameFontDisableSmall")
	f.noDeals:SetPoint("TOPLEFT", f.dealList, "TOPLEFT", 4, -4)
	f.noDeals:SetPoint("RIGHT", body, "RIGHT", -8, 0)
	f.noDeals:SetJustifyH("LEFT")

	local h2 = font(body, "GameFontNormal")
	h2:SetPoint("TOPLEFT", f.dealList, "BOTTOMLEFT", 2, -10)
	h2:SetText(T("Verkaufen", "Selling"))
	f.sell = body:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
	f.sell:SetPoint("TOPLEFT", h2, "BOTTOMLEFT", 0, -6)
	f.sell:SetPoint("RIGHT", body, "RIGHT", -8, 0)
	f.sell:SetJustifyH("LEFT")
	f.sell:SetJustifyV("TOP")
	if f.sell.SetSpacing then f.sell:SetSpacing(2) end
	f.apply = Skin.Button(body, T("Preis eintragen", "Enter price"), 120, function()
		if mod:ApplySuggestion() then Skin.Sound("U_CHAT_SCROLL_BUTTON") end
	end)
	f.apply:SetPoint("BOTTOMLEFT", body, "BOTTOMLEFT", 6, 6)
	f.list = Skin.Button(body, T("Preisliste", "Price list"), 120, function() mod:OpenWindow() end)
	f.list:SetPoint("BOTTOMRIGHT", body, "BOTTOMRIGHT", -6, 6)
	return f
end

function mod:UpdatePanel()
	if not panel then return end
	panel.dealList:SetData(deals)
	panel.noDeals:SetText(#deals == 0 and T("Keine – suche etwas: Leeroylink vergleicht jedes Angebot mit dem Ø der letzten 14 Tage und dem Händlerpreis.",
		"None – search for something: Leeroylink compares every offer with the Ø of the last 14 days and the vendor price.") or "")
	local text, can = T("Lege einen Gegenstand in das Verkaufsfeld – Leeroylink schlägt einen Preis vor.",
		"Put an item into the sell slot – Leeroylink suggests a price."), false
	if sellItem then
		local sug, info = nil, nil
		if sellItem.id then sug, info = AH:Suggest(sellItem.id) end
		local lines = { LZ.Color("ffd100", sellItem.name or ("#" .. tostring(sellItem.id))) .. ((sellItem.count or 1) > 1 and (" ×" .. sellItem.count) or "") }
		if sug then
			lines[#lines + 1] = string.format(T("Vorschlag: %s pro Stück (%s)", "Suggestion: %s each (%s)"), LZ.Color("ffffff", LZ.FormatMoney(sug.price)), sug.why)
			if (sellItem.count or 1) > 1 then
				lines[#lines + 1] = string.format(T("Ganzer Stapel: %s", "Whole stack: %s"), LZ.FormatMoney(sug.price * sellItem.count))
			end
			lines[#lines + 1] = string.format(T("Zuletzt: %s (%s)", "Last: %s (%s)"), LZ.FormatMoney(info.price), where(info))
			if info.avg then lines[#lines + 1] = string.format(T("Ø 14 Tage: %s  %s", "Ø 14 days: %s  %s"), LZ.FormatMoney(info.avg), AH.Trend(info.trend)) end
			if sug.vendorBetter then
				lines[#lines + 1] = LZ.Color("ff8060", string.format(T("Der Händler zahlt %s – nach 5 %% Gebühr bringt das AH weniger.",
					"The vendor pays %s – after the 5 %% cut the AH brings less."), LZ.FormatMoney(info.vendor)))
			end
			can = true
		else
			lines[#lines + 1] = T("Kein Preis bekannt – erst einmal danach suchen.", "No price known – search for it first.")
			if info and info.vendor then lines[#lines + 1] = string.format(T("Händler: %s", "Vendor: %s"), LZ.FormatMoney(info.vendor)) end
		end
		text = table.concat(lines, "\n")
	end
	panel.sell:SetText(text)
	if can then panel.apply:Enable() else panel.apply:Disable() end
end

local browseHooked = false
function mod:OnAuctionShow(retry)
	if not (_G.AuctionFrame or _G.AuctionHouseFrame) and not retry then    -- the game may load its AH window after us
		LZ.After(0.2, function() mod:OnAuctionShow(true) end)
		return
	end
	LZ.Check("ah", (_G.AuctionFrame and "legacy") or (_G.AuctionHouseFrame and "modern") or "unknownFrame")
	data()
	if not browseHooked and _G.AuctionFrameBrowse_Update and hooksecurefunc then
		browseHooked = true
		hooksecurefunc("AuctionFrameBrowse_Update", function() mod:MarkBrowseList() end)
	end
	hookModernSell()
	if not self.opt.ahPanel then return end
	local host = _G.AuctionFrame or _G.AuctionHouseFrame
	local f = self:BuildPanel()
	f:ClearAllPoints()
	if host then f:SetPoint("TOPLEFT", host, "TOPRIGHT", 4, -12) else f:SetPoint("CENTER", UIParent, "CENTER", 300, 0) end
	deals, dealAt, sellItem = {}, {}, nil
	self:UpdateSellItem()
	f:Show()
end

function mod:OnAuctionClosed()
	if panel then panel:Hide() end
	deals, dealAt, sellItem = {}, {}, nil
end

mod:Event("AUCTION_HOUSE_SHOW", function(self) self:OnAuctionShow() end)
mod:Event("AUCTION_HOUSE_CLOSED", function(self) self:OnAuctionClosed() end)
mod:Event("AUCTION_ITEM_LIST_UPDATE", function(self) self:ScanLegacyList() end)
mod:Event("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED", function(self) self:ScanBrowseResults() end)
mod:Event("NEW_AUCTION_UPDATE", function(self) self:UpdateSellItem() end)

----------------------------------------------------------------------
-- At vendors: what to sell where
----------------------------------------------------------------------
local merchant

-- Your bags, sorted: { ah = stacks that bring clearly more at the AH, vendor = stacks the vendor pays as much
-- or more for (and gray junk), none = how many have no AH price }. A stack: { id, n, q, slots = {{bag, slot}}, ah, vendor, gain }
function AH:BagAdvice()
	local stacks, order = {}, {}
	for _, bag in ipairs(C.BagIDs()) do
		for slot = 1, C.NumSlots(bag) do
			local id, n, q, _, noValue = C.ItemAt(bag, slot)
			if id and not noValue then
				local s = stacks[id]
				if not s then
					s = { id = id, n = 0, q = q, slots = {} }
					stacks[id] = s
					order[#order + 1] = id
				end
				s.n = s.n + (n or 1)
				s.slots[#s.slots + 1] = { bag, slot }
			end
		end
	end
	local ahList, vendorList, none = {}, {}, 0
	for _, id in ipairs(order) do
		local s = stacks[id]
		local info = AH:Info(id)
		local v = info and info.vendor or 0
		local price = info and info.price
		s.vendor, s.ah = v, price
		if price and price > 0 then
			local net = price * (1 - AH.CUT)
			if net >= v * 1.2 and (net - v) * s.n >= 100 then
				s.gain = (net - v) * s.n
				ahList[#ahList + 1] = s
			elseif v > 0 and v >= net then
				s.gain = (v - net) * s.n
				vendorList[#vendorList + 1] = s
			end
		elseif v > 0 and s.q == 0 then
			s.gain = v * s.n
			vendorList[#vendorList + 1] = s
		elseif v > 0 then
			none = none + 1
		end
	end
	local byGain = function(a, b) if a.gain ~= b.gain then return a.gain > b.gain end return a.id < b.id end
	table.sort(ahList, byGain)
	table.sort(vendorList, byGain)
	return ahList, vendorList, none
end

-- sell one stack (or with all = true every stack of it) – only while a vendor window is open
function mod:SellStack(s, all)
	if not (s and merchantOpen()) then return 0 end
	local n = 0
	for i, pos in ipairs(s.slots) do
		if i > 1 and not all then break end
		local id = C.ItemAt(pos[1], pos[2])
		if id == s.id then
			C.UseItem(pos[1], pos[2])
			n = n + 1
		end
	end
	if n > 0 then LZ.Check("ah", "sold", n) end
	return n
end

local function renderAdvice(r, e)
	r.entry = e
	if e.head then
		r.icon:Hide()
		r.name:SetText(LZ.Color("ffd100", e.head))
		r.sub:SetText(e.sub or "")
		return
	end
	r.icon:Show()
	r.icon:SetTexture(icon(e.id))
	local m = AH:Meta(e.id)
	r.name:SetText((m and LZ.Color(AH.QualityHex(m.q), m.name) or ("#" .. e.id)) .. (e.n > 1 and (" ×" .. e.n) or ""))
	if e.group == "ah" then
		r.sub:SetText(string.format(T("AH %s · Händler %s · +%s", "AH %s · vendor %s · +%s"), AH.Money(e.ah * e.n), AH.Money(e.vendor * e.n), AH.Money(e.gain)))
	else
		r.sub:SetText(string.format(T("Händler %s · AH %s", "vendor %s · AH %s"), AH.Money(e.vendor * e.n), e.ah and AH.Money(e.ah * e.n) or "–"))
	end
end

local function makeAdviceRow(list)
	local r = CreateFrame("Button", nil, list)
	local hl = r:CreateTexture(nil, "HIGHLIGHT")
	hl:SetAllPoints()
	if hl.SetColorTexture then hl:SetColorTexture(1, 1, 1, 0.08) end
	r.icon = r:CreateTexture(nil, "ARTWORK")
	r.icon:SetSize(20, 20)
	r.icon:SetPoint("LEFT", 2, 0)
	r.name = font(r)
	r.name:SetPoint("TOPLEFT", 26, -1)
	r.name:SetPoint("RIGHT", -2, 0)
	r.sub = font(r, "GameFontDisableSmall")
	r.sub:SetPoint("TOPLEFT", r.name, "BOTTOMLEFT", 0, -2)
	r.sub:SetPoint("RIGHT", -2, 0)
	r:SetScript("OnEnter", function(self)
		local e = self.entry
		if e and e.slots and GameTooltip and GameTooltip.SetBagItem then
			GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
			GameTooltip:SetBagItem(e.slots[1][1], e.slots[1][2])
			GameTooltip:Show()
		elseif e and e.id then
			showItemTip(self, e.id)
		end
	end)
	r:SetScript("OnLeave", hideTip)
	r:SetScript("OnClick", function(self)
		local e = self.entry
		if e and e.group == "vendor" then mod:SellStack(e, IsShiftKeyDown()) end
	end)
	return r
end

function mod:BuildMerchant()
	if merchant then return merchant end
	local f = Skin.Window("LeeroylinkMerchantHelp", T("Leeroylink – Verkaufen", "Leeroylink – Selling"), 270, 440,
		{ buttonBar = false, sounds = false, strata = "HIGH" })
	merchant = f
	local body = f.body
	f.summary = body:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
	f.summary:SetPoint("TOPLEFT", 8, -8)
	f.summary:SetPoint("RIGHT", body, "RIGHT", -8, 0)
	f.summary:SetJustifyH("LEFT")
	f.list = newList(body, 9, 30, makeAdviceRow, renderAdvice)
	f.list:SetPoint("TOPLEFT", body, "TOPLEFT", 6, -40)
	f.list:SetPoint("RIGHT", body, "RIGHT", -4, 0)
	f.list:SetHeight(9 * 30)
	f.note = body:CreateFontString(nil, "ARTWORK", "GameFontDisableSmall")
	f.note:SetPoint("BOTTOMLEFT", 8, 6)
	f.note:SetPoint("RIGHT", body, "RIGHT", -8, 0)
	f.note:SetJustifyH("LEFT")
	f.note:SetText(T("Klick auf „Beim Händler“: Stapel verkaufen, Umschalt+Klick: alle davon. AH-Werte nach 5 % Gebühr verglichen.",
		"Click under \"At the vendor\": sell the stack, Shift+click: all of them. AH values compared after the 5 % cut."))
	return f
end

function mod:UpdateMerchant()
	if not (merchant and merchant:IsShown()) then return end
	local ahList, vendorList, none = AH:BagAdvice()
	local rows, ahSum, vSum = {}, 0, 0
	rows[#rows + 1] = { head = T("Lieber im Auktionshaus verkaufen", "Better sold at the auction house"),
		sub = #ahList == 0 and T("nichts in den Taschen", "nothing in your bags") or nil }
	for _, s in ipairs(ahList) do s.group = "ah"; rows[#rows + 1] = s; ahSum = ahSum + s.gain end
	rows[#rows + 1] = { head = T("Beim Händler verkaufen", "Sell at the vendor"),
		sub = #vendorList == 0 and T("nichts in den Taschen", "nothing in your bags") or nil }
	for _, s in ipairs(vendorList) do s.group = "vendor"; rows[#rows + 1] = s; vSum = vSum + (s.vendor or 0) * s.n end
	merchant.list:SetData(rows, true)
	local d = data()
	merchant.summary:SetText(string.format(T("Im AH %s mehr, beim Händler %s.%s", "%s more at the AH, %s at the vendor.%s"),
		AH.Money(ahSum), AH.Money(vSum),
		(none > 0 and string.format(T(" %d ohne AH-Preis.", " %d without an AH price."), none) or "")
		.. (d and "" or (" " .. T("(Noch keine Preise von Leeroyzan.)", "(No prices from Leeroyzan yet.)")))))
	mod.merchantRows = rows
end

local bagPending = false
mod:Event("MERCHANT_SHOW", function(self)
	if not self.opt.merchantPanel then return end
	local f = self:BuildMerchant()
	f:ClearAllPoints()
	local host = _G.MerchantFrame
	if host then f:SetPoint("TOPLEFT", host, "TOPRIGHT", 4, -12) else f:SetPoint("CENTER", UIParent, "CENTER", 300, 0) end
	f:Show()
	LZ.Check("ah", "merchant")
	self:UpdateMerchant()
end)
mod:Event("MERCHANT_CLOSED", function() if merchant then merchant:Hide() end end)
mod:Event("BAG_UPDATE", function(self)
	if not (merchant and merchant:IsShown()) or bagPending then return end
	bagPending = true
	LZ.After(0.3, function() bagPending = false; mod:UpdateMerchant() end)
end)

----------------------------------------------------------------------
-- Module
----------------------------------------------------------------------
function mod:OnEnable()
	hookStackTooltips()
	-- load the prices in a quiet moment after login, so the first tooltip does not wait for them
	LZ.After(6, function()
		if mod.enabled and not (InCombatLockdown and InCombatLockdown()) then
			local d = data()
			if d then
				local n = 0
				local key, rows = AH:Realm()
				for _ in pairs(rows or {}) do n = n + 1 end
				LZ.Check("ah", nil, nil, { items = n, realm = key and tostring(key) or "", at = d.at or 0 })
			end
		end
	end)
end

function mod:OnDisable()
	if panel then panel:Hide() end
	if merchant then merchant:Hide() end
	if win then win:Hide() end
end

function mod:Summary()
	local d = data()
	if not d then return T("keine Preise von Leeroyzan", "no prices from Leeroyzan") end
	local n = 0
	local _, rows = AH:Realm()
	for _ in pairs(rows or {}) do n = n + 1 end
	return string.format(T("%d Preise, Stand %s", "%d prices, as of %s"), n, LZ.Ago(d.at or 0))
end

function mod:Report()
	local d = data()
	local lines = {}
	if d then
		local n = 0
		local key, rows = AH:Realm()
		for _ in pairs(rows or {}) do n = n + 1 end
		lines[#lines + 1] = string.format(T("Preise von Leeroyzan: %s, Stand %s", "Prices from Leeroyzan: %s, as of %s"), tostring(d.src or "Auctionator"), LZ.Ago(d.at or 0))
		lines[#lines + 1] = string.format(T("Realm: %s  ·  %d Gegenstände", "Realm: %s  ·  %d items"), tostring(key or "?"), n)
	else
		lines[#lines + 1] = LZ.Color("a02020", T("Noch keine Preise von Leeroyzan.", "No prices from Leeroyzan yet."))
		lines[#lines + 1] = T("Leeroyzan schreibt sie aus Auctionator (dessen gespeicherte Preise, das Addon muss im Spiel nicht laufen) und aus Preisen, die Freunde geteilt haben – danach /reload. Bis dahin zählen nur deine eigenen Scans.",
			"Leeroyzan writes them from Auctionator (its saved prices – the addon does not have to run in the game) and from prices friends shared – then /reload. Until then only your own scans count.")
	end
	local function top(view, title, max)
		local rows = AH:Query({ view = view })
		lines[#lines + 1] = ""
		lines[#lines + 1] = LZ.Color("ffd100", title)
		if #rows == 0 then lines[#lines + 1] = LZ.Color("808080", T("keine", "none")) end
		for i = 1, math.min(#rows, max) do
			local e = rows[i]
			local info = e.info or {}
			local extra
			if view == "vendor" then extra = string.format(T("Händler %s", "vendor %s"), AH.Money(info.vendor))
			elseif view == "owned" then extra = string.format("×%d = %s", e.own, AH.Money(e.value))
			else extra = string.format("Ø14 %s  %s", AH.Money(info.avg), AH.Trend(info.trend)) end
			lines[#lines + 1] = string.format("%s: %s  (%s)", LZ.Color(AH.QualityHex(e.q), e.name), AH.Money(info.price or info.vendor), extra)
		end
		return rows
	end
	top("bargain", string.format(T("Schnäppchen (mind. %d %% unter Ø14)", "Bargains (at least %d %% under Ø14)"), -AH.BARGAIN), 8)
	top("vendor", T("Billiger als beim Händler", "Cheaper than the vendor pays"), 5)
	local _, sum = AH:Query({ view = "owned" })
	top("owned", string.format(T("Dein Besitz: Wert im AH %s, beim Händler %s", "What you own: worth %s at the AH, %s at vendors"),
		AH.Money(sum.ahValue), AH.Money(sum.vendorValue)), 6)
	lines[#lines + 1] = ""
	lines[#lines + 1] = T("Preisliste: /lz ah [Suche]  ·  /lz ah schnäppchen  ·  /lz ah besitz", "Price list: /lz ah [search]  ·  /lz ah bargains  ·  /lz ah owned")
	return table.concat(lines, "\n")
end

mod.actions = {
	{ label = { "Preisliste öffnen", "Open price list" }, fn = function(self) self:OpenWindow("all") end },
	{ label = { "Schnäppchen", "Bargains" }, fn = function(self) self:OpenWindow("bargain") end },
	{ label = { "Mein Besitz", "My items" }, fn = function(self) self:OpenWindow("owned") end },
}

local VIEW_WORDS = { ["schnäppchen"] = "bargain", schnaeppchen = "bargain", bargains = "bargain", bargain = "bargain",
	["händler"] = "vendor", haendler = "vendor", vendor = "vendor", besitz = "owned", owned = "owned", mine = "owned" }

mod:Command({ "ah", "auktion", "auction" }, function(self, rest)
	rest = LZ.Trim(rest)
	local view = VIEW_WORDS[rest] or VIEW_WORDS[lower(rest)]     -- as typed first: lower() may change umlauts
	if view then self:OpenWindow(view, "")
	elseif rest ~= "" then self:OpenWindow("all", (rest:gsub("|c%x+|Hitem:%d+[^|]*|h%[(.-)%]|h|r", "%1")))
	else self:ToggleWindow() end
end, { "ah [Suche|schnäppchen|besitz]", "Preisliste mit Preisen aus Leeroyzan", "price list with prices from Leeroyzan" })
