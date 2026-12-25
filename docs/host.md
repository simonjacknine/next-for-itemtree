# ItemTree source imports

NextItemTree supplies `farm:itemtree` through Next! Connect on WoW Forever 1.60.1.71619 (interface **16001**). Open an item in ItemTree, choose **Sources** and click the compass. Next! keeps the previous targets if the view has no usable drops or the import fails.

## Inspected host

Reviewed [ItemTree v1.4.7 for Forever](https://www.curseforge.com/wow/addons/itemtree/files/10501665), file 10501665. The original ZIP has SHA-256 `a45cbaf767bbad91561f4db1463022ce484559aaaaf22d9118d98907f23c90ae`. The public item source summaries omit spawn coordinates. The adapter therefore depends on private UI and data contracts. Recheck these when updating the host.

| Release source | Dependency |
| --- | --- |
| `ItemTree.toc`, `Core/Init.lua` around 1603 | The host publishes the global `ItemTree`. Connect handles load order and activation. |
| `Core/API.lua` 1789–1862 | Public source summaries expose NPC and zone details. The adapter needs the underlying rows for place groups. |
| `UI/Frame.lua` 3098, 16564, 19895 and `UI/Tree.lua` 11459, 12386, 12476–12491 | The frame is lazy. Both the window and tree pane must be visible. Check `Frame.View()`, the item root key and the tree's rows. |
| `Core/ViewModel.lua` 928–965, 1023–1032, 4505, 4861, 6064–6099 | Construct a separate sources model with a shallow copy of the active options excluding `filter`. Call `SetSearching(true)` before `Rows()` to expand capped groups without changing the displayed tree. |
| `UI/Tree.lua` 6762–6767, 7272–7290 | `Tree.RowPlaceGroups(row)` returns optional groups with named annotations. Only points supplied by the host are available. |
| `Core/EraSources.lua` 2899–2909, 3554, 4652, 6652, 8571 | Use the module's `PageCreatureId(key)`, the installed reader's `CreatureIdAt(key)` and finally a positive node ID. The installed `eraSources:MapOf(areaId)` supplies the map fallback. |

The release and [upstream license](https://github.com/Rockjaw-Bonesnapper-Co/ItemTree/blob/main/LICENSE) specify **All Rights Reserved**. Install ItemTree separately. No ItemTree code, data or artwork is included. The license limits redistribution and requires prior written permission to use the host or author name to promote or endorse another work.

## Import and lifecycle

The 42 × 42 compass is an ordinary child button anchored to the window's top right at (2, −68). It uses the two QuestCompass textures from QuestTargets. Connect calls `SyncImport` on the existing update cadence. Moving or scaling the parent moves its child. A click rechecks the context, combat state, frame, tree, item and view before calling `ctx.Import()`. Hiding or changing views clears the binding and its owned tooltip. Core handles persistence, targeting and macros.

Ordinary snapshots have an empty candidate array. Only an explicit import reads source data. Hosts without a view-model module use their supplied rows. If the model exists and expansion fails, the import fails. The adapter keeps depth-one NPC drops, merges matching names in first-seen order and collects IDs, source zones and place zones. An unnamed area can use `C_Map.GetAreaInfo`. Explicit point maps take precedence over area maps. Percentages become fractions. An unmapped point is omitted while its mob and zone remain available.

The limits are **256 mobs**, **64 IDs**, **64 zones** and **256 points** per mob, with **4,096 points** across the import. Exceeding any limit rejects the whole result. An empty successful import has `imports={}`. Failed or stale reads supply no imports. Core validates and copies the result before replacing targets.

## Verification

Run `python -m pytest -q tests/test_adapter.py` with Lupa's Lua 5.1 runtime. Set `ITEMTREE_ARCHIVE` to the original Forever ZIP to include the release test. It verifies the digest, loads the host modules in memory and injects 31 synthetic drops behind a filter. The remaining tests simulate the client, callbacks and place data. No test downloads the host.

In game, check the two textures, tooltip and click behavior during window movement, view changes, combat recovery and plugin reactivation. Verify zone and distance selection with live drop data. Offline checks cannot establish client rendering, taint safety or actual spawn coverage. WoWHated's Forever index lacks a complete global function list. Its atlas build was 1.60.1.70938 and the file index was stale. The compass assets were checked directly in QuestTargets.
