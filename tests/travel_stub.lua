-- travel_stub.lua: what waypoints, the arrow, the guards menu and the exploration need on top of
-- wow_stub.lua – a world map with a canvas, world coordinates, the player's facing, explored map
-- pieces and the classic drop-down menu. tests/test_travel.py drives it.
STUB.facing = 0
function GetPlayerFacing() return STUB.facing end

-- world coordinates: every zone is 1500 x 1000 yards, placed by its rectangle on the continent
-- (continents are 30000 x 20000); x grows to the north, y to the west – like the game
function CreateVector2D(x, y)
	return { x = x, y = y, GetXY = function(self) return self.x, self.y end }
end
local CONT_W, CONT_H = 30000, 20000
function C_Map.GetWorldPosFromMapPos(m, v)
	local info = STUB.mapInfo[m]
	local r = STUB.mapRects[m]
	if not info or not r or STUB.noWorld then return nil end
	local cx = r[1] + v.x * (r[2] - r[1])
	local cy = r[3] + v.y * (r[4] - r[3])
	return info.parentMapID, CreateVector2D(-cy * CONT_H, -cx * CONT_W)
end

-- explored pieces of a map (offsets on the 1002 x 668 canvas)
STUB.explored = {}
C_MapExplorationInfo = {
	GetExploredMapTextures = function(m)
		local out = {}
		for _, t in ipairs(STUB.explored[m] or {}) do
			out[#out + 1] = { offsetX = t[1], offsetY = t[2], textureWidth = t[3], textureHeight = t[4], fileDataIDs = { 1 } }
		end
		return out
	end,
}

-- world map: a frame with a canvas; the shown map is STUB.worldMap
WorldMapFrame = CreateFrame("Frame", "WorldMapFrame")
WorldMapFrame.shown = false
local canvas = CreateFrame("Frame")
function canvas:GetWidth() return 1002 end
function canvas:GetHeight() return 668 end
function canvas:GetFrameLevel() return 5 end
WorldMapFrame.ScrollContainer = { Child = canvas }
function WorldMapFrame:GetCanvas() return canvas end
function WorldMapFrame:GetMapID() return STUB.worldMap end
function WorldMapFrame:OnMapChanged() end
function WorldMapFrame:SetMapID(id) STUB.worldMap = id; self:OnMapChanged() end
STUB.canvas = canvas

-- classic drop-down menu: remember what was added
STUB.menu = {}
function UIDropDownMenu_Initialize(frame, fn) STUB.menuInit = fn end
function UIDropDownMenu_AddButton(info, level) table.insert(STUB.menu, { info = info, level = level or 1 }) end
function ToggleDropDownMenu(level, value, frame)
	STUB.menu = {}
	STUB.menuInit(frame, 1, nil)
end
function CloseDropDownMenus() end
SOUNDKIT = { MAP_PING = 1 }
