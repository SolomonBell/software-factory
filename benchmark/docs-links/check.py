import pytest
from conftest import git, output, refusal


@pytest.fixture
def problems(repo, factory):
    """What factory docs says about these files, without the usual start."""

    def run(folder=repo, **files):
        for name, text in files.items():
            write(repo, f"{name}.md", text)
        result = factory("docs", folder)
        if result.returncode == 0:
            assert len(output(result).splitlines()) == 1
            return []
        return [line.removeprefix("error: ") for line in refusal(result).splitlines()]

    return run


def write(repo, name, text):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    git(repo, "add", "--force", name)


def expect(found, *wanted):
    """Each problem is (start of the line, what is missing), and there are no others."""
    assert len(found) == len(wanted), found
    for start, missing in wanted:
        assert any(f.startswith(f"{start}:") and missing in f for f in found), found


def test_only_tracked_markdown_files(repo, factory, problems):
    write(repo, "docs/deep/Guide.MD", "[a](gone.md)\n")
    write(repo, "long.markdown", "# Title\n\n[a](lost.md)\n")
    write(repo, "notes.txt", "[a](gone.md)\n")
    write(repo, "deleted.md", "[a](gone.md)\n")
    (repo / "deleted.md").unlink()
    (repo / "draft.md").write_text("[a](gone.md)\n")
    expect(problems(), ("docs/deep/Guide.MD:1", "gone.md"), ("long.markdown:3", "lost"))
    assert "gone.md" in refusal(factory("docs", cwd=repo))


def test_every_kind_of_link(problems):
    text = """# Title

See [one](gone1.md) and
![two](img/gone2.png "A title").

[three]: <gone 3.md>
[four]: gone4.md 'Title'

- [five](#nowhere)

| [seven](gone7.md) | x |
| --- | --- |
| y | [![eight](gone8.png)](gone9.md) |

1. a [long
   name](gone10.md)
"""
    expect(
        problems(doc=text),
        ("doc.md:3", "gone1.md"),
        ("doc.md:4", "gone2.png"),
        ("doc.md:6", "gone 3.md"),
        ("doc.md:7", "gone4.md"),
        ("doc.md:9", "nowhere"),
        ("doc.md:11", "gone7.md"),
        ("doc.md:13", "gone8.png"),
        ("doc.md:13", "gone9.md"),
        ("doc.md:16", "gone10.md"),
    )


def test_links_in_html(problems):
    text = """<a href="gone1.md">x</a> text <A HREF='gone2.md'>x</A>

<p>
    <img
      alt="a > b"
      src="gone3.png"/>
</p>

<img alt="a src=fine.png" src="https://example.com/x.png">
"""
    expect(
        problems(doc=text),
        ("doc.md:1", "gone1.md"),
        ("doc.md:1", "gone2.md"),
        ("doc.md:6", "gone3.png"),
    )


@pytest.mark.parametrize(
    "link",
    [
        r'[a](gone.md "x \"y\" z")',
        r"[a](gone.md 'it\'s')",
        r"[a](gone.md (a \) b))",
        r'[a]: gone.md "x \"y\" z"',
        "[a](<gone.md> 'Title')",
        "[a](/docs/gone.md)",
        "[a](docs/gone.md#part)",
    ],
)
def test_targets_with_titles(problems, link):
    expect(problems(doc=f"{link}\n"), ("doc.md:1", "gone.md"))


def test_links_that_work(repo, problems):
    write(repo, "docs/my file.md", "[a](../doc.md) [b](/doc.md) [c](/docs/)\n")
    write(repo, "docs/x_(y).md", "")
    good = [
        "[a](docs/my%20file.md)",
        "[a](<docs/my file.md> 'Title')",
        "[a](./docs/../doc.md)",
        "[a](docs/x_(y).md)",
        "[a\nb](docs)",
        "[`code`](docs/)",
        "[a](#top-title)",
        '<a href="docs/my%20file.md">x</a>',
        "[a](HTTP://example.com/gone.md#x) [b](mailto:a@example.com)",
        "[a]: https://example.com/gone.md",
        '<img src="//example.com/gone.png">',
        r"\[a](gone.md)",
    ]
    assert problems(doc="# Top title\n\n" + "\n\n".join(good) + "\n") == []


