import pytest
from conftest import commit

from software_factory import git
from software_factory.cli import main
from software_factory.git import GitError
from software_factory.secrets import scan

# Built from pieces, so that this file does not look like it holds real keys.
FAKE_KEYS = {
    "private key": "-----BEGIN RSA " + "PRIVATE KEY-----",
    "Anthropic key": "sk-ant-" + "a1b2" * 8,
    "OpenAI key": "sk-proj-" + "a1b2" * 10,
    "GitHub token": "ghp_" + "a1b2" * 9,
    "AWS key": "AKIA" + "A1B2" * 4,
    "Google key": "AIza" + "a1b2c" * 7,
    "Slack token": "xoxb-" + "1234567890",
    "Stripe key": "sk_live_" + "a1b2" * 5,
    "password in a URL": "postgres://admin:" + "hunter22@db/app",
    "password or key": 'db_password = "' + 'correct1horse2"',
}


@pytest.mark.parametrize("kind", FAKE_KEYS)
def test_each_kind_is_found(repo, kind):
    commit(repo, "app.py", f"# first line\n{FAKE_KEYS[kind]}\n")
    [found] = scan(repo, "main")
    assert (found.kind, found.path, found.line) == (kind, "app.py", 2)


@pytest.mark.parametrize("start", ['API_KEY = "', 'client_secret = "', '"token": "'])
def test_each_way_to_write_a_password_or_key_is_found(repo, start):
    commit(repo, "app.py", start + 'correct1horse2"\n')
    assert [f.kind for f in scan(repo, "main")] == ["password or key"]


def test_a_deleted_key_is_still_found(repo):
    commit(repo, "app.py", FAKE_KEYS["AWS key"])
    commit(repo, "app.py", "clean\n")
    assert [f.kind for f in scan(repo, "main")] == ["AWS key"]


def test_a_key_added_while_resolving_a_merge_conflict_is_found(repo):
    commit(repo, "app.py", "ours\n")
    git.run(repo, "switch", "main")
    commit(repo, "app.py", "theirs\n")
    git.run(repo, "switch", "work")
    with pytest.raises(GitError):
        git.run(repo, "merge", "main")
    # The key is in neither branch, only in the commit that finishes the merge.
    commit(repo, "app.py", FAKE_KEYS["AWS key"])
    [found] = scan(repo, "main")
    assert (found.kind, found.path, found.line) == ("AWS key", "app.py", 1)


def test_text_that_looks_like_a_diff_header_cannot_hide_a_key(repo):
    commit(repo, "app.py", f"++ b/x\n@@ -1 +1 @@\n{FAKE_KEYS['AWS key']}\n")
    [found] = scan(repo, "main")
    assert (found.path, found.line) == ("app.py", 3)


def test_key_in_a_file_marked_binary_is_found(repo):
    commit(repo, ".gitattributes", "*.dat binary\n")
    commit(repo, "a.dat", FAKE_KEYS["AWS key"])
    assert [f.path for f in scan(repo, "main")] == ["a.dat"]


def test_environment_files_are_blocked_but_examples_are_not(repo):
    commit(repo, ".env", "DEBUG=1\n")
    commit(repo, ".env.local", "DEBUG=1\n")
    commit(repo, ".env.production", "DEBUG=1\n")
    commit(repo, ".env.example", "DEBUG=\n")
    found = {f.path for f in scan(repo, "main")}
    assert found == {".env", ".env.local", ".env.production"}


@pytest.mark.parametrize(
    "text",
    [
        'password = os.environ["APP_PASSWORD_2"]',
        'password = "${DB_PASSWORD_1}"',
        'token = "changeme"',
        "https://example.com/a:b@c",
        "the secret token is stored elsewhere",
    ],
)
def test_ordinary_code_is_not_flagged(repo, text):
    commit(repo, "app.py", text + "\n")
    assert scan(repo, "main") == []


def test_unknown_base_is_an_error(repo):
    with pytest.raises(GitError):
        scan(repo, "no-such-branch")


def test_command_fails_without_printing_the_key(repo, capsys):
    commit(repo, "app.py", FAKE_KEYS["GitHub token"])
    assert main(["secrets", str(repo), "--base", "main"]) == 1
    err = capsys.readouterr().err
    assert "GitHub token at app.py:1" in err
    assert FAKE_KEYS["GitHub token"] not in err


def test_command_passes_on_clean_commits(repo, capsys):
    commit(repo, "app.py", "print('hi')\n")
    assert main(["secrets", str(repo), "--base", "main"]) == 0
    assert "no passwords or keys found" in capsys.readouterr().out


def test_command_fails_when_nothing_could_be_checked(repo, capsys):
    assert main(["secrets", str(repo), "--base", "no-such-branch"]) == 1
    assert "nothing was checked" in capsys.readouterr().err
