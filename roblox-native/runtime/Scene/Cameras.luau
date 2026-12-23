--!nonstrict
-- Named camera presets -> Reel shots. A shot entry in a spec:
--   { preset = "orbit_reveal", target = "floppy", duration = 2, ...preset options }
-- Positions are read when the take's shots are built (after actors spawn); targets follow actors.
local Cameras = {}

local function ease(u: number): number
	u = math.clamp(u, 0, 1)
	return u * u * (3 - 2 * u)
end

local function behind(pos: Vector3, facing: Vector3, distance: number, height: number): Vector3
	local flat = Vector3.new(facing.X, 0, facing.Z)
	flat = if flat.Magnitude > 1e-3 then flat.Unit else Vector3.new(0, 0, -1)
	return pos + flat * distance + Vector3.new(0, height, 0)
end

-- Solid world geometry only (actors don't take raycasts).
local solid = RaycastParams.new()
solid.RespectCanCollide = true

-- How far a camera can stand from `from` along `dir` (unit) before solid geometry, up to `want` studs, keeping 1 stud
-- clear. Static world, so every pass of a take agrees.
local function room(from: Vector3, dir: Vector3, want: number): number
	local hit = workspace:Raycast(from, dir * want, solid)
	return if hit then math.max(hit.Distance - 1, 2) else want
end

-- A hero camera that wants to stand `dist` studs out along `dir` to frame `fov`: when scenery is in the way it moves in
-- and widens the lens to keep the same framing (hero_test v03: pulled in by collision instead, it landed among the
-- ring of watchers), up to 75 degrees.
local function heroLens(from: Vector3, dir: Vector3, dist: number, fov: number): (Vector3, number)
	local d = room(from, dir, dist)
	if d >= dist then
		return from + dir * dist, fov
	end
	local wide = 2 * math.deg(math.atan(math.tan(math.rad(fov) / 2) * dist / d))
	return from + dir * d, math.min(wide, 75)
end

-- Which side of a slug shot's lane the hero cameras stand on: `want` 1 (the slug's right) or -1 forces it; otherwise
-- the side with more room along the impact camera's own line (and beside the hit), ties keeping the right. Static
-- world, so every shot of the sequence and every pass of a take agree.
function Cameras.heroSide(_ctx: any, plan: any, want: any): number
	if want == 1 or want == -1 then
		return want
	end
	if not plan then
		return 1
	end
	local way = Vector3.new(plan.way.X, 0, plan.way.Z).Unit
	local right = way:Cross(Vector3.yAxis)
	local function space(k: number): number
		local from = plan.to + Vector3.new(0, 1, 0)
		local swing = math.rad(22)
		return room(from, right * k * math.cos(swing) - way * math.sin(swing), 26) + 0.5 * room(from, right * k, 14)
	end
	return if space(-1) > space(1) + 0.5 then -1 else 1
end

