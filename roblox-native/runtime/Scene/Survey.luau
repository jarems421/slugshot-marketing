--!nonstrict
-- Reads the place's own layout in a playtest, for the tools' offline copies (Scene.survey; tools/floormap.py import):
--   floors    solid-floor height grids of the filming areas (CanCollide only), run-length encoded
--   grove     the resident slugs actually standing in the lobby, to check library/grove.json
--   species   which registry species have their model loaded, so a slug that would fail to spawn is known beforehand
-- It only looks (raycasts and attributes); nothing in the place changes.
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Survey = {}

-- World studs; the cell encoding is documented in tools/floormap.py.
Survey.AREAS = {
	{ name = "hub_plaza", origin = { -32, -34 }, size = { 68, 72 } },
	{ name = "hub_grove", origin = { 100, -10 }, size = { 40, 40 } },
}
local STEP = 0.5
local TOP, REACH = 9, 16 -- rays start here: over the floor, under the canopies' solid parts

local function encode(line: { string }): string
	local out, i = {}, 1
	while i <= #line do
		local j = i
		while j < #line and line[j + 1] == line[i] do
			j += 1
		end
		local n = j - i + 1
		table.insert(out, if n > 3 then `{line[i]}\{{n}}` else string.rep(line[i], n))
		i = j + 1
	end
	return table.concat(out)
end

local function floor(area: any, params: RaycastParams): any
	local rows = {}
	for r = 0, math.floor(area.size[2] / STEP) do
		local line = {}
		for c = 0, math.floor(area.size[1] / STEP) do
			local at = Vector3.new(area.origin[1] + c * STEP, TOP, area.origin[2] + r * STEP)
			local hit = workspace:Raycast(at, Vector3.new(0, -REACH, 0), params)
			local y = hit and hit.Position.Y
			table.insert(line, if y and y >= -4 and y <= 4.75 then string.char(48 + math.round((y + 4) * 8)) else "!")
		end
		table.insert(rows, encode(line))
		if r % 8 == 0 then
			RunService.Heartbeat:Wait()
		end
	end
	return { name = area.name, origin = area.origin, step = STEP, rle = table.concat(rows, "|") }
end

function Survey.run(library: any): any
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.RespectCanCollide = true
	local skip = {}
	for _, p in Players:GetPlayers() do
		table.insert(skip, p.Character)
	end
	local art = workspace:FindFirstChild("HubArt")
	local group = art and art:FindFirstChild("GroveSlugs")
	table.insert(skip, group)
	params.FilterDescendantsInstances = skip

	local out = { source = library.source, floors = {}, grove = {}, species = {}, hub_built = workspace:GetAttribute("HubSolidParts") ~= nil,
		hub_failed = workspace:GetAttribute("HubArtFailed") }
	for _, area in Survey.AREAS do
		table.insert(out.floors, floor(area, params))
	end
	for _, slug in if group then group:GetChildren() else {} do
		if slug:IsA("Model") and slug:GetAttribute("Slug") then
			local _, yaw = slug:GetPivot():ToOrientation()
			local p = slug:GetPivot().Position
			table.insert(out.grove, { species = slug:GetAttribute("Slug"), yaw = math.round(math.deg(yaw)),
				at = { math.round(p.X * 100) / 100, math.round(p.Y * 100) / 100, math.round(p.Z * 100) / 100 } })
		end
	end
	local assets = ReplicatedStorage:FindFirstChild("CombatAssets")
	for name, known in library.species do
		out.species[name] = assets ~= nil and assets:FindFirstChild(known.model) ~= nil
	end
	return out
end

function Survey.json(library: any): string
	return HttpService:JSONEncode(Survey.run(library))
end

return Survey
