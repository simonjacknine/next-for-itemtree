# NEXT! for ItemTree development rules

Follow the [NEXT! 2.0 master specification](https://github.com/simonjacknine/next/blob/main/docs/architecture/NEXT-2.0-Masterkonzept.md) and this product's contracts.

## Required WoWHated MCP

Every local, cloud, IDE and coding-agent session must have a reachable WoWHated MCP server (`hated-wow-mcp`). Reuse an existing alias. For Codex one possible setup is `codex mcp add wow -- npx -y hated-wow-mcp`. Never commit machine configuration or credentials.

- Discover the tools and run `wow_data_status` or `wow_api_stats` before WoW work in each session. Verify mainline, forever, mists, tbc and vanilla against the supported builds. Missing server connectivity blocks affected work. Report the blocker. Verify gaps in a running index against matching native client exports and record uncertainty.
- Before changes use `wow_api_search`, `wow_api_event_search`, `wow_api_type_search`, `wow_api_diff` and `wow_cvar_search` as relevant. For frames use `wow_ui_grep`, `wow_ui_read_file`, `wow_ui_mixin_search` and `wow_ui_template_search`. Check assets via `wow_file_search`, `wow_icon_search` and `wow_atlas_search`. Inspect local call sites and licensed version-matched upstream sources. Respect client differences.
- Before completion run `wow_lua_lint` on every affected Lua file for each flavor, `wow_toc_validate` and applicable `wow_xml_validate`, repository tests and applicable in-game checks. Report builds, warnings, gaps and missing client tests explicitly. Never claim live parity or taint safety from the index. No unapproved write/export tools.
- No release with missing checks or unverified critical behavior. Carry this standard into new product repositories.

## Runtime

Use Lua 5.1. The alpha supports WoW Forever 16001. Require QuestTargets and NextConnect. Treat ItemTree as optional and do all integration work via NextConnectAPI. Never read Core private tables or SavedVariables. No host lookup before engine readiness, login, compatible capabilities and a user-enabled plugin. Keep AddOn-owned saved data namespaced. Reject stale generations and isolate host errors. Defer activation and cleanup through combat. Only Core owns protected frames, macro text and actions.

Synchronize visible row changes, movement, scale, scroll and recycling from host callbacks in the same frame. Check identity before clicking and clear detached rows. Test intermediate positions, combat end and stale callbacks. No permanent polling or synchronous database scans.

## Verification and release

Run `python -m pytest -q tests` and the paired Core integration checks. Keep release configuration local to this repository. Apply the [Gazette patch notes editor](https://github.com/simonjacknine/addongazette/blob/main/docs/PATCH_NOTES_EDITOR.md), German source and supported translations. Follow [Gazette + BigWigs](https://github.com/simonjacknine/addongazette/blob/main/docs/BIGWIGS.md). Generate, package with `-d`, verify every final ZIP and publish only those verified bytes via the separate gated uploader. Gazette is optional. Unknown CurseForge identity blocks publishing. Require explicit first release approval. Never commit secrets.
