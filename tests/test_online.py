import os
import socket
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from software_factory import new, online
from software_factory.cli import main

DOCS = Path(__file__).parents[1] / "docs"
PAGE = "<title>App</title>"
LOGIN = (200, {}, b"<title>Log in</title>")
HIDDEN = (".claude/", ".github/", "README.md", "factory.toml", "tests/")
NAMED = "me:" + "hunter"  # Kept apart, so the secrets check sees no password.
SHOWN = "can be opened by anyone, but must stay off the website"
UNCHECKED = "must stay off the website, but can't be checked"


class Website:
    """A small server on this computer that saves every request."""

    def __init__(self):
        self.answers = {}  # By path: status, headers and body, or a function.
        self.catch_all = lambda path: (404, {}, b"nothing here")
        self.requests = []
        website = self

        class Handler(BaseHTTPRequestHandler):
            def answer(self):
                size = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(size)
                request = (self.command, self.path, dict(self.headers), body)
                website.requests.append(request)
                answer = website.answers.get(self.path)
                if answer is None:
                    answer = website.catch_all(self.path)
                if callable(answer):
                    answer(self)
                    return
                status, headers, content = answer
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(content)

            do_GET = do_HEAD = do_POST = do_PUT = answer

            def log_message(self, *_):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.handle_error = lambda *_: None  # The command may hang up.
        self.server.daemon_threads = True
        self.address = f"http://127.0.0.1:{self.server.server_port}/"
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,))
        self.thread.start()

    def serve(self, root, hidden=HIDDEN, folder="/"):
        """Put a project online as it is, without what must stay off."""
        for path in root.rglob("*"):
            name = path.relative_to(root).as_posix()
            if path.is_file() and not name.startswith((".", *hidden)):
                self.answers[folder + name] = (200, {}, path.read_bytes())
        self.answers[folder] = self.answers[folder + "index.html"]

    def paths(self):
        return [path for _, path, _, _ in self.requests]

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()


