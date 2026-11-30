--!nonstrict
-- Slug shots for human actors (owner, 2026-11-26: a shot should be "the slug actually shooting and transforming ... a
-- special moment", not a generic gunshot). A `shoot` beat with `slug` launches that species from the actor's blaster
-- muzzle at `target` and plays the game's own transformation presentation (PlayerScripts.Combat.SlugTransformation:
-- twirl in a glow, swap to <Slug>Transformed, grow in, then a hit that turns it back). Floppy never transforms
-- (docs/game-truth.md): he flies as himself and tumbles.
--
-- The game's module keeps a little state per shot (the swap, its ending clock). To stay a function of scene time, a
-- shot is rebuilt and replayed in 1/480 s steps from its launch whenever time runs backwards (a still, a patch pass).
-- Steps that fine keep the twirl and transformation smooth in slow motion (a 1/30 s step showed each pose for
-- several frames at a quarter speed).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shots = {}
local FilmTime = require(ReplicatedStorage:WaitForChild("SlugshotMarketing"):WaitForChild("FilmTime"))
local Actors = require(script.Parent.Actors) -- the flying Floppy's face (Actors.flightMood); Actors needs nothing here

-- Steps fine enough that slow motion advances the slug evenly from frame to frame: at a quarter speed 1/480 s steps
-- were 3 or 4 per filmed frame, a visible stutter (owner, 2026-11-30: the slowdown "feels choppy").
local STEP = 1 / 1920
local SPEED = 42 -- studs per second of flight (the game's shots are faster; staged shots are slowed to read)

local transformation = nil
local function module()
	if transformation == nil then
		local combat = Players.LocalPlayer:WaitForChild("PlayerScripts"):WaitForChild("Combat", 20)
		local m = combat and combat:FindFirstChild("SlugTransformation")
		transformation = if m then require(m) else false
		if transformation then
			transformation.timeScale = 1 -- staged steps are already in scene time
		end
	end
	return transformation or nil
end

local function client(name: string): any?
	local combat = Players.LocalPlayer.PlayerScripts:FindFirstChild("Combat")
	local m = combat and combat:FindFirstChild(name)
	local ok, v = pcall(function()
		return require(m)
	end)
	return if ok then v else nil
end

local recoveryModule = nil
local function recovery(): any
	recoveryModule = recoveryModule or client("FloppyRecovery")
	return recoveryModule
end

local function styleGlow(species: string): Color3
	local styles = client("TransformationStyles")
	local ok, s = pcall(function()
		return styles.of(species).glow
	end)
	return if ok and typeof(s) == "Color3" then s else Color3.fromRGB(255, 226, 150)
end

-- The game's landing (SlugVisuals.land): ImpactFx's contact sweep and chips in the slug's style, the transformed form's
-- "hit" ending, then FloppyRecovery: the base slug falls, wriggles, hops and burrows into the floor (owner,
-- 2026-11-26: "the same impact mechanics ... the same digging mechanics", not a re-creation).
local function contactCue(s: any, at: Vector3, normal: Vector3)
	local fx, styles = client("ImpactFx"), client("TransformationStyles")
	if not (fx and styles) then
		return
	end
	local style = styles.of(s.species)
	local impact = style.impact or styles.DefaultImpact
	if s.punch then
		-- Shove Punch lands as the game lands it (SlugVisuals.land): the red-orange sweep with rock chips, then the
		-- meteor fist's clap (RammstonePunchFx, on film time in the marketing build)
		local punchFx = client("RammstonePunchFx")
		fx.contact(at, normal, s.way * s.speed, impact.burst * 0.77, Color3.fromRGB(240, 55, 12), impact.debris,
			punchFx and punchFx.rock or nil)
		if punchFx then
			punchFx.impact(at, normal, s.way * s.speed, nil, false)
		end
		return
	end
	fx.contact(at, normal, s.way * s.speed, impact.burst, style.glow, impact.debris, nil)
end

-- Shove Punch's act (the game's RammstoneMotion: rear up, coil, a lunging right hook that stops dead in the target and
-- drives through). The motion keeps its own frame-time clock, so a take poses it through its review hook, ReviewTime
-- (seconds into the act, contact at PUNCH_HIT), from scene time: exact in every pass and slowed by slow motion.
local PUNCH_HIT = (10 - 1) / 24 -- RammstoneMotion HIT
local HOOK_STOP = 0.07 -- RammstoneMotion HOOK_STOP: the fist stops dead in the target, then drives on
local function punchTime(s: any, tau: number): number?
	local after = tau - s.flight
	if after < -PUNCH_HIT then
		return nil
	elseif after <= 0 then
		return PUNCH_HIT + after
	end
	return PUNCH_HIT + math.min(after, HOOK_STOP) * 0.2 + math.max(after - HOOK_STOP, 0) * 1.35
