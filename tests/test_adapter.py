import hashlib
import io
import os
from pathlib import Path
from zipfile import ZipFile

import pytest
from lupa.lua51 import LuaRuntime


ADAPTER = Path(__file__).resolve().parents[1] / "Adapter.lua"


@pytest.fixture
def lua():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.execute(r"""
        assert(_VERSION == "Lua 5.1")
        NS = {}
        secret = setmetatable({}, {__index=function() error("secret indexed") end})
        function issecretvalue(value) return rawequal(value, secret) end
        function InCombatLockdown() return combat end
        function strlower(text) return string.lower(text) end
        live, imports, buttons = true, 0, {}
        ctx = {
            IsCurrent=function() return live end,
            Import=function() imports = imports+1 end,
            ImportLabel=function() return "Gegner übernehmen" end,
        }
        function frame()
            return {shown=true, IsVisible=function(self) return self.shown end}
        end
        function row(name, id, zone)
            return {kind="row", depth=1, node={kind="npc", name=name, id=id},
                    source={type="Drop", zone=zone}}
        end
        function mount()
            view = {frame=frame(), rootKey="item:2672", View=function() return "sources" end}
            tree = {pane=frame(), rows={row("Wolf", 299)}}
            ItemTree = {UI={Frame=view, Tree=tree}}
        end
        function start()
            mount()
            assert(adapter.IsAvailable(ctx) == true)
            assert(adapter.OnEnable(ctx) == true)
        end
        function read()
            return adapter.GetSnapshot(ctx, {import=true})
        end
        function rejected()
            local result = read()
            assert(result.imports == nil and result.status ~= "ready")
        end
        function CreateFrame(kind, name, parent, template)
            assert(kind=="Button" and name==nil and template==nil)
            local button = {parent=parent, scripts={}}
            function button:SetSize(w,h) self.width,self.height=w,h end
            function button:SetPoint(...) self.anchor={...} end
            function button:SetClampedToScreen(v) self.clamped=v end
            function button:SetNormalTexture(t) self.normal=t end
            function button:SetPushedTexture(t) self.pushed=t end
            function button:SetScript(event,fn) self.scripts[event]=fn end
            function button:SetShown(v) self.shown=v end
            buttons[#buttons+1]=button
            return button
        end
    """)
    assert ADAPTER.is_file(), "missing ItemTree adapter"
    runtime.execute(ADAPTER.read_text(encoding="utf-8"), "NextItemTree", runtime.globals().NS)
    runtime.execute("adapter = assert(NS.Adapter)")
    return runtime.execute


def test_lazy_host_and_idle_snapshots(lua):
    lua("""
        assert(adapter.IsAvailable(ctx) == false)
        ItemTree = {UI={}}
        assert(adapter.IsAvailable(ctx) == true)
        assert(adapter.OnEnable(ctx))
        adapter.SyncImport(ctx)
        assert(#buttons==0)
        mount()
        local calls=0
        local function spy() calls=calls+1 end
        tree.vm={opts={}}
        ItemTree.ViewModel={New=spy}
        tree.RowPlaceGroups=spy
        adapter.SyncImport(ctx)
        view.View=spy
        local first=adapter.GetSnapshot(ctx,{requestedRevision=8})
        assert(first.status=="ready" and first.revision>=8 and #first.candidates==0)
        for _,flag in ipairs({false, 1, "true", secret}) do
            local s=adapter.GetSnapshot(ctx,{import=flag})
            assert(s.status=="ready" and s.imports==nil and #s.candidates==0)
            assert(first.candidates~=s.candidates and s.revision==first.revision)
        end
        assert(calls==0 and imports==0)
    """)