@pytest.fixture(autouse=True)
def no_proxy(monkeypatch):
    for name in ("http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.setenv("NO_PROXY", "*")
    monkeypatch.setenv("no_proxy", "*")


@pytest.fixture
def start():
    started = []

    def start():
        started.append(Website())
        return started[-1]

    yield start
    for website in started:
        website.stop()


@pytest.fixture
def site(start):
    return start()


@pytest.fixture
def project(tmp_path):
    return new.create("my-app", tmp_path, kind="web")


def write(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def run(capsys, address, root):
    """The exit code, the lines and the errors."""
    code = main(["online", address, str(root)])
    out, err = capsys.readouterr()
    return code, out.splitlines(), err.splitlines()


def errors(capsys, address, root):
    code, _, found = run(capsys, address, root)
    assert code == 1
    assert all(line.startswith("error: ") for line in found)
    return [line.removeprefix("error: ") for line in found]


def one_error(capsys, address, root):
    """The only message, when the check stopped at the page."""
    code, lines, found = run(capsys, address, root)
    assert (code, lines, len(found)) == (1, [], 1)
    return found[0].removeprefix("error: ")


def snapshot(root):
    return {
        path: path.read_bytes() if path.is_file() else None for path in root.rglob("*")
    }


# A website that is right.


def test_a_new_web_page_passes(capsys, site, project):
    site.serve(project)
    code, lines, found = run(capsys, site.address, project)
    assert (code, found) == (0, [])
    assert lines == [
        "the page opens without a login",
        "online and the same as in the project: "
        "index.html, style.css, greet.js, app.js",
        "asked for 14 files and folders that must stay off the website, and none can "
        "be opened",
    ]


def test_the_folder_can_be_left_out(site, project, monkeypatch):
    site.serve(project)
    monkeypatch.chdir(project)
    assert main(["online", site.address]) == 0


@pytest.mark.parametrize("end", ["", "/", "/index.html"])
def test_a_website_in_a_subfolder(capsys, site, project, end):
    site.serve(project, folder="/my%20app/")
    code, _, found = run(capsys, f"{site.address}my app{end}", project)
    assert (code, found) == (0, [])
    assert all(path.startswith("/my%20app/") for path in site.paths())


def test_line_endings_dont_matter(capsys, site, project):
    site.serve(project)
    for path in ("/", "/app.js"):
        status, headers, body = site.answers[path]
        site.answers[path] = (status, headers, body.replace(b"\n", b"\r\n"))
    assert run(capsys, site.address, project)[0] == 0


def test_a_redirect_on_the_same_website_is_followed(capsys, site, project):
    site.serve(project)
    site.answers["/new.js?a=1"] = site.answers["/app.js"]
    site.answers["/app.js"] = (308, {"Location": "/new.js?a=1#x"}, b"")
    assert run(capsys, site.address, project)[0] == 0


# Files that the page needs.


def test_a_changed_script(capsys, site, project):
    site.serve(project)
    site.answers["/app.js"] = (200, {}, b"old secret text")
    code, lines, found = run(capsys, site.address, project)
    assert code == 1
    assert found == ["error: app.js differs from the one in the project"]
    assert "app.js" not in lines[1] and "greet.js" in lines[1]


def test_files_that_are_not_online(capsys, site, project):
    write(
        project,
        {
            "index.html": PAGE + '<img src="cat.png"><style>@import "a.css"</style>',
            "cat.png": "cat",
            "a.css": "p { background: url(font.woff) }",
            "font.woff": "font",
        },
    )
    site.serve(project)
    del site.answers["/cat.png"], site.answers["/font.woff"]
    assert errors(capsys, site.address, project) == [
        "cat.png is not online, but the page needs it",
        "font.woff is not online, but the page needs it",
    ]


def test_a_missing_file_behind_a_catch_all_page(capsys, site, project):
    site.serve(project)
    site.catch_all = lambda path: site.answers["/"]
    del site.answers["/app.js"]
    assert errors(capsys, site.address, project) == [
        "app.js is not online, but the page needs it"
    ]


def test_a_file_that_the_project_lacks(capsys, site, project):
    (project / "app.js").unlink()
    site.serve(project)
    assert errors(capsys, site.address, project) == [
        "index.html loads app.js, which isn't in the project"
    ]


@pytest.mark.parametrize("status", [429, 500, 204])
def test_a_file_that_cant_be_compared(capsys, site, project, status):
    site.serve(project)
    site.answers["/app.js"] = (status, {}, b"")
    assert errors(capsys, site.address, project) == [
        f"app.js can't be compared: the website answered with status {status}"
    ]


def test_a_file_that_is_too_large(capsys, site, project, monkeypatch):
    monkeypatch.setattr(online, "LARGEST", 2_000_000)
    site.serve(project)
    site.answers["/app.js"] = (200, {}, b"x" * 2_000_001)
    assert errors(capsys, site.address, project) == [
        "app.js can't be compared: it is larger than 2 MB"
    ]


@pytest.mark.parametrize("page", [PAGE + "old", "<title> App</title>old"])
def test_another_version_of_the_page(capsys, site, project, page):
    write(project, {"index.html": PAGE + '<script src="app.js"></script>'})
    site.serve(project)
    site.answers["/"] = (200, {}, page.encode())
    code, lines, found = run(capsys, site.address, project)
    assert code == 1
    assert found == [
        "error: index.html differs from the one in the project, so another version "
        "may be online"
    ]
    assert lines[1] == "online and the same as in the project: app.js"


# Files that must stay off the website.


def test_files_named_in_vercelignore(capsys, site, project):
    ignored = "\r\n".join(
        ["# a comment", "notes.txt", "/drafts/", "*.log", "!keep.log", "old.txt", ""]
    )
    names = ("notes.txt", "drafts/a #1?.md", "sub/b.log", "keep.log", "100%.log")
    write(project, {".vercelignore": ignored} | dict.fromkeys(names, "private"))
    site.serve(project, hidden=("factory.toml",))
    site.answers["/drafts/a%20%231%3F.md"] = (200, {}, b"an older version")
    site.answers["/100%25.log"] = site.answers["/100%.log"]
    site.answers["/old.txt"] = (200, {}, b"a file that was deleted")

    found = errors(capsys, site.address, project)

    shown = {"notes.txt", "drafts/a #1?.md", "sub/b.log", "100%.log", "old.txt"}
    assert sorted(found) == sorted(f"{name} {SHOWN}" for name in shown)
    assert not {"/keep.log", "/README.md"} & set(site.paths())


@pytest.mark.parametrize("has_ignore", [True, False])
@pytest.mark.parametrize("is_repo", [True, False])
def test_files_that_always_stay_off(capsys, site, project, has_ignore, is_repo):
    if not has_ignore:
        (project / ".vercelignore").unlink()
    names = [".claude/agents/a.md", ".github/workflows/factory.yml", "projects.toml"]
    names += [".specialists/data-cleaner/shop.md"]
    write(project, dict.fromkeys(names, "x"))
    if is_repo:
        for command in (["init", "--quiet"], ["add", "."]):
            subprocess.run(["git", *command], cwd=project, check=True)
    site.serve(project)
    names += [".git/", ".git/HEAD", "factory.toml", "schedule.toml"]
    names += [".claude/factory-files.json"]
    for name in names:
        site.answers[f"/{name}"] = (200, {}, b"x")

    found = errors(capsys, site.address, project)

    assert sorted(found) == sorted(f"{name} {SHOWN}" for name in names)
    assert len(site.paths()) == len(set(site.paths()))


@pytest.mark.parametrize("git_is", ["a folder", "a file", "missing"])
def test_files_in_a_repo_inside_the_project(capsys, site, project, git_is):
    ignored = "private/\n!private/lib/a.md\n/vendor/lib/tests/\n*.txt\n!open.txt\n"
    repos = ("private/lib", "private/lib/deep", "vendor/lib", ".claude/worktrees/w")
    hidden = [
        "private/lib/key.pem",
        "private/lib/a.md",  # Its folder is ignored, so ! can't bring it back.
        "private/lib/deep/key.pem",
        "vendor/lib/tests/data.json",
        "vendor/lib/src/notes.txt",
        ".claude/worktrees/w/app.js",
    ]
    fine = ["vendor/lib/src/app.js", "vendor/lib/open.txt", "sub/vendor/lib/tests/a"]
    write(project, dict.fromkeys(hidden + fine, "x") | {".vercelignore": ignored})
    # The repo's own rules must not count, and git must run nothing that it names.
    write(project, {f"{repo}/.gitignore": "!*\n" for repo in repos})
    hidden += [f"{repo}/.gitignore" for repo in repos if repo != "vendor/lib"]
    for repo in repos:
        if git_is == "a folder":
            config = f"[core]\n\tfsmonitor = touch {project}/ran\n"
            subprocess.run(["git", "init", "--quiet", project / repo], check=True)
            write(project, {f"{repo}/.git/config": config})
            hidden += [f"{repo}/.git/HEAD", f"{repo}/.git/config"]
        elif git_is == "a file":  # As in a submodule or a worktree.
            write(project, {f"{repo}/.git": "gitdir: /nowhere"})
            hidden.append(f"{repo}/.git")
    site.serve(project, hidden=("factory.toml",))
    before = snapshot(project)
    for name in hidden:
        site.answers[f"/{name}"] = (200, {}, b"x")

    found = errors(capsys, site.address, project)

    assert sorted(found) == sorted(f"{name} {SHOWN}" for name in hidden)
    assert not {f"/{name}" for name in fine} & set(site.paths())
    assert snapshot(project) == before


def test_tracked_files_count_in_a_git_hook(capsys, site, project, monkeypatch):
    for command in (["init", "--quiet"], ["add", "."]):
        subprocess.run(["git", *command], cwd=project, check=True)
    monkeypatch.setenv("GIT_DIR", str(project / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(project / ".git/index"))
    site.serve(project)
    site.answers["/README.md"] = (200, {}, b"x")
    assert errors(capsys, site.address, project) == [f"README.md {SHOWN}"]


def test_files_that_only_vercelignore_hides_are_fine_without_it(capsys, site, project):
    (project / ".vercelignore").unlink()
    site.serve(project, hidden=("factory.toml",))
    assert run(capsys, site.address, project)[0] == 0


@pytest.mark.parametrize("kind", ["another page", "index.html", "a redirect"])
def test_a_website_that_answers_everything_the_same(capsys, site, project, kind):
    site.serve(project)
    site.answers["/lost"] = (200, {}, b"lost")
    answer = {
        "another page": (200, {}, b"lost"),
        "index.html": site.answers["/"],
        "a redirect": (302, {"Location": "/lost"}, b""),
    }[kind]
    site.catch_all = lambda path: answer
    code, lines, found = run(capsys, site.address, project)
    assert (code, found) == (0, [])
    assert lines[-1].endswith("and none can be opened")

    site.answers["/factory.toml"] = (200, {}, b"shown")
    assert errors(capsys, site.address, project) == [f"factory.toml {SHOWN}"]


def test_a_website_that_answers_everything_differently(capsys, site, project):
    site.serve(project)
    site.catch_all = lambda path: (200, {}, uuid.uuid4().bytes)
    code, lines, found = run(capsys, site.address, project)
    assert (code, found) == (0, [])
    assert lines[2].endswith("and none shows what the project has")
    assert "can't be recognized" in lines[3]

    site.answers["/README.md"] = (200, {}, (project / "README.md").read_bytes())
    assert errors(capsys, site.address, project) == [f"README.md {SHOWN}"]


@pytest.mark.parametrize("status", [429, 500, 503])
def test_nothing_proves_that_a_file_is_hidden(capsys, site, project, status):
    site.serve(project)
    site.answers["/README.md"] = (status, {}, b"")
    code, lines, found = run(capsys, site.address, project)
    problem = f"the website answered with status {status}"
    assert found == [f"error: README.md {UNCHECKED}: {problem}"]
    assert lines[-1] == "asked for 14 files and folders that must stay off the website"


@pytest.mark.parametrize(
    "answer",
    [(401, {}, b""), (403, {}, b""), (302, {"Location": "http://x.test"}, b"")],
)
def test_a_refused_file_is_hidden(capsys, site, project, answer):
    site.serve(project)
    site.answers["/README.md"] = answer
    assert run(capsys, site.address, project)[0] == 0


def test_only_some_of_very_many_files(capsys, site, project, monkeypatch):
    monkeypatch.setattr(online, "MOST", len(online.ALWAYS) + 4)
    many = [f"node_modules/{folder}/{file}" for folder in "abc" for file in "123"]
    names = [*many, "tests/a", "tests/b"]
    ignored = "node_modules/\ntests/\n"
    for path in (project / "tests").iterdir():
        path.unlink()
    write(project, dict.fromkeys(names, "x") | {".vercelignore": ignored})
    site.serve(project, hidden=("factory.toml", "node_modules", "tests"))
    code, lines, _ = run(capsys, site.address, project)
    assert code == 0
    assert lines[-1] == (
        f"asked for only {online.MOST} of {len(online.ALWAYS) + 11} files and folders "
        "that must stay off the website, and none can be opened"
    )
    assert site.paths()[-4:] == ["/tests/a"] + [f"/node_modules/{x}/1" for x in "abc"]


# A page that isn't the app.


@pytest.mark.parametrize(
    "status, message",
    [
        (401, "asks for a login or refuses visitors (status 401)"),
        (403, "asks for a login or refuses visitors (status 403)"),
        (404, "there is no page at"),
        (500, "the website answered with status 500"),
    ],
)
def test_a_page_with_an_error(capsys, site, project, status, message):
    site.answers["/"] = (status, {}, b"secret")
    found = one_error(capsys, site.address, project)
    assert message in found and site.address in found and "secret" not in found
    assert site.paths() == ["/"]


def test_a_login_page(capsys, site, project):
    site.serve(project)
    site.answers["/"] = LOGIN
    found = one_error(capsys, site.address, project)
    assert "isn't this project's index.html" in found and "login page" in found
    assert "Log in" not in found


def test_a_redirect_to_a_login_on_the_same_website(capsys, site, project):
    site.answers |= {"/": (302, {"Location": "login"}, b""), "/login": LOGIN}
    assert "login page" in one_error(capsys, site.address, project)


@pytest.mark.parametrize("start_of", [f"https://{NAMED}@login.test", "//login.test"])
def test_a_redirect_to_another_website(capsys, site, project, start_of):
    location = f"{start_of}/sso?token=hunter#hunter"
    site.answers["/"] = (302, {"Location": location}, b"")
    found = one_error(capsys, site.address, project)
    assert "://login.test, which may be a login page" in found
    assert "hunter" not in found
    assert site.paths() == ["/"]


@pytest.mark.parametrize(
    "location", ["http://[broken", "mailto:a@login.test", "https://a\x1b[0m.test/"]
)
def test_a_redirect_to_a_strange_address(capsys, site, project, location):
    site.answers["/"] = (302, {"Location": location}, b"")
    found = one_error(capsys, site.address, project)
    assert "leads to a" in found and "\x1b" not in found


def test_a_redirect_to_https(capsys, site, project):
    site.answers["/app/"] = (301, {"Location": "https://127.0.0.1/app/?a=b"}, b"")
    found = one_error(capsys, site.address + "app", project)
    assert found.endswith("leads to https, so use https://127.0.0.1/app/")


def test_a_circle_of_redirects_ends(capsys, site, project):
    site.answers["/"] = (302, {"Location": "/"}, b"")
    assert "keeps leading" in one_error(capsys, site.address, project)
    assert len(site.paths()) == online.REDIRECTS + 1


def test_a_refused_connection(capsys, start, project):
    website = start()
    website.server.socket.close()
    found = one_error(capsys, website.address, project)
    assert "could not be reached: Connection refused" in found
    assert "internet connection" in found


def test_an_unknown_website(capsys, project, monkeypatch):
    def unknown(*_, **__):
        raise socket.gaierror(-2, "Name or service not known")

    monkeypatch.setattr(socket, "getaddrinfo", unknown)
    found = one_error(capsys, "https://nobody.test", project)
    assert "https://nobody.test/ could not be reached: no website with this" in found


def test_an_answer_that_isnt_a_website(capsys, site, project):
    site.answers["/"] = lambda handler: handler.wfile.write(b"SSH-2.0-secret\r\n")
    found = one_error(capsys, site.address, project)
    assert "the answer can't be read" in found and "secret" not in found


def test_an_answer_that_is_cut_off(capsys, site, project):
    site.serve(project)
    site.answers["/"] = (200, {"Content-Length": "9999"}, b"<title>my-app</title>")
    assert "can't be read" in one_error(capsys, site.address, project)


@pytest.mark.parametrize(
    "address, message",
    [
        ("my-app.vercel.app", "start the address with https://"),
        ("localhost:8000", "start the address with https://"),
        (f"{NAMED}@app.test", "start the address with https://"),
        ("ftp://app.test", "must start with https:// or http://"),
        ("file:///etc/passwd", "must start with https:// or http://"),
        (f"https://{NAMED}@app.test", "must not have a name or password"),
        (f"https://{NAMED}#@app.test", "must not have a name or password"),
        (f"https://{NAMED}@app.test:port", "must not have a name or password"),
        ("https://app.test/?a=hunter", "leave out the ? or #"),
        ("https://app.test/#hunter", "leave out the ? or #"),
        ("https://", "can't be read"),
        ("https:///index.html", "can't be read"),
        ("https://app.test:99999", "can't be read"),
        ("https://[app.test", "can't be read"),
        ("https://app..test", "can't be read"),
        ("https://app.te st", "can't be read"),
        ("https://app.test/\n", "can't be read"),
    ],
)
def test_a_broken_address(capsys, project, address, message):
    found = one_error(capsys, address, project)
    assert message in found
    assert "hunter" not in found


def test_a_folder_that_cant_be_checked(capsys, project, tmp_path):
    assert "no folder at" in one_error(capsys, "https://app.test", tmp_path / "x")
    (project / "index.html").unlink()
    found = one_error(capsys, "https://app.test", project)
    assert "no index.html" in found and "without a build step" in found


def test_git_is_missing(capsys, site, project, monkeypatch):
    monkeypatch.setenv("PATH", "")
    assert "needs git" in one_error(capsys, site.address, project)
    assert site.paths() == []


# Only reads, follows nothing elsewhere and gives up.


def test_it_only_reads_and_tells_nothing(capsys, site, project, monkeypatch):
    repo = {"cwd": project, "check": True}
    subprocess.run(["git", "init", "--quiet"], **repo)
    monkeypatch.setenv("GIT_DIR", str(project / ".git"))  # As in a git hook.
    site.serve(project)
    site.answers["/"] = (200, {"Set-Cookie": "a=b"}, site.answers["/"][2])
    before = snapshot(project)

    assert run(capsys, site.address, project)[0] == 0

    assert snapshot(project) == before
    for method, _, headers, body in site.requests:
        assert (method, body) == ("GET", b"")
        assert set(headers) <= {"Accept-Encoding", "Host", "User-Agent", "Connection"}
        assert "my-app" not in str(headers)
        assert headers["User-Agent"].startswith("Python-urllib/")


def test_no_other_website_is_asked(capsys, site, start, project):
    other = start()
    there = other.address
    html = (
        f'{PAGE}<a href="{there}a"></a><img src="{there}b"><script src="app.js">'
        f'</script><link rel="stylesheet" href="{there}c">'
    )
    write(project, {"index.html": html})
    site.serve(project)
    site.answers["/app.js"] = (302, {"Location": there + "app.js"}, b"")
    site.answers["/README.md"] = (302, {"Location": there}, b"")

    found = errors(capsys, site.address, project)

    assert found == [f"app.js can't be compared: it leads to {there[:-1]}"]
    assert other.requests == []


def silent(handler):
    time.sleep(20)


def slow_body(handler):
    handler.send_response(200)
    handler.end_headers()
    drip(handler)


def slow_headers(handler):
    handler.wfile.write(b"HTTP/1.0 200 OK\r\nX-Slow: ")
    drip(handler)


def drip(handler):
    for _ in range(400):
        handler.wfile.write(b"x")
        time.sleep(0.05)


@pytest.fixture
def short_wait(monkeypatch):
    monkeypatch.setattr(online, "SECONDS", 1)
    monkeypatch.setattr(online, "TOTAL", 2)


@pytest.mark.parametrize(
    "answer, seconds, total, reason",
    [
        (silent, 0.2, 5, "no answer for 0.2 seconds"),
        (slow_body, 5, 0.5, "no complete answer within 0.5 seconds"),
        (slow_headers, 5, 0.5, "no complete answer within 0.5 seconds"),
    ],
)
def test_it_gives_up_on_a_slow_website(
    capsys, site, project, monkeypatch, answer, seconds, total, reason
):
    monkeypatch.setattr(online, "SECONDS", seconds)
    monkeypatch.setattr(online, "TOTAL", total)
    site.answers["/"] = answer
    begin = time.monotonic()
    assert reason in one_error(capsys, site.address, project)
    assert time.monotonic() - begin < 10


def test_it_waits_only_once(capsys, site, project, short_wait):
    site.serve(project)
    site.answers["/style.css"] = (200, {}, b"old")
    site.answers["/greet.js"] = silent
    code, lines, found = run(capsys, site.address, project)
    assert code == 1
    assert lines == [
        "the page opens without a login",
        "online and the same as in the project: index.html",
    ]
    assert found == [
        "error: style.css differs from the one in the project",
        f"error: stopped at {site.address}greet.js: no answer for 1 seconds. The "
        "rest wasn't checked",
    ]
    assert site.paths()[-1] == "/greet.js"


def test_a_file_outside_the_project_is_not_read(capsys, site, project):
    secret = project.parent / "secret.txt"
    secret.write_text("private")
    (project / "index.html").unlink()
    os.symlink(secret, project / "index.html")
    assert "no index.html" in one_error(capsys, site.address, project)
    assert site.paths() == []


@pytest.mark.parametrize("name", ["commands.md", "launch.md"])
def test_the_docs_explain_it(name):
    text = (DOCS / name).read_text(encoding="utf-8")
    assert "factory online https://" in text
