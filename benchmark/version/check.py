import re
import tomllib

from conftest import output


def version(project):
    text = (project / "pyproject.toml").read_text()
    return tomllib.loads(text)["project"]["version"]


def test_prints_the_version(factory, project):
    assert output(factory("--version")).strip() == f"factory {version(project)}"


def test_the_number_is_in_one_place(project):
    number = re.compile(rf"\b{re.escape(version(project))}\b")
    found = [p for p in project.glob("src/**/*.py") if number.search(p.read_text())]
    assert found == []


def test_other_commands_work_as_before(factory, tmp_path):
    (tmp_path / "factory.toml").write_text(
        '[project]\nname = "tiny"\n[commands]\ntest = "pytest"\n'
    )
    assert output(factory("check")).startswith("tiny: settings are valid")
    refusal = factory()
    assert refusal.returncode == 2