end

local function slugSize(species: string): number
	local ok, size = pcall(function()
		return require(ReplicatedStorage:WaitForChild("Combat")).Slugs[species].Size
	end)
	return if ok and type(size) == "number" then size else 1
end

-- How far a transformed form's nose reaches ahead of its middle at flying size: the game puts the nose on the hit point
-- (Transformation.contact: 0.42 of the form's length), so a form flying its middle down the path to the body's surface
-- had its head inside the person (owner, 2026-11-30: Burpy "goes through the body"). Floppy flies as himself: 0.
local reaches = {}
local function formReach(species: string): number
	if species == "Floppy" then
		return 0
	end
	if reaches[species] == nil then
		local ok, reach = pcall(function()
			local template = ReplicatedStorage:WaitForChild("CombatAssets"):FindFirstChild(species .. "Transformed")
			local style = client("TransformationStyles").of(species)
			return template:GetExtentsSize().Z * style.formScale * 0.42
		end)
		reaches[species] = if ok and type(reach) == "number" then reach else 0
	end
	return reaches[species]
end

-- A shot's plan: launch time, path and flight time. `muzzle(t)` gives the blaster muzzle's world position.
function Shots.plan(b: any, muzzleAt: (number) -> Vector3, where: any): any
	local from = muzzleAt(b.time)
	local to = where(b.target, b.time)
	-- `stop` (studs): a hit on a person lands on the body's surface, not at the target point inside it, as the game's
	-- own hit does (owner, 2026-11-30: slugs went "through the body ... Floppy goes through the body entirely")
	if b.stop and (to - from).Magnitude > b.stop + 1 then
		to -= (to - from).Unit * b.stop
	end
	-- the contact stays on the surface; a transformed form's middle stops its nose's length short of it
	local hitAt = to
	local reach = if b.stop then formReach(b.slug) else 0
	if reach > 0 and (to - from).Magnitude > reach + 1 then
		to -= (to - from).Unit * reach
	end
	local length = (to - from).Magnitude
	-- `flight` (seconds) fixes when the slug lands, whatever the distance: hero shots (tools/hero.py) time their slow
	-- motion, flash and cuts to the hit at build time, so the speed follows from it
	local speed = if b.flight then length / math.max(b.flight, 0.05) else b.speed or SPEED
	return {
		t = b.time, species = b.slug, from = from, to = to, hitAt = hitAt, way = (to - from).Unit,
		flight = b.flight or math.max(length / speed, 0.25), arc = b.arc or 0.06 * length, speed = speed,
		glow = styleGlow(b.slug), live = nil, wisps = b.wisps ~= false, mood = b.mood,
		punch = b.ability == "shove_punch" and b.slug == "Rammstone", onBody = b.victim ~= nil,
	}
end

local function pathAt(s: any, u: number): CFrame
	local p = s.from:Lerp(s.to, u) + Vector3.new(0, s.arc * 4 * u * (1 - u), 0)
	local q = s.from:Lerp(s.to, math.min(u + 0.02, 1)) + Vector3.new(0, s.arc * 4 * (u + 0.02) * (1 - u - 0.02), 0)
	return CFrame.lookAt(p, if (q - p).Magnitude > 1e-3 then q else p + s.way)
end

-- Speed wisps (owner, 2026-11-30: "wisps of wind ... pulling back ... how bullets look when you shoot them"): thin
-- streaks of air round the flying slug, each peeling off its body, sliding back and flaring out as it fades, then
-- starting again. Pure in tau (seconds since launch), so every pass matches, and slow motion slows them with the slug.
-- Beams between two attachments, each attachment's X axis turned outward so the streak bows away from the body.
local WISPS = 7
local function newWisps(s: any, parent: Instance): any
	local holder = Instance.new("Part")
	holder.Name = "SS_wisps"
	holder.Anchored, holder.CanCollide, holder.CanQuery, holder.CanTouch, holder.CastShadow = true, false, false, false, false
	holder.Transparency, holder.Size, holder.CFrame = 1, Vector3.one * 0.1, CFrame.new(s.from)
	local tint = Color3.new(1, 1, 1):Lerp(s.glow, 0.3)
	local list = {}
	for i = 1, WISPS do
		local a0, a1 = Instance.new("Attachment"), Instance.new("Attachment")
		a0.Parent, a1.Parent = holder, holder
		local beam = Instance.new("Beam")
		beam.Attachment0, beam.Attachment1 = a0, a1
		beam.FaceCamera, beam.Segments, beam.LightEmission, beam.LightInfluence = true, 10, 0.6, 0
		beam.Color = ColorSequence.new(Color3.new(1, 1, 1), tint)
		beam.CurveSize0, beam.CurveSize1 = 0, 0
		beam.Enabled = false
		beam.Parent = holder
		table.insert(list, { a0 = a0, a1 = a1, beam = beam, angle = (i - 1) * 2 * math.pi / WISPS + 0.6 * math.sin(i * 1.7),
			period = 0.15 + 0.05 * ((i * 7) % 3), phase = (i * 0.37) % 1 })
	end
	holder.Parent = parent
	return { holder = holder, list = list }
end

-- The slug's radius in studs for the wisps: its transformed form once that exists, else the flying base slug.
local function bodyRadius(live: any): number
	local form = live.state and live.state.form
	local m = if form and form.Parent then form else live.base
	if live.radiusOf ~= m then
		local _, ext = m:GetBoundingBox()
		live.radiusOf, live.radius = m, math.clamp(math.max(ext.X, ext.Y, ext.Z) * 0.42, 0.5, 3.2)
	end
	return live.radius
end

local function drawWisps(s: any, tau: number)
	local live = s.live
	local w = live.wisps
	if not w then
		return
	end
	local fade = if tau <= s.flight then math.clamp(tau / 0.04, 0, 1) else math.clamp(1 - (tau - s.flight) / 0.12, 0, 1)
	for _, it in w.list do
		it.beam.Enabled = fade > 0
	end
	if fade <= 0 then
		return
	end
	local pos = pathAt(s, math.clamp(tau / s.flight, 0, 1)).Position
	local way = s.way
	local u = way:Cross(if math.abs(way.Y) < 0.9 then Vector3.yAxis else Vector3.xAxis).Unit
	local v = way:Cross(u)
	local r = bodyRadius(live)
	-- thin, soft and capped: on a big transformed form, width and length scaled with the body read as flat paper strips
	-- (hero_test v10, Burpy)
	local length = math.min(r * 1.4 + s.speed * 0.09, 4.5)
	for _, it in w.list do
		local life = ((tau / it.period) + it.phase) % 1
		local turn = it.angle + tau * 3
		local out = u * math.cos(turn) + v * math.sin(turn)
		local head = pos - way * (r * 0.2 + life * length * 0.35) + out * r * (0.85 + 0.35 * life)
		local tail = head - way * length * (0.4 + 0.6 * life) + out * r * 0.5 * life
		it.a0.WorldCFrame = CFrame.fromMatrix(head, out, way)
		it.a1.WorldCFrame = CFrame.fromMatrix(tail, out, way)
		it.beam.CurveSize0, it.beam.CurveSize1 = r * 0.15, -r * 0.1
		it.beam.Width0, it.beam.Width1 = math.min(r * 0.2, 0.22) * (1 - 0.6 * life), 0
		local opacity = 0.75 * fade * (1 - life) ^ 0.6 * math.sin(math.min(life * 6, 1) * math.pi / 2)
		it.beam.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 1 - opacity * 0.5),
			NumberSequenceKeypoint.new(0.25, 1 - opacity),
			NumberSequenceKeypoint.new(1, 1),
		})
	end