def test_expand_filtered_sources_without_mutating_the_players_tree(lua):
    lua("""
        start()
        local visible, options = tree.rows, {filter="Vendor", source="era", flag=false}
        tree.vm = {opts=options}
        local rows = {}
        for i=1,31 do rows[i]=row("Remote "..i, i, "Ferne") end
        rows[32]=row("|cffaabbcc  Kojotenrudelanführer |r", 42, "Wald")
        rows[33]=row("Kojotenrudelanführer", 43, "Hügel")
        rows[34]=row("Nested"); rows[34].depth=2
        rows[35]=row("Vendor"); rows[35].source.type="Vendor"
        rows[36]=row("Object"); rows[36].node.kind="object"
        rows[37]={kind="summary"}
        ItemTree.ViewModel={New=function(key,mode,opts)
            assert(key=="item:2672" and mode=="sources" and opts~=options)
            assert(opts.filter==nil and opts.source=="era" and opts.flag==false)
            opts.flag=true
            return {SetSearching=function(self,b) self.searching=b end,
                    Rows=function(self) assert(self.searching==true); return rows end}
        end}
        local s=read()
        assert(s.status=="ready" and #s.candidates==0 and #s.imports==32)
        assert(s.imports[1].name=="Remote 1")
        local last=s.imports[32]
        assert(last.name=="Kojotenrudelanführer" and last.ids[42] and last.ids[43])
        assert(last.zones.Wald and last.zones["Hügel"])
        assert(tree.rows==visible and options.filter=="Vendor" and not options.flag)
        last.ids[43]=nil
        local nextRead=read()
        assert(nextRead.revision>s.revision and nextRead.imports[32].ids[43])
    """)


def test_module_and_installed_instance_coordinate_fallbacks(lua):
    lua("""
        start()
        local first=row("Wolf", 98, "Wald")
        first.node.key="npc:299"
        local second=row("Wolf", -1)
        second.node.key="npc:-1"
        tree.rows={first, second, row("Wolf", 45), row("Bear")}
        ItemTree.EraSources={PageCreatureId=function(key)
            if key=="npc:299" then return 299 end
        end}
        local era={maps={[12]=1429}}
        ItemTree.eraSources=setmetatable({}, {__index=era})
        function era:CreatureIdAt(key)
            assert(self==ItemTree.eraSources and key=="npc:-1")
            return 82
        end
        function era:MapOf(area)
            assert(self==ItemTree.eraSources)
            return self.maps[area]
        end
        C_Map={GetAreaInfo=function(area) if area==12 then return "Elwynn" end end}
        local p={x=25,y=75}
        function tree.RowPlaceGroups(entry)
            if entry~=first then return end
            return {{areaId=12, points={p,{map="1426",x=50,y=12.5}}},
                    {areaId=99999, points={{x=10,y=20}}},
                    {zone="Ufer", points={{map=1426,x=0,y=100}}},
                    source="era", approx=true}
        end
        local s=read()
        assert(#s.imports==2 and next(s.imports[2].ids)==nil)
        local m=s.imports[1]
        assert(m.ids[299] and m.ids[82] and m.ids[45] and not m.ids[98])
        assert(m.zones.Wald and m.zones.Elwynn and m.zones.Ufer and #m.points==3)
        p.x=50
        local a,b,c=unpack(m.points)
        assert(a.map==1429 and a.x==.25 and a.y==.75 and a.zone=="Elwynn")
        assert(b.map==1426 and b.x==.5 and b.y==.125)
        assert(c.zone=="Ufer" and c.x==0 and c.y==1)
    """)


