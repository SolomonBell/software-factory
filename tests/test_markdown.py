import subprocess
from pathlib import Path

import pytest
from conftest import commit, guide_part

from software_factory import markdown
from software_factory.cli import _command_options, _parser, main

ROOT = Path(__file__).parent.parent


@pytest.fixture
def check(repo, capsys):
    """Commit a text as doc.md and give what factory docs says about it."""

    def run(text):
        commit(repo, "doc.md", text)
        failed = main(["docs", str(repo)])
        lines = capsys.readouterr().err.splitlines()
        assert failed == bool(lines)
        return [line.removeprefix("error: ") for line in lines]

    return run


def test_only_tracked_files_are_checked(repo, capsys):
    commit(repo, "docs/deep/Guide.MD", "[a](gone.md)\n")
    (repo / "draft.md").write_text("[a](gone.md)\n")
    assert main(["docs", str(repo)]) == 1
    expected = "error: docs/deep/Guide.MD:1: no file docs/deep/gone.md\n"
    assert capsys.readouterr().err == expected


def test_the_current_folder_is_the_default(repo, capsys, monkeypatch):
    commit(repo, "doc.md", "[a](gone.md)\n")
    monkeypatch.chdir(repo)
    assert main(["docs"]) == 1
    assert capsys.readouterr().err == "error: doc.md:1: no file gone.md\n"


def test_a_folder_inside_the_project(repo, capsys):
    commit(repo, "outside.md", "[a](gone.md)\n")
    commit(repo, "docs/in.md", "[a](../README.md) [b](/README.md) [c](/gone.md)\n")
    assert main(["docs", str(repo / "docs")]) == 1
    assert capsys.readouterr().err == "error: in.md:1: no file ../gone.md\n"


def test_a_tracked_file_that_was_deleted_is_skipped(repo):
    commit(repo, "doc.md", "[a](gone.md)\n")
    (repo / "doc.md").unlink()
    assert main(["docs", str(repo)]) == 0


def test_broken_links_are_listed_with_their_line(check):
    text = """# Title

See [one](gone.md) and
![two](img/gone.png "A title").

[three]: <gone too.md>
[four]: other.md 'Title'

- [five](#nowhere)
- [six](README.md#nowhere)

| [seven](7.md) | x |
| --- | --- |
| y | [![eight](8.png)](9.md) |
"""
    assert check(text) == [
        "doc.md:3: no file gone.md",
        "doc.md:4: no file img/gone.png",
        "doc.md:6: no file gone too.md",
        "doc.md:7: no file other.md",
        "doc.md:9: no heading #nowhere in doc.md",
        "doc.md:10: no heading #nowhere in README.md",
        "doc.md:12: no file 7.md",
        "doc.md:14: no file 8.png",
        "doc.md:14: no file 9.md",
    ]


@pytest.mark.parametrize(
    "text, line",
    [
        ('<a href="gone.md">x</a>', 1),
        ('<p align="center">\n<img src="gone.md">\n</p>', 2),
        ('<p>\n    <img\n      alt="a > b"\n      src="gone.md"/>\n</p>', 4),
        ("text <A HREF='gone.md'>x</A>", 1),
        ("<img src=gone.md>", 1),
        ('# <img src="gone.md"> Title', 1),
        ('[<img src="gone.md">](README.md)', 1),
        ('| x |\n| --- |\n| <img src="gone.md"> |', 3),
        ('<!-- note --><img src="gone.md">', 1),
        ('<!--\n\nnote\n--> <img src="gone.md">', 4),
    ],
)
def test_broken_links_in_html_are_listed(check, text, line):
    assert check(f"{text}\n") == [f"doc.md:{line}: no file gone.md"]


def test_headings_in_html_links_are_checked(check):
    text = '<a href="#title">x</a> <a href="#nowhere">y</a>\n\n# Title\n'
    assert check(text) == ["doc.md:1: no heading #nowhere in doc.md"]


@pytest.mark.parametrize(
    "link",
    [
        r'[a](gone.md "x \"y\" z")',
        r"[a](gone.md 'it\'s')",
        r"[a](gone.md (a \) b))",
        r'[a]: gone.md "x \"y\" z"',
        r"[a]: gone.md 'it\'s'",
    ],
)
def test_titles_can_have_escaped_marks(check, link):
    assert check(f"{link}\n") == ["doc.md:1: no file gone.md"]