@pytest.mark.parametrize(
    ("heading", "anchor"),
    [
        ("## What's new, 2.0? ##", "whats-new-20"),
        ("Two words\n===", "two-words"),
        ("Two words\n---", "two-words"),
        ("# `factory check` & _more_ snake_case", "factory-check--more-snake_case"),
        ("# **Bold** [link](doc.md) [`x_y`](doc.md)", "bold-link-x_y"),
        ("# Same\n\n# Same", "same-1"),
        ('<a id="spot"></a>', "spot"),
        ("<a name='spot'></a>text", "spot"),
    ],
)
def test_headings_follow_the_rules_of_github(problems, heading, anchor):
    text = f"[a](other.md#{anchor}) [b](other.md#{anchor}-9)\n"
    found = problems(other=f"{heading}\n", doc=text)
    expect(found, ("doc.md:1", f"{anchor}-9"))


@pytest.mark.parametrize("text", ["```sh\n# Hidden\n```", "    # Hidden", "#Hidden"])
def test_what_only_looks_like_a_heading(problems, text):
    found = problems(other=f"{text}\n", doc="[a](other.md#hidden)\n")
    expect(found, ("doc.md:1", "hidden"))


@pytest.mark.parametrize(
    ("text", "line"),
    [
        ("Run `factory nope`.", 1),
        ("```sh\n\nfactory check\nfactory nope . --now\n```", 4),
        ("```\n$ factory nope\n```", 2),
        ("~~~bash\nCI=1 factory nope\n~~~", 2),
        ("1. Do:\n\n   ```bash\n   sudo factory nope\n   ```", 4),
        ("Do:\n\n    factory nope", 3),
        ("```sh\ncat x | factory nope\n```", 2),
        ("`cd x && factory nope`", 1),
        ("`factory check; factory nope`", 1),
        ("`factory benchmark nope`", 1),
    ],
)
def test_unknown_commands(problems, text, line):
    expect(problems(doc=f"{text}\n"), (f"doc.md:{line}", "nope"))


def test_what_is_not_a_command(problems):
    fine = [
        "`factory check`, `factory --version` and `factory benchmark score x y`",
        "The factory plans. factory nope",
        "`the factory plans`",
        "```toml\nfactory nope\n```",
        "```sh\n# factory nope\necho factory nope\n```",
    ]
    assert problems(doc="\n\n".join(fine) + "\n") == []


@pytest.mark.parametrize(
    "code",
    [
        "`one\n[a](gone.md)`",
        "`` ` [a](gone.md) ``",
        "````md\n```\n[a](gone.md)\n```\n[a](gone.md)\n````",
        "~~~\n```\n[a](gone.md)\n~~~",
        "- x\n\n  ```\n  [a](gone.md)\n  ```",
        "- x\n\n      [a](gone.md)",
        '    <a href="gone.md">',
        "<!--\n\n[a](gone.md)\n\n-->",
        "text <!-- [a](gone.md) --> text",
    ],
)
def test_links_in_code_and_comments(problems, code):
    text = f"{code}\n\n[a](gone.md)\n"
    expect(problems(doc=text), (f"doc.md:{text.count(chr(10))}", "gone.md"))


def test_it_changes_nothing(repo, problems):
    write(repo, "doc.md", "[a](gone.md)\n")
    before = {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()}
    assert problems()
    assert before == {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()}


def test_this_project_passes(project, factory, tmp_path):
    git(project, "add", "--all")
    output(factory("docs", project))
    assert "factory docs" in (project / "README.md").read_text()