@pytest.mark.parametrize("kind,limit", [
    ("names", 256), ("ids", 64), ("zones", 64), ("per_mob", 256), ("total", 4096),
])
def test_limits_are_inclusive_and_never_truncate(lua, kind, limit):
    lua("""
        start()
        local kind,limit=...
        function tree.RowPlaceGroups(entry)
            if entry.point then return {{points={entry.point}}} end
        end
        local function add(i)
            local number=kind=="names" and i or kind=="total" and math.ceil(i/256) or 1
            local r=row("Wolf "..number, kind=="ids" and i or 1, kind=="zones" and "Zone "..i or "Wald")
            if kind=="total" or kind=="per_mob" then r.point={map=12,x=5,y=50} end
            tree.rows[i]=r
        end
        for i=1,limit do add(i) end
        local good=read()
        assert(good.status=="ready")
        local count=0
        for _,mob in ipairs(good.imports) do
            if kind=="ids" or kind=="zones" then
                for _ in pairs(mob[kind]) do count=count+1 end
            else
                count=count+(kind=="names" and 1 or #mob.points)
            end
        end
        assert(count==limit)
        add(limit+1)
        rejected()
        tree.rows[limit+1]=nil
        assert(read().status=="ready")
    """, kind, limit)


@pytest.mark.parametrize("break_host", [
    "view.View=function() error('view') end",
    "view.frame.shown=secret",
    "view.rootKey=secret",
    "tree.pane.shown=false",
    "tree.rows[3]=tree.rows[2]; tree.rows[2]=nil",
    "tree.rows[2].node=secret",
    "tree.rows[2].source.type=secret",
    "tree.rows[2].node.name='Bad; Name'",
    "tree.rows[2].node.id=secret",
    "tree.rows[2].source.zone=secret",
    "tree.rows[2].source.zone={}",
    "tree.rows[2].node.key='npc:7'; ItemTree.EraSources={PageCreatureId=function() error('id') end}",
    "tree.RowPlaceGroups=function() error('groups') end",
    "tree.RowPlaceGroups=function() return {{zone=secret}} end",
    "tree.RowPlaceGroups=function() return {{points={[2]=point}}} end",
    "tree.RowPlaceGroups=function() return {{points=true}} end",
    "point.x=0/0",
    "point.y=101",
    "point.map=secret",
    "point.x=secret",
    "ItemTree.eraSources={MapOf=function() error('map') end}",
    "C_Map={GetAreaInfo=function() return secret end}",
    "ItemTree.ViewModel={New=function() error('model') end}; tree.vm={opts={}}",
    "ItemTree.ViewModel={New=function() return tree.vm end}; tree.vm={opts={}}",
    "tree.RowPlaceGroups=function() view.rootKey='item:99' end",
    "tree.RowPlaceGroups=function() live=false end",
    "tree.RowPlaceGroups=function() combat=true end",
    "tree.RowPlaceGroups=function() adapter.OnDisable() end",
])
def test_bad_or_obsolete_data_cannot_commit_a_prefix(lua, break_host):
    lua("""
        start()
        tree.rows[2]=row("Bear", 7)
        point={map=1,x=2,y=3}
        tree.RowPlaceGroups=function(r)
            if r==tree.rows[2] then return {{areaId=12, points={point}}} end
        end
    """)
    lua(break_host)
    lua("rejected()")


def test_empty_is_distinct_from_failed_expansion(lua):
    lua("""
        start()
        tree.rows[1].source.type="Vendor"
        local empty=read()
        assert(empty.status=="ready" and #empty.imports==0 and #empty.candidates==0)
        tree.rows[1].source.type="Drop"
        tree.vm={opts={}}
        ItemTree.ViewModel={New=function()
            return {SetSearching=function() end, Rows=function() error("db unavailable") end}
        end}
        assert(read().status=="error")
        local idle=adapter.GetSnapshot(ctx,{})
        assert(idle.status=="ready" and idle.imports==nil)
    """)