end

-- The pace of the forms' own real-time motion and particles (a take sets it every rendered frame: Scene.film advances
-- them one frame's worth on the first render of a held frame and freezes them for the rest; 1 outside a take).
local pace = 1
local liveShots = {}

local function applyPace(s: any)
	local live = s.live
	if not live then
		return
	end
	local form = live.state and live.state.form
	if form and form.Parent then
		form:SetAttribute("TimeScale", pace)
	end
	for _, root in { live.base, form } do
		for _, e in if root then root:GetDescendants() else {} do
			if e:IsA("ParticleEmitter") then
				if e:GetAttribute("SS_TimeScale") == nil then
					e:SetAttribute("SS_TimeScale", e.TimeScale)
				end
				e.TimeScale = e:GetAttribute("SS_TimeScale") * pace
			end
		end
	end
end

function Shots.setPace(k: number)
	pace = k
	for s in liveShots do
		applyPace(s)
	end
end

local function build(s: any, parent: Instance)
	local assets = ReplicatedStorage:WaitForChild("CombatAssets")
	local template = assets:FindFirstChild(s.species .. "Flight")
	assert(template, `shoot: no CombatAssets.{s.species}Flight`)
	local base = template:Clone()
	for _, d in base:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored, d.CanCollide, d.CanTouch, d.CanQuery = true, false, false, false
		elseif d:IsA("LuaSourceContainer") then
			d:Destroy()
		end
	end
	base:PivotTo(CFrame.new(s.from))
	base.Parent = parent
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { parent, workspace.CurrentCamera }
	local live = { base = base, clock = -1, state = nil, params = params, landed = false, ending = false, recovery = nil,
		gone = false }
	FilmTime.reseed(math.floor(s.t * 1000) % 100003 + 1) -- the same chips and dirt in every pass
	local T = module()
	if T and s.species ~= "Floppy" then
		local launch = { id = 0, slugId = s.species, origin = s.from, velocity = s.way * (s.speed or SPEED), route = nil,
			ability = if s.punch then "main" else nil }
		live.state = T.new(s.species, base, launch, params, parent)
		if live.state and s.onBody and not s.punch and live.state.style then
			-- Thrown off a person, a form rears nose-up by 1.5 x its style's `rear`: 0.45 for all but Rammstone (0.15),
			-- about 39 degrees, which on Burpy read like Dragon's Breath's back-flap rather than a hit (owner,
			-- 2026-11-30). Staged hits use Rammstone's 0.15 on a copy of the style (the game's own styles untouched).
			local style = table.clone(live.state.style)
			style.impact = table.clone(style.impact or client("TransformationStyles").DefaultImpact)
			style.impact.rear = math.min(style.impact.rear or 0.15, 0.15)
			live.state.style = style
		end
		if s.punch and live.state then
			-- the game predicts the hit from its own ballistic flight; a staged shot flies straight and slower, so the
			-- punch's approach and timing follow the staged path instead
			live.state.punchApproach = { time = s.flight, point = s.hitAt, way = s.way, normal = -s.way }
			live.state.form:SetAttribute("ImpactIn", s.flight)
		end
	end
	-- the slug's own colour lights the muzzle as it leaves (no generic muzzle flash)
	local glowPart = Instance.new("Part")
	glowPart.Anchored, glowPart.CanCollide, glowPart.CanQuery, glowPart.CanTouch = true, false, false, false
	glowPart.Transparency, glowPart.Size, glowPart.CFrame = 1, Vector3.one * 0.1, CFrame.new(s.from)
	local light = Instance.new("PointLight")
	light.Color, light.Range, light.Shadows, light.Brightness = s.glow, 9, false, 0
	light.Parent = glowPart
	glowPart.Parent = parent
	live.light = light
	s.live = live
	liveShots[s] = true
	if s.wisps then
		live.wisps = newWisps(s, parent)
	end
	if s.mood and s.species == "Floppy" then
		live.face = Actors.flightFace(base)
	end
