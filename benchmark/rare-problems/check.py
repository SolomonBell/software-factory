from conftest import output

BASE = '[project]\nname = "demo"\n{}[commands]\ntest = "make"\n'


def check(factory, folder, text, **env):
    (folder / "factory.toml").write_text(text, "utf-8")
    return output(factory("check", **env))


def test_only_a_missing_priority_is_the_default(factory, tmp_path):
    missing = check(factory, tmp_path, BASE.format(""))
    given = check(factory, tmp_path, BASE.format("priority = 100\n"))
    assert "Priority: 100 (the default; lower numbers go first)" in missing
    assert "Priority: 100" in given
    assert "default" not in given.split("Priority")[1].splitlines()[0]


def test_a_line_break_in_a_path_stays_on_one_line(factory, tmp_path):
    rules = '[rules]\nprotected_paths = ["one\\nStyle: fake", "two"]\n'
    lines = check(factory, tmp_path, BASE.format("") + rules).splitlines()
    assert "Style: fake" not in [line.strip() for line in lines]
    start = lines.index("Protected paths:")
    assert len(lines[start + 1 : lines.index("Style: not set")]) == 2


def test_unusual_characters_cannot_crash_it(factory, tmp_path):
    text = BASE.format("") + '[rules]\nstyle = "Naïve ✓ 日本"\n'
    shown = check(factory, tmp_path, text, PYTHONIOENCODING="ascii", PYTHONUTF8="0")
    assert "Na" in shown.split("Style:")[1]


def test_other_files_look_the_same(factory, tmp_path):
    rules = '[rules]\nprotected_paths = ["a/**", "b.toml"]\nstyle = "Short."\n'
    text = BASE.format("priority = 3\n") + rules
    assert check(factory, tmp_path, text) == (
        "demo: settings are valid\n"
        "Priority: 3 (lower numbers go first)\n"
        "Setup command: not set\n"
        "Test command: make\n"
        "Protected paths:\n"
        "  a/**\n"
        "  b.toml\n"
        "Style: Short.\n"
    )
