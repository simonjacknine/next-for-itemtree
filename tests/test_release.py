"""Offline release contract. No product tags, credentials or remote calls."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
TAG = "v1.0.0"
ARCHIVE = ".release/NextItemTree-v1.0.0-forever.zip"
NAME = "NextItemTree-1.0.0.zip"
RELATION = {"slug": "addon-gazette", "type": "optionalDependency"}
SHA = "a" * 40


def test_product_identity_and_dependency_direction():
    path = ROOT / "tools/product.json"
    assert path.is_file(), "No product manifest for independent packaging"
    product = json.loads(path.read_text())
    assert product["repository"] == "simonjacknine/next-for-itemtree"
    assert product["repositoryId"] == 1508708125
    assert product["requiredProductIds"] == ["core", "connect"]
    assert product["apiRequires"] == {"connect": {"major": 1, "minMinor": 0}}
    assert product["requiredCapabilities"] == ["targetSource"]
    assert product["runtime"] == ["Adapter.lua", "Plugin.lua"]
    assert product["host"] == "ItemTree"
    assert product["optionalDependencies"] == ["addon-gazette"]
    assert product["flavors"] == {
        "Forever": {"build": "1.60.1.71619", "interface": 16001, "gameVersionTypeID": 88568}
    }
    deps = product["requiredDependencies"]
    assert deps["core"] == {"directory": "QuestTargets", "curseforgeProjectId": 1709717, "slug": "next"}
    assert deps["connect"]["directory"] == "NextConnect"
    if not (product["curseforgeProjectId"] and deps["connect"]["curseforgeProjectId"]
            and deps["connect"]["slug"]):
        assert product["uploadStatus"] == "blocked"


def test_real_source_contract():
    assert (ROOT / ".pkgmeta").is_file(), "Missing BigWigs recipe"
    from tools import release
    product = release.product()
    release.check_tag(product, TAG)
    release.check_source(product)


@pytest.fixture
def product():
    from tools import release
    return release.product()


@pytest.mark.parametrize("tag", ["1.0.0", "v01.0.0", "v1.0.0-rc1", "v1.0.0-hotfix",
                                  "v1.0.0-r2", "v1.0.0\n", "v1.0.1", "v1.0.0/All"])
def test_only_exact_manifest_tag(product, tag):
    from tools import release
    with pytest.raises(ValueError):
        release.check_tag(product, tag)


@pytest.mark.parametrize("old,new", [
    ("QuestTargets, NextConnect", "QuestTargets"),
    ("QuestTargets, NextConnect", "NextConnect"),
    ("NextConnect", "NextConnect, OtherAddon"),
    ("OptionalDeps: ItemTree", "OptionalDeps: QuestieDB"),
    ("OptionalDeps: ItemTree", "OptionalDeps: ItemTree, AddonGazette"),
    ("## OptionalDeps", "## RequiredDeps"),
    ("## OptionalDeps", "## Deps: OtherAddon\n## OptionalDeps"),
    ("16001", "16001, 11509"),
    ("16001", "16001\n## Interface-Retail: 120107"),
    ("## Version:", "## X-Curse-Project-ID: 1709717\n## Version:"),
    ("# GazetteProvider.lua", "GazetteProvider.lua"),
    ("Plugin.lua", "OtherAddon.lua"),
])
def test_bad_source_toc(product, tmp_path, monkeypatch, old, new):
    from tools import release
    monkeypatch.chdir(tmp_path)
    Path(".pkgmeta").write_bytes((ROOT / ".pkgmeta").read_bytes())
    source = (ROOT / product["toc"]).read_text()
    assert old in source
    Path(product["toc"]).write_text(source.replace(old, new))
    with pytest.raises(ValueError):
        release.check_source(product)


@pytest.mark.parametrize("old,new", [
    ("- next", "- addon-gazette"),
    ("- next", "- next\n  - other"),
    ("- addon-gazette", "- next"),
    ("- GazetteProvider.lua", "- Plugin.lua"),
    ("ignore:", "externals:\n  Libs: other\nignore:"),
    ("ignore:", "required-dependencies:\n  - other\nignore:"),
])
def test_wrong_pkgmeta_directives(product, tmp_path, monkeypatch, old, new):
    from tools import release
    monkeypatch.chdir(tmp_path)
    source = (ROOT / ".pkgmeta").read_text()
    assert old in source
    Path(".pkgmeta").write_text(source.replace(old, new))
    Path(product["toc"]).write_bytes((ROOT / product["toc"]).read_bytes())
    with pytest.raises(ValueError):
        release.check_source(product)


def test_release_notes_have_all_gazette_locales(product):
    from tools import release
    assert (ROOT / "CHANGELOG.md").is_file(), "Missing German notes"
    assert set(product["locales"]) == {
        "deDE", "enUS", "esES", "esMX", "frFR", "itIT", "jaJP", "koKR",
        "ptBR", "ruRU", "trTR", "zhCN", "zhTW",
    }
    release.check_notes(product)


def test_stable_release_rejects_an_invalid_date(product, tmp_path, monkeypatch):
    from tools import release
    monkeypatch.chdir(tmp_path)
    Path("docs").mkdir()
    for path in [product["changelog"], *release.translations(product).values()]:
        Path(path).write_text("## [1.0.0] - 2026-02-31\n\n### Important\n\n- Install the plugin.\n")
    with pytest.raises(ValueError):
        release.check_notes(dict(product, channel="stable"))


def test_partial_translation_is_rejected(product, tmp_path, monkeypatch):
    from tools import release
    import shutil
    shutil.copytree(ROOT / "docs", tmp_path / "docs")
    shutil.copy(ROOT / "CHANGELOG.md", tmp_path)
    monkeypatch.chdir(tmp_path)
    release.check_notes(product)
    with Path("docs/release-enUS.md").open("a") as f:
        f.write("\n- Extra change\n")
    with pytest.raises(ValueError):
        release.check_notes(product)


@pytest.fixture
def package(product, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path(".release").mkdir()
    files = {f: b"-- module\n" for f in product["runtime"]}
    files["GazetteProvider.lua"] = b"-- provider\n"
    files["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    toc = (ROOT / product["toc"]).read_text()
    files[product["toc"]] = toc.replace("@project-version@", TAG).replace(
        "#@non-debug@\n# GazetteProvider.lua\n#@end-non-debug@", "GazetteProvider.lua").encode()
    for name, data in files.items():
        Path(name).write_bytes(data)
    Path("RELEASE.md").write_text("### Added\n\n- Install **NEXT! Connect**.\n")
    Path("docs").mkdir()
    Path("docs/release-enUS.md").write_text(
        "## [1.0.0]\n\n### Added\n\n- Install **NEXT! Connect**.\n\n## [0.9.0]\n\n- Old notes\n")
    return files


def archive(files):
    with ZipFile(ARCHIVE, "w") as z:
        z.writestr("NextItemTree/", b"")
        for name, data in files.items():
            z.writestr("NextItemTree/" + name, data)
    return {ARCHIVE: hashlib.sha256(Path(ARCHIVE).read_bytes()).hexdigest()}


def test_verified_bytes_survive_handoff(product, package):
    from tools import release
    digests = archive(package)
    notes_hash = release.stage(product, TAG, digests, RELATION)
    assets = release.load_assets(product, TAG, digests, RELATION, notes_hash)
    assert assets[NAME] == Path(ARCHIVE).read_bytes()
    assert assets["SHA256SUMS.txt"] == (digests[ARCHIVE] + "  " + NAME + "\n").encode()
    for name in assets:
        path = Path("dist") / name
        path.write_bytes(b"tampered")
        with pytest.raises(ValueError):
            release.load_assets(product, TAG, digests, RELATION, notes_hash)
        path.write_bytes(assets[name])


@pytest.mark.parametrize("bad", ["LICENSE", "Init.lua", "../QuestTargets/X.lua", "tools/release.py",
                                 "GazetteProvider.lua", "Plugin.lua", "version", "interface",
                                 "required", "host", "duplicate", "relation", "digest", "extra ZIP"])
def test_reject_unsafe_package(product, package, bad):
    from tools import release
    toc = product["toc"]
    if bad == "LICENSE":
        del package[bad]
    elif "." in bad:
        package[bad] = b"-- unexpected"
    elif bad == "version":
        package[toc] = package[toc].replace(b"v1.0.0", b"@project-version@")
    elif bad == "interface":
        package[toc] = package[toc].replace(b"16001", b"16000")
    elif bad == "required":
        package[toc] = package[toc].replace(b", NextConnect", b"")
    elif bad == "host":
        package[toc] = package[toc].replace(b"OptionalDeps: ItemTree", b"OptionalDeps: QuestieDB")
    elif bad == "duplicate":
        package[toc] += b"GazetteProvider.lua\n"
    elif bad == "extra ZIP":
        Path(".release/other.zip").touch()
    digests = archive(package)
    if bad == "digest":
        digests[ARCHIVE] = "0" * 64
    relation = dict(RELATION, type="requiredDependency") if bad == "relation" else RELATION
    with pytest.raises(ValueError):
        release.stage(product, TAG, digests, relation)
    assert not Path("dist").exists()


def test_current_notes_only(product, package):
    from tools import release
    digests = archive(package)
    Path("RELEASE.md").write_text("## Unreleased\n\n- Raw commit log")
    with pytest.raises(ValueError):
        release.stage(product, TAG, digests, RELATION)


def test_alpha_is_blocked_even_with_publishing_enabled(product):
    assert (ROOT / "tools/publish.py").exists(), "Missing separate publisher"
    from tools import publish
    with pytest.raises(ValueError):
        publish.authorize(dict(product, curseforgeProjectId=None), TAG, {"CURSEFORGE_ENABLED": "true"}, {})


@pytest.fixture
def authorized(product):
    # Synthetic data for the offline transport only. No external projects are selected.
    product.update(channel="stable", uploadStatus="approved", curseforgeProjectId=111)
    product["requiredDependencies"]["connect"].update(curseforgeProjectId=222, slug="fixture-only")
    env = dict(GITHUB_REPOSITORY="simonjacknine/next-for-itemtree", GITHUB_REPOSITORY_ID="1508708125",
               GITHUB_REF="refs/tags/v1.0.0", GITHUB_REF_PROTECTED="true", GITHUB_SHA=SHA,
               GITHUB_EVENT_NAME="release", CURSEFORGE_ENABLED="true", CURSEFORGE_PROJECT_ID="111",
               CONNECT_CURSEFORGE_PROJECT_ID="222", CONNECT_CURSEFORGE_SLUG="fixture-only")
    event = {"action": "published", "release": {"tag_name": TAG, "draft": False,
                                               "prerelease": False, "id": 29}}
    return product, env, event


@pytest.mark.parametrize("key,bad", [
    ("GITHUB_REPOSITORY", "other/next-for-itemtree"), ("GITHUB_REPOSITORY_ID", "1"),
    ("GITHUB_REF", "refs/heads/main"), ("GITHUB_REF_PROTECTED", "false"),
    ("GITHUB_EVENT_NAME", "push"), ("CURSEFORGE_ENABLED", ""), ("CURSEFORGE_PROJECT_ID", "9"),
    ("CONNECT_CURSEFORGE_PROJECT_ID", ""), ("CONNECT_CURSEFORGE_SLUG", "other"),
    ("channel", "alpha"), ("uploadStatus", "blocked"), ("curseforgeProjectId", None),
    ("prerelease", True), ("draft", True), ("tag_name", "v1.0.0-rc"), ("action", "created"),
])
def test_event_or_mapping_mismatch(authorized, key, bad):
    from tools import publish
    p, env, event = authorized
    next(obj for obj in [p, env, event, event["release"]] if key in obj)[key] = bad
    with pytest.raises(ValueError):
        publish.authorize(p, TAG, env, event)


@pytest.mark.parametrize("target", [None, 0, False, 1709717, 222])
def test_unapproved_or_null_project_cannot_publish(authorized, target):
    from tools import publish
    p, env, event = authorized
    with pytest.raises(ValueError):
        publish.authorize(dict(p, curseforgeProjectId=target), TAG,
                          dict(env, CURSEFORGE_PROJECT_ID=str(target)), event)


@pytest.mark.parametrize("key,bad", [
    ("curseforgeProjectId", None), ("curseforgeProjectId", 0), ("curseforgeProjectId", False),
    ("curseforgeProjectId", 1709717), ("curseforgeProjectId", 111),
    ("slug", None), ("slug", ""), ("slug", "next"), ("slug", "addon-gazette"),
    ("slug", "wrong/slug"), ("slug", "a" * 129), ("directory", "QuestTargets"),
])
def test_missing_or_conflicting_connect_cannot_publish(authorized, key, bad):
    from tools import publish
    p, env, event = authorized
    connect = p["requiredDependencies"]["connect"]
    connect[key] = bad
    env.update(CONNECT_CURSEFORGE_PROJECT_ID=str(connect["curseforgeProjectId"]),
               CONNECT_CURSEFORGE_SLUG=str(connect["slug"]))
    with pytest.raises(ValueError):
        publish.authorize(p, TAG, env, event)


def test_publisher_rejects_a_dropped_required_relation(authorized):
    from tools import publish
    p, env, event = authorized
    p["requiredProductIds"].remove("connect")
    with pytest.raises(ValueError):
        publish.authorize(p, TAG, env, event)


VERSIONS = [{"name": "1.60.1", "gameVersionTypeID": 88568, "id": 1}]


@pytest.mark.parametrize("rows", [[], VERSIONS * 2, [dict(VERSIONS[0], id=0)],
                                  [dict(VERSIONS[0], gameVersionTypeID=1)],
                                  [dict(VERSIONS[0], name="1.60.0")]])
def test_no_guessing_game_versions(product, rows):
    from tools import publish
    with pytest.raises(ValueError):
        publish.game_versions(product, rows)


@pytest.mark.parametrize("failure", [None, "moved", "assets", "changed", "bad digest", "lost reply"])
def test_one_exact_upload_and_permanent_reservation(authorized, package, monkeypatch, failure):
    from tools import release, publish
    from email.parser import BytesParser
    from email.policy import default
    p, env, event = authorized
    release_id = publish.authorize(p, TAG, env, event)
    digests = archive(package)
    notes_hash = release.stage(p, TAG, digests, RELATION)
    assets = release.load_assets(p, TAG, digests, RELATION, notes_hash)
    uploaded = {}
    sent = []
    reservations = set()

    def server(host, path, body=None, mime="application/json"):
        if path.endswith("/game/versions"):
            return VERSIONS
        if "/releases/tags/" in path:
            return dict(event["release"], assets=[{}] if failure == "assets" else [],
                        id=30 if failure == "changed" else 29)
        if "/commits/" in path:
            return {"sha": "b" * 40 if failure == "moved" else SHA}
        if path.endswith("/git/refs"):
            ref = json.loads(body)["ref"]
            if ref in reservations:
                raise ValueError("reserved")
            reservations.add(ref)
            return {"ref": ref}
        if host == "uploads.github.com":
            name = path.split("?name=")[1]
            uploaded[name] = body
            if failure == "bad digest":
                return {"state": "uploaded", "digest": "sha256:" + "0" * 64}
            return {"state": "uploaded", "digest": "sha256:" + hashlib.sha256(body).hexdigest()}
        assert host == "wow.curseforge.com" and path == "/api/projects/111/upload-file"
        assert reservations and uploaded == assets
        msg = BytesParser(policy=default).parsebytes(b"Content-Type: " + mime.encode() + b"\r\n\r\n" + body)
        metadata, file = msg.iter_parts()
        sent.append((json.loads(metadata.get_payload(decode=True)), file.get_payload(decode=True)))
        if failure == "lost reply":
            raise ValueError("timeout")
        return {"id": 432}

    monkeypatch.setattr(publish, "request", server)
    if failure:
        with pytest.raises(ValueError):
            publish.send(p, TAG, SHA, release_id, assets, RELATION)
        if failure in ("moved", "assets", "changed"):
            assert not reservations and not uploaded and not sent
            return
        assert reservations and len(sent) == int(failure == "lost reply")
    else:
        publish.send(p, TAG, SHA, release_id, assets, RELATION)
    with pytest.raises(ValueError, match="reserved"):
        publish.send(p, TAG, SHA, release_id, assets, RELATION)
    if failure:
        assert len(sent) == int(failure == "lost reply")
        return
    assert len(sent) == 1
    metadata, content = sent[0]
    assert content == Path(ARCHIVE).read_bytes()
    assert metadata["relations"] == {"projects": [
        {"slug": "next", "type": "requiredDependency"},
        {"slug": "fixture-only", "type": "requiredDependency"},
        RELATION,
    ]}
    assert metadata["gameVersions"] == [1]
    assert metadata["releaseType"] == "release"
    assert metadata["changelog"] == Path("RELEASE.md").read_text()
    receipt = json.loads(uploaded["curseforge.json"])
    assert receipt["fileId"] == 432 and receipt["sha256"] == digests[ARCHIVE]
    assert receipt["relations"] == metadata["relations"]
    assert receipt["repository"] == "simonjacknine/next-for-itemtree" and receipt["commit"] == SHA


def test_temporary_preview_only(tmp_path):
    import subprocess
    import sys
    result = subprocess.run([sys.executable, "-m", "tools.preview", str(tmp_path), str(tmp_path)],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode and "pinned checkout" in result.stderr
    assert not list(tmp_path.iterdir())


def test_retain_only_checked_zip_outside_the_checkout(product, package, tmp_path):
    from tools import preview, release
    digests = archive(package)
    release.stage(product, TAG, digests, RELATION)
    out = tmp_path / "retained"
    checked = Path(ARCHIVE).read_bytes()
    path = Path("dist") / NAME
    path.write_bytes(b"modified")
    with pytest.raises(ValueError):
        preview.retain(product, out, digests)
    assert not (out / NAME).exists()
    path.write_bytes(checked)
    with pytest.raises(ValueError):
        preview.retain(product, ROOT / "docs", digests)
    preview.retain(product, out, digests)
    assert list(out.iterdir()) == [out / NAME]
    assert (out / NAME).read_bytes() == checked
    with pytest.raises(FileExistsError):
        preview.retain(product, out, digests)


def test_preview_cli_accepts_output_directory(tmp_path):
    import subprocess
    import sys
    result = subprocess.run([sys.executable, "-m", "tools.preview", str(tmp_path), str(tmp_path),
                             "--output", str(tmp_path / "out")], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode and "pinned checkout" in result.stderr
    assert not list(tmp_path.iterdir())


def test_confirmed_connect_must_be_in_pkgmeta(authorized, tmp_path, monkeypatch):
    from tools import release
    p, _, _ = authorized
    monkeypatch.chdir(tmp_path)
    Path(p["toc"]).write_bytes((ROOT / p["toc"]).read_bytes())
    recipe = (ROOT / ".pkgmeta").read_text()
    before, _, after = recipe.partition("required-dependencies:")
    optional = after[after.index("optional-dependencies:"):]
    required = before + "required-dependencies:\n  - next\n"
    Path(".pkgmeta").write_text(required + optional)
    with pytest.raises(ValueError):
        release.check_source(p)
    Path(".pkgmeta").write_text(required + "  - fixture-only\n" + optional)
    release.check_source(p)


def test_dry_run_and_authorization_cannot_contact_remote_with_unmapped_connect(
        package, authorized, monkeypatch, capsys):
    from tools import publish, release
    p, env, event = authorized
    digests = archive(package)
    notes_hash = release.stage(p, TAG, digests, RELATION)
    Path("event.json").write_text(json.dumps(event))
    env.update(TAG=TAG, DIGESTS=json.dumps(digests), RELATION=json.dumps(RELATION),
               NOTES_HASH=notes_hash, GITHUB_EVENT_PATH="event.json")
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    p["requiredDependencies"]["connect"].update(curseforgeProjectId=None, slug=None)
    monkeypatch.setattr(publish, "product", lambda: p)
    monkeypatch.setattr(publish, "request", lambda *args: pytest.fail("unexpected network call"))
    publish.main("--dry-run")
    assert "dry run" in capsys.readouterr().out
    for mode in ("--authorize", "--publish"):
        with pytest.raises(ValueError, match="Connect"):
            publish.main(mode)
