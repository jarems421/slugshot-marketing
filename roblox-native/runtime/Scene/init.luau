--!nonstrict
-- SlugshotScene: runs a declarative scene spec (roblox-native/scenes/**/*.json, validated by tools/scene.py
-- and built into the marketing place). Client side, during a playtest.
--
-- One engine: Scene.prepare builds the set and actors and returns frame(t), which poses every actor and the
-- camera as a pure function of scene time. Three drivers use it:
--   Scene.run(id, opts)    real-time preview (opts.speed, default 1); returns the take manifest
--   Scene.film(id, opts)   frame-stepped filming: scene frame i is held for opts.hold rendered frames and
--                          stamped with its index, so a recording that drops frames can be resampled to
--                          exact 30 fps (tools/take.py film). opts.portrait (default true) rolls the camera
--                          for native-resolution vertical video.
--   Scene.still(id, t)     poses everything at t and leaves the camera there (for a screenshot)
-- Every take builds its set and actors and destroys them afterwards (the reset).
local CollectionService = game:GetService("CollectionService")
local HttpService = game:GetService("HttpService")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Root = ReplicatedStorage:WaitForChild("SlugshotMarketing")
local Reel = require(Root:WaitForChild("Reel"))
local Actors = require(script.Actors)
local Cameras = require(script.Cameras)
local Canon = require(script.Canon)
local Humans = require(script.Humans)
local Shots = require(script.Shots)
local Survey = require(script.Survey)
local Locations = require(script.Locations)
local FilmTime = require(Root:WaitForChild("FilmTime"))

local Scene = {}
Scene.FPS = 30

