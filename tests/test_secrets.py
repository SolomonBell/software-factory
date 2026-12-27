import json
import time

import pytest
from conftest import commit

from software_factory import git
from software_factory.cli import main
from software_factory.git import GitError
from software_factory.secrets import in_text, scan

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


@pytest.mark.parametrize(
    ("kind", "key"),
    [
        ("private key", "-----BEGIN " + "PRIVATE KEY-----"),
        ("private key", "-----BEGIN OPENSSH " + "PRIVATE KEY-----"),
        ("GitHub token", "github_pat_" + "a1b2" * 10),
        *(("GitHub token", f"gh{one}_" + "a1b2" * 9) for one in "ousr"),
        ("AWS key", "ASIA" + "A1B2" * 4),
        ("Stripe key", "rk_live_" + "a1b2" * 5),
        ("OpenAI key", "sk-" + "a1b2" * 10),
        ("password in a URL", "https://aws:" + "a1b2" * 250 + "@example.com/simple"),
        ("password in a URL", "https://" + "a1b2" * 250 + ":x-oauth-basic@example.com"),
    ],
)
def test_other_forms_of_a_kind_are_found(repo, kind, key):
    commit(repo, "app.py", f"{key}\n")
    assert [f.kind for f in scan(repo, "main")] == [kind]


@pytest.mark.parametrize(
    ("kind", "key"),
    [
        ("Anthropic key", "sk-ant-" + "a1-b_" * 7),
        ("OpenAI key", "sk-proj-" + "a1-b_" * 8),
        ("Google key", "AIza" + "a1-b_" * 7),
        *(("Slack token", f"xox{one}-" + "1234567890") for one in "aeoprs"),
        ("password in a URL", "postgresql+psycopg2://admin:" + "hunter22@db/app"),
        ("password in a URL", "https://ada:" + "hunt3r@example.com"),  # 6 characters.
        ("password or key", 'passwd = "' + 'correct1horse2"'),
        ("password or key", 'SECRET_KEY_BASE = "' + 'correct1horse2"'),
        ("password or key", 'token = "' + 'abcdefghij12"'),  # 12 characters.
    ],
)
def test_keys_with_other_letters_names_and_lengths_are_found(repo, kind, key):
    commit(repo, "app.py", f"{key}\n")
    assert [f.kind for f in scan(repo, "main")] == [kind]


def test_renaming_a_file_to_an_environment_file_is_found(repo):
    git.run(repo, "switch", "main")
    commit(repo, "settings.txt", "DEBUG=1\n")
    git.run(repo, "switch", "-C", "work")
    git.run(repo, "mv", "settings.txt", ".env")
    git.run(repo, "commit", "-m", "Rename")
    assert [f.path for f in scan(repo, "main")] == [".env"]


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("color.ui", "always"),
        ("diff.noprefix", "true"),
        ("diff.mnemonicPrefix", "true"),
        ("diff.external", "true"),
    ],
)
def test_someones_git_settings_cannot_hide_a_key(repo, name, value):
    git.run(repo, "config", name, value)
    commit(repo, "app.py", FAKE_KEYS["AWS key"])
    commit(repo, ".env", "DEBUG=1\n")
    found = {(f.kind, f.path) for f in scan(repo, "main")}
    assert found == {("AWS key", "app.py"), ("environment file", ".env")}


def test_a_git_setting_cannot_hide_the_second_of_two_near_changes(repo):
    git.run(repo, "config", "diff.interHunkContext", "5")
    git.run(repo, "switch", "main")
    commit(repo, "app.py", "a\nb\nc\nd\ne\nf\n")
    git.run(repo, "switch", "-C", "work")
    commit(repo, "app.py", f"x\nb\nc\n{FAKE_KEYS['AWS key']}\ne\nf\n")
    assert [f.line for f in scan(repo, "main")] == [4]