-- ctx: { Shot, Curve, target(name) -> () -> CFrame?, frame(name) -> CFrame, center(names) -> Vector3 }
Cameras.presets = {
	-- Wide, fixed: the whole set or both actors.
	static_wide = function(s, ctx)
		local c = ctx.center(s.targets or { s.target })
		local f = ctx.frame((s.targets or { s.target })[1])
		local at = behind(c, f.LookVector, s.distance or 16, s.height or 6)
		return ctx.Shot.still({ at = CFrame.lookAt(at, c + Vector3.new(0, s.aim or 1.5, 0)), duration = s.duration, fov = s.fov or 50 })
	end,
	-- Two actors framed together, from the side of their line.
	two_shot = function(s, ctx)
		local a, b = ctx.frame(s.targets[1]).Position, ctx.frame(s.targets[2]).Position
		local mid = (a + b) / 2
		local side = (b - a).Unit:Cross(Vector3.yAxis)
		local at = mid + side * (s.distance or ((b - a).Magnitude * 0.9 + 4)) + Vector3.new(0, s.height or 2.5, 0)
		return ctx.Shot.still({ at = CFrame.lookAt(at, mid + Vector3.new(0, s.aim or 1.5, 0)), duration = s.duration, fov = s.fov or 45 })
	end,
	orbit_reveal = function(s, ctx)
		return ctx.Shot.orbit({ target = ctx.target(s.target), radius = s.radius or 8, height = s.height or 2.2,
			from = s.from or -40, to = s.to or 40, duration = s.duration, fov = s.fov or 50 })
	end,
	dolly_in = function(s, ctx)
		local f = ctx.frame(s.target)
		local aim = f.Position + Vector3.new(0, s.aim or 1, 0)
		local from = behind(f.Position, f.LookVector, s.from_distance or 14, s.height or 2.5)
		local to = behind(f.Position, f.LookVector, s.to_distance or 6, s.height or 2.5)
		return ctx.Shot.dolly({ from = CFrame.lookAt(from, aim), to = CFrame.lookAt(to, aim), duration = s.duration,
			fov = s.fov or 50, ease = ctx.Curve.rise(0, 1) })
	end,
	-- A slow glide through the set (the lobby tour, owner 2026-12-01: "very chill, slow, just very scenic"): the lens
	-- moves from mark `from` to mark `to` while the aim moves from `look_from` to `look_to` (or stays on `look`), eased
	-- in and out. Marks carry heights, so a glide can crane down a light column or rise over a bridge.
	glide = function(s, ctx)
		local function at(name: string): Vector3
			local cf = ctx.target(name)()
			assert(cf, `glide: no mark {name}`)
			return cf.Position
		end
		local a, b = at(s.from), at(s.to)
		local la, lb = at(s.look_from or s.look), at(s.look_to or s.look)
		-- ease "linear" keeps a steady drift (glides chained across cuts); the default eases in and out
		local curve = if s.ease == "linear"
			then function(k: number): number
				return k
			end
			else ctx.Curve.rise(0, 1)
		-- fov_from -> fov_to: open wide on the whole place, then close in as the lens travels (owner, 2026-12-01: "it
		-- should start zoomed out and then slowly zoom in ... you can't see the full thing")
		local fov: any = s.fov or 55
		if s.fov_from and s.fov_to then
			local f0, f1 = s.fov_from, s.fov_to
			fov = function(k: number): number
				return f0 + (f1 - f0) * curve(k)
			end
		end
		return ctx.Shot.dolly({ from = CFrame.lookAt(a, la), to = CFrame.lookAt(b, lb), duration = s.duration,
			fov = fov, ease = curve })
	end,
	-- A drone flight through waypoints (owner, 2026-12-01: "almost like you're a drone ... flying around everywhere"):
	-- `path` is a list of { at = seconds into the shot, pos = mark, look = mark, fov = number? }. The lens and the aim
	-- each follow a smooth curve through their marks (Hermite, tangents from the neighbouring waypoints over their
	-- times), so an orbit sampled every 30 degrees flies as a circle and speed carries through each waypoint. The
	-- first and last waypoints are still: the flight eases out of the first and into the last.
	path = function(s, ctx)
		local function at(name: string): Vector3
			local cf = ctx.target(name)()
			assert(cf, `path: no mark {name}`)
			return cf.Position
		end
		local ts, ps, ls, fs = {}, {}, {}, {}
		for i, w in s.path do
			ts[i], ps[i], ls[i] = w.at, at(w.pos), at(w.look)
			fs[i] = w.fov or (fs[i - 1] or s.fov or 60)
		end
		local n = #ts
		local function tangent(list: { any }, i: number): any
			if i == 1 or i == n then
				return list[i] * 0
			end
			return (list[i + 1] - list[i - 1]) / (ts[i + 1] - ts[i - 1])
		end
		local function curve(list: { any }, t: number): any
			if t <= ts[1] then
				return list[1]
			elseif t >= ts[n] then
				return list[n]
			end
			local i = 1
			while ts[i + 1] < t do
				i += 1
			end
			local h = ts[i + 1] - ts[i]
			local u = (t - ts[i]) / h
			local u2, u3 = u * u, u * u * u
			return list[i] * (2 * u3 - 3 * u2 + 1) + tangent(list, i) * (h * (u3 - 2 * u2 + u))
				+ list[i + 1] * (-2 * u3 + 3 * u2) + tangent(list, i + 1) * (h * (u3 - u2))
		end
		return {
			duration = s.duration,
			pose = function(t: number)
				return CFrame.lookAt(curve(ps, t), curve(ls, t)), curve(fs, t), nil
			end,
		}
	end,
	-- Low, close, looking up: makes a small slug look big.
	slug_low_angle = function(s, ctx)
		local f = ctx.frame(s.target)
		local at = behind(f.Position, f.LookVector, s.distance or 5, s.height or 0.4)
		return ctx.Shot.still({ at = CFrame.lookAt(at, f.Position + Vector3.new(0, s.aim or 1.2, 0)), duration = s.duration, fov = s.fov or 60 })
	end,
	reaction_closeup = function(s, ctx)
		local f = ctx.frame(s.target)
		local head = f.Position + Vector3.new(0, s.aim or 4.5, 0)
		local at = behind(head, f.LookVector, s.distance or 4, 0.2)
		return ctx.Shot.still({ at = CFrame.lookAt(at, head), duration = s.duration, fov = s.fov or 40 })
	end,
	-- `look` (the target's own axes, like `offset`) aims off the target, e.g. between two people walking together.
	follow = function(s, ctx)
		local o, l = s.offset or { 0, 3, 8 }, s.look or { 0, 0, 0 }
		return ctx.Shot.follow({ target = ctx.target(s.target), offset = Vector3.new(o[1], o[2], o[3]),
			aim = Vector3.new(l[1], l[2], l[3]), duration = s.duration, fov = s.fov or 55 })
	end,
	-- Fast punch-in: same framing, field of view snaps narrower early in the shot.
	snap_zoom = function(s, ctx)
		local f = ctx.frame(s.target)
		local aim = f.Position + Vector3.new(0, s.aim or 1.5, 0)
		local at = behind(f.Position, f.LookVector, s.distance or 10, s.height or 3)
		local snap = math.clamp((s.snap or 0.15) / s.duration, 0.01, 1)
		return ctx.Shot.still({ at = CFrame.lookAt(at, aim), duration = s.duration, fov = ctx.Curve.ease(s.fov or 55, s.fov_end or 30, snap) })
	end,
	-- Size-aware framings for creatures of any size. `size` is the frame height in actor heights (1.2 = a tight
	-- close-up of a slug, 2.5 = a medium shot). `side` swings the camera off the actor's face axis (degrees,
	-- positive to the actor's left) so eyelines read; `eye` is the camera height as a fraction of actor height.
	-- Named framings (owner, 2026-11-27: "too zoomed in" again): a medium shows the whole stance with the people around
	-- it, a wide shows the group in its place. Same geometry as close_up, only the default size differs.
	medium = function(s, ctx)
		return Cameras.presets.close_up(setmetatable({ size = s.size or 2.4 }, { __index = s }), ctx)
	end,
	wide = function(s, ctx)
		return Cameras.presets.close_up(setmetatable({ size = s.size or 5.5, eye = s.eye or 0.35 }, { __index = s }), ctx)
	end,
	close_up = function(s, ctx)
		local f, h = ctx.frame(s.target), ctx.height(s.target)
		local head = ctx.head(s.target)
		local fov = s.fov or 30
		local dist = (s.size or 1.3) * h / (2 * math.tan(math.rad(fov) / 2))
		-- A long lens far off showed a character's clothing at low resolution: Roblox composites clothes sharper for
		-- characters near the camera, and Raf filmed from 18.5+ studs among a dozen nearer people came out blocky while
		-- every subject filmed from 15 studs or less was sharp (laugh_tax v01/v02, owner 2026-12-01: clothes "flicker" to
		-- low quality). Close-ups and mediums move in and widen the lens instead, keeping the same framing.
		local maxDist = s.max_dist or (if (s.size or 1.3) <= 3.2 then 13 else nil)
		if maxDist and dist > maxDist then
			fov = math.deg(2 * math.atan((s.size or 1.3) * h / (2 * maxDist)))
			dist = maxDist
		end
		local dir = (f * CFrame.Angles(0, math.rad(s.side or 18), 0)).LookVector
		local at = head + dir * dist + Vector3.new(0, (s.eye or 0) * h, 0)
		local aim = head - Vector3.new(0, (s.headroom or 0.12) * h, 0)
		return ctx.Shot.still({ at = CFrame.lookAt(at, aim), duration = s.duration, fov = fov })
	end,
	-- A slow push from `from_size` to `size`: the camera tells you who matters ("this is Floppy").
	push_in = function(s, ctx)
		local f, h = ctx.frame(s.target), ctx.height(s.target)
		local head = ctx.head(s.target)
		local fov = s.fov or 32
		local k = h / (2 * math.tan(math.rad(fov) / 2))
		local dir = (f * CFrame.Angles(0, math.rad(s.side or 10), 0)).LookVector
		local lift = Vector3.new(0, (s.eye or 0.05) * h, 0)
		local aim = head - Vector3.new(0, (s.headroom or 0.15) * h, 0)
		local from = head + dir * (s.from_size or 3) * k + lift
		local to = head + dir * (s.size or 1.4) * k + lift
		return ctx.Shot.dolly({ from = CFrame.lookAt(from, aim), to = CFrame.lookAt(to, aim), duration = s.duration,
			fov = fov, ease = ctx.Curve.rise(0, 1) })
	end,
	-- Shot/reverse-shot: over `from`'s shoulder onto `target`'s face. `shoulder` picks the side (1 right, -1 left).
	over_shoulder = function(s, ctx)
		local a, b = ctx.frame(s.from).Position, ctx.head(s.target)
		local ha = ctx.height(s.from)
		local flat = Vector3.new(b.X - a.X, 0, b.Z - a.Z).Unit
		local right = flat:Cross(Vector3.yAxis)
		local at = a - flat * (s.back or 1.1) * ha + right * (s.shoulder or 1) * (s.offset or 0.55) * ha
			+ Vector3.new(0, (s.eye or 0.85) * ha, 0)
		return ctx.Shot.still({ at = CFrame.lookAt(at, b - Vector3.new(0, 0.1 * ctx.height(s.target), 0)),
			duration = s.duration, fov = s.fov or 34 })
	end,
	-- Hero shot, part 1 (owner, 2026-11-30: "any scene involving shooting a slug ... should be the star"): in front of the
	-- shooter, a third of the way round toward the lane's open side (`side` auto, or 1 / -1), their face and the
	-- blaster aimed just past the lens; the slug launches toward the camera before the ride picks it up. Filmed from
	-- behind (v02-v05), the narrow 9:16 frame was filled by the shooter's back or arm, or the camera was crowded by
	-- whatever stood behind them; in front is the firing lane, which is always clear.
	-- `target` = the shooter, `shot` = which of their slug shots. Built by tools/hero.py; usable on its own.
	hero_aim = function(s, ctx)
		local plan = ctx.shotPlan(s.target, s.shot or 1)
		local a = ctx.frame(s.target).Position
		local to = if plan then plan.to else a + ctx.frame(s.target).LookVector * 20
		local flat = Vector3.new(to.X - a.X, 0, to.Z - a.Z).Unit
		local right = flat:Cross(Vector3.yAxis)
		local side = Cameras.heroSide(ctx, plan, s.side)
		local look = a + flat * (s.ahead or 1) + Vector3.new(0, s.aim or 2.6, 0)
		local turn = math.rad(s.angle or 33) -- off the lane, toward the open side
		local dir = (flat * math.cos(turn) + right * side * math.sin(turn) + Vector3.new(0, s.rise or 0.08, 0)).Unit
		local at, fov = heroLens(look, dir, s.distance or 8.5, s.fov or 50)
		return ctx.Shot.still({ at = CFrame.lookAt(at, look), duration = s.duration, fov = fov })
	end,
	-- Hero shot, part 2 (owner, 2026-11-30: "your camera zooms in as everything's slowing down, so that you can see the
	-- transformation ... closer and closer ... Then it slows down fully for the first moment of the punch / impact, and
	-- then it zooms out ... right after the impact"). One unbroken camera from just after launch to the end:
	--   flight: beside the slug on the lane's open side, swinging from ahead of it (its face, the twirl, the
	--           transformation) to just behind side-on, closing in while the lens narrows: the frame's height goes from
	--           `far` studs to `near` and the field of view from `fov` to `fov_near`;
	--   hit:    holds the contact for `hold` seconds after it (the take is near frozen there);
	--   after:  pulls back over `out` seconds to the knockback framing (`after` studs tall, from the impact's side and a
	--           little back toward the shooter, moved in and widened if scenery is in the way) and turns to the victim.
	-- Scene time drives it, so it slows and freezes with the take. `target` = the shooter, `shot` = which slug shot.
	hero_follow = function(s, ctx)
		local plan = ctx.shotPlan(s.target, s.shot or 1)
		if not plan then
			return Cameras.presets.wide({ target = s.target, duration = s.duration }, ctx)
		end
		local way = Vector3.new(plan.way.X, 0, plan.way.Z).Unit
		local right = way:Cross(Vector3.yAxis) * Cameras.heroSide(ctx, plan, s.side)
		local victim = if s.victim then ctx.target(s.victim) else nil
		local fov0, fov1, fov2 = s.fov or 50, s.fov_near or 40, s.fov_after or 46
		local hitP = plan.hitAt or plan.to -- the contact, on the body's surface
		-- how far a form's nose is ahead of its middle: the look moves from the middle to the nose as the camera closes in,
		-- landing on the contact (owner, 2026-11-30: on Burpy the zoom went in "behind him rather than on him")
		local nose = (hitP - plan.to).Magnitude
		local function along(u: number, z: number): (Vector3, Vector3, number)
			-- the flight's framing at progress u (0 launch .. 1 contact) and zoom z: the camera's offset from the slug,
			-- the look's lead ahead of it, and the field of view
			-- ending a little behind the slug (`angle_end`, default -15): level with or past it, the victim's body hid
			-- the hit (hero_test v07); a long form without the punch ends square-on so its head shows (v11, Burpy)
			local angle = math.rad(45 + ((s.angle_end or -15) - 45) * u)
			local dir = right * math.cos(angle) + way * math.sin(angle)
			local fov = fov0 + (fov1 - fov0) * z
			local height = (s.far or 10) + ((s.near or 6) - (s.far or 10)) * z
			return dir * (height / (2 * math.tan(math.rad(fov) / 2))) + Vector3.new(0, 1.2 - 0.7 * u, 0),
				way * (1.5 + (nose - 1.5) * u), fov
		end
		local afterAt, afterFov = nil, fov2
		return {
			duration = s.duration,
			pose = function(lt)
				local tau = ctx.start + lt - plan.t
				if tau <= plan.flight then
					-- wide while the slug leaves the muzzle and transforms (owner, 2026-11-30: zoomed in from the start,
					-- "you never even see the initial slug that's shot"), then zooming in to the contact
					local u = ease(tau / math.max(plan.flight, 1e-3))
					local wide = math.min(s.wide_for or 0.25, plan.flight * 0.5)
					local z = ease((tau - wide) / math.max(plan.flight - wide, 1e-3))
					local p = (ctx.slug(s.target, s.shot or 1, ctx.start + lt) or CFrame.new(plan.to)).Position
					local off, lead, fov = along(u, z)
					return CFrame.lookAt(p + off, p + lead), fov, nil
				end
				-- the flight ends with the slug's middle at plan.to (a form's nose on the surface), framed as at u = 1
				local off, _, fov = along(1, 1)
				local at1, look1 = plan.to + off, hitP
				if not afterAt then
					local swing = math.rad(22)
					local dir = right * math.cos(swing) - way * math.sin(swing)
					afterAt, afterFov = heroLens(hitP + Vector3.new(0, 1.2, 0), dir,
						(s.after or 16) / (2 * math.tan(math.rad(fov2) / 2)), fov2)
				end
				local z = ease((tau - plan.flight - (s.hold or 0.03)) / (s.out or 0.45))
				local v = if victim then victim() else nil
				local look2 = (if v then v.Position - Vector3.new(0, 0.6, 0) else hitP) + way * (s.lead or 1)
				return CFrame.lookAt(at1:Lerp(afterAt, z), look1:Lerp(look2, z)), fov + (afterFov - fov) * z, nil
			end,
		}
	end,
	-- Hero shot, part 3: the hit, side-on at the impact point from the same side as the ride (the slug keeps crossing
	-- the screen the same way), a little back toward the shooter so the slug's arrival reads, aimed `lead` studs past
	-- the target so the knockback has room. `size` is the 9:16 frame's height in studs (16 = a person's whole fall).
	hero_impact = function(s, ctx)
		local plan = ctx.shotPlan(s.target, s.shot or 1)
		if not plan then
			return Cameras.presets.wide({ target = s.target, duration = s.duration }, ctx)
		end
		local p = plan.to
		local way = Vector3.new(plan.way.X, 0, plan.way.Z).Unit
		local right = way:Cross(Vector3.yAxis)
		local side = Cameras.heroSide(ctx, plan, s.side)
		local fov = s.fov or 46
		local dist = (s.size or 16) / (2 * math.tan(math.rad(fov) / 2))
		local swing = math.rad(s.swing or 22) -- degrees back from square-on, toward the shooter
		local dir = right * side * math.cos(swing) - way * math.sin(swing)
		local at, lens = heroLens(p + Vector3.new(0, s.height or 1.2, 0), dir, dist, fov)
		local look = p + way * (s.lead or 2.5) - Vector3.new(0, s.drop or 1.2, 0)
		return ctx.Shot.still({ at = CFrame.lookAt(at, look), duration = s.duration, fov = lens })
	end,
	-- A slug shot as its own moment (owner, 2026-11-26): from beside the shooter's muzzle, the camera rides along with
	-- the flying slug (`target` = the shooter, `shot` = which of their slug shots), a little behind and to one side,
	-- looking ahead of it, so its twirl, glow and transformation fill the frame.
	slug_shot = function(s, ctx)
		local side, back, up = s.side or 2.2, s.back or 3.2, s.height or 0.8
		return {
			duration = s.duration,
			pose = function(lt)
				local cf = ctx.slug(s.target, s.shot or 1, ctx.start + lt) or ctx.frame(s.target)
				local at = cf.Position + cf.RightVector * side - cf.LookVector * back + Vector3.new(0, up, 0)
				return CFrame.lookAt(at, cf.Position + cf.LookVector * (s.lead or 1.5)), s.fov or 55, nil
			end,
		}
	end,
	-- The slug-shot cutscene camera (owner, 2026-11-26: the ride-along was "too zoomed in" with "no emphasis"). Frames
	-- the shooter's `shot` (`target` = the shooter) wide enough to read the twirl, the transformation and the world:
	--   mode "orbit": circles the slug in flight through `sweep` {from, to} degrees (0 = its right side, 90 = ahead),
	--                 `distance` and `height` in studs, aiming `lead` studs ahead; pair with clock "output" and a
	--                 slowmo segment for a bullet-time sweep.
	--   mode "pan":   locked off beside the path, `along` (0 muzzle .. 1 target), `distance` to its `side` (1 right,
	--                 -1 left), and turns to follow the slug.
	--   mode "ride":  the default single-shot cutscene. Rides beside the slug at `angle` degrees (0 = its right side,
	--                 90 = ahead), `near` studs away while it twirls, easing out to `distance` from `zoom_at` seconds
	--                 after launch (default: 0.7 of the slug's twirl, as the glow hides the swap) over `zoom_for`, then
	--                 holds through the game's impact and burrow. Split screen is for duels only (owner, 2026-11-26).
	slug_cam = function(s, ctx)
		local k = s.shot or 1
		local function slugAt(lt)
			return ctx.slug(s.target, k, ctx.start + lt) or ctx.frame(s.target)
		end
		local first = slugAt(0)
		local way = Vector3.new(first.LookVector.X, 0, first.LookVector.Z).Unit
		local right = way:Cross(Vector3.yAxis)
		local fov, dist, up = s.fov or 40, s.distance or 7, s.height or 1
		local fixed = nil
		if s.mode == "pan" then
			local path = ctx.slug(s.target, k, math.huge)
			local from, to = first.Position, if path then path.Position else first.Position + way * 10
			fixed = from:Lerp(to, s.along or 0.3) + right * dist * (s.side or 1) + Vector3.new(0, up, 0)
		end
		return {
			duration = s.duration,
			pose = function(lt)
				local cf = slugAt(lt)
				local p = cf.Position
				if fixed then
					return CFrame.lookAt(fixed, p + way * (s.lead or 0)), fov, nil
				end
				if s.mode == "ride" then
					-- One unbroken angle beside the slug (owner, 2026-11-26: no angle changes mid-shot): close while it
					-- twirls, easing out as the glow hides the swap so the transformed form fits, then wide through the
					-- hit and the burrow (the path stops at the target, so the camera settles there).
					local plan, spin = ctx.shotPlan(s.target, k)
					local tau = ctx.start + lt - (if plan then plan.t else ctx.start)
					local zoomAt = s.zoom_at or (if spin then spin * 0.7 else math.huge)
					local u = ease((tau - zoomAt) / (s.zoom_for or 0.35))
					-- Wide enough for the transformed form in a 9:16 frame (its length across the narrow width), unless
					-- `distance` says otherwise; after the hit it eases in to `land` so the fall and burrow read.
					local far = s.distance
					if not far then
						local size = 0
						local live = plan and plan.live
						local form = live and live.state and live.state.form
						if form and form.Parent then
							local _, ext = form:GetBoundingBox()
							size = math.max(ext.X, ext.Z)
						end
						local half = math.atan(math.tan(math.rad(fov) / 2) * 9 / 16)
						far = math.max(7, size * 0.75 / math.tan(half) + 1)
						s._far = math.max(s._far or 0, far)
						far = s._far
					end
					local d = (s.near or 2.4) + (far - (s.near or 2.4)) * u
					local lead = (s.lead or 0) * u
					if plan and tau > plan.flight then
						-- after the hit the slug bounces back and burrows where it lands: look at it, not ahead of it
						lead *= 1 - ease((tau - plan.flight) / 0.25)
						local k = ease((tau - plan.flight - 0.4) / 0.6)
						d += ((s.land or 4) - d) * k
					end
					-- `side` (hero shots): the lane's open side, mirrored; without it the ride keeps the slug's right
					-- `angle_end` swings the camera round during the flight (hero shots: from ahead of the slug, where its
					-- face and transformation read, to behind it, where the target comes up; owner, 2026-11-30)
					local deg = s.angle or 35
					if s.angle_end and plan then
						deg += (s.angle_end - deg) * ease(tau / math.max(plan.flight, 1e-3))
					end
					if s.side ~= nil and Cameras.heroSide(ctx, plan, s.side) < 0 then
						deg = 180 - deg
					end
					local angle = math.rad(deg)
					local dir = right * math.cos(angle) + way * math.sin(angle)
					local at = p + dir * d + Vector3.new(0, up * (0.35 + 0.65 * u), 0)
					return CFrame.lookAt(at, p + way * lead), fov, nil
				end
				local u = if s.duration > 0 then ease(lt / s.duration) else 0
				local sweep = s.sweep or { 20, 70 }
				local angle = math.rad(sweep[1] + (sweep[2] - sweep[1]) * u)
				local dir = right * math.cos(angle) + way * math.sin(angle)
				local at = p + dir * dist + Vector3.new(0, up, 0)
				return CFrame.lookAt(at, p + way * (s.lead or 0.8)), fov, nil
			end,
		}
	end,
	whip_pan = function(s, ctx)
		local a, b = ctx.frame(s.from).Position, ctx.frame(s.to).Position
		local at = (a + b) / 2 + Vector3.new(0, s.height or 3, 0) + (b - a).Unit:Cross(Vector3.yAxis) * (s.distance or 10)
		return ctx.Shot.whip({ at = at, from = ctx.target(s.from), to = ctx.target(s.to), duration = s.duration, fov = s.fov or 50 })
	end,
}

-- `ctx.at(start)` returns a context whose frame/head/position read actors as they stand at the shot's start,
-- so fixed framings use where actors are at that cut, and a still posed mid-shot frames it the same way as
-- the filmed take. After that the shot is a pure function of its local time.
-- A `split` shot (owner, 2026-11-26: "your screen gets split in half ... then your screen comes together") holds two
-- views of the same moment. A take films view 1; a second pass with layer "b" films view 2, and take.py split
-- composites them, top and bottom, behind a slanted divider that opens and closes. Each view is any shot entry.
function Cameras.build(shotSpec: any, ctx: any, start: number)
	if shotSpec.preset == "split" then
		local view = table.clone(shotSpec.views[if ctx.layer == "b" then 2 else 1])
		view.duration = shotSpec.duration
		view.clock = view.clock or shotSpec.clock
		return Cameras.build(view, ctx, start)
	end
	local preset = Cameras.presets[shotSpec.preset]
	assert(preset, `unknown camera preset {shotSpec.preset}`)
	local inner
	return {
		duration = shotSpec.duration,
		start = start,
		clock = shotSpec.clock, -- "output": moves at the video's pace through slow motion
		-- what the shot looks at: the camera keeps a clear line to it (init.luau `unblock`); rides and splits have none
		-- (a moving shot camera frames itself: given the shooter as a subject, the follow camera was slid toward them
		-- with its aim kept, and looked off past the hit; hero_test v12)
		subject = shotSpec.subject or (if shotSpec.preset == "slug_cam" or shotSpec.preset == "slug_shot"
				or shotSpec.preset == "hero_follow"
			then nil
			else shotSpec.target or (shotSpec.targets and shotSpec.targets[1])),
		-- background extras at the lens or in the way step out of this shot (hero shots: never film from inside the crowd)
		extras = shotSpec.solid_extras == true,
		pose = function(t: number)
			if not inner then
				inner = preset(shotSpec, ctx.at(start))
				if shotSpec.shake then
					inner = ctx.Shot.shake(inner, { amplitude = shotSpec.shake, seed = ctx.seed })
				end
			end
			return inner.pose(t)
		end,
	}
end

-- Vertical video from a landscape viewport: roll the camera a quarter turn so the 9:16 frame lies along the
-- viewport's long side (native pixels instead of an upscaled centre crop), and convert the spec's FOV (the
-- 9:16 frame's vertical FOV) to Roblox's FieldOfView (the viewport's vertical, i.e. the portrait's horizontal).
function Cameras.portrait(cf: CFrame, fov: number): (CFrame, number)
	local h = 2 * math.deg(math.atan(math.tan(math.rad(fov) / 2) * 9 / 16))
	return cf * CFrame.Angles(0, 0, math.rad(90)), h
end

return Cameras
