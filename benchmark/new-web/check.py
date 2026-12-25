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


def index(folder):
    (found,) = folder.rglob("index.html")
    return found.read_text()


def test_creates_the_files(page, factory):
    names = {path.name for path in page.iterdir()}
    assert {"README.md", ".gitignore", "factory.toml"} <= names
    assert index(page)
    output(factory("check", "my-app"))


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_its_own_test_passes(page):
    commands = tomllib.loads((page / "factory.toml").read_text())["commands"]
    subprocess.run(commands["test"], shell=True, cwd=page, check=True, timeout=120)
    scripts = [p for p in page.rglob("*") if p.suffix in {".js", ".mjs", ".cjs"}]
    assert any("node:test" in path.read_text() for path in scripts)


def test_loads_nothing_from_npm_or_another_website(page):
    package = page / "package.json"
    assert not package.exists() or "ependencies" not in package.read_text()
    outside = r"""["']?(https?:)?//"""
    loads = rf"""src\s*=\s*{outside}|<link[^>]*href\s*=\s*{outside}"""
    loads += rf"""|url\(\s*{outside}|@import\s+{outside}"""
    assert not re.search(loads, everything(page))


def test_fits_a_phone_and_both_color_modes(page):
    html = index(page)
    assert re.search(r"<title>\s*\S", html)
    assert "width=device-width" in html
    assert re.search(
        r"prefers-color-scheme|color-scheme|light-dark\(", everything(page)
    )


def test_can_be_used_with_a_keyboard(page):
    html = index(page)
    assert not re.search(r"""tabindex\s*=\s*["']?[1-9]""", html)
    clickable = re.findall(r"<(?:div|span|p|li|img)\b[^>]*\bonclick[^>]*>", html)
    assert all("tabindex" in tag for tag in clickable)
    # A text field alone doesn't make something else that is clicked reachable.
    if re.search(r"""onclick|["']click["']""", everything(page)):
        controls = r"""<(button|a|select|summary)\b|tabindex"""
        controls += r"""|<input[^>]*type=["']?(button|submit|checkbox|radio|range)"""
        controls += r"""|createElement\(\s*["'`](button|a|select|summary)"""
        assert re.search(controls, everything(page), re.I)


def test_python_is_still_the_default(factory, tmp_path):
    output(factory("new", "my-app"))
    assert list((tmp_path / "my-app").rglob("*.py"))
    assert not list((tmp_path / "my-app").rglob("index.html"))


def test_the_readme_explains_both(project):
    text = (project / "README.md").read_text()
    assert "--kind web" in text
    assert re.search(r"factory new [\w<>-]+(?![\w<>-]| +--kind)", text)