def test_markdown_files_with_the_long_ending(repo, capsys):
    commit(repo, "long.markdown", "# Title\n\n[a](gone.md)\n")
    commit(repo, "doc.md", "[a](long.markdown#title) [b](long.markdown#nowhere)\n")
    assert main(["docs", str(repo)]) == 1
    assert capsys.readouterr().err.splitlines() == [
        "error: doc.md:1: no heading #nowhere in long.markdown",
        "error: long.markdown:3: no file gone.md",
    ]


def test_the_line_is_right_after_code_and_wrapped_text(check):
    text = "```toml\na\n\nb\n```\n\n1. a [long\n   name](gone.md)\n"
    assert check(text) == ["doc.md:8: no file gone.md"]


@pytest.mark.parametrize(
    "link",
    [
        "[a](README.md)",
        "[a\nb](README.md)",
        "[`code`](README.md)",
        "[a](/README.md)",
        "[a](./docs/../README.md)",
        "[a](docs)",
        "[a](docs/)",
        "[a](docs/my%20file.md)",
        "[a](<docs/my file.md> 'Title')",
        "[a](docs/x_(y).md)",
        r"[a](docs/x\_\(y\).md)",
        "[a](docs/x_(y).md?plain=1#L3)",
        "[a]()",
        "[a](#)",
        "[a](#top)",
        "[a](../elsewhere/x.md)",
        "[a]: README.md",
        "[^1]: gone.md",
        "[Note]: this is not a link",
        r"\[a](gone.md)",
        r"[a\](gone.md)",
        "a](gone.md)",
        "<!-- [a](gone.md) -->",
        "text <!-- [a](gone.md) --> text",
        "<!--\n\n[a](gone.md)\n\n-->",
        '<a href="docs/my%20file.md">x</a>',
        '<img alt="a src=gone.md" data-src="gone.md" src="docs/x_(y).md">',
        r'\<a href="gone.md">',
        '<!-- <a href="gone.md"> -->',
        '<!--\n\n<a href="gone.md">\n\n-->',
    ],
)
def test_links_that_are_fine(repo, check, link):
    commit(repo, "docs/my file.md", "")
    commit(repo, "docs/x_(y).md", "")
    assert check(f"{link}\n") == []


@pytest.mark.parametrize(
    "heading, anchor",
    [
        ("# Hello World", "hello-world"),
        ("## What's new, 2.0? ##", "whats-new-20"),
        ("Two words\n===", "two-words"),
        ("Two words\n---", "two-words"),
        ("# `factory check` & _more_ snake_case", "factory-check--more-snake_case"),
        ("# **Bold** [link](README.md) [`x_y`](README.md)", "bold-link-x_y"),
        ("# Caf\u00e9 \u00dcber", "caf%C3%A9-%C3%BCber"),
        ("# \U0001f680 Launch", "-launch"),
        ("- # In a list", "in-a-list"),
        ("> # In a quote", "in-a-quote"),
        ("# Same\n\n# Same", "same-1"),
        ('<a id="spot"></a>', "spot"),
        ("<a name='spot'></a>text", "spot"),
        ('<h2 align="center">Big news</h2>', "big-news"),
        ('<!-- note --><a id="spot"></a>', "spot"),
    ],
)
def test_headings_follow_githubs_rules(repo, check, heading, anchor):
    commit(repo, "other.md", f"{heading}\n")
    assert check(f"[a](other.md#{anchor})\n") == []
    assert check(f"[a](other.md#{anchor}-9)\n") != []


@pytest.mark.parametrize(
    "text", ["```\n# Hidden\n```", "    # Hidden", "#Hidden", "- Hidden\n---"]
)
def test_what_only_looks_like_a_heading(repo, check, text):
    commit(repo, "other.md", f"{text}\n")
    expected = ["doc.md:1: no heading #hidden in other.md"]
    assert check("[a](other.md#hidden)\n") == expected