-- Slow motion (owner, 2026-11-26: the slug shot had "no emphasis ... not slowed down"). `slowmo` segments in a spec
-- ({from, until, rate, ramp}, scene seconds) play scene time at `rate`, easing in and out over `ramp`. The scene stays
-- written in scene time; the video's time is out(t) = t + the extra seconds the segments before t add, and frames
-- are filmed at out-times mapped back to scene time. Segments sit in dialogue gaps (tools/scene.py checks), so the
-- edit only adds silence there (take.py warp).
local function buildWarp(segments: { any }?, duration: number): any
	local list = {}
	for _, s in segments or {} do
		local a, b, rate = s.from, s["until"], s.rate
		local ramp = math.min(s.ramp or 0.08, (b - a) / 2)
		local curve = s.curve -- hero shots: { {t, rate}, ... } in scene seconds, eased between points (tools/hero.py)
		local function rateAt(t: number): number
			if t <= a or t >= b then
				return 1
			end
			if curve then
				for i = 2, #curve do
					local p, q = curve[i - 1], curve[i]
					if t <= q[1] then
						local u = math.clamp((t - p[1]) / math.max(q[1] - p[1], 1e-6), 0, 1)
						return p[2] + (q[2] - p[2]) * Actors.smooth(u)
					end
				end
				return curve[#curve][2]
			end
			local e = if t < a + ramp then Actors.smooth((t - a) / ramp)
				elseif t > b - ramp then Actors.smooth((b - t) / ramp)
				else 1
			return 1 - (1 - rate) * e
		end
		local n, h = 2000, (b - a) / 2000
		local cum = table.create(n + 1, 0)
		for i = 1, n do
			cum[i + 1] = cum[i] + (1 / rateAt(a + (i - 0.5) * h) - 1) * h
		end
		table.insert(list, { from = a, ["until"] = b, rate = rate, ramp = ramp, rateAt = rateAt, cum = cum, h = h, n = n,
			extra = cum[n + 1] })
	end
	table.sort(list, function(x, y)
		return x.from < y.from
	end)
	local total = 0
	for _, s in list do
		total += s.extra
	end
	local function outAt(t: number): number
		local out = t
		for _, s in list do
			if t >= s["until"] then
				out += s.extra
			elseif t > s.from then
				local x = (t - s.from) / s.h
				local i = math.floor(x)
				out += s.cum[i + 1] + (s.cum[math.min(i + 2, s.n + 1)] - s.cum[i + 1]) * (x - i)
			end
		end
		return out
	end
	local function sceneAt(out: number): number
		if total == 0 then
			return out
		end
		local lo, hi = math.max(0, out - total), out
		for _ = 1, 48 do
			local mid = (lo + hi) / 2
			if outAt(mid) < out then
				lo = mid
			else
				hi = mid
			end
		end
		return (lo + hi) / 2
	end
	local function rateAt(t: number): number
		for _, s in list do
			if t > s.from and t < s["until"] then
				return s.rateAt(t)
			end
		end
		return 1
	end
	return { segments = list, outAt = outAt, sceneAt = sceneAt, rateAt = rateAt, duration = outAt(duration) }
end

local function decode(module: Instance): any
	return HttpService:JSONDecode(require(module :: ModuleScript))
end

function Scene.list(): { string }
	local out = {}
	for _, m in Root.Scenes:GetChildren() do
		table.insert(out, m.Name)
	end
	table.sort(out)
	return out
end

function Scene.load(id: string): any
	-- Rehearsal: a spec validated by tools/scene.py (`scene.py json ID`) and handed to the playtest through
	-- _G.SlugshotSceneSpecs[id] replaces the built one until the place is rebuilt.
	local rehearsal = _G.SlugshotSceneSpecs and _G.SlugshotSceneSpecs[id]
	if rehearsal then
		return HttpService:JSONDecode(rehearsal)
	end
	local module = Root.Scenes:FindFirstChild(id)
	assert(module, `no scene {id}; built scenes: {table.concat(Scene.list(), ", ")}`)
	return decode(module)
end

local library = decode(Root:WaitForChild("Library"))
Actors.humans = Humans
Actors.species = library.species
Humans.bind(Actors, library)

local function v3(t: { number }): Vector3
	return Vector3.new(t[1], t[2] or 0, t[3] or 0)
end

local function now(): number
	return DateTime.now().UnixTimestampMillis
end

local function buildSet(set: any, parent: Instance): (CFrame, () -> ())
	if set.kind == "cyc" then
		local cyc = Reel.Cyc.build(parent, CFrame.new(v3(set.at or { 4000, 1500, 4000 })), { radius = set.radius })
		return cyc.top, cyc.destroy
	elseif set.kind == "place" then
		return CFrame.new(v3(set.origin)) * CFrame.Angles(0, math.rad(set.yaw or 0), 0), function() end
	elseif set.kind == "location" then
		-- a temporary location (Locations.luau), built once and kept for the next take
		Locations.ensure(set._location)
		return Locations.origin(set._location) * CFrame.Angles(0, math.rad(set.yaw or 0), 0), function() end
	end
	error(`unknown set kind {set.kind}`)
end

-- Film look: depth of field off (it blurs small subjects near the lens and turns off anti-aliasing), optional
-- per-scene light tweaks; everything restored afterwards.
local function applyLook(look: any?): () -> ()
	local undo = {}
	for _, root in { Lighting, workspace.CurrentCamera } do
		for _, e in root:GetDescendants() do
			if e:IsA("DepthOfFieldEffect") or e:IsA("BlurEffect") then
				table.insert(undo, { e, "Enabled", e.Enabled })
				e.Enabled = false
			end
		end
	end
	-- Close-ups sit far inside Roblox's shadow-map resolution: shadow edges on small faces render as hard pixel
	-- blocks (owner, 2026-11-25: "rectangular and blocky ... so stiff"). Soften them for the take.
	table.insert(undo, { Lighting, "ShadowSoftness", Lighting.ShadowSoftness })
	Lighting.ShadowSoftness = look and look.shadow_softness or 1
	-- Lamps and crystals keep their shadows (owner, 2026-11-25: "I still want the shadows"). The flashing first
	-- blamed on them came from the hub's clock running apart from scene time (see FilmClock); look.local_shadows =
	-- false still turns them off for a scene that needs it.
	if look and look.local_shadows == false then
		for _, e in workspace:GetDescendants() do
			if (e:IsA("PointLight") or e:IsA("SpotLight") or e:IsA("SurfaceLight")) and e.Shadows then
				table.insert(undo, { e, "Shadows", true })
				e.Shadows = false
			end
		end
	end
	local made = {}
	local function set(inst: Instance, key: string, value: any)
		table.insert(undo, { inst, key, (inst :: any)[key] })
		;(inst :: any)[key] = if type(value) == "table" then Color3.fromRGB(value[1], value[2], value[3]) else value
	end
	if look then
		for key, value in look.lighting or {} do
			set(Lighting, key, value)
		end
		-- A film grade (the lobby tour, owner 2026-12-01: "enhance the shaders"): post effects by class, e.g.
		-- effects = { BloomEffect = { Intensity = 0.6 }, Atmosphere = { Haze = 1.5 } }. The place's own effect of that
		-- class is adjusted (or one is added for the take), and everything is put back afterwards.
		for class, props in look.effects or {} do
			local inst = Lighting:FindFirstChildOfClass(class)
			if not inst then
				inst = Instance.new(class)
				inst.Name = "SS_look"
				inst.Parent = Lighting
				table.insert(made, inst)
			end
			for key, value in props do
				set(inst, key, value)
			end
		end
	end
	return function()
		for i = #undo, 1, -1 do
			local u = undo[i]
			u[1][u[2]] = u[3]
		end
		for _, inst in made do
			inst:Destroy()
		end
	end
end

function Scene.prepare(id: string, options: any?): any
	local opts = options or {}
	local spec = Scene.load(id)
	local ok, why = Canon.check(spec)
	assert(ok, `scene {id} rejected by canon check: {why}`)
	local dialogue = spec._dialogue

	local stage = Instance.new("Folder")
	stage.Name = `SS_scene_{spec.id}`
	stage.Parent = workspace
	local origin, destroySet = buildSet(spec.set, stage)

	local exclude = RaycastParams.new()
	exclude.FilterType = Enum.RaycastFilterType.Exclude
	local character = Players.LocalPlayer.Character
	exclude.FilterDescendantsInstances = { stage, character }

	local function mark(name: string): CFrame
		local m = spec.marks[name]
		assert(m, `unknown mark {name}`)
		return origin * CFrame.new(m[1], m[2] or 0, m[3] or 0) * CFrame.Angles(0, math.rad(m[4] or 0), 0)
	end
	-- The floor under a pair of feet (owner, 2026-11-27: people "sunken into the ground", "stuck in the cracks" on the
	-- spawn plaza). One ray at the centre dropped anyone standing over a crack into it, and walks went in a straight
	-- line between the two marks' heights, through every bump. Now: a footprint of rays against solid floor only
	-- (glow, crystals and ink are non-colliding), keeping the highest hit no more than `up` above `near`, so feet bridge
	-- a crack narrower than about 1.7 studs and ride over bumps. Static geometry, so the same answer every pass.
	local solid = RaycastParams.new()
	solid.FilterType = Enum.RaycastFilterType.Exclude
	solid.RespectCanCollide = true
	solid.FilterDescendantsInstances = { stage, character }
	local FOOT = { Vector2.zero }
	for k = 0, 7 do
		table.insert(FOOT, Vector2.new(math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)) * 0.85)
	end
	local groundCache = {}
	local function groundAt(x: number, z: number, near: number, up: number): number?
		x, z = math.round(x * 10) / 10, math.round(z * 10) / 10
		local key = `{x},{z},{math.round(near * 4)},{up}`
		local cached = groundCache[key]
		if cached ~= nil then
			return cached or nil
		end
		local best = nil
		for _, o in FOOT do
			local hit = workspace:Raycast(Vector3.new(x + o.X, near + up + 0.5, z + o.Y), Vector3.new(0, -(up + 3.5), 0), solid)
			if hit and hit.Position.Y <= near + up and (not best or hit.Position.Y > best) then
				best = hit.Position.Y
			end
		end
		groundCache[key] = best or false
		return best
	end
	-- Marks for actors sit on whatever ground is below them (sets keep marks relative; the floor decides height).
	local grounded = {}
	local function place(name: string, actor: any): CFrame
		local cf = mark(name)
		if (spec.set.kind ~= "place" and spec.set.kind ~= "location") or (actor and actor.def.ground == false) then
			return cf
		end
		if not grounded[name] then
			local hit = workspace:Raycast(cf.Position + Vector3.new(0, 12, 0), Vector3.new(0, -40, 0), exclude)
			local y = if hit then hit.Position.Y else cf.Position.Y
			-- A centre ray in a crack finds its bottom; the rim around it is where the feet go. In a crack when the
			-- footprint finds floor well above the centre on opposite sides (beside a rock, only one side rises).
			local high = {}
			for k = 2, #FOOT do
				local o = FOOT[k]
				local h = workspace:Raycast(Vector3.new(cf.X + o.X, y + 4.5, cf.Z + o.Y), Vector3.new(0, -7.5, 0), solid)
				high[k - 1] = h ~= nil and h.Position.Y > y + 0.5 and h.Position.Y <= y + 4
			end
			local crack = false
			for k = 1, 4 do
				crack = crack or (high[k] and high[k + 4])
			end
			grounded[name] = (if crack then groundAt(cf.X, cf.Z, y, 4) else groundAt(cf.X, cf.Z, y, 0.8)) or y
		end
		return CFrame.new(cf.X, grounded[name], cf.Z) * cf.Rotation
	end

	local actors = {}
	for name, def in spec.actors or {} do
		actors[name] = Actors.spawn(name, def, stage)
		if (spec.set.kind == "place" or spec.set.kind == "location") and def.ground ~= false then
			-- between marks too: the floor under each step (Actors/Humans frameAt), never more than a step up
			actors[name].groundAt = function(x: number, z: number, near: number): number?
				return groundAt(x, z, near, 0.8)
			end
		end
	end
	for _, a in actors do
		a.cast = actors -- a held slug finds its holder
	end
	local where -- name, t -> Vector3 (an actor's head, or a mark)
	local function frameAt(name: string, t: number): CFrame
		local a = actors[name]
		return if a then Actors.frameAt(a, t, where) else mark(name)
	end
	local lensAt: Vector3? = nil
	local function headAt(name: string, t: number): Vector3
		local a = actors[name]
		if not a then
			return mark(name).Position
		end
		return (frameAt(name, t) * CFrame.new(0, a.eye or a.height * 0.72, 0)).Position
	end
	where = function(name: string, t: number): Vector3
		-- "camera": the lens of the shot being filmed, for lines said to the viewer (owner, 2026-11-26: Floppy should
		-- look into the screen). The previous frame's camera, so it lags one frame at a cut; looks ease anyway.
		if name == "camera" then
			return lensAt or headAt(next(actors), t)
		end
		return headAt(name, t)
	end
	-- Initial facing: `face` on the actor def turns it toward an actor or mark on its first frame.
	for name, def in spec.actors or {} do
		Actors.compile(actors[name], spec.timeline or {}, place, dialogue)
		if def.face then
			local here = actors[name].tracks.home.Position
			local there = if spec.marks[def.face] then mark(def.face).Position else place(spec.actors[def.face].mark, actors[def.face]).Position
			local d = there - here
			actors[name].tracks.home = CFrame.new(here) * CFrame.Angles(0, math.atan2(-d.X, -d.Z), 0)
		end
	end

	local function ctxAt(start: number)
		return {
			Shot = Reel.Shot, Curve = Reel.Curve, seed = opts.seed or 1, start = start,
			-- a human's k-th slug shot in flight at scene time tt (the slug_shot camera)
			slug = function(n, k, tt)
				local a = actors[n]
				return if a and a.human then Humans.shotFrame(a, k or 1, tt, where) else nil
			end,
			shotPlan = function(n, k)
				local a = actors[n]
				if a and a.human then
					return Humans.shotPlan(a, k or 1, where)
				end
				return nil, nil
			end,
			frame = function(n) return frameAt(n, start) end,
			head = function(n) return headAt(n, start) end,
			height = function(n) return actors[n] and actors[n].height or 5 end,
			position = function(n) return frameAt(n, start).Position end,
			center = function(names)
				local sum = Vector3.zero
				for _, n in names do
					sum += frameAt(n, start).Position
				end
				return sum / #names
			end,
			target = function(n)
				return function(): CFrame?
					local a = actors[n]
					if a and a.model.Parent then
						return a.model:GetPivot()
					end
					-- a mark works too (an orbit around a place rather than a person: the grove's residents)
					return if spec.marks[n] then mark(n) else nil
				end
			end,
		}
	end
	-- layer "b" films the second view of every split shot (a second pass; take.py split composites the two)
	local ctx = { Shot = Reel.Shot, Curve = Reel.Curve, seed = opts.seed or 1, at = ctxAt, layer = opts.layer or "a" }

	local shots, total = {}, 0
	for _, s in spec.shots do
		table.insert(shots, Cameras.build(s, ctx, total))
		total += s.duration
	end
	local warp = buildWarp(spec.slowmo, total)

	-- Impact accents (spec `fx`, scene seconds): a "flash" brightens the whole image and fades (a ColorCorrection,
	-- so it is lit like the world, not a white card); a "shake" jolts the camera and settles. Both are pure in t.
	local grade = Instance.new("ColorCorrectionEffect")
	grade.Name = "SS_fx"
	grade.Parent = Lighting
	local function accents(t: number, cf: CFrame): CFrame
		local bright, contrast, tint = 0, 0, Color3.new(1, 1, 1)
		for i, f in spec.fx or {} do
			local u = (t - f.at) / (f.duration or 0.3)
			if u < 0 or u >= 1 then
				continue
			end
			local k = (1 - u) ^ 2
			if f.type == "flash" then
				bright += (f.strength or 0.45) * k
				contrast += 0.25 * k
				local c = f.tint or { 255, 236, 205 }
				tint = Color3.new(1, 1, 1):Lerp(Color3.fromRGB(c[1], c[2], c[3]), k)
			elseif f.type == "shake" then
				local a, w = (f.amplitude or 0.25) * k, (f.rate or 22) * (t - f.at)
				cf = cf * CFrame.new(a * math.noise(w, i, 0.5), a * math.noise(w, i, 7.5), 0)
					* CFrame.Angles(0, 0, a * 0.12 * math.noise(w, i, 13.5))
			end
		end
		grade.Brightness, grade.Contrast, grade.TintColor = bright, contrast, tint
		return cf
	end

	local events = {}
	for _, b in spec.timeline or {} do
		if b.cue or b.marker then
			table.insert(events, b)
		end
	end
	table.sort(events, function(a, b)
		return a.time < b.time
	end)

	local portrait = opts.portrait
	local camera = workspace.CurrentCamera
	local lock = nil
	-- The hub's look-only motion (drifting islands and their sun shadows, lamp pulses, lava) follows scene time
	-- through workspace.FilmClock (a marketing patch to the game's HubMotion), so every pass and patch of a take
	-- agrees. world.clock picks where in their cycle the take happens.
	local worldClock = spec.world and spec.world.clock or 60
	-- Camera collision (owner, 2026-11-26: "always so packed in tight"): wide shots in the cavern and the arena kept
	-- ending up inside rock and cover blocks (black frames). Like a game camera, slide the camera along its line toward
	-- the subject until nothing solid is in between, keeping its direction. Invisible and non-colliding parts don't count.
	local function unblock(cf: CFrame, aim: Vector3): CFrame
		-- A held slug's `where` is its resting mark, not the hand it's in: never pull toward a subject that isn't
		-- plausibly in shot (V03: the camera was pulled off into the hub and filmed sky).
		if (aim - cf.Position).Magnitude > 40 then
			return cf
		end
		local params = RaycastParams.new()
		params.FilterType = Enum.RaycastFilterType.Exclude
		local skip = { stage, character }
		local from, to = aim, cf.Position
		for _ = 1, 6 do
			params.FilterDescendantsInstances = skip
			local hit = workspace:Raycast(from, to - from, params)
			if not hit then
				return cf
			end
			local part = hit.Instance
			if part:IsA("BasePart") and (part.Transparency > 0.9 or not part.CanCollide) then
				table.insert(skip, part)
			else
				local toward = (aim - hit.Position)
				local pulled = hit.Position + toward.Unit * math.min(0.8, toward.Magnitude * 0.5)
				return CFrame.new(pulled) * cf.Rotation
			end
		end
		return cf
	end
	-- Walk-through decor in front of the lens (owner, 2026-11-27: the grove shot spent its length inside a bluebell).
	-- The hub's flowers, mushrooms and crystals are visible but neither solid nor queryable, so the raycast above can't
	-- see them. Collect them once (near the set, mostly opaque, 1.5-30 studs across) and keep the line from the
	-- subject to the camera out of their boxes. Static, so the same answer on every pass.
	local decor = nil
	local function clearDecor(cf: CFrame, aim: Vector3): CFrame
		if (aim - cf.Position).Magnitude > 40 then
			return cf
		end
		-- A coarse grid (16-stud cells, each part filed under every cell its box reaches), so a frame only looks at the
		-- decor near the lens line rather than thousands of parts.
		local CELL = 16
		if not decor then
			decor = {}
			for _, d in workspace:GetDescendants() do
				if d:IsA("BasePart") and not d.CanCollide and d.Transparency < 0.5 and not d:IsDescendantOf(stage)
					and not (character and d:IsDescendantOf(character)) then
					local m = math.max(d.Size.X, d.Size.Y, d.Size.Z)
					if m >= 1.5 and m <= 30 and (d.Position - origin.Position).Magnitude < 160 then
						local e = { part = d, r = d.Size.Magnitude / 2 }
						for cx = math.floor((d.Position.X - e.r) / CELL), math.floor((d.Position.X + e.r) / CELL) do
							for cz = math.floor((d.Position.Z - e.r) / CELL), math.floor((d.Position.Z + e.r) / CELL) do
								local key = cx * 100000 + cz
								decor[key] = decor[key] or {}
								table.insert(decor[key], e)
							end
						end
					end
				end
			end
		end
		local seg = cf.Position - aim
		local len = seg.Magnitude
		local best = 1
		local seen, near = {}, {}
		for k = 0, math.ceil(len / (CELL / 2)) do
			local q = aim + seg * math.min(1, k * (CELL / 2) / math.max(len, 1e-3))
			for dx = -1, 1 do
				for dz = -1, 1 do
					for _, e in decor[(math.floor(q.X / CELL) + dx) * 100000 + math.floor(q.Z / CELL) + dz] or {} do
						if not seen[e] then
							seen[e] = true
							table.insert(near, e)
						end
					end
				end
			end
		end
		for _, e in near do
			local p = e.part
			if (p.Position - aim).Magnitude > len + e.r or not p.Parent then
				continue
			end
			local half = p.Size / 2 + Vector3.one * 0.3
			local a, b = p.CFrame:PointToObjectSpace(aim), p.CFrame:PointToObjectSpace(cf.Position)
			if math.abs(a.X) <= half.X and math.abs(a.Y) <= half.Y and math.abs(a.Z) <= half.Z then
				continue -- the subject stands in this box (a flower bed it is part of): not in the way
			end
			local d = b - a
			local t0, t1 = 0, 1
			for _, axis in { "X", "Y", "Z" } do
				local o, v, h = a[axis], d[axis], half[axis]
				if math.abs(v) < 1e-6 then
					if math.abs(o) > h then
						t0 = 2
						break
					end
				else
					local u1, u2 = (-h - o) / v, (h - o) / v
					t0, t1 = math.max(t0, math.min(u1, u2)), math.min(t1, math.max(u1, u2))
					if t0 > t1 then
						break
					end
				end
			end
			-- only what's at the lens (the camera inside it, or within 4 studs behind it) moves the camera; decor further
			-- along the line is foreground in a wide (owner, 2026-11-27: wides must stay wide, the wild cavern's
			-- flowers turned a 15-stud orbit into a face close-up)
			if t0 <= t1 and (1 - t1) * len <= 4 and t0 < best then
				best = t0
			end
		end
		if best >= 1 or best < 0.5 then
			return cf
		end
		local keep = math.max(0.5, best * len - 0.6)
		return CFrame.new(aim + seg.Unit * keep) * cf.Rotation
	end
	-- Background extras in front of a hero camera (owner, 2026-11-30: Potential Man's Rammstone hit was filmed from inside
	-- the crowd). The crowd is cheated for the shot, as a film crew would: an extra standing at the lens, or between the
	-- lens and the subject, steps out of that shot (parked under the world for the frame; the next frame poses them
	-- again), so the camera keeps its framing and nobody blocks the hit. Pulling the camera in front of them instead
	-- landed it among the ring of watchers (hero_test v03). Actors don't take raycasts (CanQuery off), so each extra is
	-- an upright body. Only for shots that ask (`solid_extras`, the hero shots).
	-- Cast members too, on a shot framed on one subject (laugh_tax v01, 2026-11-30: a medium on Kai is lensed 17 studs
	-- down his eyeline, so Mira's hair from the victims' row filled the frame; Kai's legs filled Floppy's close-up). Only
	-- the strictly-between test and a tighter lens radius apply to them, so a cast member beside the shot stays in it.
	local PARKED = CFrame.new(0, -4000, 0)
	local function clearExtras(cf: CFrame, aim: Vector3, t: number, subject: string?)
		local lens = cf.Position
		local seg = aim - lens
		local flat = Vector3.new(seg.X, 0, seg.Z)
		local flen = flat.Magnitude
		for name, a in actors do
			local extra = string.sub(name, 1, 4) == "amb_"
			if not a.model.Parent or name == subject or not (extra or subject) then
				continue
			end
			local feet = frameAt(name, t).Position
			local top = feet.Y + (a.height or 5) + 0.4
			local near = Vector3.new(feet.X - lens.X, 0, feet.Z - lens.Z).Magnitude < (if extra then 4.5 else 2.5)
				and lens.Y > feet.Y - 1 and lens.Y < top + 2
			local blocking = false
			if flen > 1e-3 then
				local u = Vector3.new(feet.X - lens.X, 0, feet.Z - lens.Z):Dot(flat) / (flen * flen)
				local q = lens + seg * math.clamp(u, 0, 1)
				-- a head just under the sight line still fills the bottom of a long-lens frame (slug_picks_you v05: the
				-- line to the taller instructor's face cleared Juno's head by a stud, and Juno's hair filled every
				-- close-up of her), so anyone whose head comes within 1.5 studs under it counts
				blocking = u > 0 and u < (if extra then 0.97 else 0.9) and Vector3.new(q.X - feet.X, 0, q.Z - feet.Z).Magnitude < 1.8
					and q.Y > feet.Y - 0.5 and q.Y < top + 1.5
			end
			if near or blocking then
				a.model:PivotTo(PARKED)
			end
		end
	end
	local lastT = -math.huge
	-- The portals' swirls (HubMotion, tag HubPortalSwirl) are emitted on a 10-16 s beat, and Roblox doesn't run
	-- particles far from the camera: a camera that cuts in from across the cavern saw only the centre glow (owner,
	-- 2026-12-01: "not the full spiral glow"). Like the game does when you reach a portal, each cut restarts every
	-- swirl, one already at its peak fading out and one fading in, so they are whole at once (far ones too).
	local lastIndex = 0
	local function restartSwirls()
		for _, e in CollectionService:GetTagged("HubPortalSwirl") do
			local surface = e.Parent
			if e:IsA("ParticleEmitter") and e.Enabled and surface then
				local start = surface:FindFirstChild(e.Name .. "Start")
				e:Clear()
				if start and start:IsA("ParticleEmitter") then
					start:Clear()
					start:Emit(1)
				end
				e:Emit(1)
			end
		end
	end
	-- How much of the 9:16 picture is covered by something right at the lens (0..1): a grid of rays through the frame,
	-- 2.2 studs long, against the actors' parts as boxes (actors don't take raycasts) and the set. Finished videos had
	-- a sleeve or a head of hair over the whole lens for a second at a time (Laugh Tax 11.6 s, Potential Man V03 69 s)
	-- and nothing said so. Takes and previews note it in their manifest; take.py prints it.
	local REACH = 2.2
	local lensFov = 50
	local lensParams = RaycastParams.new()
	lensParams.FilterType = Enum.RaycastFilterType.Exclude
	lensParams.FilterDescendantsInstances = { character }
	local function lensCovered(cf: CFrame): number
		local near = {}
		for _, a in actors do
			if a.model.Parent and (a.model:GetPivot().Position - cf.Position).Magnitude < 14 then
				for _, p in a.model:GetDescendants() do
					if p:IsA("BasePart") and p.Transparency < 0.7
						and (p.Position - cf.Position).Magnitude < REACH + p.Size.Magnitude / 2 then
						table.insert(near, p)
					end
				end
			end
		end
		local tall = math.tan(math.rad(lensFov) / 2)
		local hit, rays = 0, 0
		for r = -3, 3 do
			for c = -2, 2 do
				rays += 1
				local dir = cf:VectorToWorldSpace(Vector3.new(c / 2.5 * tall * 9 / 16, r / 3.5 * tall, -1)).Unit * REACH
				local covered = workspace:Raycast(cf.Position, dir, lensParams) ~= nil
				for _, p in near do
					if covered then
						break
					end
					local o, v, half = p.CFrame:PointToObjectSpace(cf.Position), p.CFrame:VectorToObjectSpace(dir), p.Size / 2
					local t0, t1 = 0, 1
					for _, axis in { "X", "Y", "Z" } do
						if math.abs(v[axis]) < 1e-6 then
							t1 = if math.abs(o[axis]) > half[axis] then -1 else t1
						else
							local u1, u2 = (-half[axis] - o[axis]) / v[axis], (half[axis] - o[axis]) / v[axis]
							t0, t1 = math.max(t0, math.min(u1, u2)), math.min(t1, math.max(u1, u2))
						end
					end
					covered = t0 <= t1
				end
				hit += if covered then 1 else 0
			end
		end
		return hit / rays
	end
	local function frame(t: number): (CFrame, number, number)
		workspace:SetAttribute("FilmClock", worldClock + t)
		-- The game's effect modules run on this (FilmTime); going back in time drops what was born later.
		if t < lastT then
			FilmTime.rewind(t)
		end
		lastT = t
		workspace:SetAttribute("FilmNow", t)
		local speaker = Actors.speakerAt(dialogue, t)
		for _, a in actors do
			Actors.pose(a, t, where, speaker)
		end
		local index, shot = #shots, shots[#shots]
		for i, s in shots do
			if t < s.start + s.duration then
				index, shot = i, s
				break
			end
		end
		local lt = math.clamp(t - shot.start, 0, shot.duration)
		if shot.clock == "output" and shot.duration > 0 then
			-- a camera that keeps moving at the video's pace through slow motion (bullet-time orbits)
			local a, b = warp.outAt(shot.start), warp.outAt(shot.start + shot.duration)
			lt = math.clamp((warp.outAt(t) - a) / math.max(b - a, 1e-6), 0, 1) * shot.duration
		end
		local cf, fov = shot.pose(lt)
		if index ~= lastIndex then
			lastIndex = index
			restartSwirls()
		end
		if shot.subject and not opts.no_unblock then
			cf = clearDecor(unblock(cf, where(shot.subject, t)), where(shot.subject, t))
		end
		if shot.extras then
			-- a moving hero camera has no fixed subject: what it looks at, 18 studs out, so nobody stands between it and
			-- a victim thrown back (hero_test v08: 8 studs left a watcher in front of the knockback)
			clearExtras(cf, if shot.subject then where(shot.subject, t) else cf.Position + cf.LookVector * 18, t, shot.subject)
		end
		cf = accents(t, cf)
		workspace:SetAttribute("FilmNow", t)
		FilmTime.step(t)
		fov = fov or 50
		local plain = cf
		lensAt, lensFov = plain.Position, fov
		if portrait then
			cf, fov = Cameras.portrait(cf, fov)
		end
		-- Roblox draws detail around Camera.Focus: left at the player, distant set pieces and small actors
		-- drop to low detail or vanish. Focus goes on what the shot looks at.
		lock = { cf = cf, fov = fov, focus = CFrame.new(plain.Position + plain.LookVector * 8) }
		camera.CameraType = Enum.CameraType.Scriptable
		camera.CFrame, camera.FieldOfView, camera.Focus = lock.cf, lock.fov, lock.focus
		return plain, fov, index
	end
	-- Re-applied after every other render step, so no game camera script can move the shot mid-frame.
	RunService:BindToRenderStep("SlugshotSceneCamera", Enum.RenderPriority.Last.Value + 50, function()
		if lock then
			camera.CameraType = Enum.CameraType.Scriptable
			camera.CFrame, camera.FieldOfView, camera.Focus = lock.cf, lock.fov, lock.focus
		end
	end)

	-- Cues fire once as the clock passes them; the VFX burst is the runner's placeholder (real effects come
	-- from the game or the edit). Sounds here are for preview only: the edit owns the final mix.
	local fired = 0
	local function cues(t: number, manifest: any)
		while fired < #events and events[fired + 1].time <= t do
			fired += 1
			local b = events[fired]
			if b.marker then
				table.insert(manifest.cues, { type = "marker", name = b.marker, elapsed = b.time, at = now() })
			else
				local c = b.cue
				table.insert(manifest.cues, { type = c.type, name = c.name or c.effect or c.sound, elapsed = b.time, at = now() })
				local host = c.actor and actors[c.actor] and actors[c.actor].model
				if c.type == "vfx" and host then
					local p = Instance.new("Part")
					p.Anchored, p.CanCollide, p.Transparency, p.Size = true, false, 1, Vector3.one * 0.2
					p.CFrame = host:GetPivot()
					p.Parent = stage
					local emitter = Instance.new("ParticleEmitter")
					emitter.Rate = 0
					emitter.Speed = NumberRange.new(c.speed or 8)
					emitter.Lifetime = NumberRange.new(0.4, 0.8)
					emitter.Color = ColorSequence.new(Color3.fromRGB(255, 210, 63))
					emitter.TimeScale = manifest.time_scale or 1
					emitter.Parent = p
					emitter:Emit(c.count or 24)
				elseif c.type == "sound" and not manifest.silent then
					local s = library.sounds[c.sound]
					if s then
						local snd = Instance.new("Sound")
						snd.SoundId, snd.Volume, snd.Parent = s.id, c.volume or s.volume or 0.6, stage
						snd:Play()
					end
				end
			end
		end
	end

	-- The lobby's grove residents are animated by the game on real time: in a held film frame they race ahead
	-- (owner, 2026-11-25: background slugs "jumping really fast"). They leave the world for the take; a scene
	-- that wants background life places its own slug actors, which follow scene time. `world.grove = "keep"`
	-- keeps them (real-time previews only).
	local grove = workspace:FindFirstChild("HubArt") and workspace.HubArt:FindFirstChild("GroveSlugs")
	local groveParent = grove and grove.Parent
	if grove and not (spec.world and spec.world.grove == "keep") then
		grove.Parent = nil
	end
	local restoreLook = applyLook(spec.look)
	local restoreUi = Reel.Stage.clear({ keep = { "SS_FrameStamp" } })
	-- The filming client's avatar must stay in the world (the lobby's client presentation, lighting included,
	-- follows it), so it is parked under the set, invisible and casting no shadow. Under, not beside: the game's
	-- client draws the blaster holster on the avatar's back outside the character model, and its ink showed as
	-- black blobs behind the slugs (owner, 2026-11-25: "black circles" in the opener).
	local hidden = {}
	local parkedAt = character and character:GetPivot()
	if character then
		local root = character:FindFirstChild("HumanoidRootPart") :: BasePart?
		for _, d in character:GetDescendants() do
			if d:IsA("BasePart") then
				table.insert(hidden, { d, d.Transparency, d.CastShadow })
				d.Transparency, d.CastShadow = 1, false
			elseif d:IsA("Decal") then
				table.insert(hidden, { d, d.Transparency })
				d.Transparency = 1
			end
		end
		if root then
			table.insert(hidden, { root, root.Transparency, root.CastShadow, root.Anchored })
			root.Anchored = true
		end
		character:PivotTo(origin * CFrame.new(0, -40, 0))
	end
	local function destroy()
		RunService:UnbindFromRenderStep("SlugshotSceneCamera")
		workspace:SetAttribute("FilmClock", nil)
		workspace:SetAttribute("FilmTimeScale", nil)
		Shots.setPace(1)
		workspace:SetAttribute("FilmNow", nil)
		FilmTime.clear()
		if grove and groveParent and grove.Parent == nil then
			grove.Parent = groveParent
		end
		restoreUi()
		restoreLook()
		for _, h in hidden do
			h[1].Transparency = h[2]
			if h[3] ~= nil then
				h[1].CastShadow = h[3]
			end
			if h[4] ~= nil then
				h[1].Anchored = h[4]
			end
		end
		if character and parkedAt then
			character:PivotTo(parkedAt)
		end
		destroySet()
		grade:Destroy()
		stage:Destroy()
		camera.CameraType = Enum.CameraType.Custom
		camera.FieldOfView = 70
	end

	return {
		spec = spec, duration = total, frame = frame, cues = cues, destroy = destroy, shots = shots,
		dialogue = dialogue, actors = actors, warp = warp, lensCovered = lensCovered,
	}