def test_compass_visibility_click_and_tooltip_ownership(lua):
    lua(r"""
        start()
        local b=assert(buttons[1])
        assert(b.parent==view.frame and b.shown and b.clamped and b.width==42 and b.height==42)
        assert(b.anchor[1]=="TOPLEFT" and b.anchor[2]==view.frame and b.anchor[3]=="TOPRIGHT")
        assert(b.anchor[4]==2 and b.anchor[5]==-68)
        local texture="Interface\\AddOns\\QuestTargets\\Textures\\QuestCompass"
        assert(b.normal==texture.."Up" and b.pushed==texture.."Down")
        GameTooltip={}
        function GameTooltip:SetOwner(owner,where) self.owner=owner; assert(where=="ANCHOR_RIGHT") end
        function GameTooltip:IsOwned(owner) return self.owner==owner end
        function GameTooltip:SetText(label) self.text=label end
        function GameTooltip:Show() self.shown=true end
        function GameTooltip:Hide() self.shown=false end
        b.scripts.OnEnter(b)
        assert(GameTooltip.shown and GameTooltip.text=="Gegner übernehmen")
        GameTooltip.owner=frame()
        b.scripts.OnLeave(b)
        assert(GameTooltip.shown)
        b.scripts.OnClick(b,"RightButton")
        assert(imports==0)
        b.scripts.OnClick(b,"LeftButton")
        assert(imports==1)
        b.scripts.OnEnter(b)
        tree.pane.shown=false
        b.scripts.OnClick(b)
        assert(imports==1)
        adapter.SyncImport(ctx)
        assert(not b.shown and not GameTooltip.shown)
        tree.pane.shown=true
        view.rootKey="npc:13"
        adapter.SyncImport(ctx)
        assert(not b.shown)
        view.rootKey="item:99"
        view.View=function() return "uses" end
        adapter.SyncImport(ctx)
        assert(not b.shown)
        view.View=function() return "sources" end
        adapter.SyncImport(ctx)
        assert(b.shown and #buttons==1)
        b.scripts.OnClick(b)
        assert(imports==2)
        ItemTree=nil
        adapter.SyncImport(ctx)
        assert(not b.shown)
    """)


def test_late_frame_replacement_reenable_and_stale_handlers(lua):
    lua("""
        mount()
        view.frame=nil
        assert(adapter.OnEnable(ctx))
        assert(#buttons==0)
        view.frame=frame()
        adapter.SyncImport(ctx)
        local first=assert(buttons[1])
        local stale=first.scripts.OnClick
        view.frame=frame()
        stale(first)
        adapter.SyncImport(ctx)
        local second=assert(buttons[2])
        assert(not first.shown and second.shown and second.parent==view.frame)
        local obsolete=second.scripts.OnClick
        stale(first)
        adapter.OnDisable()
        assert(not second.shown)
        obsolete(second)
        rejected()
        assert(adapter.OnEnable(ctx))
        assert(#buttons==2 and second.shown)
        obsolete(second)
        assert(imports==0)
        second.scripts.OnClick(second)
        assert(imports==1)
        local old=ctx
        adapter.OnDisable(old)
        ctx={IsCurrent=old.IsCurrent,Import=old.Import,ImportLabel=old.ImportLabel}
        assert(adapter.OnEnable(ctx))
        adapter.OnDisable(old)
        adapter.SyncImport(old)
        assert(second.shown)
        live=false
        second.scripts.OnClick(second)
        adapter.SyncImport(ctx)
        assert(imports==1 and not second.shown)
        rejected()
    """)


def test_combat_and_missing_services(lua):
    lua("""
        mount()
        assert(adapter.OnEnable({})==false)
        combat=true
        assert(adapter.OnEnable(ctx)==false and #buttons==0)
        combat=false
        assert(adapter.OnEnable(ctx))
        local b=assert(buttons[1])
        combat=true
        b.scripts.OnClick(b)
        adapter.SyncImport(ctx)
        rejected()
        combat=false
        adapter.SyncImport(ctx)
        assert(imports==0 and b.shown)
        ctx.IsCurrent=function() return secret end
        b.scripts.OnClick(b)
        assert(imports==0)
        rejected()
    """)


