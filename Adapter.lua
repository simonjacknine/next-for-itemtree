local _, NS = ...
local Adapter = {}
NS.Adapter = Adapter

local session
local function readable(v)
    return not (issecretvalue and issecretvalue(v))
end

local function is(v, kind)
    return readable(v) and type(v) == kind
end

local function plain(v)
    return is(v, "table") and getmetatable(v) == nil
end

local function integer(v)
    return is(v, "number") and v >= 1 and v <= 2147483647 and v % 1 == 0
end

-- Group lists can carry named annotations (source, approx, zonesMore).
-- A hole in the numeric sequence must never turn an import into a prefix.
local function list(t)
    if not plain(t) then return false end
    local count, last = 0, 0
    for k, v in next, t do
        if not readable(k) or not readable(v) then return false end
        if type(k) ~= "string" then
            if not integer(k) then return false end
            count, last = count + 1, math.max(last, k)
        end
    end
    return count == last
end

local function call(fn, ...)
    if not is(fn, "function") then return false end
    local ok, value = pcall(fn, ...)
    if not ok or not readable(value) then return false end
    return true, value
end

-- Frames, view models and the installed era reader have inherited methods.
local function lookup(object, key)
    return object[key]
end

local function method(object, key, optional, ...)
    if not readable(object) then return false end
    if optional and object == nil then return true end
    if type(object) ~= "table" then return false end
    local ok, fn = call(lookup, object, key)
    if not ok then return false end
    if optional and fn == nil then return true end
    return call(fn, object, ...)
end

local function visible(frame)
    local ok, shown = method(frame, "IsVisible", false)
    return ok and shown == true
end

function Adapter.IsAvailable(ctx)
    return plain(ItemTree) and plain(ItemTree.UI)
end

local function locked()
    local combat = InCombatLockdown()
    return not readable(combat) or combat
end

local function current(s)
    if not s or s ~= session or locked() then return false end
    local ok, live = call(s.ctx.IsCurrent)
    return ok and live == true and s == session
end

-- ItemTree builds its frames lazily. Only inspect the open view on a sync.
local function sourceView()
    if not Adapter.IsAvailable() then return end
    local ui = ItemTree.UI
    local view, tree = ui.Frame, ui.Tree
    if not plain(view) or not plain(tree) or not visible(view.frame) or not visible(tree.pane)
        or not is(view.rootKey, "string") or not view.rootKey:match("^item:%d+$")
        or not plain(tree.rows) then return end
    local ok, mode = call(view.View)
    if ok and mode == "sources" then return view.frame, tree, view.rootKey end
end

local function sourceRows(host, tree, root)
    local model = host.ViewModel
    if not readable(model) then return end
    if model == nil then return tree.rows end
    if not plain(model) or not is(tree.vm, "table") then return end
    local options = rawget(tree.vm, "opts")
    if not plain(options) then return end
    -- Searching lifts ItemTree's group caps. Leave the user's live VM untouched.
    local opts = {}
    for key, value in next, options do
        if not readable(key) or not readable(value) then return end
        if key ~= "filter" then opts[key] = value end
    end
    local ok, vm = call(model.New, root, "sources", opts)
    if not ok or not is(vm, "table") or rawequal(vm, tree.vm) then return end
    if not method(vm, "SetSearching", false, true) then return end
    local got, rows = method(vm, "Rows", false)
    if got then return rows end
end

local function creatureID(host, node)
    local key, module, era = node.key, host.EraSources, host.eraSources
    if not readable(key) or not readable(module) or not readable(era) then return false end
    if type(key) == "string" then
        if module ~= nil and (not plain(module) or not readable(module.PageCreatureId)) then return false end
        if module and module.PageCreatureId ~= nil then
            local ok, id = call(module.PageCreatureId, key)
            if not ok then return false end
            if id ~= nil then return integer(id), id end
        end
        local ok, id = method(era, "CreatureIdAt", true, key)
        if ok and id == nil then ok, id = method(module, "CreatureIdAt", true, key) end
        if not ok then return false end
        if id ~= nil then return integer(id), id end
    end
    if not readable(node.id) then return false end
    if integer(node.id) then return true, node.id end
    return true
end

local function add(set, key)
    if set[key] then return true end
    local n = 0
    for _ in next, set do
        n = n + 1
        if n == 64 then return false end
    end
    set[key] = true
    return true
