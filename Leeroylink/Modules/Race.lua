-- Race: level races with friends and the guild. Name a race, pick a target level and maybe a
-- deadline; a code brings friends in, guild mates find it by themselves. Everyone counts from the
-- moment they joined (experience gained since then); the place goes by level reached, then by
-- progress in that level. No website: the clients tell each other through hidden addon messages
-- (guild channel, and whispers to members who are online), and pass on what they know of the others.
--
-- Messages (prefix "Leeroylink", fields separated by ";"):
--   RC1;ST;<id>;<target>;<deadline>;<created>;<creator>;<member>;<class>;<lvl>;<pct>;<gained>;<played>;<joined>;<done>;<seen>;<name>
--   RC1;LIST                          which races do you run? -> ST of each
--   RC1;LEFT;<id>;<member>
local ADDON, LZ = ...
local T, P = LZ.T, LZ.P
local Skin = LZ.Skin

local PREFIX, VER, SEP = "Leeroylink", "RC1", ";"
local SEND_GAP, ONLINE = 30, 15 * 60

local mod = LZ:NewModule("Race", {
	title = { "Levelrennen", "Level races" },
	desc = {
		"Wer ist zuerst auf Stufe 40? Rennen anlegen (Name, Ziel-Stufe, Frist), Code an Freunde schicken oder in der Gilde finden lassen; Rangliste mit EP seit dem Beitritt, EP pro Stunde und wer gerade spielt. Läuft über unsichtbare Addon-Nachrichten, ohne Webseite. /lz rennen",
		"Who reaches level 40 first? Create a race (name, target level, deadline), send the code to friends or let the guild find it; leaderboard with XP since joining, XP per hour and who is playing. Runs over hidden addon messages, no website. /lz race",
	},
	defaults = { guild = true, news = true },
	options = {
		{ key = "guild", label = { "Rennen in der Gilde teilen und finden", "Share and find races in the guild" } },
		{ key = "news", label = { "Überholen und Zieleinläufe melden (Maskottchen/Chat)", "Report overtakes and finishes (mascot/chat)" } },
	},
})

----------------------------------------------------------------------
-- Helpers
----------------------------------------------------------------------
local function pass(ok, ...) if ok then return ... end end
local function call(f, ...) if type(f) == "function" then return pass(pcall(f, ...)) end end
local function try(f, ...) if type(f) ~= "function" then return false end return (pcall(f, ...)) end
local function G(name) return _G[name] end
local function num(v) return tonumber(v) or 0 end

local function base(name)
	if type(name) ~= "string" or name == "" then return nil end
	return name:match("^([^%-]+)") or name
end
local function lkey(name) local b = base(name); return b and b:lower() end
local function myName() return (call(G("UnitName"), "player")) end
local function myKey() return lkey(myName()) end

local function clean(s, max)
	s = tostring(s or ""):gsub("[;|:\r\n]", " "):gsub("%s+", " ")
	s = LZ.Trim(s)
	if #s > (max or 40) then s = s:sub(1, max or 40) end
	return s
end

local function maxLevel()
	local m = call(G("GetMaxPlayerLevel"))
	if type(m) == "number" and m > 0 then return m end
	return num(G("MAX_PLAYER_LEVEL")) > 0 and G("MAX_PLAYER_LEVEL") or 60
end

local function races()
	LZ.gdb.races = LZ.gdb.races or {}
	return LZ.gdb.races
end

local ID_CHARS = "0123456789abcdefghijklmnopqrstuvwxyz"
local function newID()
	local v, out = time() * 1000 + math.random(0, 999), ""
	while v > 0 do
		local d = v % 36
		out = ID_CHARS:sub(d + 1, d + 1) .. out
		v = math.floor(v / 36)
	end
	return out
end

function mod:IsMember(r, key) return r and r.members and r.members[key or myKey()] ~= nil end
function mod:Mine(r) return self:IsMember(r) and r.chars and r.chars[LZ.charKey] end
function mod:Ended(r) return r and num(r.deadline) > 0 and time() > num(r.deadline) end