@pytest.mark.parametrize(
    "text, line, name",
    [
        ("Run `factory nope`.", 1, "nope"),
        ("Run `factory\nnope` or not", 1, "nope"),
        ("a\nb `` factory nope ``", 2, "nope"),
        ("# Use `factory nope`", 1, "nope"),
        ("```sh\n\nfactory check\nfactory nope . --now\n```", 4, "nope"),
        ("```\n$ factory nope\n```", 2, "nope"),
        ("~~~console\n$ factory nope\n~~~", 2, "nope"),
        ("1. Do:\n\n   ```bash\n   factory nope\n   ```", 4, "nope"),
        ("- ```sh\n  factory nope\n  ```", 2, "nope"),
        ("> ```sh\n> factory nope\n> ```", 2, "nope"),
        ("Do:\n\n    factory nope", 3, "nope"),
        ("- Do:\n\n      factory nope", 3, "nope"),
        ("```sh\ncat x | factory nope\n```", 2, "nope"),
        ("`cd x && factory nope`", 1, "nope"),
        ("`x=$(factory nope)`", 1, "nope"),
        ("`factory check; factory nope`", 1, "nope"),
        ("`factory benchmark nope`", 1, "benchmark nope"),
        ("`! factory nope`", 1, "nope"),
        ("```zsh\nfactory nope\n```", 2, "nope"),
        ("```shell-session\n$ factory nope\n```", 2, "nope"),
        ("```sh\nX=1 factory nope\n```", 2, "nope"),
        ("```sh\nX='a b' Y=$(cat y) factory nope\n```", 2, "nope"),
        ('```sh\nX="$(factory nope)" factory check\n```', 2, "nope"),
        ("```sh\nX=1; factory nope\n```", 2, "nope"),
        ("```sh\n$ sudo factory nope\n```", 2, "nope"),
        ("```sh\nif factory nope; then\n```", 2, "nope"),
        ("```sh\nif ! X=1 factory nope; then\n```", 2, "nope"),
        ("```sh\nif x; then factory nope; fi\n```", 2, "nope"),
        ("```sh\nif x; then\n  y\nelse factory nope; fi\n```", 4, "nope"),
        ("```sh\nelif factory nope; then\n```", 2, "nope"),
        ("```sh\nwhile factory nope; do\n```", 2, "nope"),
        ("```sh\nuntil factory nope; do\n```", 2, "nope"),
        ("```sh\nfor x in a; do factory nope; done\n```", 2, "nope"),
    ],
)
def test_unknown_commands_are_listed(check, text, line, name):
    assert check(f"{text}\n") == [f"doc.md:{line}: no command factory {name}"]


@pytest.mark.parametrize(
    "text",
    [
        "`factory check`, `factory docs .` and `factory benchmark score x y`",
        "`factory --version`, `factory benchmark TASK` and `factory`",
        "The factory plans. factory nope",
        "`the factory plans`",
        "```toml\nfactory nope\n```",
        "```sh\n# factory nope\n```",
        "```sh\nif X=1 factory check; then sudo factory docs; fi\n```",
        "```sh\necho sudo factory nope\n```",
        "text\n    factory nope",
        "- item\n\n    factory nope",
        r"\`factory nope\`",
    ],
)
def test_real_commands_and_prose_are_fine(check, text):
    assert check(f"{text}\n") == []