end

local function newManifest(spec: any, take: string, mode: string): any
	return {
		scene = spec.id, take = take, truth = spec.truth, format = spec.format, mode = mode,
		dialogue = spec._dialogue and spec._dialogue.id or nil,
		marks = {}, cues = {}, camera = {}, started_ms = now(),
	}
end

-- Notes any stretch where a quarter of the picture or more is covered at the lens, in scene seconds.
local COVERED = 0.25
local function checkLens(st: any, manifest: any, t: number, cf: CFrame, shot: number)
	local share = st.lensCovered(cf)
	manifest.covered = manifest.covered or {}
	local last = manifest.covered[#manifest.covered]
	if share < COVERED then
		if last then
			last.open = nil
		end
	elseif last and last.open and last.shot == shot then
		last["until"], last.share = t, math.max(last.share, share)
	else
		table.insert(manifest.covered, { shot = shot, from = t, ["until"] = t, share = share, open = true })
	end
end

local function sample(manifest: any, t: number, cf: CFrame)
	table.insert(manifest.camera, { t = t, elapsed = t, pos = { cf.X, cf.Y, cf.Z }, look = { cf.LookVector.X, cf.LookVector.Y, cf.LookVector.Z } })
end

-- Real-time preview: wall clock x speed. Frame drops skip time but never change what any moment looks like.
function Scene.run(id: string, options: any?): any
	Scene.clear() -- a standing still would be filmed too (see Scene.film)
	local opts = options or {}
	local st = Scene.prepare(id, { portrait = opts.portrait, seed = opts.seed, layer = opts.layer })
	local takeName = opts.take or `{st.spec.id}_{os.date("!%Y%m%dT%H%M%S")}`
	local manifest = newManifest(st.spec, takeName, "realtime")
	manifest.silent = opts.silent
	local speed = opts.speed or 1
	local ok, err = pcall(function()
		local t0 = os.clock()
		local lastShot, nextSample, rendered = 0, 0, 0
		table.insert(manifest.marks, { kind = "start", shot = 1, elapsed = 0, at = now() })
		while true do
			local out = (os.clock() - t0) * speed
			if out >= st.warp.duration then
				break
			end
			local t = st.warp.sceneAt(out)
			local cf, _, shot = st.frame(t)
			if shot ~= lastShot and lastShot ~= 0 then
				table.insert(manifest.marks, { kind = "cut", shot = shot, elapsed = st.shots[shot].start, at = now() })
			end
			lastShot = shot
			st.cues(t, manifest)
			if t >= nextSample then
				sample(manifest, nextSample, select(1, st.frame(nextSample)))
				nextSample += st.spec.capture and st.spec.capture.sample or 0.5
			end
			rendered += 1
			if rendered % 8 == 0 then
				checkLens(st, manifest, t, cf, shot)
			end
			RunService.RenderStepped:Wait()
		end
		table.insert(manifest.marks, { kind = "end", shot = #st.shots, elapsed = st.duration, at = now() })
	end)
	st.destroy()
	manifest.ended_ms = now()
	manifest.completed = ok
	manifest.error = if ok then nil else tostring(err)
	return manifest
end

-- Frame index stamp: `bits` squares down the left edge of the viewport (white = 1), outside the portrait crop.
local STAMP = { x = 6, y = 40, size = 22, gap = 6, bits = 13 }

local function mountStamp(): (ScreenGui, { Frame })
	local gui = Instance.new("ScreenGui")
	gui.Name = "SS_FrameStamp"
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 1000
	local squares = {}
	for i = 1, STAMP.bits + 2 do
		local f = Instance.new("Frame")
		f.BorderSizePixel = 0
		f.Size = UDim2.fromOffset(STAMP.size, STAMP.size)
		f.Position = UDim2.fromOffset(STAMP.x, STAMP.y + (i - 1) * (STAMP.size + STAMP.gap))
		f.Parent = gui
		squares[i] = f
	end
	-- the first two squares are references: always white, then always black
	squares[1].BackgroundColor3 = Color3.new(1, 1, 1)
	squares[2].BackgroundColor3 = Color3.new(0, 0, 0)
	-- Calibration: a full-viewport magenta card at the start of a take, so a recording of the whole Studio window
	-- (tools/rec.py) can be cropped to exactly the viewport.
	local card = Instance.new("Frame")
	card.Name = "Calibration"
	card.BorderSizePixel = 0
	card.Size = UDim2.fromScale(1, 1)
	card.BackgroundColor3 = Color3.fromRGB(255, 0, 255)
	card.ZIndex = 0
	card.Visible = false
	card.Parent = gui
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	return gui, squares
end

local function stamp(squares: { Frame }, index: number)
	for b = 0, STAMP.bits - 1 do
		local on = bit32.band(bit32.rshift(index, b), 1) == 1
		squares[b + 3].BackgroundColor3 = if on then Color3.new(1, 1, 1) else Color3.new(0, 0, 0)
	end
end

-- Frame-stepped filming. Holds scene frame i (t = i/30) for `hold` rendered frames, stamped with i. A pre-roll
-- of frame 0 and a post-roll of the last frame give the recorder room to start and stop. Particle emitters in
-- the world are slowed to match, so ambient motion keeps its real speed in the finished video.
-- The lobby is ready to film when its solid art is built (the game's HubArt marks that with workspace.HubSolidParts,
-- about two minutes after play starts; takes started earlier filmed walls appearing mid-shot, seen as dark-to-light
-- flashes: owner, 2026-11-26) and the joining screen has finished (workspace.LobbyArrivalSeconds; it covers the view and
-- turns the camera round the whole lobby first). Waits for both, at most 4 minutes; returns whether the art was built
-- and how long it waited.
local function lobbyReady(): (boolean, number)
	local from = os.clock()
	local scripts = Players.LocalPlayer:FindFirstChild("PlayerScripts")
	local function arriving(): boolean
		return workspace:GetAttribute("LobbyArrivalSeconds") == nil and scripts ~= nil
			and scripts:FindFirstChild("LobbyArrival", true) ~= nil
	end
	while workspace:FindFirstChild("HubArt") and os.clock() - from < 240
		and (workspace:GetAttribute("HubSolidParts") == nil or arriving()) do
		task.wait(0.5)
	end
	return workspace:GetAttribute("HubSolidParts") ~= nil, math.floor((os.clock() - from) * 10) / 10
end

-- The lobby drops to Low detail by itself when it renders under 24 fps for 15 s, which a frame-stepped take always
-- does: no glows, bloom or sparkle, switched off partway through. A take holds High; the returned function puts back
-- whatever was set before.
local function fullDetail(): () -> ()
	local before = workspace:GetAttribute("HubReduceDetail")
	workspace:SetAttribute("HubReduceDetail", false)
	return function()
		workspace:SetAttribute("HubReduceDetail", before)
	end
end

-- The place as it stands, for the tools' offline copies: `ss roblox survey` explains the round trip.
function Scene.survey(): string
	local built = lobbyReady()
	assert(built, "the lobby's solid art never finished building; its floors can't be read yet")
	return Survey.json(library)
end

function Scene.film(id: string, options: any?): any
	-- A still left standing (Scene.still) stays in the world until cleared: filmed after one, its posed actors
	-- appeared as doubles (living plaza demo, 2026-11-27: a second Raf floating behind the real one).
	Scene.clear()
	local opts = options or {}
	local hold = opts.hold or 4
	-- Resolution guard (owner rule: native-resolution masters). The rolled 9:16 frame is the viewport's height wide
	-- and 16/9 of it tall; a viewport under 1000 px high (Studio not maximised) would mean upscaled footage.
	local vp = workspace.CurrentCamera.ViewportSize
	assert(opts.allow_small or (vp.Y >= 1000 and vp.X >= vp.Y * 16 / 9),
		`viewport {math.floor(vp.X)}x{math.floor(vp.Y)} is too small for native 1080x1920: maximise the Studio window`)
	-- Studio's Automatic graphics quality drops lamps, glows and sparkles when the frame rate dips, so passes of
	-- one take lit the slugs differently and the decoded video flickered between them (owner, 2026-11-25:
	-- shadows "jittering, cut"). Takes render at the top quality level and restore the owner's setting after.
	-- (Settable when the take is started from Studio MCP; a game script can't, and then this is a no-op.)
	-- The frame-rate manager and distance-based mesh detail also change what is drawn while a take renders slowly:
	-- frames came out softer at random, worst on close-ups (owner, 2026-11-26: "randomly everything goes blurry").
	local built, waited = lobbyReady()
	local restoreDetail = fullDetail()
	local quality, frm, meshDetail = nil, nil, nil
	pcall(function()
		quality = settings().Rendering.QualityLevel
		settings().Rendering.QualityLevel = Enum.QualityLevel.Level21
		frm = settings().Rendering.FrameRateManager
		settings().Rendering.FrameRateManager = Enum.FramerateManagerMode.Off
		meshDetail = settings().Rendering.MeshPartDetailLevel
		settings().Rendering.MeshPartDetailLevel = Enum.MeshPartDetailLevel.Level04
	end)
	local st = Scene.prepare(id, { portrait = opts.portrait ~= false, seed = opts.seed, layer = opts.layer })
	local takeName = opts.take or `{st.spec.id}_{os.date("!%Y%m%dT%H%M%S")}`
	local manifest = newManifest(st.spec, takeName, "film")
	manifest.quality = if quality then "Level21" else "unlocked"
	manifest.silent = true
	manifest.hub_built, manifest.hub_wait_s = built, waited
	local warp = st.warp
	local frames = math.ceil(warp.duration * Scene.FPS)
	local gui, squares = mountStamp()
	local camera = workspace.CurrentCamera

	-- measure the render rate during the pre-roll to slow the world's particles to scene time
	local slowed = {}
	local portalSwirls = {}
	-- A chunk or patch pass films frames first..last; earlier frames are posed instantly (not filmed) so any
	-- eased state reaches frame `first` exactly as in a full pass.
	local first = math.clamp(opts.first or 0, 0, frames - 1)
	local last = math.clamp(opts.last or frames - 1, first, frames - 1)
	manifest.first, manifest.last = first, last
	local ok, err = pcall(function()
		-- The portal surface pulses on FilmClock. Its extra swirl layers are emitted on real time,
		-- so their bloom disagrees between a full take and a patch at the same scene frame.
		for _, swirl in CollectionService:GetTagged("HubPortalSwirl") do
			if swirl:IsA("ParticleEmitter") and swirl.Parent then
				portalSwirls[swirl] = swirl.Enabled
				swirl.Enabled = false
				swirl:Clear()
				local startup = swirl.Parent:FindFirstChild(swirl.Name .. "Start")
				if startup and startup:IsA("ParticleEmitter") then
					startup:Clear()
				end
			end
		end
		-- Warm-up: a take started soon after play began filmed the cavern while its textures were still loading,
		-- so the background brightened over the first seconds and frames mixed from a later pass flashed between
		-- dark and light (owner, 2026-11-26). Load what the take shows, then look through every shot once so the
		-- renderer has it all resident before frame `first` is filmed. (frame(t) is pure; no cues fire here.)
		local warm = os.clock()
		-- Bounded: PreloadAsync never returned while Studio's own TexturePack uploads were failing (HTTP 429), and the
		-- take sat in it for 6+ minutes (2026-11-26). The look-through and queue drain below still settle assets.
		local preloaded = false
		task.spawn(function()
			pcall(function()
				game:GetService("ContentProvider"):PreloadAsync({ workspace })
			end)
			preloaded = true
		end)
		local p0 = os.clock()
		while not preloaded and os.clock() - p0 < 45 do
			task.wait(0.5)
		end
		manifest.preload_complete = preloaded
		for _, s in st.shots do
			for _, k in { 0, 0.5, 0.95 } do
				st.frame(s.start + s.duration * k)
				for _ = 1, 10 do
					RunService.RenderStepped:Wait()
				end
			end
		end
		while game:GetService("ContentProvider").RequestQueueSize > 0 and os.clock() - warm < 30 do
			RunService.RenderStepped:Wait()
		end
		manifest.warmup_s = math.floor((os.clock() - warm) * 10) / 10
		for i = 0, first do
			st.frame(warp.sceneAt(i / Scene.FPS))
			st.cues(warp.sceneAt(i / Scene.FPS), manifest)
		end
		local card = gui:FindFirstChild("Calibration")
		if card then
			card.Visible = true
			task.wait(0.6)
			card.Visible = false
		end
		stamp(squares, first)
		local c0, n = os.clock(), 0
		while os.clock() - c0 < (opts.preroll or 2) do
			RunService.RenderStepped:Wait()
			n += 1
		end
		local fps = n / (os.clock() - c0)
		local scale = math.clamp(fps / (Scene.FPS * hold), 0.05, 1)
		manifest.render_fps, manifest.time_scale = fps, scale
		-- Real-time motion scripts that honour a TimeScale attribute (the game's transformed slug forms) slow to match.
		workspace:SetAttribute("FilmTimeScale", scale)
		for _, e in workspace:GetDescendants() do
			if e:IsA("ParticleEmitter") then
				table.insert(slowed, { e, e.TimeScale })
				e.TimeScale = e.TimeScale * scale
			end
		end
		-- Real-time motion (the game's form motion scripts, particles) advances one frame's worth of scene time on the
		-- first render of each held frame and is frozen for the rest of the hold, which are the only renders stamped:
		-- every copy the decoder can pick shows the same moment. Running through the whole hold, the sharpest copy it
		-- kept could be anywhere within a frame's motion, a visible stutter, worst in slow motion (owner, 2026-11-30:
		-- the slowdown "feels choppy ... you can see the frames"). In slow motion the advance shrinks by the rate.
		local pace = -1
		local function paceTo(k: number)
			if k ~= pace then
				pace = k
				workspace:SetAttribute("FilmTimeScale", k)
				Shots.setPace(k)
				for _, s in slowed do
					if s[1].Parent then
						s[1].TimeScale = s[2] * k
					end
				end
			end
		end
		table.insert(manifest.marks, { kind = "start", shot = 1, elapsed = 0, at = now() })
		local lastShot = 1
		for i = first, last do
			local t = warp.sceneAt(i / Scene.FPS)
			local cf, _, shot = st.frame(t)
			st.cues(t, manifest)
			stamp(squares, i)
			if shot ~= lastShot then
				table.insert(manifest.marks, { kind = "cut", shot = shot, elapsed = st.shots[shot].start, at = now() })
				lastShot = shot
				-- A new view's textures stream in over a few frames: clothing showed blocky for the first frames after
				-- a cut (owner, 2026-11-26: "randomly everything goes blurry ... maybe when there's a cut"). Render it
				-- unstamped (the decoder skips unstamped frames) until they have loaded.
				squares[1].BackgroundColor3 = Color3.new(0, 0, 0)
				for _ = 1, opts.settle or 24 do
					RunService.RenderStepped:Wait()
				end
				squares[1].BackgroundColor3 = Color3.new(1, 1, 1)
			end
			if i % 15 == 0 then
				sample(manifest, t, cf)
			end
			if i % 4 == 0 then
				checkLens(st, manifest, t, cf, shot)
			end
			squares[1].BackgroundColor3 = Color3.new(0, 0, 0) -- unstamped while the motion advances
			paceTo(scale * hold * warp.rateAt(t)) -- one frame of scene time over one render
			RunService.RenderStepped:Wait()
			paceTo(0)
			RunService.RenderStepped:Wait()
			squares[1].BackgroundColor3 = Color3.new(1, 1, 1)
			for _ = 3, math.max(hold, 3) do
				RunService.RenderStepped:Wait()
			end
		end
		table.insert(manifest.marks, { kind = "end", shot = #st.shots, elapsed = st.duration, at = now() })
		task.wait(opts.postroll or 1)
	end)
	for _, s in slowed do
		if s[1].Parent then
			s[1].TimeScale = s[2]
		end
	end
	for swirl, enabled in portalSwirls do
		if swirl.Parent then
			swirl.Enabled = enabled
		end
	end
	manifest.viewport = { camera.ViewportSize.X, camera.ViewportSize.Y }
	manifest.stamp = STAMP
	manifest.frames, manifest.fps, manifest.hold, manifest.portrait = frames, Scene.FPS, hold, opts.portrait ~= false
	manifest.layer = opts.layer
	-- Video time: the slow segments (take.py warp adds their extra seconds of silence to the dialogue) and the
	-- split shots' frame ranges (take.py split composites the "b" pass into them).
	manifest.duration_out = warp.duration
	manifest.warp = {}
	for _, w in warp.segments do
		table.insert(manifest.warp, { from = w.from, ["until"] = w["until"], rate = w.rate, ramp = w.ramp, extra = w.extra,
			out_from = warp.outAt(w.from) })
	end
	manifest.splits = {}
	for i, s in st.spec.shots do
		if s.preset == "split" then
			local sh = st.shots[i]
			table.insert(manifest.splits, { shot = i, first = math.floor(warp.outAt(sh.start) * Scene.FPS + 0.5),
				last = math.floor(warp.outAt(sh.start + sh.duration) * Scene.FPS + 0.5) - 1,
				open = s.open or 0.3, close = s.close or 0.3, slant = s.slant or 0.05, divider = s.divider })
		end
	end
	gui:Destroy()
	st.destroy()
	restoreDetail()
	if quality then
		pcall(function()
			settings().Rendering.QualityLevel = quality
			settings().Rendering.FrameRateManager = frm
			settings().Rendering.MeshPartDetailLevel = meshDetail
		end)
	end
	manifest.ended_ms = now()
	manifest.completed = ok
	manifest.error = if ok then nil else tostring(err)
	return manifest
end

-- Live filming: the take plays in real time while every render is stamped with its 30 fps output index, so
-- `take.py film` decodes it like a frame-stepped take. For scenes whose life is the world's own motion (the lobby tour,
-- owner 2026-12-01: "the waterfall's jittering ... even the sparkles and the mist"): the lobby's client scripts run on
-- os.clock and real dt and ignore FilmTimeScale, so a frame-stepped take, crawling at a quarter speed, caught them
-- after uneven slices of real time. Live, they move at their own speed and render continuously. No slow motion.
function Scene.live(id: string, options: any?): any
	Scene.clear()
	local opts = options or {}
	local vp = workspace.CurrentCamera.ViewportSize
	assert(opts.allow_small or (vp.Y >= 1000 and vp.X >= vp.Y * 16 / 9),
		`viewport {math.floor(vp.X)}x{math.floor(vp.Y)} is too small for native 1080x1920: maximise the Studio window`)
	local built, waited = lobbyReady()
	local restoreDetail = fullDetail()
	local quality, frm, meshDetail = nil, nil, nil
	pcall(function()
		quality = settings().Rendering.QualityLevel
		settings().Rendering.QualityLevel = Enum.QualityLevel.Level21
		frm = settings().Rendering.FrameRateManager
		settings().Rendering.FrameRateManager = Enum.FramerateManagerMode.Off
		meshDetail = settings().Rendering.MeshPartDetailLevel
		settings().Rendering.MeshPartDetailLevel = Enum.MeshPartDetailLevel.Level04
	end)
	local st = Scene.prepare(id, { portrait = opts.portrait ~= false, seed = opts.seed })
	local manifest = newManifest(st.spec, opts.take or `{st.spec.id}_{os.date("!%Y%m%dT%H%M%S")}`, "live")
	manifest.silent = true
	manifest.hub_built, manifest.hub_wait_s = built, waited
	assert(#st.warp.segments == 0, "Scene.live plays in real time: a take with slow motion needs Scene.film")
	local frames = math.ceil(st.warp.duration * Scene.FPS)
	local gui, squares = mountStamp()
	local ok, err = pcall(function()
		-- warm-up as Scene.film: the hub built, then every shot looked through once so its textures are resident
		local warm = os.clock()
		for _, s in st.shots do
			for _, k in { 0, 0.5, 0.95 } do
				st.frame(s.start + s.duration * k)
				for _ = 1, 10 do
					RunService.RenderStepped:Wait()
				end
			end
		end
		manifest.warmup_s = math.floor((os.clock() - warm) * 10) / 10
		st.frame(0)
		local card = gui:FindFirstChild("Calibration")
		if card then
			card.Visible = true
			task.wait(0.6)
			card.Visible = false
		end
		stamp(squares, 0)
		task.wait(opts.preroll or 1)
		local t0, rendered = os.clock(), 0
		local lastShot, nextSample = 0, 0
		table.insert(manifest.marks, { kind = "start", shot = 1, elapsed = 0, at = now() })
		while true do
			local out = os.clock() - t0
			if out >= st.warp.duration then
				break
			end
			local cf, _, shot = st.frame(out)
			st.cues(out, manifest)
			stamp(squares, math.min(frames - 1, math.floor(out * Scene.FPS)))
			if shot ~= lastShot and lastShot ~= 0 then
				table.insert(manifest.marks, { kind = "cut", shot = shot, elapsed = st.shots[shot].start, at = now() })
			end
			lastShot = shot
			if out >= nextSample then
				sample(manifest, out, cf)
				nextSample += 0.5
			end
			if rendered % 8 == 0 then
				checkLens(st, manifest, out, cf, shot)
			end
			rendered += 1
			RunService.RenderStepped:Wait()
		end
		manifest.render_fps = rendered / math.max(os.clock() - t0, 1e-3)
		table.insert(manifest.marks, { kind = "end", shot = #st.shots, elapsed = st.duration, at = now() })
		stamp(squares, frames - 1)
		task.wait(opts.postroll or 1)
	end)
	manifest.viewport = { workspace.CurrentCamera.ViewportSize.X, workspace.CurrentCamera.ViewportSize.Y }
	manifest.stamp = STAMP
	manifest.frames, manifest.fps, manifest.hold, manifest.portrait = frames, Scene.FPS, 1, opts.portrait ~= false
	manifest.first, manifest.last = 0, frames - 1
	manifest.duration_out, manifest.warp, manifest.splits = st.warp.duration, {}, {}
	manifest.quality = if quality then "Level21" else "unlocked"
	gui:Destroy()
	st.destroy()
	restoreDetail()
	if quality then
		pcall(function()
			settings().Rendering.QualityLevel = quality
			settings().Rendering.FrameRateManager = frm
			settings().Rendering.MeshPartDetailLevel = meshDetail
		end)
	end
	manifest.ended_ms = now()
	manifest.completed = ok
	manifest.error = if ok then nil else tostring(err)
	return manifest
end

-- Pose at t (frames 0..t are run in order so eased state matches a filmed take) and leave the scene standing
-- until Scene.clear(); returns the camera CFrame for a screenshot.
local standing = nil
function Scene.still(id: string, t: number, options: any?): string
	Scene.clear()
	local opts = options or {}
	standing = Scene.prepare(id, { portrait = opts.portrait, seed = opts.seed, layer = opts.layer })
	local cf, fov
	for i = 0, math.floor(t * Scene.FPS) do
		cf, fov = standing.frame(i / Scene.FPS)
	end
	cf, fov = standing.frame(t)
	local look = cf.Position + cf.LookVector * 10
	return HttpService:JSONEncode({ t = t, fov = fov, pos = { cf.X, cf.Y, cf.Z }, look = { look.X, look.Y, look.Z } })
end

function Scene.clear()
	if standing then
		standing.destroy()
		standing = nil
	end
end

-- Non-blocking start for tools that can't wait (Studio MCP): the result lands in _G.SlugshotTake.
function Scene.start(mode: string, id: string, options: any?)
	_G.SlugshotTake = { running = true }
	task.spawn(function()
		local m = if mode == "film" then Scene.film(id, options)
			elseif mode == "live" then Scene.live(id, options)
			else Scene.run(id, options)
		_G.SlugshotTake = { running = false, json = HttpService:JSONEncode(m) }
	end)
end

function Scene.runJson(id: string, options: any?): string
	return HttpService:JSONEncode(Scene.run(id, options))
end

function Scene.filmJson(id: string, options: any?): string
	return HttpService:JSONEncode(Scene.film(id, options))
end

return Scene
