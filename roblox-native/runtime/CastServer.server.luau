-- Marketing place only (added by roblox-native/tools/make_marketing_place.py): the server half of human actors
-- (Scene/Humans.luau). Players:CreateHumanoidModelFromDescription and InsertService run on the server only, so the
-- filming client asks here, through ReplicatedStorage.SlugshotMarketing.Cast, for:
--   "rig", key, look      an R6 character from free Roblox-owned clothing and hair (catalog IDs), stored as
--                         ReplicatedStorage.SlugshotMarketingRigs[key]
--   "emote", catalogId    a free Roblox emote's KeyframeSequence, stored as SlugshotMarketingRigs["emote_<id>"]
-- Nothing is published, bought or uploaded; the place never saves these.
local InsertService = game:GetService("InsertService")
local KeyframeSequenceProvider = game:GetService("KeyframeSequenceProvider")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local remote = ReplicatedStorage:WaitForChild("SlugshotMarketing"):WaitForChild("Cast") :: RemoteFunction
local store = Instance.new("Folder")
store.Name = "SlugshotMarketingRigs"
store.Parent = ReplicatedStorage

local function color(c: { number }?, default: Color3): Color3
	return if c then Color3.fromRGB(c[1], c[2], c[3]) else default
end

local ACCESSORIES = { hair = "HairAccessory", hat = "HatAccessory", face = "FaceAccessory", neck = "NeckAccessory",
	back = "BackAccessory", front = "FrontAccessory", shoulder = "ShouldersAccessory", waist = "WaistAccessory" }

local function rig(key: string, look: any): string
	local d = Instance.new("HumanoidDescription")
	local skin = color(look.skin, Color3.fromRGB(234, 184, 146))
	local colors = look.colors or {}
	for _, part in { "Head", "Torso", "LeftArm", "RightArm", "LeftLeg", "RightLeg" } do
		(d :: any)[part .. "Color"] = color(colors[part], skin)
	end
	d.Shirt = look.shirt or 0
	d.Pants = look.pants or 0
	d.GraphicTShirt = look.tshirt or 0
	for field, property in ACCESSORIES do
		if look[field] then
			(d :: any)[property] = table.concat(look[field], ",")
		end
	end
	local model = Players:CreateHumanoidModelFromDescription(d, Enum.HumanoidRigType.R6)
	-- Parody looks (owner, 2026-11-28): clothing by template image ID and meshes worn as accessories, taken from
	-- public Creator Store models (library.json humans.<id>.source says which).
	for field, class in { shirt_template = "Shirt", pants_template = "Pants" } do
		if look[field] then
			local c = model:FindFirstChildOfClass(class) or Instance.new(class)
			if class == "Shirt" then
				(c :: Shirt).ShirtTemplate = `rbxassetid://{look[field]}`
			else
				(c :: Pants).PantsTemplate = `rbxassetid://{look[field]}`
			end
			c.Parent = model
		end
	end
	for i, m in look.meshes or {} do
		local attach = model:FindFirstChild(m.part or "Head") :: BasePart
		local handle: BasePart
		if m.box then -- a plain block (a blindfold, a chest plate)
			handle = Instance.new("Part")
			handle.Size = Vector3.new(m.box[1], m.box[2], m.box[3])
			handle.Material = Enum.Material.SmoothPlastic
		elseif m.size then -- a MeshPart mesh, sized in studs
			handle = game:GetService("AssetService"):CreateMeshPartAsync(`rbxassetid://{m.mesh}`)
			handle.Size = Vector3.new(m.size[1], m.size[2], m.size[3])
			if m.texture then
				(handle :: MeshPart).TextureID = `rbxassetid://{m.texture}`
			end
		else -- a SpecialMesh at its own size times scale
			handle = Instance.new("Part")
			handle.Size = Vector3.one
			local sm = Instance.new("SpecialMesh")
			sm.MeshType = Enum.MeshType.FileMesh
			sm.MeshId = `rbxassetid://{m.mesh}`
			sm.TextureId = if m.texture then `rbxassetid://{m.texture}` else ""
			local s = m.scale or { 1, 1, 1 }
			sm.Scale = Vector3.new(s[1], s[2], s[3])
			sm.Parent = handle
		end
		handle.Name = "Handle"
		handle.Color = color(m.color, Color3.new(1, 1, 1))
		handle.CanCollide, handle.Massless = false, true
		local off, rot = m.offset or { 0, 0, 0 }, m.rot or { 0, 0, 0 }
		local cf = CFrame.new(off[1], off[2], off[3]) * CFrame.Angles(math.rad(rot[1]), math.rad(rot[2]), math.rad(rot[3]))
		handle.CFrame = attach.CFrame * cf
		local weld = Instance.new("Weld")
		weld.Part0, weld.Part1, weld.C0 = attach, handle, cf
		weld.Parent = handle
		local acc = Instance.new("Accessory")
		acc.Name = m.name or `SS_mesh_{i}`
		handle.Parent = acc
		acc.Parent = model
	end
	local old = store:FindFirstChild(key)
	if old then
		old:Destroy()
	end
	model.Name = key
	model.Parent = store
	return key
end

local function emote(id: number): string
	local key = `emote_{math.floor(id)}`
	if store:FindFirstChild(key) then
		return key
	end
	local asset = InsertService:LoadAsset(id)
	local ks = asset:FindFirstChildWhichIsA("KeyframeSequence", true)
	if not ks then
		local animation = asset:FindFirstChildWhichIsA("Animation", true)
		assert(animation, `catalog item {id} holds no animation`)
		ks = KeyframeSequenceProvider:GetKeyframeSequenceAsync(animation.AnimationId)
	end
	ks.Name = key
	ks.Parent = store
	asset:Destroy()
	return key
end

remote.OnServerInvoke = function(_player: Player, op: string, a: any, b: any)
	if op == "rig" and type(a) == "string" and type(b) == "table" then
		return rig(a, b)
	elseif op == "emote" and type(a) == "number" then
		return emote(a)
	end
	error(`SlugshotMarketing.Cast: bad request {op}`)
end