-- my races with this character
function mod:MyRaces()
	local out = {}
	for _, r in pairs(races()) do if self:Mine(r) then out[#out + 1] = r end end
	table.sort(out, function(a, b) return num(a.created) > num(b.created) end)
	return out
end

----------------------------------------------------------------------
-- Standings
----------------------------------------------------------------------
function mod:Standings(r)
	local list = {}
	for key, m in pairs(r.members or {}) do list[#list + 1] = { key = key, m = m } end
	table.sort(list, function(a, b)
		local x, y = a.m, b.m
		local dx, dy = num(x.done), num(y.done)
		if (dx > 0) ~= (dy > 0) then return dx > 0 end
		if dx > 0 and dx ~= dy then return dx < dy end
		if num(x.lvl) ~= num(y.lvl) then return num(x.lvl) > num(y.lvl) end
		if num(x.pct) ~= num(y.pct) then return num(x.pct) > num(y.pct) end
		if num(x.gained) ~= num(y.gained) then return num(x.gained) > num(y.gained) end
		return a.key < b.key
	end)
	for i, e in ipairs(list) do e.place = i end
	return list
end

function mod:PlaceOf(r, key)
	key = key or myKey()
	for _, e in ipairs(self:Standings(r)) do if e.key == key then return e.place, #self:Standings(r) end end
end

-- the race shown by the mascot: the newest that still runs
function mod:MyStanding()
	for _, r in ipairs(self:MyRaces()) do
		if not self:Ended(r) then
			local place, of = self:PlaceOf(r)
			if place then return { name = r.name, place = place, of = of, race = r } end
		end
	end
end

----------------------------------------------------------------------
-- Messages
----------------------------------------------------------------------
local lastSend, whispered = {}, {}

local function sendRaw(chatType, target, msg)
	local CI = _G.C_ChatInfo
	local f = (type(CI) == "table" and CI.SendAddonMessage) or G("SendAddonMessage")
	if type(f) ~= "function" then return false end
	local ok, res = pcall(f, PREFIX, msg, chatType, target)
	if not ok then return false end
	if type(res) == "number" then return res == 0 end
	return res ~= false
end

local function inInstance()
	local inside, kind = call(G("IsInInstance"))
	return (inside and kind ~= "none") and true or false
end

local function inGuild() return call(G("IsInGuild")) and true or false end

-- names of guild mates (lower case), to know who already hears the guild channel
local function guildMates()
	local out = {}
	if not inGuild() then return out end
	for i = 1, num((call(G("GetNumGuildMembers")))) do
		local name = call(G("GetGuildRosterInfo"), i)
		local k = lkey(name)
		if k then out[k] = true end
	end
	return out
end

local function onlineFriends()
	local out, FL = {}, _G.C_FriendList
	if type(FL) ~= "table" then return out end
	for i = 1, num((call(FL.GetNumFriends))) do
		local f = call(FL.GetFriendInfoByIndex, i)
		if type(f) == "table" and f.connected and f.name then out[lkey(f.name)] = f.name end
	end
	return out
end

local function encodeStatus(r, key)
	local m = r.members[key]
	return table.concat({ VER, "ST", r.id, r.target, num(r.deadline), num(r.created), r.creator or "", m.name or key,
		m.class or "", num(m.lvl), string.format("%.1f", num(m.pct)), math.floor(num(m.gained)), math.floor(num(m.played)),
		num(m.joined), num(m.done), num(m.seen), r.name }, SEP)
end

-- to the guild and to members outside of it who are online (friends, or heard from lately)
function mod:Targets(r, except)
	local out, mates, friends = {}, guildMates(), onlineFriends()
	for key, m in pairs(r.members or {}) do
		if key ~= myKey() and key ~= except and not mates[key] then
			if friends[key] then out[#out + 1] = friends[key]
			elseif m.got and time() - m.got < ONLINE and m.from then out[#out + 1] = m.from end
		end
	end
	return out
end

function mod:Send(r, keys, to)
	if inInstance() then return false end
	local msgs = {}
	for _, k in ipairs(keys) do if r.members[k] then msgs[#msgs + 1] = encodeStatus(r, k) end end
	local sent = false
	for _, msg in ipairs(msgs) do
		if to then
			whispered[lkey(to)] = time()
			sent = sendRaw("WHISPER", to, msg) or sent
		else
			if self.opt.guild and inGuild() then sent = sendRaw("GUILD", nil, msg) or sent end
			for _, name in ipairs(self:Targets(r)) do
				whispered[lkey(name)] = time()
				sent = sendRaw("WHISPER", name, msg) or sent
			end
		end
	end
	return sent
end

-- my status of a race; force: right now, else at most every SEND_GAP seconds
function mod:Broadcast(r, force)
	if not self:IsMember(r) then return end
	local now = time()
	if not force and lastSend[r.id] and now - lastSend[r.id] < SEND_GAP then
		r.dirty = true
		return
	end
	lastSend[r.id], r.dirty = now, nil
	self:Send(r, { myKey() })
end

local function split(text)
	local parts = {}
	for p in (text .. SEP):gmatch("(.-)" .. SEP) do parts[#parts + 1] = p end
	return parts
end

local function news(text)
	if not mod.opt.news then return end
	local M = LZ.modules.Mascot
	if M and M.enabled and M.opt.window and M.opt.bubbles then LZ.Emit("RaceNews", text) else mod:Print(text) end
end

function mod:OnMessage(text, sender)
	if type(text) ~= "string" then return end
	local parts = split(text)
	if parts[1] ~= VER then return end
	local fromKey = lkey(sender)
	if not fromKey or fromKey == myKey() then return end
	local cmd = parts[2]
	if cmd == "LIST" then
		if not self.opt.guild then return end
		local mine = self:MyRaces()
		if #mine == 0 then return end
		LZ.After(1 + math.random() * 2, function()
			for _, r in ipairs(mine) do self:Send(r, { myKey() }, sender) end
		end)
	elseif cmd == "LEFT" then
		local r = races()[parts[3] or ""]
		local k = lkey(parts[4])
		if r and k and r.members and r.members[k] and k == fromKey then r.members[k] = nil; self:Changed(r) end
	elseif cmd == "ST" then
		self:OnStatus(parts, sender, fromKey)
	end
end

function mod:OnStatus(p, sender, fromKey)
	local id, target = p[3], tonumber(p[4])
	if type(id) ~= "string" or not id:match("^[%w]+$") or #id > 14 or not target then return end
	target = math.floor(target)
	if target < 2 or target > 100 then return end
	local name = clean(table.concat(p, SEP, 17))
	if name == "" then return end
	local memberName = clean(p[8], 24)
	local key = lkey(memberName)
	if not key or key == myKey() then
		-- someone tells me about my own status: nothing to learn, but they run the race
		key = nil
	end
	local all = races()
	local r = all[id]
	local isNew = not r
	if not r then
		r = { id = id, name = name, target = target, deadline = num(p[5]), created = num(p[6]), creator = clean(p[7], 24), members = {}, chars = {} }
		all[id] = r
	end
	r.heard = time()
	if not key then return end
	local m = r.members[key]
	local seen = num(p[16])
	if m and num(m.seen) > seen then return end   -- older news than what I have
	local first = not m
	local before = self:Mine(r) and self:PlaceOf(r)
	m = m or {}
	m.name, m.class = memberName, clean(p[9], 16)
	m.lvl, m.pct, m.gained, m.played = num(p[10]), num(p[11]), num(p[12]), num(p[13])
	m.joined, m.done, m.seen = num(p[14]), num(p[15]), seen
	if key == fromKey then m.got, m.from = time(), sender end
	r.members[key] = m
	if self:Mine(r) then
		if first then
			-- a new member: tell them about everyone I know
			LZ.After(0.5 + math.random(), function()
				local keys = {}
				for k in pairs(r.members) do if k ~= key then keys[#keys + 1] = k end end
				self:Send(r, keys, sender)
			end)
			news(string.format(T("%s läuft jetzt mit im Rennen „%s“.", "%s joined the race \"%s\"."), memberName, r.name))
		end
		if m.done > 0 and not m.doneNews then
			m.doneNews = true
			local place = self:PlaceOf(r, key)
			news(string.format(T("%s hat Stufe %d erreicht – Platz %d im Rennen „%s“!", "%s reached level %d – place %d in \"%s\"!"), memberName, r.target, place or 0, r.name))
		end
		local after = self:PlaceOf(r)
		if before and after and after > before then
			news(string.format(T("%s hat dich überholt! Du bist jetzt Platz %d.", "%s overtook you! You are now place %d."), memberName, after))
		end
	elseif isNew and self.opt.guild then
		self.found = self.found or {}
		self.found[id] = true
	end
	self:Changed(r)
end

----------------------------------------------------------------------
-- Creating, joining, leaving
----------------------------------------------------------------------
local function myClass() local _, c = call(G("UnitClass"), "player"); return c end
local function myLevel() return num(call(G("UnitLevel"), "player")) end
local function myPct()
	local cur, max = num(call(G("UnitXP"), "player")), num(call(G("UnitXPMax"), "player"))
	return max > 0 and math.floor(cur / max * 1000) / 10 or 0
end

function mod:MeIn(r)
	local now = time()
	local m = r.members[myKey()] or { joined = now, gained = 0, played = 0, done = 0 }
	m.name, m.class, m.lvl, m.pct, m.seen = myName(), myClass(), myLevel(), myPct(), now
	if num(m.done) == 0 and m.lvl >= r.target then m.done = now end
	r.members[myKey()] = m
	r.chars = r.chars or {}
	r.chars[LZ.charKey] = true
	return m
end

function mod:Create(name, target, days)
	name = clean(name)
	target = math.floor(num(target))
	days = num(days)
	if name == "" then return nil, T("Bitte einen Namen angeben.", "Please give a name.") end
	if target < 2 or target > maxLevel() then return nil, string.format(T("Ziel-Stufe zwischen 2 und %d.", "Target level between 2 and %d."), maxLevel()) end
	if target <= myLevel() then return nil, string.format(T("Du bist schon Stufe %d – das Ziel muss darüber liegen.", "You are level %d already – the target must be higher."), myLevel()) end
	local now = time()
	local r = { id = newID(), name = name, target = target, created = now, creator = myName(), members = {}, chars = {},
		deadline = days > 0 and (now + math.floor(days * 86400)) or 0 }
	races()[r.id] = r
	self:MeIn(r)
	self:Broadcast(r, true)
	self:Changed(r)
	return r
end

function mod:Code(r)
	return string.format("LZR:%s:%d:%d:%s:%s", r.id, r.target, num(r.deadline), r.creator or "", r.name)
end

function mod:ParseCode(code)
	code = LZ.Trim(code)
	local id, target, deadline, creator, name = code:match("LZR:([%w]+):(%d+):(%d+):([^:]*):(.+)$")
	if not id then return nil end
	return { id = id, target = tonumber(target), deadline = tonumber(deadline), creator = clean(creator, 24), name = clean(name) }
end

-- a code, a race ID or (the start of) a race name I heard of
function mod:Join(text)
	local c = self:ParseCode(text)
	local all = races()
	local r
	if c then
		r = all[c.id]
		if not r then
			r = { id = c.id, name = c.name, target = c.target, deadline = c.deadline, created = time(), creator = c.creator, members = {}, chars = {} }
			all[c.id] = r
		end
	else
		local want = LZ.Trim(text):lower()
		if want == "" then return nil, T("Code oder Name fehlt.", "Code or name missing.") end
		r = all[want]
		if not r then
			for _, x in pairs(all) do if x.name:lower():find(want, 1, true) then r = x break end end
		end
	end
	if not r then return nil, T("Unbekanntes Rennen – den Code vom Ersteller einfügen (LZR:…).", "Unknown race – paste the creator's code (LZR:…).") end
	if self:Ended(r) then return nil, T("Das Rennen ist schon vorbei.", "That race is over.") end
	if myLevel() >= r.target then return nil, string.format(T("Du bist schon Stufe %d.", "You are level %d already."), myLevel()) end
	self:MeIn(r)
	self:Broadcast(r, true)
	-- the creator first, if outside the guild
	if c and c.creator ~= "" and lkey(c.creator) ~= myKey() then self:Send(r, { myKey() }, c.creator) end
	if self.opt.guild and inGuild() then sendRaw("GUILD", nil, VER .. SEP .. "LIST") end
	self:Changed(r)
	return r
end

function mod:Leave(r)
	if not r then return false end
	if self:IsMember(r) and not inInstance() then
		local msg = table.concat({ VER, "LEFT", r.id, myName() or "" }, SEP)
		if self.opt.guild and inGuild() then sendRaw("GUILD", nil, msg) end
		for _, name in ipairs(self:Targets(r)) do sendRaw("WHISPER", name, msg) end
	end
	races()[r.id] = nil
	self:Changed(r)
	return true
end

-- ask the guild which races run
function mod:AskGuild()
	if not inGuild() then return false end
	self.found = {}
	return sendRaw("GUILD", nil, VER .. SEP .. "LIST")
end

-- races heard of that I do not run (guild discovery)
function mod:Discovered()
	local out = {}
	for _, r in pairs(races()) do
		if not self:Mine(r) and not self:Ended(r) and next(r.members or {}) then out[#out + 1] = r end
	end
	table.sort(out, function(a, b) return num(a.heard) > num(b.heard) end)
	return out
end

----------------------------------------------------------------------
-- My progress
----------------------------------------------------------------------
local xp = {}

function mod:Gained(delta)
	local lvl, pct = myLevel(), myPct()
	for _, r in ipairs(self:MyRaces()) do
		local m = r.members[myKey()]
		if m and num(m.done) == 0 and not self:Ended(r) then
			local before = self:PlaceOf(r)
			m.gained = num(m.gained) + math.max(0, delta or 0)
			local up = lvl > num(m.lvl)
			m.lvl, m.pct, m.seen = lvl, pct, time()
			if lvl >= r.target then
				m.done = time()
				local place = self:PlaceOf(r)
				news(string.format(T("Ziel erreicht! Stufe %d – Platz %d im Rennen „%s“.", "Finish! Level %d – place %d in \"%s\"."), r.target, place or 0, r.name))
				self:Broadcast(r, true)
			else
				local after = self:PlaceOf(r)
				if before and after and after < before then
					local list = self:Standings(r)
					local passed = list[after + 1] and list[after + 1].m.name or "?"
					news(string.format(T("Du hast %s überholt – Platz %d!", "You overtook %s – place %d!"), passed, after))
				end
				self:Broadcast(r, up)
			end
			self:Changed(r)
		end
	end
end

mod:Event("PLAYER_XP_UPDATE", function(self, _, unit)
	if unit and unit ~= "player" then return end
	local cur, max = num(call(G("UnitXP"), "player")), num(call(G("UnitXPMax"), "player"))
	local delta = 0
	if xp.cur then delta = (max == xp.max and cur >= xp.cur) and (cur - xp.cur) or ((xp.max - xp.cur) + cur) end
	xp.cur, xp.max = cur, max
	self:Gained(delta)
end)
mod:Event("PLAYER_LEVEL_UP", function(self) LZ.After(0.5, function() self:Gained(0) end) end)

mod:Event("CHAT_MSG_ADDON", function(self, _, prefix, text, _, sender)
	if prefix ~= PREFIX then return end
	self:OnMessage(text, sender)
end)

-- once a minute: play time in running races, held-back updates, the end of a race
local ticker
local function tick()
	if not mod.enabled then return end
	for _, r in ipairs(mod:MyRaces()) do
		local m = r.members[myKey()]
		if m and num(m.done) == 0 and not mod:Ended(r) then
			m.played = num(m.played) + 60
			m.seen = time()
			if r.dirty then mod:Broadcast(r) end
		end
		if mod:Ended(r) and not r.endNews then
			r.endNews = true
			local first = mod:Standings(r)[1]
			news(string.format(T("Das Rennen „%s“ ist vorbei – gewonnen hat %s!", "The race \"%s\" is over – %s won!"), r.name, first and first.m.name or "?"))
		end
	end
end

-- "player not found" after a whisper to a member who just went offline: not worth a red line
local function chatFilter(_, _, msg)
	local fmt = G("ERR_CHAT_PLAYER_NOT_FOUND_S")
	if type(msg) ~= "string" or type(fmt) ~= "string" then return false end
	local who = msg:match(LZ.FormatToPattern and LZ.FormatToPattern(fmt) or "^$")
	local k = who and lkey(who)
	return k and whispered[k] and time() - whispered[k] < 10 or false
end

function mod:OnEnable()
	xp.cur, xp.max = num(call(G("UnitXP"), "player")), num(call(G("UnitXPMax"), "player"))
	local CI = _G.C_ChatInfo
	if not (type(CI) == "table" and try(CI.RegisterAddonMessagePrefix, PREFIX)) then try(G("RegisterAddonMessagePrefix"), PREFIX) end
	if not self.filtered and G("ChatFrame_AddMessageEventFilter") then
		self.filtered = true
		call(G("ChatFrame_AddMessageEventFilter"), "CHAT_MSG_SYSTEM", chatFilter)
	end
	if not ticker and _G.C_Timer and C_Timer.NewTicker then ticker = C_Timer.NewTicker(60, function() LZ:Safe(tick) end) end
	LZ.After(10, function()
		if not mod.enabled then return end
		for _, r in ipairs(mod:MyRaces()) do
			if not mod:Ended(r) then mod:MeIn(r); mod:Broadcast(r, true) end
		end
		if mod.opt.guild and inGuild() then sendRaw("GUILD", nil, VER .. SEP .. "LIST") end
	end)
end

function mod:OnLogout()
	for _, r in ipairs(self:MyRaces()) do
		local m = r.members[myKey()]
		if m then m.lvl, m.pct = myLevel(), myPct() end
	end
end

----------------------------------------------------------------------
-- Text
----------------------------------------------------------------------
local function classColored(name, class)
	local c = _G.RAID_CLASS_COLORS and class and RAID_CLASS_COLORS[class]
	if c and c.colorStr then return "|c" .. c.colorStr .. name .. "|r" end
	return name
end

function mod:Deadline(r)
	if num(r.deadline) == 0 then return T("ohne Frist", "no deadline") end
	local left = num(r.deadline) - time()
	if left <= 0 then return string.format(T("beendet am %s", "ended %s"), date("%d.%m. %H:%M", r.deadline)) end
	return string.format(T("bis %s (noch %s)", "until %s (%s left)"), date("%d.%m. %H:%M", r.deadline),
		left > 86400 and string.format(T("%d T", "%d d"), math.floor(left / 86400)) or LZ.Duration(left))
end

function mod:Head(r)
	return string.format(T("Ziel: Stufe %d · %s · angelegt von %s", "Target: level %d · %s · created by %s"),
		r.target, self:Deadline(r), r.creator ~= "" and r.creator or "?")
end

function mod:StandingLines(r)
	local out = {}
	for _, e in ipairs(self:Standings(r)) do
		local m = e.m
		local rate = num(m.played) >= 600 and num(m.gained) * 3600 / num(m.played) or 0
		local state
		if num(m.done) > 0 then
			state = LZ.Color("40c040", string.format(T("im Ziel %s", "finished %s"), date("%d.%m. %H:%M", m.done)))
		else
			local online = e.key == myKey() or (m.got and time() - m.got < 6 * 60)
			state = online and LZ.Color("40c040", T("spielt gerade", "playing now")) or LZ.Color("808080", LZ.Ago(m.seen))
		end
		out[#out + 1] = string.format("%d. %s – %s %d (%.1f %%) · +%s %s%s · %s", e.place, classColored(m.name or e.key, m.class),
			T("Stufe", "level"), num(m.lvl), num(m.pct), LZ.Num and LZ.Num(num(m.gained)) or num(m.gained), T("EP", "XP"),
			rate > 0 and string.format(" · %s/h", LZ.Num and LZ.Num(math.floor(rate)) or math.floor(rate)) or "", state)
	end
	return out
end

function mod:Summary()
	local s = self:MyStanding()
	if s then return string.format(T("%s: Platz %d/%d", "%s: place %d/%d"), s.name, s.place, s.of) end
	return T("kein Rennen", "no race")
end

function mod:Report()
	local lines = {}
	local mine = self:MyRaces()
	if #mine == 0 then lines[#lines + 1] = T("Du läufst in keinem Rennen.", "You are not in a race.") end
	for _, r in ipairs(mine) do
		lines[#lines + 1] = LZ.Color("ffd100", r.name)
		lines[#lines + 1] = self:Head(r)
		for _, l in ipairs(self:StandingLines(r)) do lines[#lines + 1] = l end
		lines[#lines + 1] = T("Code: ", "Code: ") .. self:Code(r)
		lines[#lines + 1] = ""
	end
	local found = self:Discovered()
	if #found > 0 then
		lines[#lines + 1] = LZ.Color("ffd100", T("In der Gilde gefunden", "Found in the guild"))
		for _, r in ipairs(found) do
			local n = 0
			for _ in pairs(r.members) do n = n + 1 end
			lines[#lines + 1] = string.format(T("%s – Stufe %d, %d Teilnehmer (/lz rennen beitreten %s)", "%s – level %d, %d runners (/lz race join %s)"), r.name, r.target, n, r.id)
		end
		lines[#lines + 1] = ""
	end
	lines[#lines + 1] = T("Fenster: /lz rennen · neu <Stufe> [Tage] <Name> · beitreten <Code> · gilde · verlassen <Name>",
		"Window: /lz race · new <level> [days] <name> · join <code> · guild · leave <name>")
	return table.concat(lines, "\n")
end

function mod:Changed()
	if self.window and self.window:IsShown() and self.window.refresh then self.window.refresh() end
	local M = LZ.modules.Mascot
	if M and M.enabled and M.Refresh then LZ:Safe(M.Refresh, M) end
end

----------------------------------------------------------------------
-- Window
----------------------------------------------------------------------
local function editBox(parent, w, label)
	local fs = parent:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
	fs:SetText(label)
	local eb = CreateFrame("EditBox", nil, parent, "InputBoxTemplate")
	eb:SetSize(w, 20)
	eb:SetAutoFocus(false)
	eb:SetScript("OnEscapePressed", function(e) e:ClearFocus() end)
	eb.label = fs
	return eb
end

function mod:Form(kind, r)
	local f = self.form
	if not f then
		f = Skin.Window("LeeroylinkRaceForm", "", 340, 210, { portrait = false, sounds = false })
		f:SetFrameStrata("DIALOG")
		local b = f.body or f
		f.name = editBox(b, 250, T("Name des Rennens", "Name of the race"))
		f.level = editBox(b, 60, T("Ziel-Stufe", "Target level"))
		f.days = editBox(b, 60, T("Frist in Tagen (leer = keine)", "Deadline in days (empty = none)"))
		f.code = editBox(b, 290, T("Code", "Code"))
		f.name.label:SetPoint("TOPLEFT", 14, -10); f.name:SetPoint("TOPLEFT", 18, -24)
		f.level.label:SetPoint("TOPLEFT", 14, -52); f.level:SetPoint("TOPLEFT", 18, -66)
		f.days.label:SetPoint("TOPLEFT", 120, -52); f.days:SetPoint("TOPLEFT", 124, -66)
		f.code.label:SetPoint("TOPLEFT", 14, -10); f.code:SetPoint("TOPLEFT", 18, -24)
		f.hint = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
		f.hint:SetPoint("TOPLEFT", 14, -96); f.hint:SetPoint("RIGHT", -14, 0); f.hint:SetJustifyH("LEFT")
		f.ok = Skin.Button(f, T("OK", "OK"), 100, function() LZ:Safe(f.submit) end)
		f.ok:SetPoint("BOTTOMRIGHT", -12, 10)
		f.cancel = Skin.Button(f, T("Schließen", "Close"), 100, function() f:Hide() end)
		f.cancel:SetPoint("RIGHT", f.ok, "LEFT", -6, 0)
		for _, eb in ipairs({ f.name, f.level, f.days, f.code }) do eb:SetScript("OnEnterPressed", function() LZ:Safe(f.submit) end) end
		self.form = f
	end
	local new, join, show = kind == "new", kind == "join", kind == "code"
	for _, eb in ipairs({ f.name, f.level, f.days }) do eb:SetShown(new); eb.label:SetShown(new) end
	f.code:SetShown(join or show); f.code.label:SetShown(join or show)
	f.ok:SetShown(not show)
	local title = new and T("Neues Levelrennen", "New level race") or join and T("Rennen beitreten", "Join a race") or T("Code zum Teilen", "Code to share")
	if f.SetTitle then f:SetTitle(title) elseif f.TitleText then f.TitleText:SetText(title) end
	f.hint:SetText(new and T("Freunde laden dich mit dem Code ein, den du danach bekommst; die Gilde sieht das Rennen von selbst.",
		"Friends join with the code you get next; the guild sees the race by itself.")
		or join and T("Den Code vom Ersteller einfügen (LZR:…), oder den Namen eines Rennens aus der Gilde.",
			"Paste the creator's code (LZR:…), or the name of a race from the guild.")
		or T("Strg+C kopiert den Code – dann in den Chat oder Discord einfügen.", "Ctrl+C copies the code – then paste it in chat or Discord."))
	if new then
		f.name:SetText(""); f.level:SetText(tostring(math.min(maxLevel(), myLevel() + 10))); f.days:SetText("")
		f.name:SetFocus()
	elseif join then
		f.code:SetText(""); f.code:SetFocus()
	else
		f.code:SetText(self:Code(r)); f.code:SetFocus(); f.code:HighlightText()
	end
	f.submit = function()
		if new then
			local race, err = mod:Create(f.name:GetText(), f.level:GetText(), f.days:GetText())
			if not race then f.hint:SetText(LZ.Color("ff4040", err)) return end
			mod.selected = race.id
			mod:Form("code", race)
		elseif join then
			local race, err = mod:Join(f.code:GetText())
			if not race then f.hint:SetText(LZ.Color("ff4040", err)) return end
			mod.selected = race.id
			f:Hide()
			mod:Print(string.format(T("Du läufst jetzt mit: „%s“ (Ziel Stufe %d).", "You are in: \"%s\" (target level %d)."), race.name, race.target))
		end
		mod:Changed()
	end
	f:Show()
	return f
end

function mod:ShowWindow()
	local w = self.window
	if not w then
		w = Skin.Window("LeeroylinkRaces", P(self.title), 640, 420, {
			pos = self.opt.winPos, save = function(p) mod.opt.winPos = p end,
		})
		local body = w.body or w
		local list = Skin.List(body, 190, function(key) mod.selected = key; w.refresh() end)
		local holder = CreateFrame("Frame", nil, body)
		holder:SetPoint("TOPLEFT", list, "TOPRIGHT", 4, 0)
		holder:SetPoint("BOTTOMRIGHT", -4, 4)
		local page = Skin.ParchmentPage(holder)
		local buttons = {
			{ T("Neues Rennen", "New race"), function() mod:Form("new") end },
			{ T("Beitreten", "Join"), function() mod:Form("join") end },
			{ T("Gilde fragen", "Ask guild"), function()
				if not mod:AskGuild() then mod:Print(T("Du bist in keiner Gilde.", "You are not in a guild.")) return end
				LZ.After(3, function() w.refresh() end)
			end },
			{ T("Code teilen", "Share code"), function() local r = races()[mod.selected or ""]; if r then mod:Form("code", r) end end },
			{ T("Verlassen", "Leave"), function() local r = races()[mod.selected or ""]; if r then mod:Leave(r); mod.selected = nil end end },
		}
		local prevB
		for _, b in ipairs(buttons) do
			local btn = Skin.Button(w, b[1], 112, function() LZ:Safe(b[2]) end)
			if prevB then btn:SetPoint("LEFT", prevB, "RIGHT", 4, 0) else btn:SetPoint("BOTTOMLEFT", 12, 6) end
			prevB = btn
		end
		w.refresh = function()
			local items = {}
			for _, r in ipairs(mod:MyRaces()) do
				local place = mod:PlaceOf(r)
				items[#items + 1] = { key = r.id, label = string.format("%s  (%d.)", r.name, place or 0), off = mod:Ended(r) }
			end
			for _, r in ipairs(mod:Discovered()) do items[#items + 1] = { key = r.id, label = "+ " .. r.name, off = true } end
			if not races()[mod.selected or ""] then mod.selected = items[1] and items[1].key end
			list:SetItems(items, mod.selected)
			local r = races()[mod.selected or ""]
			if not r then
				page:SetPage(T("Noch kein Rennen", "No race yet"), nil,
					T("Lege mit „Neues Rennen“ eins an, tritt mit einem Code bei, oder frag deine Gilde, welche Rennen laufen.",
						"Create one with \"New race\", join with a code, or ask your guild which races run."))
				return
			end
			local body2 = mod:StandingLines(r)
			if not mod:Mine(r) then
				table.insert(body2, 1, LZ.Color("ffd100", T("Gehört in deiner Gilde – „Beitreten“ und den Namen eingeben.", "Heard in your guild – \"Join\" and type its name.")))
			end
			body2[#body2 + 1] = ""
			body2[#body2 + 1] = T("Gezählt wird ab dem Beitritt. Platz: erst wer im Ziel ist, dann Stufe, dann Fortschritt in der Stufe.",
				"Counted from joining. Place: finishers first, then level, then progress in the level.")
			page:SetPage(r.name, mod:Head(r), table.concat(body2, "\n"))
		end
		self.window = w
	end
	w:Show()
	w.refresh()
end

----------------------------------------------------------------------
-- Command
----------------------------------------------------------------------
mod:Command({ "rennen", "race" }, function(self, rest)
	local cmd, arg = LZ.Trim(rest):match("^(%S*)%s*(.-)$")
	cmd = (cmd or ""):lower()
	if cmd == "" then self:ShowWindow() return end
	if cmd == "neu" or cmd == "new" then
		local lvl, a2 = arg:match("^(%d+)%s*(.-)$")
		local days, name = (a2 or ""):match("^(%d+)%s+(.+)$")
		if not days then name = a2 end
		local r, err = self:Create(name, lvl, days)
		if not r then self:Print(err) return end
		self:Print(string.format(T("Rennen „%s“ angelegt. Code für Freunde: %s", "Race \"%s\" created. Code for friends: %s"), r.name, self:Code(r)))
	elseif cmd == "beitreten" or cmd == "join" then
		local r, err = self:Join(arg)
		if not r then self:Print(err) return end
		self:Print(string.format(T("Du läufst jetzt mit: „%s“ (Ziel Stufe %d).", "You are in: \"%s\" (target level %d)."), r.name, r.target))
	elseif cmd == "gilde" or cmd == "guild" then
		if not self:AskGuild() then self:Print(T("Du bist in keiner Gilde.", "You are not in a guild.")) return end
		LZ.After(3, function()
			local found = self:Discovered()
			if #found == 0 then self:Print(T("Keine Rennen in der Gilde gefunden.", "No races found in the guild.")) return end
			for _, r in ipairs(found) do self:Print(string.format("%s – %s %d (/lz rennen beitreten %s)", r.name, T("Stufe", "level"), r.target, r.id)) end
		end)
	elseif cmd == "verlassen" or cmd == "leave" then
		local want = arg:lower()
		for _, r in ipairs(self:MyRaces()) do
			if want == "" or r.id == want or r.name:lower():find(want, 1, true) then
				self:Leave(r)
				self:Print(string.format(T("Rennen „%s“ verlassen.", "Left the race \"%s\"."), r.name))
				return
			end
		end
		self:Print(T("Kein passendes Rennen.", "No matching race."))
	else
		self:Print(self:Report())
	end
end, { "rennen", "Levelrennen: Fenster, neu, beitreten, gilde, verlassen", "level races: window, new, join, guild, leave" })