end

local function addZone(mob, zone)
    if not readable(zone) then return false end
    if zone == nil or zone == "" then return true end
    return type(zone) == "string" and #zone <= 180 and not zone:find("[%c|]") and add(mob.zones, zone)
end

local function percent(n)
    return is(n, "number") and n >= 0 and n <= 100
end

local function locations(state, row, mob)
    local tree = state.tree
    if not addZone(mob, row.source.zone) then return false end
    if not readable(tree.RowPlaceGroups) then return false end
    if tree.RowPlaceGroups == nil then return true end
    local ok, groups = call(tree.RowPlaceGroups, row)
    if not ok then return false end
    if groups == nil then return true end
    if not list(groups) then return false end
    for _, group in ipairs(groups) do
        if not plain(group) then return false end
        local place, area = group.zone, group.areaId
        if not readable(place) or not readable(area) or (area ~= nil and not integer(area)) then return false end
        if place == "" then place = nil end
        if not place and area and C_Map and C_Map.GetAreaInfo then
            ok, place = call(C_Map.GetAreaInfo, area)
            if not ok then return false end
        end
        if not addZone(mob, place) then return false end
        if place == "" then place = nil end
        local groupMap
        if area then
            ok, groupMap = method(state.host.eraSources, "MapOf", true, area)
            if not ok then return false end
        end
        local points = group.points
        if not readable(points) or (points ~= nil and not list(points)) then return false end
        for _, point in ipairs(points or {}) do
            if not plain(point) or not readable(point.map) then return false end
            local map = point.map
            if map == nil then map = groupMap end
            -- An unmapped area still contributes its zone and creature.
            if map ~= nil then
                map = tonumber(map)
                if not integer(map) or not percent(point.x) or not percent(point.y)
                    or #mob.points >= 256 or state.points >= 4096 then return false end
                mob.points[#mob.points+1] = {map=map, x=point.x/100, y=point.y/100, zone=place}
                state.points = state.points + 1
            end
        end
    end
    return true
end

local function safeName(raw)
    if not is(raw, "string") or #raw > 1024 then return end
    local name = raw:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):match("^%s*(.-)%s*$")
    if name ~= "" and #name <= 180 and not name:find("[%c%[%];/|]") then return name end
end

-- Match Core's identity comparison even on clients where strlower is ASCII-only.
-- Keep the first display spelling and send original zone strings to Core.
local lowerPairs
local function fallbackCaseMap()
    local upper = "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞŸŒŠŽĞŞİЁАБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
    local lower = "àáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿœšžğşiёабвгдежзийклмнопрстуфхцчшщъыьэюя"
    local letters = {}
    local nextLower = lower:gmatch("[\194-\223][\128-\191]")
    for letter in upper:gmatch("[\194-\223][\128-\191]") do letters[letter] = nextLower() end
    return letters
end

local function nameKey(text)
    if strlower and strlower("ÄЯ") == "äя" then return strlower(text) end
    lowerPairs = lowerPairs or fallbackCaseMap()
    return (text:gsub("[A-Z]", string.lower):gsub("[\194-\223][\128-\191]", lowerPairs))
end

