<h1 align="center">
  <img src="https://raw.githubusercontent.com/simonjacknine/next/f8ca33fbacf14aca8d17c324d366c4e4a03fdace/docs/images/next.png" width="88" height="88" alt=""><br>
  Next! for ItemTree
</h1>

<p align="center">
  <strong>Find creatures that drop the item you need.</strong><br>
  Keep your Next! button, keybind and character macro.
</p>

<p align="center">
  <a href="https://github.com/simonjacknine/next/issues/156"><img src="https://img.shields.io/badge/Next%21_2.0-alpha-2563eb?logo=github" height="20" alt="Next! 2.0 alpha"></a>
  <a href="#installation"><img src="https://img.shields.io/badge/WoW-Forever-965b13" height="20" alt="Forever"></a>
  <a href="https://github.com/simonjacknine/next-connect"><img src="https://img.shields.io/badge/Connect_API-v1-17756a" height="20" alt="Connect API version 1"></a>
  <a href="https://github.com/simonjacknine/addongazette"><img src="https://simonjacknine.github.io/addongazette/addons/badge.svg" height="20" alt="Addon Gazette supported"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/simonjacknine/next-for-itemtree?color=64748b" height="20" alt="MIT license"></a>
</p>

<p align="center">
  <a href="#installation"><strong>Installation</strong></a> ·
  <a href="https://github.com/simonjacknine/next">Next!</a> ·
  <a href="https://github.com/simonjacknine/next/issues/156">2.0 roadmap</a> ·
  <a href="https://github.com/simonjacknine/next-for-itemtree/tree/codex/issue-156-e07-itemtree">Source code</a> ·
  <a href="https://github.com/simonjacknine/next-for-itemtree/issues">Report a problem</a>
</p>

> [!IMPORTANT]
> **Development alpha.** Use a separate WoW profile and matching test packages. If you play with [Next! 1.9.x](https://github.com/simonjacknine/next/releases/latest), keep your existing setup.

## Installation

Use the **Next! 2.0.0-alpha.5** test set. Close WoW and back up your addon folders and SavedVariables first.

| Install | Purpose |
| --- | --- |
| [Next! Connect](https://github.com/simonjacknine/next-connect) | Manages the plugin and its settings. |
| [Next!](https://github.com/simonjacknine/next) | Provides the targeting button, keybinds and macros. |
| [ItemTree](https://www.curseforge.com/wow/addons/itemtree) | Supplies the source data. |
| **NextItemTree** | Connects ItemTree to Next!. |

Extract the plugin under `Interface/AddOns` so that `NextItemTree/NextItemTree.toc` exists. Enable all four addons and type `/nextconnect` in game.

## In game

Open an ingredient in ItemTree, select **Sources**, then click the import compass. Use **Target ItemTree mobs** in the relevant zone.

## Support

Run `/nextconnect status ItemTree` in the current Connect build.
In your public [issue](https://github.com/simonjacknine/next-for-itemtree/issues/new), share **only the affected status line**, the client build, relevant versions and steps to reproduce the problem.
On older versions, copy just that line from `/nextconnect status`. Hide chat, names and paths in screenshots. Keep full status lists, debug output, deletion codes and SavedVariables private.

[Feedback privacy and deletion](https://feedback.jacknine.org/privacy)

<details>
<summary><strong>Rollback and development</strong></summary>

Close WoW before switching versions. Remove the alpha folders and restore your original addon folders. Keep your SavedVariables backup until you have checked your settings in game.

- [Source and tests](https://github.com/simonjacknine/next-for-itemtree/tree/codex/issue-156-e07-itemtree) · [Changes](https://github.com/simonjacknine/next-for-itemtree/blob/codex/issue-156-e07-itemtree/docs/release-enUS.md)
- [Technical reference](https://github.com/simonjacknine/next-for-itemtree/blob/codex/issue-156-e07-itemtree/docs/host.md) · [Release checks](https://github.com/simonjacknine/next-for-itemtree/blob/codex/issue-156-e07-itemtree/docs/release.md)
- [License](LICENSE) · [Report a problem with the base addon](https://github.com/simonjacknine/next/issues)

Run `python -m pytest -q tests` from the development checkout with pytest and Lupa installed.

</details>
