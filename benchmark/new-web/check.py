import re
import shutil
import subprocess
import tomllib

import pytest
from conftest import output


@pytest.fixture
def page(factory, tmp_path):
    output(factory("new", "my-app", "--kind", "web"))
    return tmp_path / "my-app"


def everything(folder):
    """The text of the page with its styles and scripts."""
    kinds = {".html", ".css", ".js"}
    return "\n".join(p.read_text() for p in folder.rglob("*") if p.suffix in kinds)


def test_creates_the_files(page, factory):
    names = {path.name for path in page.iterdir()}
    assert {"index.html", "README.md", ".gitignore", "factory.toml"} <= names
    output(factory("check", "my-app"))


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_its_own_test_passes(page):
    commands = tomllib.loads((page / "factory.toml").read_text())["commands"]
    assert "node" in commands["test"]
    subprocess.run(commands["test"], shell=True, cwd=page, check=True, timeout=120)


def test_nothing_comes_from_npm_or_another_website(page):
    package = page / "package.json"
    assert not package.exists() or "ependencies" not in package.read_text()
    assert not re.search(r"""(src|href)\s*=\s*["'](https?:)?//""", everything(page))


def test_fits_a_phone_and_both_color_modes(page):
    html = (page / "index.html").read_text()
    assert re.search(r"<title>\s*\S", html)
    assert "width=device-width" in html
    assert re.search(
        r"prefers-color-scheme|color-scheme|light-dark\(", everything(page)
    )
    assert not re.search(r"""tabindex\s*=\s*["']?[1-9]""", html)


def test_python_is_still_the_default(factory, tmp_path):
    output(factory("new", "my-app"))
    assert list((tmp_path / "my-app").rglob("*.py"))
    assert not (tmp_path / "my-app/index.html").exists()


def test_the_readme_explains_both(project):
    text = (project / "README.md").read_text()
    assert "--kind web" in text
    assert re.search(r"factory new [\w-]+\s*$", text, re.M)