local function collect(host, tree, rows)
    if not list(rows) then return end
    local state = {host=host, tree=tree, points=0}
    local imports, seen = {}, {}
    for _, row in ipairs(rows) do
        if not plain(row) or not readable(row.kind) or not readable(row.depth) then return end
        local node, source = row.node, row.source
        if not readable(node) or not readable(source) then return end
        if node and (not plain(node) or not readable(node.kind)) then return end
        if source and (not plain(source) or not readable(source.type)) then return end
        if row.kind == "row" and row.depth == 1 and node and node.kind == "npc"
            and source and source.type == "Drop" then
            local name = safeName(node.name)
            if not name then return end
            local key = nameKey(name)
            local mob = seen[key]
            if not mob then
                if #imports >= 256 then return end
                mob = {name=name, ids={}, zones={}, points={}}
                imports[#imports+1], seen[key] = mob, mob
            end
            local ok, id = creatureID(host, node)
            if not ok or (id and not add(mob.ids, id)) then return end
            if not locations(state, row, mob) then return end
        end
    end
    return imports
end

function Adapter.GetSnapshot(ctx, request)
    local s = session
    if not s or s.ctx ~= ctx or not current(s) then return {status="unavailable", revision=0} end
    if not plain(request) then request = nil end
    local importing = request and readable(request.import) and request.import == true
    if importing or s.retry then s.revision = s.revision + 1 end
    if request and integer(request.requestedRevision) then
        s.revision = math.max(s.revision, request.requestedRevision)
    end
    if s.revision > 2147483647 then return {status="error", revision=2147483647} end
    local snapshot = {status="ready", revision=s.revision, candidates={}}
    s.retry = importing
    if not importing then return snapshot end
    local frame, tree, root = sourceView()
    if not frame then return {status="unavailable", revision=s.revision} end
    local host = ItemTree
    local imports = collect(host, tree, sourceRows(host, tree, root))
    if not imports then return {status="error", revision=s.revision} end
    local now, sameTree, sameRoot = sourceView()
    if not current(s) or not now or not rawequal(host, ItemTree)
        or frame ~= now or tree ~= sameTree or root ~= sameRoot then
        return {status="unavailable", revision=s.revision}
    end
    s.retry = false
    snapshot.imports = imports
    return snapshot
end

-- Unprotected child buttons inherit the window's movement, scale and visibility.
local buttons = {}
local function compass(frame)
    if buttons[frame] then return buttons[frame] end
    local button = CreateFrame("Button", nil, frame)
    button:SetSize(42, 42)
    button:SetPoint("TOPLEFT", frame, "TOPRIGHT", 2, -68)
    button:SetClampedToScreen(true)
    button:SetNormalTexture("Interface\\AddOns\\QuestTargets\\Textures\\QuestCompassUp")
    button:SetPushedTexture("Interface\\AddOns\\QuestTargets\\Textures\\QuestCompassDown")
    buttons[frame] = button
    return button
end

local function hideTooltip(button)
    local ok, owned = method(GameTooltip, "IsOwned", false, button)
    if ok and owned == true then GameTooltip:Hide() end
end

local function detach(s)
    local button = s.button
    if not button then return end
    s.button, s.frame, s.root, s.tree, s.binding = nil, nil, nil, nil, nil
    button:SetShown(false)
    hideTooltip(button)
    button:SetScript("OnClick", nil)
    button:SetScript("OnEnter", nil)
    button:SetScript("OnLeave", nil)
    button:SetScript("OnHide", nil)
end

function Adapter.SyncImport(ctx)
    local s = session
    if not s or s.ctx ~= ctx or locked() then return end
    if not current(s) then return detach(s) end
    local frame, tree, root = sourceView()
    if s.frame == frame and s.tree == tree and s.root == root then return end
    detach(s)
    if not frame or not current(s) then return end
    local button = compass(frame)
    s.button, s.frame, s.root, s.tree = button, frame, root, tree
    local function valid()
        if s.binding ~= valid or not current(s) then return false end
        local owner, activeTree, item = sourceView()
        return owner == frame and activeTree == tree and item == root
    end
    s.binding = valid
    button:SetScript("OnClick", function(_, mouse)
        if readable(mouse) and (mouse == nil or mouse == "LeftButton") and valid() then ctx.Import() end
    end)
    button:SetScript("OnEnter", function()
        if not valid() or not GameTooltip then return end
        local ok, text = call(ctx.ImportLabel)
        if not ok or not is(text, "string") or text == "" then return end
        GameTooltip:SetOwner(button, "ANCHOR_RIGHT")
        GameTooltip:SetText(text)
        GameTooltip:Show()
    end)
    local function leave()
        if s.binding == valid then hideTooltip(button) end
    end
    button:SetScript("OnLeave", leave)
    button:SetScript("OnHide", leave)
    button:SetShown(true)
end

function Adapter.OnEnable(ctx)
    if not plain(ctx) or not is(ctx.IsCurrent, "function") or not is(ctx.Import, "function")
        or not is(ctx.ImportLabel, "function") or locked() then return false end
    if session then detach(session) end
    session = {ctx=ctx, revision=1}
    Adapter.SyncImport(ctx)
    return true
end

function Adapter.OnDisable(ctx)
    if not session or (ctx and session.ctx ~= ctx) then return end
    local s = session
    session = nil
    detach(s)
end
