import os
import shutil
import subprocess
import sys
import tomllib

import pytest
from conftest import output, refusal


def test_creates_a_project_that_works(factory, tmp_path):
    output(factory("new", "my-app"))
    folder = tmp_path / "my-app"
    names = {path.name for path in folder.iterdir()}
    assert {"README.md", ".gitignore", "factory.toml"} <= names
    assert ".git" not in names
    output(factory("check", "my-app"))
    commands = tomllib.loads((folder / "factory.toml").read_text())["commands"]
    env = tmp_path / "env"
    subprocess.run([sys.executable, "-m", "venv", env], check=True)
    path = f"{env / 'bin'}{os.pathsep}{os.environ['PATH']}"
    for command in (commands["setup"], commands["test"]):
        subprocess.run(
            command,
            shell=True,
            cwd=folder,
            check=True,
            env=os.environ | {"PATH": path},
            timeout=300,
        )


def test_a_folder_with_files_is_left_alone(factory, tmp_path):
    folder = tmp_path / "my-app"
    folder.mkdir()
    (folder / "notes.txt").write_text("mine")
    result = factory("new", "my-app")
    refusal(result)
    assert result.returncode == 1
    assert [path.name for path in folder.iterdir()] == ["notes.txt"]


def test_works_after_a_normal_install(project, tmp_path):
    """The other checks use the project's own setup, which reads its folder."""
    copy, env = tmp_path / "copy", tmp_path / "env"
    shutil.copytree(project, copy, ignore=shutil.ignore_patterns(".git"))
    subprocess.run([sys.executable, "-m", "venv", env], check=True)
    programs = env / ("Scripts" if os.name == "nt" else "bin")
    install = [programs / "python", "-m", "pip", "install", "--quiet", copy]
    subprocess.run(install, check=True, timeout=300)
    shutil.rmtree(copy)
    subprocess.run([programs / "factory", "new", "my-app"], cwd=tmp_path, check=True)
    assert (tmp_path / "my-app/factory.toml").exists()


@pytest.mark.parametrize("name", ["1app", "my app", "class", "a/b", "../up", "é!"])
def test_names_that_python_cannot_use_are_refused(factory, tmp_path, name):
    before = set(tmp_path.parent.rglob("*"))
    refusal(factory("new", name))
    assert set(tmp_path.parent.rglob("*")) == before


def test_the_readme_shows_the_command(project):
    assert "factory new" in (project / "README.md").read_text()
