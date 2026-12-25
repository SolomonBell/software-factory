from software_factory.cli import main

VALID = """
[project]
name = "app"
[commands]
test = "pytest"
[rules]
protected_paths = ["secrets/**"]
"""


def test_check_accepts_a_valid_file(tmp_path, capsys):
    (tmp_path / "factory.toml").write_text(VALID)
    assert main(["check", str(tmp_path)]) == 0
    assert capsys.readouterr().out == "app: settings are valid\n"


def test_check_fails_when_the_file_is_missing(tmp_path, capsys):
    assert main(["check", str(tmp_path)]) == 1
    assert "error: no factory.toml" in capsys.readouterr().err


def test_protects_reports_both_answers(tmp_path, capsys):
    (tmp_path / "factory.toml").write_text(VALID)
    main(["protects", "secrets/key.txt", str(tmp_path)])
    main(["protects", "app.py", str(tmp_path)])
    assert capsys.readouterr().out == (
        "secrets/key.txt: protected\napp.py: not protected\n"
    )
