"""Verify the NextItemTree Forever release and seal the one BigWigs ZIP."""
import hashlib
import io
import json
import os
import re
import stat
import sys
from datetime import date
from pathlib import Path
from zipfile import ZipFile

REPO = "simonjacknine/next-for-itemtree"
REPO_ID = 1508708125
ADDON = "NextItemTree"
DIST = Path("dist")
VERSION = r"(?:0|[1-9][0-9]{0,2})"
PROVIDER = "GazetteProvider.lua"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def product():
    p = json.loads(Path(__file__).with_name("product.json").read_text())
    require((p["repository"], p["repositoryId"]) == (REPO, REPO_ID)
            and p["id"] == "itemtree" and p["displayName"] == "NEXT! for ItemTree"
            and p["directory"] == p["artifactPrefix"] == ADDON
            and p["toc"] == ADDON + ".toc" and p["tagPrefix"] == "v", "Wrong product")
    require(p["apiRequires"] == {"connect": {"major": 1, "minMinor": 0}} and not p["apiExports"]
            and p["requiredCapabilities"] == ["targetSource"], "Unexpected API contract")
    require(p["generated"] == [PROVIDER] and p["licenses"] == ["LICENSE"] and p["assets"] == []
            and p["runtime"] == ["Adapter.lua", "Plugin.lua"], "Runtime allowlist")
    require(p["flavors"] == {
        "Forever": {"build": "1.60.1.71619", "interface": 16001, "gameVersionTypeID": 88568}
    }, "Expected Forever only")
    check_dependencies(p)
    return p


def check_dependencies(p):
    deps = p["requiredDependencies"]
    require(p["requiredProductIds"] == ["core", "connect"] and set(deps) == {"core", "connect"}
            and deps["core"] == {"directory": "QuestTargets", "curseforgeProjectId": 1709717, "slug": "next"}
            and deps["connect"]["directory"] == "NextConnect"
            and p["host"] == "ItemTree" and p["optionalDependencies"] == ["addon-gazette"],
            "Unexpected plugin dependencies")
    slug = deps["connect"]["slug"]
    if slug is not None:
        require(isinstance(slug, str) and len(slug) <= 128
                and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)
                and slug not in ["next", *p["optionalDependencies"]], "Invalid Connect relation")


def check_tag(p, tag):
    require(re.fullmatch(rf"v{VERSION}\.{VERSION}\.{VERSION}", tag)
            and tag == p["tagPrefix"] + p["version"], "Expected exact vMAJOR.MINOR.PATCH")


def translations(p):
    return {lang: f"docs/release-{lang}.md" for lang in p["locales"] if lang != "deDE"}


def check_notes(p):
    require(p["changelog"] == "CHANGELOG.md" and len(p["locales"]) == 13, "Missing release locales")
    paths = translations(p)
    require("deDE" in p["locales"] and "enUS" in paths and len(paths) + 1 == len(p["locales"])
            and set(paths.values()) == {str(f) for f in Path("docs").glob("release-????.md")},
            "Incomplete locale set")

    # Keep headings, versions, dates, and the number of bullets per section in sync.
    def structure(path):
        lines = Path(path).read_text().splitlines()
        return ["-" if line.startswith("- ") else line for line in lines
                if line.startswith(("## ", "### ", "- "))]

    source = structure(p["changelog"])
    heading = "## [" + p["version"] + "]"
    require(source and source[0].split(" - ")[0] == heading and "-" in source, "Missing current notes")
    if p["channel"] == "stable":
        require(re.fullmatch(re.escape(heading) + r" - \d{4}-\d{2}-\d{2}", source[0]),
                "Date the stable release")
        date.fromisoformat(source[0][-10:])
    for path in paths.values():
        require(structure(path) == source, f"Translation differs from German outline: {path}")


def check_toc(p, text, tag):
    fields, files = {}, []
    for line in map(str.strip, text.splitlines()):
        if line.startswith("##"):
            key, _, value = line[2:].partition(":")
            fields.setdefault(key.strip().lower(), []).append(value.strip())
        elif line and not line.startswith("#"):
            files.append(line)
    require(fields.get("version") == [tag], "Wrong TOC version")
    if "x-curse-project-id" in fields:
        project = p["curseforgeProjectId"]
        require(type(project) is int and project > 0 and fields["x-curse-project-id"] == [str(project)],
                "Unexpected CurseForge project in TOC")
    deps = p["requiredDependencies"]
    expected = [deps[k]["directory"] for k in p["requiredProductIds"]]
    require(fields.get("dependencies") == [", ".join(expected)]
            and fields.get("optionaldeps") == [p["host"]]
            and not fields.keys() & {"requireddeps", "deps", "requireddependencies", "optionaldependencies"},
            "Unexpected TOC dependency")
    require(fields.get("interface") == ["16001"]
            and not any(k.startswith("interface-") for k in fields), "Expected Forever only")
    require(fields.get("title") == [p["displayName"]] and fields.get("x-addongazette") == ["1"],
            "Unexpected TOC metadata")
    require(files == [PROVIDER, *p["runtime"]], "Unexpected TOC load order or provider")


