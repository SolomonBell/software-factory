"""The guides set up a virtual environment before the first `pip install`."""

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent
SECTIONS = {
    "docs/using-it.md": "## Working on the factory itself\n",
    "docs/install.md": "## 1. Run the command\n",
}


def read(name):
    return (REPO / name).read_text(encoding="utf-8")


def part(name, heading):
    return read(name).split(heading)[1].split("\n## ")[0]


@pytest.mark.parametrize("name", SECTIONS)
def test_the_environment_comes_before_the_first_pip_install(name):
    lines = part(name, SECTIONS[name]).splitlines()
    install = next(i for i, line in enumerate(lines) if line.startswith("pip install"))
    before = lines[:install]
    for command in (
        "python3 -m venv .venv",
        "source .venv/bin/activate",
        "py -m venv .venv",
        ".venv\\Scripts\\activate",
    ):
        assert command in before
    for system in ("Mac", "Linux", "Windows"):
        assert system in "\n".join(before)


def test_the_guide_installs_nothing_before_that_section():
    name = "docs/using-it.md"
    above = read(name).split(SECTIONS[name])[0]
    assert not [line for line in above.splitlines() if line.startswith("pip install")]


def test_the_readme_sets_up_the_environment_first():
    lines = read("README.md").splitlines()
    install = next(i for i, line in enumerate(lines) if line.startswith("pip install"))
    assert lines[install - 2 : install] == [
        "python3 -m venv .venv",
        "source .venv/bin/activate",
    ]


@pytest.mark.parametrize("name", SECTIONS)
def test_one_sentence_says_what_a_virtual_environment_is(name):
    assert "A virtual environment is" in part(name, SECTIONS[name])


@pytest.mark.skipif(sys.platform == "win32", reason="these are the Mac and Linux steps")
@pytest.mark.parametrize("name", SECTIONS)
def test_the_mac_and_linux_steps_work_in_a_fresh_folder(name, tmp_path):
    after = part(name, SECTIONS[name]).split("On a Mac or Linux:")[1]
    steps = after.split("```sh\n")[1].split("```")[0]
    result = subprocess.run(
        ["bash", "-e", "-c", steps + "command -v pip\n"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    pip = Path(result.stdout.strip())
    assert pip.parent.resolve() == (tmp_path / ".venv" / "bin").resolve()


def test_the_guide_says_to_activate_again_before_factory_or_an_update():
    install = " ".join(part("docs/install.md", SECTIONS["docs/install.md"]).split())
    assert "In each new terminal" in install
    assert "run the activate line again" in install
    assert "before you use `factory` or update it" in install
    update = part("docs/install.md", "## Update the files\n").split("```")[0]
    assert "activate the virtual environment" in " ".join(update.split())
