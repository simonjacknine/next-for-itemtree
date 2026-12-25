"""Offline smoke test with pinned local Gazette and BigWigs checkouts."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from tools import release


def pinned(path, sha):
    path = Path(path).resolve()
    git = ["git", "-C", path]
    if (not (path / ".git").exists()
            or subprocess.check_output([*git, "rev-parse", "HEAD"]).decode().strip() != sha
            or subprocess.check_output([*git, "status", "--porcelain"])):
        sys.exit(f"Expected clean pinned checkout at {path}")
    return path


def retain(p, destination, digests, dist=release.DIST):
    directory = Path(destination).resolve()
    release.require(not directory.is_relative_to(Path(__file__).resolve().parents[1]),
                    "Choose an output directory outside this repository")
    name = f'{p["artifactPrefix"]}-{p["version"]}.zip'
    data = (dist / name).read_bytes()
    release.require(list(digests.values()) == [release.digest(data)], "Changed preview ZIP")
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / name).open("xb") as file:
        file.write(data)
    print(f"Retained {directory / name}")


def preview(gazette, packager, output=None):
    gazette = pinned(gazette, "c6fca7b2d9282a7b19005301d7ef22e6469070e7")
    packager = pinned(packager, "01e8631a69c69d7654c788d152630d5fed9e3812")
    p = release.product()
    tag = "v" + p["version"]
    release.check_tag(p, tag)
    release.check_source(p)
    release.check_notes(p)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "preview"
        # Reuse an existing local HEAD for the packager's Git queries. No commits,
        # tags, credentials, or writes to the original checkout are needed.
        env = dict(PATH=os.environ["PATH"], HOME=tmp, PYTHONDONTWRITEBYTECODE="1",
                   GITHUB_OUTPUT=str(Path(tmp) / "outputs"), GAZETTE_MODE="verify-zip",
                   GAZETTE_NAME=p["directory"])
        subprocess.run(["git", "clone", "-q", "--local", "--no-checkout", "--no-tags",
                        "--no-hardlinks", "--single-branch", Path.cwd(), root], check=True, env=env)
        for name in [".pkgmeta", ".gitignore", "LICENSE", "CHANGELOG.md", p["toc"], *p["runtime"]]:
            shutil.copy(name, root)
        for folder in ["docs", "tools", "tests", ".github"]:
            shutil.copytree(folder, root / folder, ignore=shutil.ignore_patterns("__pycache__"))
        toc = root / p["toc"]
        toc.write_text(toc.read_text().replace("@project-version@", tag))

        def run(*cmd):
            subprocess.run(cmd, check=True, cwd=root, env=env)

        run("git", "add", ".")
        cli = [sys.executable, gazette / "tools/gazette"]
        run(*cli, "release-notes", "--tag", tag, "--changelog", "docs/release-enUS.md",
            "--output", "RELEASE.md")
        options = ["--packager", "bigwigs", "--name", p["directory"]]
        run(*cli, "generate", *options, "--content-locale", "deDE", "--locale-alias", "enGB=enUS",
            "--locale-alias", "ptPT=ptBR",
            *(f"--translation={k}={v}" for k, v in release.translations(p).items()))
        run("bash", packager / "release.sh", "-d", "-n", "{package-name}-" + tag + "{classic}")
        run(*cli, "verify-zip", ".release/*.zip", *options, "--tag", tag,
            *(f"--locale={locale}" for locale in p["locales"]), "--github-output", env["GITHUB_OUTPUT"])
        run(sys.executable, gazette / "tools/registration.py")
        outputs = Path(env["GITHUB_OUTPUT"])

        def values():
            return dict(line.split("=", 1) for line in outputs.read_text().splitlines())

        env.update(TAG=tag, DIGESTS=values()["archive-digests"], RELATION=values()["curseforge-relation"])
        run(sys.executable, "-m", "tools.release", "stage")
        env.update(NOTES_HASH=values()["notes_hash"])
        run(sys.executable, "-m", "tools.publish", "--dry-run")
        print((root / "dist/RELEASE.md").read_text())
        print((root / "dist/SHA256SUMS.txt").read_text())
        if output is not None:
            retain(p, output, json.loads(env["DIGESTS"]), root / release.DIST)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gazette")
    parser.add_argument("packager")
    parser.add_argument("--output", type=Path, help="Keep the verified ZIP outside this repository")
    args = parser.parse_args()
    preview(args.gazette, args.packager, args.output)