def check_source(p):
    # BigWigs reads line-oriented block lists, not general YAML.
    sections = {}
    for line in Path(".pkgmeta").read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            key, _, value = line.partition(":")
            require(key not in sections, "Duplicate .pkgmeta section")
            sections[key] = [value.strip()] if value.strip() else []
        else:
            sections[key].append(line.strip())
    sections.pop("ignore", None)
    # Unconfirmed projects have no slug. An incomplete graph can only be previewed.
    required = [p["requiredDependencies"][key]["slug"] for key in p["requiredProductIds"]]
    require(sections == {
        "package-as": [p["directory"]], "license-output": ["LICENSE"],
        "manual-changelog": ["filename: RELEASE.md", "markup-type: markdown"],
        "plain-copy": ["- GazetteProvider.lua", "- LICENSE"],
        "required-dependencies": [f"- {slug}" for slug in required if slug],
        "optional-dependencies": [f"- {slug}" for slug in p["optionalDependencies"]],
    }, "Unexpected packaging directives or relations")
    toc = Path(p["toc"]).read_text()
    block = "#@non-debug@\n# GazetteProvider.lua\n#@end-non-debug@"
    require(toc.count(block) == 1, "Missing generated provider block")
    check_toc(p, toc.replace(block, PROVIDER), "@project-version@")


def check_zip(p, data, tag):
    root = p["directory"] + "/"
    names = [p["toc"], *p["runtime"], *p["generated"], *p["licenses"]]
    with ZipFile(io.BytesIO(data)) as z:
        require(sorted(z.namelist()) == sorted([root] + [root + f for f in names]), "ZIP allowlist")
        require(sum(i.file_size for i in z.infolist()) <= 16 * 1024**2, "ZIP too large")
        for item in z.infolist():
            kind = stat.S_IFMT(item.external_attr >> 16)
            require(kind in (0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG), "Unsafe ZIP member")
        for name in names:
            content = z.read(root + name)
            require(content.strip() and not Path(name).is_symlink(), "Empty or linked file")
            if name == p["toc"]:
                check_toc(p, content.decode("utf-8-sig"), tag)
                continue
            source = Path(name).read_bytes()
            if name in p["runtime"]:
                content = content.replace(b"\r\n", b"\n")
                source = source.replace(b"\r\n", b"\n")
            require(content == source, f"ZIP differs from source: {name}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate(p, tag, digests, relation, data):
    check_tag(p, tag)
    require(digests == {f".release/{ADDON}-{tag}-forever.zip": digest(data)}, "Gazette digest mismatch")
    require(relation == {"slug": "addon-gazette", "type": "optionalDependency"},
            "Expected Gazette optional relation")


def bundle(p, data, notes):
    name = f'{p["artifactPrefix"]}-{p["version"]}.zip'
    require(notes.strip(), "Missing selected notes")
    return {name: data, "RELEASE.md": notes,
            "SHA256SUMS.txt": f"{digest(data)}  {name}\n".encode()}


def stage(p, tag, digests, relation):
    archives = list(Path(".release").glob("*.zip"))
    require(len(archives) == 1 and str(archives[0]) in digests, "Expected one Forever ZIP")
    data = archives[0].read_bytes()
    validate(p, tag, digests, relation, data)
    check_zip(p, data, tag)
    notes = Path("RELEASE.md").read_bytes()
    english = Path(translations(p)["enUS"]).read_text()
    heading = re.escape("## [" + p["version"] + "]")
    section = re.search(rf"^{heading}[^\n]*\n(.*?)(?=^## |\Z)", english, re.M | re.S)
    require(section and section[1].strip() == notes.decode().strip(), "Wrong selected release notes")
    assets = bundle(p, data, notes)
    DIST.mkdir()
    for name, content in assets.items():
        (DIST / name).write_bytes(content)
    return digest(notes)


def load_assets(p, tag, digests, relation, notes_hash):
    name = f'{p["artifactPrefix"]}-{p["version"]}.zip'
    data = (DIST / name).read_bytes()
    validate(p, tag, digests, relation, data)
    notes = (DIST / "RELEASE.md").read_bytes()
    require(digest(notes) == notes_hash, "Changed notes")
    expected = bundle(p, data, notes)
    require({f.name for f in DIST.iterdir()} == set(expected)
            and (DIST / "SHA256SUMS.txt").read_bytes() == expected["SHA256SUMS.txt"],
            "Unexpected bundle or checksums")
    return expected


def output(key, value):
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        print(f"{key}={value}", file=out)


if __name__ == "__main__":
    p = product()
    if sys.argv[1:] == ["prepare"]:
        tag = "v" + p["version"]
        check_tag(p, tag)
        check_notes(p)
        check_source(p)
        output("tag", tag)
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print("translations<<END", file=out)
            for locale, path in translations(p).items():
                require(re.fullmatch("[a-z]{2}[A-Z]{2}", locale), "Unknown locale")
                print(f"{locale}={path}", file=out)
            print("END", file=out)
    elif sys.argv[1:] == ["stage"]:
        env = os.environ
        output("notes_hash", stage(p, env["TAG"], json.loads(env["DIGESTS"]), json.loads(env["RELATION"])))
    else:
        sys.exit("Use prepare or stage")
