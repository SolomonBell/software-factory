import os

import pytest
from conftest import git, output, refusal

OWN = (
    b"# Mine.\r\n[project]\r\nname = 'shop'\r\n\r\n[commands]\r\ntest = 'npm test'\r\n"
)
BUILDER = ".claude/agents/builder.md"


def tree(root):
    """Every file and link with its content and time, but not what git keeps."""
    found = {}
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        if name == ".git" or name.startswith(".git/") or path.is_dir():
            continue
        content = os.readlink(path) if path.is_symlink() else path.read_bytes()
        found[name] = content, path.lstat().st_mtime_ns
    return found


@pytest.fixture
def refused(factory, repo):
    """The error of an install that must fail and change nothing."""

    def run(*options):
        before = tree(repo)
        result = factory("install", repo, *options)
        error = refusal(result)
        assert result.returncode == 1
        assert tree(repo) == before
        return error

    return run


@pytest.mark.parametrize("kind", ["python", "web"])
def test_a_new_project_can_be_connected(factory, tmp_path, kind):
    output(factory("new", "my-app", "--kind", kind))
    root = tmp_path / "my-app"
    before = tree(root)
    git(tmp_path, "init", "--quiet", "my-app")
    output(factory("install", "my-app"))
    after = tree(root)
    assert {name: after[name] for name in before} == before
    assert (root / BUILDER).is_file()
    output(factory("check", "my-app"))


def test_a_valid_file_is_kept(factory, repo):
    (repo / "factory.toml").write_bytes(OWN)
    before = tree(repo)
    said = output(factory("install", repo))
    after = tree(repo)
    assert after["factory.toml"] == before["factory.toml"]
    assert BUILDER in after
    assert any(
        "factory.toml" in line and "kept" in line.lower() for line in lines(said)
    )
    assert not any(line.strip() == "factory.toml" for line in lines(said))


def lines(text):
    return text.splitlines()


@pytest.mark.parametrize(
    ("text", "reasons"),
    [
        (b"not [ valid", ["TOML"]),
        (b"[project]\npriority = 0\n", ["project.name", "commands.test", "priority"]),
        (OWN + b"tset = 'x'\r\n", ["tset"]),
        (b"\xff", ["factory.toml"]),
    ],
)
def test_one_that_is_not_valid_is_refused(repo, refused, text, reasons):
    (repo / "factory.toml").write_bytes(text)
    error = refused()
    assert all(reason in error for reason in reasons)


def test_other_files_in_the_way_are_still_refused(repo, refused):
    (repo / "factory.toml").write_bytes(OWN)
    (repo / BUILDER).parent.mkdir(parents=True)
    (repo / BUILDER).write_text("mine\n")
    error = refused()
    assert BUILDER in error
    assert "factory.toml is already" not in error


@pytest.mark.parametrize("options", [[], ["--name", "shop"]])
def test_without_a_file_the_test_command_is_needed(refused, options):
    assert "--test" in refused(*options)


def test_with_a_test_command_a_file_is_written(factory, repo):
    output(factory("install", repo, "--test", "npm test", "--name", "shop"))
    assert "npm test" in output(factory("check", repo))


@pytest.mark.parametrize(
    "options",
    [
        ["--test", "npm test"],
        ["--test", "pytest"],
        ["--name", "shop"],
        ["--test", "npm test", "--name", "shop"],
    ],
)
def test_options_that_the_file_answers_are_refused(repo, refused, options):
    (repo / "factory.toml").write_bytes(OWN)
    error = refused(*options)
    assert all(option in error for option in options[::2])


@pytest.mark.parametrize("options", [[], ["--test", "npm test"]])
def test_what_is_in_place_of_the_file(repo, refused, tmp_path, options):
    outside = tmp_path / "outside.toml"
    (repo / "factory.toml").symlink_to(outside)
    assert "factory.toml" in refused(*options)
    assert not outside.exists()
    (repo / "factory.toml").unlink()
    (repo / "factory.toml").mkdir()
    assert "factory.toml" in refused(*options)


def test_again(factory, repo):
    (repo / "factory.toml").write_bytes(OWN)
    output(factory("install", repo))
    before = tree(repo)
    said = output(factory("install", repo))
    assert tree(repo) == before
    assert "nothing" in said.lower()
    (repo / BUILDER).unlink()
    assert BUILDER in output(factory("install", repo))
    after = tree(repo)
    assert after.keys() == before.keys()
    assert after["factory.toml"] == before["factory.toml"]


def test_an_update_after_it(factory, repo):
    (repo / "factory.toml").write_bytes(OWN)
    output(factory("install", repo))
    (repo / BUILDER).write_text("mine\n")
    before = tree(repo)
    assert BUILDER in output(factory("install", repo, "--update"))
    assert tree(repo) == before


def test_the_guide_explains_it(project):
    text = " ".join((project / "docs" / "install.md").read_text().split())
    assert "A `factory.toml` that you edited counts as other content" not in text