end

local function destroy(s: any)
	local live = s.live
	s.lastLive = nil
	if not live then
		return
	end
	if live.state and not live.state.ended then
		module().destroy(live.state)
	end
	live.base:Destroy()
	live.light.Parent:Destroy()
	if live.wisps then
		live.wisps.holder:Destroy()
	end
	s.live = nil
	liveShots[s] = nil
end

-- One step of the shot at tau seconds after launch (called in order, every STEP).
local function advance(s: any, tau: number)
	local live = s.live
	workspace:SetAttribute("FilmNow", s.t + tau) -- the game's effects started in this step are born now (FilmTime)
	local T = module()
	live.light.Brightness = 2.5 * math.max(0, 1 - tau / 0.25)
	if tau <= s.flight then
		local frame = pathAt(s, tau / s.flight)
		if live.state then
			if live.state.form.Parent then
				live.state.form:SetAttribute("TimeScale", pace)
				if s.punch then
					live.state.form:SetAttribute("ReviewTime", punchTime(s, tau))
				end
			end
			T.step(live.state, tau, frame)
		else
			-- Floppy (or a slug without a form): flies as himself, tumbling end over end. With a mood he flies face
			-- first, wobbling, so his face reads in the close ride (owner, 2026-11-30; hero_test v02: a slowed tumble
			-- still showed mostly his back)
			local turn = if live.face
				then CFrame.Angles(0.35 * math.sin(tau * 9), 0.25 * math.sin(tau * 5.3), 0.3 * math.sin(tau * 7.1))
				else CFrame.Angles(-tau * 14, 0, 0)
			live.base:PivotTo(frame * turn)
			if live.face then
				Actors.flightMood(live.face, tau, s.mood)
			end
		end
		return
	end
	if live.gone then
		return
	end
	local now = s.t + tau
	if not live.landed then
		live.landed = true
		local hit = workspace:Raycast(s.hitAt - s.way * 1.5 + Vector3.yAxis * 0.5, s.way * 3 - Vector3.yAxis * 1.5, live.params)
		-- a hit on a person lands on the body, not the floor: its sweep and clap face back along the shot
		local onBody = s.punch or s.onBody
		live.normal = if hit then hit.Normal elseif onBody then -s.way else Vector3.yAxis
		local at = if hit then hit.Position else s.hitAt
		live.ground = at.Y
		contactCue(s, at, live.normal)
		if live.state and live.state.swapped then
			-- as the game does for a player hit (SlugVisuals.land): no surface normal, so the form is thrown straight back
			-- and up off the body; rebounding off a "floor" made Burpy dip and then look up (owner, 2026-11-30)
			local bounce = T.bounce(live.state, at, if s.onBody and not hit then Vector3.zero else live.normal,
				s.way * s.speed, live.params)
			local contact = if s.punch then T.armedContact(live.state, at, s.way * s.speed, live.normal)
				else T.contact(live.state, at, s.way * s.speed)
			local armed = if s.punch then { normal = live.normal, params = live.params, cue = function() end } else nil
			if T.endWith(live.state, "hit", contact, bounce, armed) then
				live.ending = true
				return
			end
		end
		if live.state then
			T.finish(live.state, at, live.normal)
		end
		live.recovery = recovery().new(live.base, slugSize(s.species), at, live.normal, s.way * s.speed, live.params, nil,
			now)
	end
	if live.ending then
		if s.punch and live.state.form.Parent then
			live.state.form:SetAttribute("ReviewTime", punchTime(s, tau))
		end
		local done, position, recoil = T.stepEnd(live.state, STEP)
		if done then
			live.ending = false
			live.recovery = recovery().new(live.base, slugSize(s.species), position, Vector3.zero, recoil or Vector3.zero,
				live.params, nil, now, recoil ~= nil)
		end
		return
	end
	if live.recovery and recovery().step(live.recovery, now) then
		live.gone = true
		live.base.Parent = nil
	end
