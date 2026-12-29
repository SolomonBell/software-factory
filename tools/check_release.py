"""Test a trusted local factory wheel in a disposable environment, offline."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import tomllib
import venv
from pathlib import Path
from zipfile import BadZipFile, ZipFile


def resources(source):
    """Expected package files, derived independently from the install manifest."""
    target = "software_factory/"
    files = {target + "checks.yml": source / "src/software_factory/checks.yml"}
    for name in ("idea", "pause", "task"):
        files[target + f"forms/{name}.yml"] = (
            source / f".github/ISSUE_TEMPLATE/{name}.yml"
        )
    for folder in ("agents", "skills", "specialists"):
        for item in (source / ".claude" / folder).rglob("*"):
            if item.is_file() and item.suffix in {".md", ".js"}:
                rel = item.relative_to(source / ".claude").as_posix()
                files[target + "claude/" + rel] = item
    for item in (source / "src/software_factory").glob("*.py"):
        files[target + item.name] = item
    return files


class BundleError(ValueError):
    """A fixed diagnostic safe to print without paths or archive contents."""


def _metadata(source):
    with (source / "pyproject.toml").open("rb") as stream:
        version = tomllib.load(stream)["project"]["version"]
    prefix = f"software_factory-{version}.dist-info/"
    return {
        prefix + name
        for name in (
            "METADATA",
            "WHEEL",
            "RECORD",
            "entry_points.txt",
            "top_level.txt",
            "licenses/LICENSE",
        )
    }


def verify_bundle(wheel, source):
    expected = resources(source)
    with ZipFile(wheel) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise BundleError("duplicate wheel entries")
        if expected.keys() - set(names):
            raise BundleError("missing wheel resources")
        if set(names) - expected.keys() - _metadata(source):
            raise BundleError("unexpected wheel content")
        for name, path in expected.items():
            if archive.read(name) != path.read_bytes():
                raise BundleError("different wheel resource contents")
    return len(expected)


def exercise(folder, python):
    """Exercise installed code, with no real remote and no user repository."""
    project = folder / "sample"
    project.mkdir()
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("GIT_", "PYTHON"))
    }
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

    def run(*args):
        return subprocess.run(
            args,
            cwd=project,
            env=env,
            text=True,
            capture_output=True,
            check=True,
            timeout=60,
        ).stdout

    def factory(*args):
        return run(
            python.with_name("factory.exe" if os.name == "nt" else "factory"), *args
        )

    run("git", "init", "--quiet", "--initial-branch=main", "--template=")
    run("git", "config", "user.name", "Release check")
    run("git", "config", "user.email", "fixture@example.invalid")
    run("git", "remote", "add", "origin", str(folder / "offline.git"))
    marker = project / "owner.txt"
    marker.write_bytes(b"Keep this user file.\n")
    factory("install", ".", "--test", "git status")
    manifest = project / ".claude/factory-files.json"
    before = manifest.read_bytes()
    run("git", "add", ".")
    run("git", "commit", "--quiet", "-m", "Local sample")
    # Model a fetched main tip without pushing or fetching anything.
    run("git", "update-ref", "refs/remotes/origin/main", "HEAD")
    factory("check")
    factory("doctor")
    factory("install", ".", "--update")
    if manifest.read_bytes() != before or run("git", "status", "--porcelain"):
        raise ValueError("same-version update changed the fixture")
    factory("install", ".", "--remove")
    if manifest.exists() or marker.read_bytes() != b"Keep this user file.\n":
        raise ValueError("removal did not preserve the expected files")


def check(wheel, source):
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        candidate = folder / "candidate"
        candidate.mkdir()
        staged = candidate / wheel.name
        shutil.copyfile(wheel, staged)
        digest = hashlib.sha256(staged.read_bytes()).hexdigest()

        def require_unchanged():
            if hashlib.sha256(staged.read_bytes()).hexdigest() != digest:
                raise BundleError("staged wheel changed during verification")

        count = verify_bundle(staged, source)
        require_unchanged()
        env = folder / "env"
        venv.create(env, with_pip=True)
        python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        require_unchanged()
        subprocess.run(
            [
                python,
                "-I",
                "-m",
                "pip",
                "--isolated",
                "install",
                "--no-index",
                "--no-deps",
                "--quiet",
                staged.resolve(),
            ],
            cwd=folder,
            capture_output=True,
            check=True,
            timeout=120,
        )
        require_unchanged()
        exercise(folder, python)
        require_unchanged()
    return {
        "wheel": wheel.name,
        "sha256": digest,
        "files_verified": count,
        "lifecycle": "passed",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(check(args.wheel, Path(__file__).resolve().parents[1])))
    except BundleError as error:
        parser.error(str(error))
    except BadZipFile:
        parser.error("invalid wheel archive")
    except (OSError, subprocess.SubprocessError, ValueError, RuntimeError):
        parser.error("wheel verification or offline lifecycle failed")


if __name__ == "__main__":
    main()

