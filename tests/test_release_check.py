import runpy
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).parents[1]
CHECK = runpy.run_path(str(ROOT / "tools" / "check_release.py"))


@pytest.mark.parametrize("problem", ["missing", "different", None])
def test_package_inputs_must_match_checkout(tmp_path, problem):
    files = CHECK["resources"](ROOT)
    for path in (
        "checks.yml",
        "claude/agents/builder.md",
        "claude/skills/run-task/SKILL.md",
        "claude/skills/take-pictures/shoot.js",
        "claude/specialists/shared/rules.md",
        "forms/task.yml",
        "cli.py",
    ):
        assert "software_factory/" + path in files
    wheel = tmp_path / "fixture.whl"
    with ZipFile(wheel, "w") as archive:
        for name, source in files.items():
            if name.endswith("/builder.md") and problem:
                if problem == "different":
                    archive.writestr(name, b"obsolete instructions")
                continue
            archive.write(source, name)
    verify = CHECK["verify_bundle"]
    if problem:
        with pytest.raises(ValueError, match=problem):
            verify(wheel, ROOT)
    else:
        assert verify(wheel, ROOT) == len(files)