end

-- Pose every shot of one actor at t. Shots are rebuilt and replayed when time runs backwards.
function Shots.pose(list: { any }, t: number, parent: Instance)
	for _, s in list do
		local tau = t - s.t
		if tau < 0 or tau > s.flight + 3 then
			destroy(s)
			continue
		end
		if s.live and tau < s.live.clock - 1e-6 then
			destroy(s)
		end
		if not s.live then
			build(s, parent)
		end
		local live = s.live
		local next = if live.clock < 0 then 0 else live.clock + STEP
		while next <= tau + 1e-6 do
			advance(s, next)
			live.clock = next
			next += STEP
		end
		drawWisps(s, tau)
		-- The forms' particles run on real time: in a take (and its slow motion) they follow the film's pace.
		applyPace(s)
	end
end

-- When the slug's twirl ends and its form takes over (the game's Transformation.Spin), seconds after launch; nil for
-- Floppy, who never transforms.
function Shots.spin(s: any): number?
	if s.species == "Floppy" then
		return nil
	end
	local ok, spin = pcall(function()
		return require(ReplicatedStorage:WaitForChild("Combat")).Slugs[s.species].Transformation.Spin
	end)
	return if ok and type(spin) == "number" then spin else nil
end

-- Where the slug is at t on its way (a camera follows it); before launch, at the muzzle facing the target.
-- After the hit the game throws the form back off the surface and the base slug falls, wriggles and burrows wherever
-- it lands, so a camera following the shot follows the slug itself from then on (owner, 2026-11-26: the V-test shot
-- stared at empty floor), easing over from the path's end.
local function liveAt(s: any): Vector3?
	local live = s.live
	if not live or live.gone then
		return nil
	end
	local form = live.state and live.state.form
	for _, m in { form, live.base } do
		if m and m.Parent then
			-- the body itself: a model's pivot can sit well away from where its mesh draws
			local body, size = nil, 0
			for _, d in m:GetDescendants() do
				if d:IsA("BasePart") and d.Transparency < 1 and d.Size.Magnitude > size then
					body, size = d, d.Size.Magnitude
				end
			end
			local p = if body then body.Position else m:GetPivot().Position
			if p.Y > -1000 then -- parked models sit far below the world
				-- a burrowing slug goes into the floor; the camera stays above it, on the dirt
				return if live.ground then Vector3.new(p.X, math.max(p.Y, live.ground + 0.3), p.Z) else p
			end
		end
	end
	return nil
end

function Shots.frameAt(s: any, t: number): CFrame
	local tau = t - s.t
	local frame = pathAt(s, math.clamp(tau / s.flight, 0, 1))
	if tau <= s.flight or not s.live or math.abs(s.live.clock - tau) > 0.05 then
		return frame
	end
	local p = liveAt(s)
	if p then
		s.lastLive = p
	end
	p = p or s.lastLive
	if not p then
		return frame
	end
	local u = math.clamp((tau - s.flight) / 0.3, 0, 1)
	u = u * u * (3 - 2 * u)
	return frame.Rotation + frame.Position:Lerp(p, u)
end

function Shots.clear(list: { any })
	for _, s in list do
		destroy(s)
	end
end

return Shots
