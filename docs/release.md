# NEXT! for ItemTree release runbook

**1.0.0 is a local WoW Forever alpha. Publication is blocked.** Both this plugin
and Connect lack confirmed CurseForge project IDs. The [product manifest](../tools/product.json)
owns this repository's release configuration. It has no build dependency on another
NEXT! checkout.

## Preview

Use Python 3.12 with pytest and lupa 2.8, Node 24, Git, Bash, jq and zip.
Start in this repository's root with clean, pinned checkouts of
[Gazette 1.5.2](https://github.com/simonjacknine/addongazette/tree/c6fca7b2d9282a7b19005301d7ef22e6469070e7)
and [BigWigs 2.7.0](https://github.com/BigWigsMods/packager/tree/01e8631a69c69d7654c788d152630d5fed9e3812).

```sh
python -m pytest -q tests
python -m tools.preview /path/to/addongazette /path/to/packager --output /tmp/next-alpha
```

Omit `--output` for a disposable smoke test. All resource plugins can use the same
external output directory. The command keeps only the verified
`NextItemTree-1.0.0.zip` there and refuses to replace an existing file.
Compare the printed SHA-256 with the retained ZIP before paired tests.

Preview uses an untagged scratch clone and the current working files.
It resolves the TOC version to `v1.0.0` in that copy, generates Gazette data,
packages once with BigWigs `-d`, checks every ZIP, then rechecks the bundle
through the offline publisher. No publishing credentials, new commits or tags
are needed. The Git revision printed by BigWigs identifies the base checkout.
Preview ZIP timestamps can differ between runs.

## Compatibility and installation

- Use an isolated profile. Back up the addon folders and SavedVariables.
  Extract each verified ZIP under `Interface/AddOns`. This plugin contributes
  only `NextItemTree/`. Restore the complete backup with WoW closed to roll back.
- Target WoW Forever 1.60.1.71619, Interface 16001. The
  [BigWigs game version type](https://github.com/BigWigsMods/packager/blob/01e8631a69c69d7654c788d152630d5fed9e3812/release.sh#L2909)
  is 88568. The publisher requires one matching file version ID for 1.60.1.
- Require NEXT! 2.0 (`QuestTargets`) and NEXT! Connect 1.0 (`NextConnect`).
  The plugin uses Connect API 1.0 and `targetSource`. An unavailable host or
  incompatible API must leave the integration inactive.
- Check [the host contract](host.md) with the host present and absent. Verify target changes, combat recovery and the shared action. No host dependency mapping is approved.
- Addon Gazette is optional. Verify the provider with Gazette absent and in
  both load orders. The numeric release ID is 1000000 for `NextItemTree` v1.0.0.

## Before the first public release

1. Reconcile this repository, its ID, addon folder and project ID with the
   ecosystem catalog. The [Core listing](https://www.curseforge.com/wow/addons/next)
   supplies the required `next` relation for project 1709717. Confirm the
   Connect project and slug after Connect and Core are available in the app.
   Set `requiredDependencies.connect.curseforgeProjectId` and
   `requiredDependencies.connect.slug` and add that same slug after `next`
   in the [BigWigs recipe](../.pkgmeta). Keep `addon-gazette` optional.
   A missing required mapping blocks both GitHub attachments and CF uploads.
2. Follow the [Gazette editor](https://github.com/simonjacknine/addongazette/blob/c6fca7b2d9282a7b19005301d7ef22e6469070e7/docs/PATCH_NOTES_EDITOR.md).
   Update the German [changelog](../CHANGELOG.md) and twelve translations
   together. Keep the same headings and one bullet per effect. Replace preview
   wording and date all current headings as `## [X.Y.Z] - YYYY-MM-DD`.
   Review the first bullet in each language. Preserve historical release IDs.
3. Record the paired Core and Connect revisions, MCP results, native client
   tests and translation review. Complete a controlled upload-path check and
   test installation, upgrade and removal in the CurseForge app. Local tests
   use a simulated HTTP transport. Require explicit first-release approval.
4. Configure protected `v*` release tags and restrict the `curseforge`
   environment to authorized releases. Put the project-scoped `CF_API_TOKEN`
   only in that environment. Set repository variables `CURSEFORGE_PROJECT_ID`,
   `CONNECT_CURSEFORGE_PROJECT_ID` and `CONNECT_CURSEFORGE_SLUG` to the confirmed
   values. After approval, set the plugin's `curseforgeProjectId`,
   `channel` to `stable`, `uploadStatus` to `approved` and the repository variable
   `CURSEFORGE_ENABLED` to `true`. Review the alpha assertions with this change.

## Release and recovery

The [workflow](../.github/workflows/release.yml) runs branch and pull request
checks without publishing secrets. It labels only the runner's disposable
preview checkout. Only a published stable GitHub release on the exact protected
`vX.Y.Z` tag can publish. Use the reviewed English notes and start with no
attached assets. Drafts, prereleases, RC and hotfix suffixes cannot publish.
Use the next patch version for fixes. Never create a dummy release.

The build checks the event commit, prepares English `RELEASE.md`, generates
the provider and verifies the BigWigs `-forever.zip` archive. The Actions
artifact contains the unchanged ZIP under its distribution name, selected
notes and `SHA256SUMS.txt`. Run `sha256sum --check SHA256SUMS.txt` in the bundle.

The separate publisher validates the same artifact against Gazette's digest
and optional relation, checks the notes digest, release and tag, and reserves
`refs/tags/curseforge/vX.Y.Z/Forever` once. Protect these refs against changes.
It verifies GitHub attachment digests before sending one upload. The
`curseforge.json` receipt records the file ID, commit, tag, repository,
relations and digest. On timeout, conflict or missing receipt, stop and check
the reservation, GitHub assets and CF moderation queue. Reconcile by file ID
and digest. Never clear a reservation or retry an ambiguous upload automatically.
