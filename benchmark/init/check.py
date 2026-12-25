import tomllib

import pytest
from conftest import output, refusal


def load(folder):
    return tomllib.loads((folder / "factory.toml").read_text("utf-8"))


def test_writes_a_file_in_the_current_folder(factory, tmp_path):
    folder = tmp_path / "my-project"
    folder.mkdir()
    output(factory("init", "--test", "npm test", cwd=folder))
    settings = load(folder)
    assert settings["project"]["name"] == "my-project"
    assert settings["commands"]["test"] == "npm test"
    assert {"factory.toml", ".github/**"} <= set(settings["rules"]["protected_paths"])
    assert (folder / "factory.toml").read_text().count("#") >= 3


def test_writes_a_file_in_another_folder_with_a_name(factory, tmp_path):
    (tmp_path / "a").mkdir()
    output(factory("init", "a", "--test", "make", "--name", "Other name"))
    assert load(tmp_path / "a")["project"]["name"] == "Other name"


@pytest.mark.parametrize(
    "text", ['say "hi"', "it's", r"C:\new\table", "tick ''' and \"\"\" quotes"]
)
def test_quotes_and_backslashes_survive(factory, tmp_path, text):
    output(factory("init", "--test", text, "--name", text))
    settings = load(tmp_path)
    assert settings["project"]["name"] == settings["commands"]["test"] == text
    output(factory("check"))


def test_an_existing_file_is_left_alone(factory, tmp_path):
    (tmp_path / "factory.toml").write_text("mine")
    result = factory("init", "--test", "make")
    assert "factory.toml" in refusal(result)
    assert result.returncode == 1
    assert (tmp_path / "factory.toml").read_text() == "mine"


def test_the_test_command_is_needed(factory, tmp_path):
    assert "test" in refusal(factory("init"))
    assert not (tmp_path / "factory.toml").exists()


def test_the_readme_shows_the_command(project):
    assert "factory init" in (project / "README.md").read_text()