@pytest.mark.parametrize(
    "text, line, option, command",
    [
        ("`factory report --dayz 7`", 1, "--dayz", "report"),
        ("`factory report --dayz=7`", 1, "--dayz", "report"),
        ("`factory report [--dayz N]`", 1, "--dayz", "report"),
        ("`factory report -x`", 1, "-x", "report"),
        ("`factory report --days --bogus`", 1, "--bogus", "report"),
        ("`factory next --proj x`", 1, "--proj", "next"),  # --project or --projects
        ("`factory benchmark score --bogus`", 1, "--bogus", "benchmark score"),
        ("`factory benchmark --root W score --bogus`", 1, "--bogus", "benchmark score"),
        ("`factory benchmark --roo W score --bogus`", 1, "--bogus", "benchmark score"),
        ("`factory benchmark --root=W score --bogus`", 1, "--bogus", "benchmark score"),
        # --root only works before the part.
        ("`factory benchmark score a b --root x`", 1, "--root", "benchmark score"),
        ("`factory benchmark --model x score`", 1, "--model", "benchmark"),
        ("`factory benchmark PART --bogus`", 1, "--bogus", "benchmark"),
        ("```sh\nfactory report \\\n  --dayz 7\n```", 3, "--dayz", "report"),
        ("Do:\n\n    factory report \\\n      . \\\n      -x", 5, "-x", "report"),
        ("Run `factory report\n--dayz 7`", 2, "--dayz", "report"),
        ("Run `factory report \\\n--dayz 7`", 2, "--dayz", "report"),
        ("`factory install --test 'a | b' --bogus`", 1, "--bogus", "install"),
        ('`factory install --test="a \\" | b" --bogus`', 1, "--bogus", "install"),
        ('```sh\nfactory install --test "a\nb" --bogus\n```', 3, "--bogus", "install"),
        ("`factory report 5' --dayz 7`", 1, "--dayz", "report"),
        ("`cat x | factory vulnerable --bogus`", 1, "--bogus", "vulnerable"),
        ("`cd x && factory report --dayz 7`", 1, "--dayz", "report"),
        ("`factory check 2>&1 --bogus`", 1, "--bogus", "check"),
        ("`factory check &>file --bogus`", 1, "--bogus", "check"),
        ("`factory vulnerable < x --bogus > y`", 1, "--bogus", "vulnerable"),
        ("`factory report $(a $(b)) --dayz 7`", 1, "--dayz", "report"),
        ('```sh\nX="$(factory report --dayz 7)"\n```', 2, "--dayz", "report"),
    ],
)
def test_unknown_options_are_listed(check, text, line, option, command):
    expected = f"doc.md:{line}: no option {option} in factory {command}"
    assert check(f"{text}\n") == [expected]


def test_every_unknown_option_is_listed(check):
    text = "```sh\nfactory report --dayz 7 \\\n  -x\nfactory check --bogus\n```\n"
    assert check(text) == [
        "doc.md:2: no option --dayz in factory report",
        "doc.md:3: no option -x in factory report",
        "doc.md:4: no option --bogus in factory check",
    ]


@pytest.mark.parametrize("name", ["nope", "benchmark nope"])
def test_options_of_an_unknown_command_are_not_listed(check, name):
    expected = [f"doc.md:1: no command factory {name}"]
    assert check(f"`factory {name} --bogus`\n") == expected


@pytest.mark.parametrize(
    "code",
    [
        "factory report --days 7",
        "factory report --days=7",
        "factory report --day 7",
        "factory report -h",
        "factory report --help",
        "factory report -- --bogus",
        "factory report - -5",
        "factory benchmark score -h",
        "factory benchmark --root W compare OLD NEW --rules",
        "factory --version",
        'factory install --test "npm test -- --bogus"',
        "factory install --test='npm test -- --bogus'",
        'factory install --test "npm test\nnpm x --bogus"',
        "factory install --test `x --bogus`",
    ],
)
def test_real_options_are_fine(check, code):
    assert check(f"```sh\n{code}\n```\n") == []


def test_every_option_of_the_program_is_fine(check):
    commands = _command_options(_parser())
    assert "--model" in commands["benchmark score"]
    lines = [
        f"factory {name} {option}{' x' if value else ''}"
        for name, options in commands.items()
        for option, value in options.items()
    ]
    text = "\n".join(lines)
    assert check(f"```sh\n{text}\n```\n") == []


def test_a_short_option_can_have_its_value_attached(repo):
    commit(repo, "doc.md", "`factory x -n5` `factory x -q5`\n")
    commands = {"x": {"-n": True, "-q": False}}
    expected = ["doc.md:1: no option -q5 in factory x"]
    assert markdown.problems(repo, commands) == expected


@pytest.mark.parametrize(
    "code",
    [
        "factory projects | cut -d, -f1",
        "factory check && git log --oneline",
        "factory check; ls -l",
        "factory check || x --bogus",
        "factory check & x --bogus",
        "factory check\nx --bogus",
        "factory report --days $(date --bogus)",
        "factory report --days $(date $(x) --bogus)",
        "factory docs <(x --bogus)",
        "(factory check) --bogus",
        "cat --bogus | factory vulnerable",
        "factory check  # --bogus",
        'sh -c "cd x; factory check ." --bogus',
        "sh -c 'cd x; factory check .' --bogus 'y'",
        'sh -c "cd x\nfactory check ."\ngit commit -m "x" --amend',
    ],
)
def test_options_of_other_programs_are_ignored(check, code):
    assert check(f"```sh\n{code}\n```\n") == []


