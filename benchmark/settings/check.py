import re

from conftest import output, refusal

FULL = """\
[project]
name = "demo"
priority = 37
[commands]
setup = "make ready"
test = "make verify"
[rules]
protected_paths = ["secret/**", "locked.toml"]
style = "Prefer tiny modules."
"""


def test_a_full_file_is_explained(factory, tmp_path):
    (tmp_path / "factory.toml").write_text(FULL)
    first, *rest = output(factory("check")).splitlines()
    assert first == "demo: settings are valid"
    text = "\n".join(rest)
    for value in (
        "37",
        "make ready",
        "make verify",
        "secret/**",
        "locked.toml",
        "Prefer tiny modules.",
    ):
        assert value in text


def test_missing_settings_are_named(factory, tmp_path):
    (tmp_path / "factory.toml").write_text(
        '[project]\nname = "tiny"\n[commands]\ntest = "make verify"\n'
    )
    first, *rest = output(factory("check")).splitlines()
    assert first == "tiny: settings are valid"
    text = "\n".join(rest).lower()
    for setting in ("priority", "setup", "protected", "style"):
        assert setting in text
    assert "100" in text
    # The other three have no default that applies.
    assert len(re.findall(r"not set|none|empty|default|missing", text)) >= 3


def test_an_invalid_file_prints_only_errors(factory, tmp_path):
    (tmp_path / "factory.toml").write_text('[project]\nname = "x"\npriority = "a"\n')
    result = factory("check")
    assert "priority" in refusal(result)
    assert result.returncode == 1
    assert result.stdout == b""