def test_case_variants_share_one_identity_without_utf8_strlower(lua):
    lua("""
        start()
        strlower=nil
        tree.rows={row("WÖLFE", 1), row("wölfe", 2)}
        local mobs=read().imports
        assert(#mobs==1 and mobs[1].name=="WÖLFE" and mobs[1].ids[2])
    """)


def test_same_frame_reopening_cannot_revive_old_handlers(lua):
    lua("""
        start()
        local b=buttons[1]
        local click=b.scripts.OnClick
        view.frame.shown=false
        adapter.SyncImport(ctx)
        view.frame.shown=true
        adapter.SyncImport(ctx)
        click(b)
        assert(imports==0 and b.shown)
        b.scripts.OnClick(b)
        assert(imports==1)
    """)


def test_real_147_model_with_synthetic_drops():
    path = os.environ.get("ITEMTREE_ARCHIVE")
    if not path:
        pytest.skip("Set ITEMTREE_ARCHIVE to the original v1.4.7 Forever release ZIP")
    blob = Path(path).read_bytes()
    assert hashlib.sha256(blob).hexdigest() == "a45cbaf767bbad91561f4db1463022ce484559aaaaf22d9118d98907f23c90ae"
    host = LuaRuntime(register_eval=False, register_builtins=False)
    host.execute("""
        python=nil; package=nil; os=nil; io=nil; require=nil; dofile=nil; loadfile=nil; debug=nil
        ItemTree={}
        function GetLocale() return "enUS" end
        function InCombatLockdown() return false end
        function CreateFrame()
            return setmetatable({}, {__index=function() return function() end end})
        end
        UIParent=CreateFrame()
    """)
    # Keep module order from the original TOC. Load no database packs or client event loop.
    modules = {"Locales/enUS.lua", "UI/Theme.lua", "UI/Sound.lua", "UI/Frame.lua",
               "UI/Assets.lua", "UI/Badges.lua", "UI/Tree.lua"}
    with ZipFile(io.BytesIO(blob)) as archive:
        for line in archive.read("ItemTree/ItemTree.toc").decode("utf-8-sig").splitlines():
            mod = line.strip().replace("\\", "/")
            if mod.startswith("Core/") or mod in modules:
                source = archive.read("ItemTree/" + mod).decode("utf-8-sig")
                host.execute(source, "ItemTree", host.globals().ItemTree, name=mod)
    host.execute("""
        local h=ItemTree
        h.Graph.RegisterNamer(function(key)
            if key:match("^npc:") then return "Wolf "..key:sub(5) end
        end, true)
        h.Graph.RegisterProvider(function(key,dir)
            local drops={}
            if key=="item:2672" and dir==h.Edges.UP then
                for i=299,329 do
                    drops[#drops+1]={type=h.Edges.Types.DROPPED_BY,target="npc:"..i,source=key}
                end
            end
            return drops
        end)
        local f,tree=h.UI.Frame,h.UI.Tree
        f.frame={IsVisible=function() return true end}
        f.rootKey="item:2672"
        f.View=function() return "sources" end
        tree.pane=f.frame
        tree.vm=h.ViewModel.New(f.rootKey, "sources", {filter="Vendor"})
        tree.rows=tree.vm:Rows()
        assert(#tree.rows<31)
        NS={}
    """)
    host.execute(ADAPTER.read_text(encoding="utf-8"), "NextItemTree", host.globals().NS)
    host.execute("""
        local ctx={IsCurrent=function() return true end,Import=function() end,ImportLabel=function() end}
        assert(NS.Adapter.OnEnable(ctx))
        local s=NS.Adapter.GetSnapshot(ctx,{import=true})
        assert(s.status=="ready" and #s.imports==31)
        local ids={}
        for _,mob in ipairs(s.imports) do ids[next(mob.ids)]=mob.name end
        for id=299,329 do assert(ids[id]=="Wolf "..id) end
        assert(ItemTree.UI.Tree.vm.opts.filter=="Vendor" and not ItemTree.UI.Tree.vm.searching)
    """)
