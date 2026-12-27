from pathlib import Path

import pytest

from software_factory.settings import Settings, SettingsError, load, parse

MINIMAL = {"project": {"name": "app"}, "commands": {"test": "pytest"}}


def problems(data):
    with pytest.raises(SettingsError) as caught:
        parse(data)
    return caught.value.problems


def test_minimal_file_gets_defaults():
    assert parse(MINIMAL) == Settings(name="app", test="pytest")


def test_this_repo_has_valid_settings():
    project = load(Path(__file__).parent.parent)
    assert project.protects(".github/workflows/tests.yml")
    assert project.protects("factory.toml")
    assert project.protects("CLAUDE.md")
    assert project.protects("docs/CLAUDE.md")
    assert project.protects(".mcp.json")
    # Tasks may add commands. The checks themselves are in guard.py.
    assert not project.protects("src/software_factory/cli.py")


def test_every_problem_is_reported_at_once():
    assert problems({"project": {"priority": 0}}) == [
        "project.name is required and must be text",
        "commands.test is required and must be text",
        "project.priority must be a whole number, 1 or more",
    ]


def test_misspelled_rule_is_rejected():
    data = MINIMAL | {"rules": {"protected_path": ["secrets/**"]}}
    assert problems(data) == ["unknown setting: rules.protected_path"]


def test_unknown_section_is_rejected():
    assert problems(MINIMAL | {"rule": {}}) == ["unknown section: rule"]


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ("x", "specialists must be a table"),
        ({"cook": "x"}, "specialists.cook must be a table"),
        ({"cook": {"rule": []}}, "unknown setting: specialists.cook.rule"),
        ({"cook": {"off": "yes"}}, "specialists.cook.off must be true or false"),
        ({"cook": {"rules": "x"}}, "specialists.cook.rules must be a list"),
        ({"cook": {"checks": ["a\nb"]}}, "specialists.cook.checks must be a list"),
        ({"cook": {"rules": ["x"] * 11}}, "specialists.cook.rules has 11 texts"),
    ],
)
def test_wrong_changes_to_a_specialist_are_rejected(changes, problem):
    [found] = problems(MINIMAL | {"specialists": changes})
    assert found.startswith(problem)


@pytest.mark.parametrize("value", ["secrets/**", [1], [""]])
def test_protected_paths_must_be_a_list_of_paths(value):
    data = MINIMAL | {"rules": {"protected_paths": value}}
    assert problems(data) == ["rules.protected_paths must be a list of paths"]


def test_priority_rejects_true():
    data = MINIMAL | {"project": {"name": "app", "priority": True}}
    assert problems(data) == ["project.priority must be a whole number, 1 or more"]


def test_section_must_be_a_table():
    assert "commands must be a table" in problems(MINIMAL | {"commands": "pytest"})


def test_missing_file(tmp_path):
    with pytest.raises(SettingsError, match="no factory.toml"):
        load(tmp_path)


def test_broken_toml(tmp_path):
    (tmp_path / "factory.toml").write_text("[project")
    with pytest.raises(SettingsError, match="not valid TOML"):
        load(tmp_path)


@pytest.mark.parametrize(
    ("pattern", "path", "expected"),
    [
        ("secrets/**", "secrets/a/b.txt", True),
        ("secrets/**", "my-secrets/a.txt", False),
        ("*.env", "prod.env", True),
        ("*.env", "config/prod.env", False),
        ("**/*.env", "config/deep/prod.env", True),
        ("**/*.env", "prod.env", True),
        ("a?.py", "ab.py", True),
        ("a?.py", "a/.py", False),
        ("secrets/**", "./secrets/a.txt", True),
        ("secrets/**", "src/../secrets/a.txt", True),
        ("secrets/**", "src\\..\\secrets\\a.txt", True),
        ("secrets/**", "Secrets/a.txt", True),
        ("secrets/**", "../elsewhere.txt", True),
    ],
)
def test_protected_path_matching(pattern, path, expected):
    project = Settings(name="app", test="pytest", protected_paths=(pattern,))
    assert project.protects(path) is expected