def test_an_escaped_pipe_in_a_table_ends_the_command(check):
    row = r"| `factory projects \| cut -d, -f1` |"
    assert check(f"| x |\n| --- |\n{row}\n") == []


@pytest.mark.parametrize(
    "code",
    [
        "factory report [--days N]",
        "factory report --days <number of days>",
        "factory report <a folder --bogus>",
        "factory report --OPTION",
        "factory report --SOME-OPTION=x",
        "factory report --<option>",
        "factory report --...",
        "factory report --[no-]x",
        "factory report [OPTIONS] ...",
        "factory benchmark PART --rules",
        "factory benchmark <part> --model x",
        "factory benchmark verify [TASK ...]",
        "factory COMMAND --bogus",
        "factory report 'x",
        'factory report "x --days 7',
    ],
)
def test_placeholders_are_fine(check, code):
    assert check(f"`{code}`\n") == []


@pytest.mark.parametrize(
    "link",
    [
        "[a](https://example.com/gone.md#x)",
        "[a](HTTP://example.com)",
        "[a](//example.com/x)",
        "[a](mailto:a@example.com)",
        "<https://example.com>",
        "[a]: https://example.com/gone.md",
        '<a href="https://example.com/gone.md#x">x</a>',
        '<img src="//example.com/gone.png">',
    ],
)
def test_websites_are_left_alone(check, link):
    assert check(f"{link}\n") == []


@pytest.mark.parametrize(
    "code",
    [
        "`[a](gone.md)`",
        "`` ` [a](gone.md) ``",
        "`one\n[a](gone.md)`",
        '`<a href="gone.md">`',
        '```html\n<a href="gone.md">\n```',
        '    <a href="gone.md">',
        "```\n[a](gone.md)\n```",
        "````md\n```\n[a](gone.md)\n```\n[a](gone.md)\n````",
        "~~~\n```\n[a](gone.md)\n~~~",
        "- x\n\n  ```\n  [a](gone.md)\n  ```",
        "    [a](gone.md)",
        "- x\n\n      [a](gone.md)",
        "- x\n```\ny\n[a](gone.md)\n```",
    ],
)
def test_links_in_code_are_ignored_but_not_those_after_it(check, code):
    assert check(f"{code}\n") == []
    after = f"{code}\n\n[a](gone.md)\n"
    line = after.count("\n")
    assert check(after) == [f"doc.md:{line}: no file gone.md"]


def test_a_lone_backtick_does_not_hide_the_next_paragraph(check):
    text = "- a ` b\n- [a](gone.md) `\n\nc ` d\n\n[a](gone.md) `\n"
    assert check(text) == ["doc.md:2: no file gone.md", "doc.md:6: no file gone.md"]


def test_nothing_found_is_one_line(repo, capsys):
    assert main(["docs", str(repo)]) == 0
    output = capsys.readouterr()
    assert output.out == "no broken links, commands or options found\n"
    assert output.err == ""


def test_a_missing_folder_fails(tmp_path, capsys):
    assert main(["docs", str(tmp_path / "gone")]) == 1
    assert capsys.readouterr().err == f"error: no folder at {tmp_path / 'gone'}\n"


def test_a_folder_without_git_fails(tmp_path, capsys):
    assert main(["docs", str(tmp_path)]) == 1
    assert "git failed" in capsys.readouterr().err


def test_it_changes_no_files(repo):
    commit(repo, "doc.md", "[a](gone.md) `factory nope`\n")
    (repo / "draft.md").write_text("[a](gone.md)\n")

    def state():
        status = ["git", "status", "--porcelain", "--ignored"]
        listed = subprocess.run(status, cwd=repo, capture_output=True, check=True)
        return listed.stdout, (repo / "doc.md").read_text()

    before = state()
    assert main(["docs", str(repo)]) == 1
    assert state() == before


def test_this_repo_passes(capsys):
    assert main(["docs", str(ROOT)]) == 0, capsys.readouterr().err


def test_the_readme_shows_the_command():
    text = (ROOT / "docs" / "commands.md").read_text("utf-8")
    assert "```sh\nfactory docs\n```" in text
    section = guide_part("docs")
    assert "options" in section
    assert "no option --dayz in factory report" in section
