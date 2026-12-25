"""Publish a verified NextItemTree bundle once. Dry runs use no network or credentials."""
import json
import os
import secrets
import sys
from http.client import HTTPSConnection
from pathlib import Path

from tools.release import (ADDON, REPO, REPO_ID, check_dependencies, check_tag, digest,
                           load_assets, product, require)

GITHUB = "api.github.com"
CF = "wow.curseforge.com"
BASE = f"/repos/{REPO}"


def positive(value):
    return type(value) is int and value > 0


def check_projects(p):
    check_dependencies(p)
    project = p["curseforgeProjectId"]
    connect = p["requiredDependencies"]["connect"]
    reserved = {1709717}  # Core
    require(positive(project) and project not in reserved, "Missing or conflicting plugin project ID")
    dependency = connect["curseforgeProjectId"]
    require(positive(dependency) and dependency not in reserved and dependency != project
            and connect["slug"], "Unresolved or conflicting Connect project")


def authorize(p, tag, env, event):
    check_tag(p, tag)
    check_projects(p)
    connect = p["requiredDependencies"]["connect"]
    require(str(p["curseforgeProjectId"]) == env.get("CURSEFORGE_PROJECT_ID")
            and str(connect["curseforgeProjectId"]) == env.get("CONNECT_CURSEFORGE_PROJECT_ID")
            and connect["slug"] == env.get("CONNECT_CURSEFORGE_SLUG"), "Unconfirmed project mapping")
    require(p["channel"] == "stable" and p["uploadStatus"] == "approved"
            and env.get("CURSEFORGE_ENABLED") == "true", "Publishing disabled")
    require(env["GITHUB_REPOSITORY"] == REPO and env["GITHUB_REPOSITORY_ID"] == str(REPO_ID)
            and env["GITHUB_EVENT_NAME"] == "release" and event["action"] == "published"
            and env["GITHUB_REF"] == f"refs/tags/{tag}" and env["GITHUB_REF_PROTECTED"] == "true",
            "Expected protected ItemTree plugin release")
    return stable_release(event["release"], tag)


def stable_release(release, tag):
    require(release["tag_name"] == tag and release["draft"] is False
            and release["prerelease"] is False and positive(release["id"]), "Not a stable release")
    return release["id"]


def game_versions(p, rows):
    ids = []
    for client in p["flavors"].values():
        version = client["build"].rsplit(".", 1)[0]
        matches = [r["id"] for r in rows if r["name"] == version
                   and r["gameVersionTypeID"] == client["gameVersionTypeID"]]
        require(len(matches) == 1 and positive(matches[0]) and matches[0] not in ids,
                "Invalid or ambiguous CurseForge game versions")
        ids.append(matches[0])
    return ids


def request(host, path, body=None, mime="application/json"):
    # Fixed endpoints only. No redirects, server bodies in logs, or automatic retries.
    headers = {"User-Agent": ADDON, "Content-Type": mime}
    if host == CF:
        headers["X-Api-Token"] = os.environ["CF_API_TOKEN"]
    else:
        require(host in (GITHUB, "uploads.github.com"), "Unknown host")
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    conn = HTTPSConnection(host, timeout=90)
    try:
        conn.request("GET" if body is None else "POST", path, body, headers)
        response = conn.getresponse()
        require(200 <= response.status < 300, f"{host} HTTP {response.status}")
        return json.loads(response.read())
    except Exception:
        raise ValueError(f"{host} request failed. Check reservation and remote state before retrying.") from None
    finally:
        conn.close()


def multipart(metadata, filename, data):
    boundary = secrets.token_hex(24)
    prefix = (f'--{boundary}\r\nContent-Disposition: form-data; name="metadata"\r\n'
              f'Content-Type: application/json\r\n\r\n{json.dumps(metadata)}\r\n'
              f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
              'Content-Type: application/zip\r\n\r\n')
    return (prefix.encode() + data + f"\r\n--{boundary}--\r\n".encode(),
            f"multipart/form-data; boundary={boundary}")


def send(p, tag, sha, release_id, assets, relation):
    check_projects(p)
    require(relation == {"slug": "addon-gazette", "type": "optionalDependency"},
            "Expected Gazette optional relation")
    projects = [{"slug": p["requiredDependencies"][key]["slug"], "type": "requiredDependency"}
                for key in p["requiredProductIds"]]
    projects.append(relation)
    projects.extend({"slug": slug, "type": "optionalDependency"}
                    for slug in p["optionalDependencies"] if slug != relation["slug"])
    release = request(GITHUB, f"{BASE}/releases/tags/{tag}")
    require(stable_release(release, tag) == release_id and not release["assets"],
            "Changed release or existing assets. Never overwrite")
    require(request(GITHUB, f"{BASE}/commits/refs/tags/{tag}")["sha"] == sha, "Moved tag")
    versions = game_versions(p, request(CF, "/api/game/versions"))
    metadata = {"displayName": f'{p["displayName"]} {p["version"]}', "releaseType": "release",
                "changelog": assets["RELEASE.md"].decode(), "changelogType": "markdown",
                "gameVersions": versions, "relations": {"projects": projects}}
    filename = next(name for name in assets if name.endswith(".zip"))
    payload, mime = multipart(metadata, filename, assets[filename])

    def attach(name, data):
        result = request("uploads.github.com", f"{BASE}/releases/{release_id}/assets?name={name}",
                         data, "application/octet-stream")
        require(result["state"] == "uploaded" and result["digest"] == "sha256:" + digest(data),
                "GitHub asset digest missing or incorrect")

    # Atomic create, never update or remove. A timeout may mean CF accepted the file.
    ref = f"refs/tags/curseforge/{tag}/Forever"
    request(GITHUB, f"{BASE}/git/refs", json.dumps({"ref": ref, "sha": sha}).encode())
    for name, data in assets.items():
        attach(name, data)
    result = request(CF, f'/api/projects/{p["curseforgeProjectId"]}/upload-file', payload, mime)
    require(positive(result.get("id")), "No file ID. Reconcile the reservation manually")
    receipt = {"repository": REPO, "tag": tag, "commit": sha, "releaseId": release_id,
               "fileId": result["id"], "filename": filename, "sha256": digest(assets[filename]),
               "gameVersions": versions, "relations": metadata["relations"]}
    print(f'CurseForge file {receipt["fileId"]} accepted for {tag} at {sha}')
    attach("curseforge.json", json.dumps(receipt, indent=2).encode())


def main(mode):
    p, env = product(), os.environ
    tag = env["TAG"]
    relation = json.loads(env["RELATION"])
    assets = load_assets(p, tag, json.loads(env["DIGESTS"]), relation, env["NOTES_HASH"])
    if mode == "--dry-run":
        print(f"Verified {REPO} {tag} · dry run only · {p['uploadStatus']}")
        return
    require(mode in ("--authorize", "--publish"), "Choose --dry-run, --authorize or --publish")
    release_id = authorize(p, tag, env, json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text()))
    if mode == "--publish":
        require(env.get("CF_API_TOKEN") and env.get("GH_TOKEN"), "Missing upload credentials")
        send(p, tag, env["GITHUB_SHA"], release_id, assets, relation)


if __name__ == "__main__":
    main(*sys.argv[1:])