def test_a_signature_cannot_confuse_the_place_in_a_message(repo):
    git.run(repo, "config", "log.showSignature", "true")
    message = f"Fix\n\n{FAKE_KEYS['AWS key']}"
    git.run(repo, "commit", "--allow-empty", "-m", message)
    # Not a real signature, but enough for git to say something about it.
    header, body = git.run(repo, "cat-file", "commit", "HEAD").split("\n\n", 1)
    signature = "-----BEGIN PGP SIGNATURE-----\n \n x\n -----END PGP SIGNATURE-----"
    signed = f"{header}\ngpgsig {signature}\n\n{body}"
    write = ("hash-object", "-t", "commit", "-w", "--stdin")
    head = git.run(repo, *write, input=signed).strip()
    git.run(repo, "reset", "--hard", head)
    [found] = scan(repo, "main")
    assert (found.commit, found.line) == (head[:10], 3)


def test_an_environment_file_in_a_folder_with_an_accent_is_found(repo):
    commit(repo, "d\u00e9/.env", "DEBUG=1\n")
    assert [f.path for f in scan(repo, "main")] == ["d\u00e9/.env"]


def test_an_environment_file_in_a_folder_with_a_space_is_found(repo):
    # Git puts a tab after such a path.
    commit(repo, "my app/.env", "DEBUG=1\n")
    assert [f.path for f in scan(repo, "main")] == ["my app/.env"]


@pytest.mark.parametrize("odd", ["\f", "\r", "\x0b", "\x1c", "\x85", "\u2028"])
def test_a_key_after_an_odd_line_break_is_found_on_its_line(repo, odd):
    # Python would start a new line at each of these, but git doesn't.
    text = f"first\nbefore{odd}{FAKE_KEYS['AWS key']}\nlast\n"
    (repo / "app.py").write_bytes(text.encode())
    git.run(repo, "add", "app.py")
    git.run(repo, "commit", "-m", "Odd")
    assert [(f.kind, f.line) for f in scan(repo, "main")] == [("AWS key", 2)]


@pytest.mark.parametrize("line", ['api_key = "KEY"', "{'api_key': 'KEY'}"])
@pytest.mark.parametrize("times", [1, 2])
def test_a_key_inside_json_is_found(repo, line, times):
    text = line.replace("KEY", "correct1" + "horse2")
    if times == 2:
        text = text.replace("'", '"')
    for _ in range(times):  # A notebook, and a notebook saved inside JSON.
        text = json.dumps({"source": [text]})
    commit(repo, "a.ipynb", text)
    assert [f.kind for f in scan(repo, "main")] == ["password or key"]


@pytest.mark.parametrize(
    ("message", "line"), [("Add KEY", 1), ("Fix it\n\nIt said KEY here", 3)]
)
def test_a_key_in_a_commit_message_is_found(repo, capsys, message, line):
    key = FAKE_KEYS["GitHub token"]
    git.run(repo, "commit", "--allow-empty", "-m", message.replace("KEY", key))
    commit(repo, "app.py", "clean\n")
    assert main(["secrets", str(repo), "--base", "main"]) == 1
    err = capsys.readouterr().err
    head = git.run(repo, "rev-parse", "HEAD~1")[:10]
    assert err == (
        f"error: GitHub token at the commit message:{line} in commit {head}\n"
    )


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
        json.dumps({"source": ['token = "changeme"', 'password = input("Your 1st")']}),
        # Too short, and the marks that JSON adds must not make them longer.
        json.dumps('"refresh_token": "newtoken123"'),
        json.dumps(json.dumps('tokenizer = "distilgpt2"')),
        json.dumps(json.dumps(json.dumps('secret_name = "app-key-1"'))),
        json.dumps({"tokens": "a1", "text": 'the 12 secrets of "good" models'}),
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


@pytest.mark.parametrize(
    "text", ["token", "token\\", 'token="', "a.a-", "AB ", "a://b:cdefgh"]
)
def test_one_long_line_takes_no_time(text):
    start = time.monotonic()
    in_text("-----BEGIN " + text * (1_000_000 // len(text)))
    assert time.monotonic() - start < 20
