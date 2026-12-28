"""Checks the example in examples/newer-versions with a stand-in for the registry.

No test asks the real one. Every connection to another computer fails here.
"""

import ast
import getpass
import importlib.util
import json
import re
import shlex
import socket
import ssl
import sys
import threading
import time
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).parents[1]
HERE = ROOT / "examples" / "newer-versions"
README = HERE / "README.md"
HOST = "127.0.0.1"
GOOD = "good@1.0.0"
GOOD_LINE = "good 1.0.0: up to date."


def package(name, version):
    """An answer with made-up people. The program must never show them."""
    person = {"name": "Made Up", "email": "made-up@example.com"}
    return {"name": name, "version": version, "maintainers": [person]}


class StandIn(ThreadingHTTPServer):
    """Gives each address its prepared answers, one after the other.

    The last one stays. An answer is a status, headers and content, or a function that
    gets the handler.
    """

    daemon_threads = True

    def __init__(self):
        super().__init__((HOST, 0), Handler)
        self.answers = {}
        self.requests = []
        self.open = self.most_open = self.thinks = 0
        self.lock = threading.Lock()
        self.over = threading.Event()
        self.address = f"http://{HOST}:{self.server_port}"
        self.has("good", "1.0.0")

    def has(self, name, version):
        self.gives(name, (200, {}, json.dumps(package(name, version))))

    def gives(self, name, *answers):
        self.answers[f"/{name.replace('/', '%2F')}/latest"] = list(answers)

    def count(self, change):
        with self.lock:
            self.open += change
            self.most_open = max(self.most_open, self.open)

    @property
    def paths(self):
        return [path for _, path, _ in self.requests]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        server = self.server
        server.count(1)
        server.requests.append((self.command, self.path, dict(self.headers)))
        prepared = server.answers.get(self.path, [(404, {}, '"Not Found"')])
        answer = prepared.pop(0) if len(prepared) > 1 else prepared[0]
        time.sleep(server.thinks)  # Requests at the same time would meet here.
        server.count(-1)
        if callable(answer):
            answer(self)
        else:
            self.give(*answer)

    do_POST = do_PUT = do_DELETE = do_HEAD = do_PATCH = do_GET

    def give(self, status, headers, content, length=None):
        content = content.encode() if isinstance(content, str) else content
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        if "Transfer-Encoding" not in headers:
            self.send_header("Content-Length", str(length or len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *_):
        pass


@pytest.fixture
def stand_ins():
    """Makes stand-in servers, and stops them after the test."""
    made = []

    def make():
        server = StandIn()
        thread = threading.Thread(target=server.serve_forever, args=(0.005,))
        thread.start()
        made.append((server, thread))
        return server

    yield make
    for server, thread in made:
        server.over.set()
        server.shutdown()
        thread.join()
        server.server_close()


@pytest.fixture
def newer(monkeypatch):
    """newer.py, which can only reach this computer and never really waits."""
    spec = importlib.util.spec_from_file_location("newer", HERE / "newer.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "newer", module)
    spec.loader.exec_module(module)

    for name in ("http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.setenv("no_proxy", "*")
    connect, look_up = socket.socket.connect, socket.getaddrinfo

    def guarded_connect(self, address):
        assert address[0] == HOST, f"a connection to {address}"
        return connect(self, address)

    def guarded_look_up(host, *others, **named):
        assert host == HOST, f"a look-up of {host}"
        return look_up(host, *others, **named)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket, "getaddrinfo", guarded_look_up)

    module.slept = []
    clock = SimpleNamespace(monotonic=time.monotonic, sleep=module.slept.append)
    monkeypatch.setattr(module, "time", clock)
    return module


@pytest.fixture
def registry(newer, stand_ins, monkeypatch):
    server = stand_ins()
    monkeypatch.setattr(newer, "REGISTRY", server.address)
    return server


def test_a_list_gets_its_answers(newer, registry, tmp_path, capsys):
    registry.thinks = 0.005
    registry.has("lodash", "4.17.21")
    registry.has("@types/node", "24.0.1")
    registry.has("ahead", "1.9.0")
    registry.has("beta", "2.0.0-beta.1")
    path = tmp_path / "list.txt"
    path.write_text(
        "# mine\n\nlodash@4.17.20\n  @types/node@20.1.0\nahead@1.10.0\nbeta@1.0.0\n"
        "lodash@4.17.21\n",
        "utf-8",
    )
    assert newer.main([GOOD, "--list", str(path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        GOOD_LINE,
        "lodash 4.17.20: behind by a small step. The latest version is 4.17.21.",
        "@types/node 20.1.0: behind by a big step. The latest version is 24.0.1.",
        "ahead 1.10.0: newer than the latest version that npm names, 1.9.0.",
        "beta 1.0.0: unclear. The latest version that npm names is only a test "
        "version, 2.0.0-beta.1. The program can't tell if there is a newer finished "
        "one.",
        "lodash 4.17.21: up to date.",
        "",
        "In the list: 6. 1 behind by a big step, 1 behind by a small step, "
        "2 up to date, 1 newer than the latest, 1 unclear.",
    ]
    names = ("good", "lodash", "@types%2Fnode", "ahead", "beta")
    assert registry.paths == [f"/{name}/latest" for name in names]
    assert registry.most_open == 1
    assert newer.slept == [newer.PAUSE] * 4
    assert newer.PAUSE == 1


def test_a_request_only_reads_and_says_nothing_private(newer, registry):
    assert newer.main(["@types/node@20.1.0"]) == 1
    [(method, path, headers)] = registry.requests
    assert (method, path) == ("GET", "/@types%2Fnode/latest")
    assert headers == {
        "Accept-Encoding": "identity",
        "Host": registry.address.removeprefix("http://"),
        "User-Agent": "newer-versions-example/1",
        "Accept": "application/json",
        "Connection": "close",
    }
    said = headers["User-Agent"]
    assert getpass.getuser() not in said and socket.gethostname() not in said


def test_it_asks_the_real_registry_and_needs_only_python(newer):
    assert newer.REGISTRY == "https://registry.npmjs.org"
    tree = ast.parse((HERE / "newer.py").read_text("utf-8"))
    used = set()
    for one in ast.walk(tree):
        if isinstance(one, ast.Import):
            used |= {alias.name.split(".")[0] for alias in one.names}
        elif isinstance(one, ast.ImportFrom):
            used.add(one.module.split(".")[0])
    assert used and used <= sys.stdlib_module_names


# Every problem has its sentence, and the next package still gets its answer


def too_short(handler):
    handler.give(200, {}, '{"name": "bad"', length=500)


def chunk_too_short(handler):
    handler.protocol_version = "HTTP/1.1"
    handler.give(200, {"Transfer-Encoding": "chunked"}, b'ff\r\n{"name"')
    handler.close_connection = True


def hang_up(handler):
    handler.close_connection = True


def answer(content):
    return 200, {}, content


JSON_PROBLEM = "The answer wasn't in the format JSON"
CONTENT_PROBLEM = "The answer didn't have the expected content"
CUT_OFF = "The answer was cut off or damaged on the way"
CASES = {
    "unknown": ((404, {}, '"Not Found"'), "The registry doesn't know this package"),
    "refused": (
        (403, {}, "secret words"),
        "The registry refused the request (status 403)",
    ),
    "empty status": ((204, {}, ""), "The registry refused the request (status 204)"),
    "cut off": (too_short, CUT_OFF),
    "cut off in a chunk": (chunk_too_short, CUT_OFF),
    "no answer at all": (hang_up, CUT_OFF),
    "web page": (answer("<html>secret words</html>"), JSON_PROBLEM),
    "wrong letters": (answer(b"\xff\xfe\x00"), JSON_PROBLEM),
    "very deep": (answer("[" * 200_000), JSON_PROBLEM),
    "empty": (answer(""), JSON_PROBLEM),
    "a list": (answer('["secret words"]'), CONTENT_PROBLEM),
    "no version": (answer('{"name": "bad"}'), CONTENT_PROBLEM),
    "odd version": (answer('{"name": "bad", "version": "1.0"}'), CONTENT_PROBLEM),
    "number": (answer('{"name": "bad", "version": 1}'), CONTENT_PROBLEM),
    "long version": (
        answer(json.dumps(package("bad", "1.0.0-" + "a" * 251))),
        CONTENT_PROBLEM,
    ),
    "another name": (answer(json.dumps(package("worse", "1.0.0"))), CONTENT_PROBLEM),
    "too large": (answer(" " * 200_000), "The answer was far too large"),
}


def check_problem(newer, capsys, sentence):
    """bad@1.0.0 gets the sentence, and the good package after it an answer."""
    assert newer.main(["bad@1.0.0", GOOD]) == 1
    printed = capsys.readouterr()
    first, second, _, total = printed.out.splitlines()
    assert first.startswith(f"bad@1.0.0: no answer. {sentence}")
    assert first.endswith(".")
    assert second == GOOD_LINE
    assert total == "In the list: 2. 1 up to date, 1 without an answer."
    assert "secret" not in printed.out and "Made Up" not in printed.out
    assert printed.err == ""
    return first


@pytest.mark.parametrize("case", CASES)
def test_a_bad_answer_is_explained_and_not_asked_again(
    newer, registry, monkeypatch, capsys, case
):
    prepared, sentence = CASES[case]
    monkeypatch.setattr(newer, "LARGEST", 100_000 if case == "too large" else 5_000_000)
    registry.gives("bad", prepared)
    check_problem(newer, capsys, sentence)
    assert registry.paths == ["/bad/latest", "/good/latest"]


def test_a_silent_registry(newer, registry, monkeypatch, capsys):
    monkeypatch.setattr(newer, "SILENCE", 0.2)
    registry.gives("bad", lambda handler: handler.server.over.wait(5))
    check_problem(newer, capsys, "The answer took too long.")


def test_an_answer_that_drips(newer, registry, monkeypatch, capsys):
    def drip(handler):
        handler.give(200, {}, "", length=100_000)
        try:
            for _ in range(200):  # Two seconds, if the program doesn't hang up.
                handler.wfile.write(b" ")
                time.sleep(0.01)
        except OSError:
            pass  # The program hung up.

    monkeypatch.setattr(newer, "LONGEST", 0.2)
    registry.gives("bad", drip)
    check_problem(newer, capsys, "The answer took too long.")


@pytest.mark.parametrize(
    "problem, sentence",
    [
        (ConnectionRefusedError("secret"), "The registry can't be reached."),
        (socket.gaierror("secret"), "The registry can't be reached."),
        (TimeoutError("secret"), "The answer took too long."),
        (ssl.SSLCertVerificationError("secret"), "Python couldn't check"),
    ],
)
def test_no_connection(newer, registry, monkeypatch, capsys, problem, sentence):
    connect, left = socket.create_connection, [problem]

    def fail_once(*all, **named):
        if left:
            raise left.pop()
        return connect(*all, **named)

    monkeypatch.setattr(socket, "create_connection", fail_once)
    check_problem(newer, capsys, sentence)
    assert registry.paths == ["/good/latest"]


def test_a_redirect_is_not_followed(newer, registry, stand_ins, capsys):
    other = stand_ins()
    for status in (301, 302, 303, 307, 308):
        for target in (f"{other.address}/bad/latest", "http://["):
            registry.gives("bad", (status, {"Location": target}, ""))
            check_problem(newer, capsys, "The answer pointed to another address")
    assert other.requests == []
    assert registry.paths.count("/bad/latest") == 10


def in_seconds(seconds):
    return format_datetime(datetime.now(UTC) + timedelta(seconds=seconds), usegmt=True)


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_a_second_try_can_help(newer, registry, capsys, status):
    fine = answer(json.dumps(package("bad", "1.0.1")))
    registry.gives("bad", (status, {}, "secret words"), fine)
    assert newer.main(["bad@1.0.0", GOOD]) == 0
    assert "bad 1.0.0: behind by a small step." in capsys.readouterr().out
    assert newer.slept == [2, 1]


@pytest.mark.parametrize(
    "status, sentence",
    [
        (429, "The registry got too many requests from your internet connection. Try"),
        (500, "The registry has a problem of its own (error 500). Try again in a few"),
        (503, "The registry has a problem of its own (error 503). Try again in a few"),
    ],
)
def test_there_is_only_one_second_try(newer, registry, capsys, status, sentence):
    registry.gives("bad", (status, {}, "secret words"))
    check_problem(newer, capsys, sentence)
    assert registry.paths == ["/bad/latest"] * 2 + ["/good/latest"]


@pytest.mark.parametrize(
    "header, least, most",
    [("3", 3, 3), ("0", 1, 1), ("soon", 2, 2), ("-5", 2, 2), (5, 3, 5), (-60, 1, 1)],
)
def test_a_short_wait_is_kept(newer, registry, capsys, header, least, most):
    header = header if isinstance(header, str) else in_seconds(header)
    registry.gives("bad", (429, {"Retry-After": header}, ""))
    check_problem(newer, capsys, "The registry got too many requests")
    assert registry.paths == ["/bad/latest"] * 2 + ["/good/latest"]
    assert least <= newer.slept[0] <= most


@pytest.mark.parametrize(
    "header, when",
    [
        ("11", "11 seconds"),
        ("300", "5 minutes"),
        ("7200", "2 hours"),
        (3000, "50 minutes"),
    ],
)
def test_after_a_long_wait_the_person_comes_back(newer, registry, capsys, header, when):
    header = header if isinstance(header, str) else in_seconds(header)
    registry.gives("bad", (429, {"Retry-After": header}, ""))
    line = check_problem(newer, capsys, "The registry got too many requests")
    assert line.endswith(f" Try again in about {when}.")
    assert registry.paths == ["/bad/latest", "/good/latest"]
    assert newer.slept == [1]


# Names, versions and wrong calls

ODD_NAMES = """../x . .. - -x a/b @a/../b @a/b/c @a @/b /x x/ x?y x#y x%2fy x\\y x:y
    //example.com/x http://example.com @http://example.com/x x@y user@example.com/x"""


def test_a_made_up_name_sends_no_request(newer, registry, capsys):
    names = [*ODD_NAMES.split(), "x\n", "x\r\nHost: y", "x y", "é", "\udcff", "a" * 215]
    assert newer.main(["--", *(f"{name}@1.0.0" for name in names), GOOD]) == 1
    *lines, good, _, _ = capsys.readouterr().out.splitlines()
    assert len(lines) == len(names)
    for line in lines:
        assert line.isascii()
        assert line.endswith(
            "no answer. This isn't a package name that the program can ask for."
        )
    assert good == GOOD_LINE
    assert registry.paths == ["/good/latest"]


def test_unusual_names_that_exist_are_asked(newer, registry):
    names = ["JSONStream", "@a/b.c_d-e~f", "7zip", "a" * 214]
    for name in names:
        registry.has(name, "1.0.0")
    assert newer.main([f"{name}@1.0.0" for name in names]) == 0
    assert len(registry.requests) == len(names)


def test_only_an_exact_version_is_taken(newer, registry, capsys):
    versions = "^4.0.0 ~1.2.3 1.2 v1.2.3 latest 01.2.3 1.x 1.2.3-01".split()
    assert newer.main([*(f"lodash@{version}" for version in versions), GOOD]) == 1
    lines = capsys.readouterr().out.splitlines()
    for version, line in zip(versions, lines, strict=False):
        assert line.startswith(f"lodash@{version}: no answer. Write one exact version")
    assert lines[len(versions)] == GOOD_LINE
    assert registry.paths == ["/good/latest"]


@pytest.mark.parametrize("entry", ["lodash", "@types/node", "@1.0.0"])
def test_a_missing_version_is_explained(newer, registry, capsys, entry):
    assert newer.main([entry]) == 1
    assert "The version is missing" in capsys.readouterr().out
    assert registry.requests == []


@pytest.mark.parametrize(
    "mine, latest, kind",
    [
        ("1.9.0", "1.10.0", "SMALL"),
        ("1.10.0", "1.9.0", "AHEAD"),
        ("1.9.0", "2.0.0", "BIG"),
        ("0.2.0", "0.3.0", "BIG"),
        ("0.2.0", "0.2.1", "SMALL"),
        ("0.9.0", "1.0.0", "BIG"),
        ("2.0.0-beta.1", "2.0.0", "SMALL"),
        ("2.0.0", "2.0.0-beta.1", "UNCLEAR"),
        ("1.0.0", "2.0.0-beta.1", "UNCLEAR"),
        ("1.0.0+one", "1.0.0+two", "UP_TO_DATE"),
        ("1.0.0+a-b", "1.0.0", "UP_TO_DATE"),
    ],
)
def test_steps(newer, mine, latest, kind):
    assert newer.compare(mine, latest) == getattr(newer, kind)


def test_the_order_of_the_example_on_semver_org(newer):
    ends = "-alpha -alpha.1 -alpha.beta -beta -beta.2 -beta.11 -rc.1".split()
    versions = [f"1.0.0{end}" for end in [*ends, ""]]
    places = [newer.order(version) for version in versions]
    assert places == sorted(places)
    assert len(set(places)) == len(versions)


def test_a_wrong_call_asks_nothing(newer, registry, tmp_path, capsys):
    (tmp_path / "empty.txt").write_text("# nothing\n", "utf-8")
    (tmp_path / "odd.txt").write_bytes("lodash@1.0.0".encode("utf-16"))
    calls = {
        "there is no package to ask for": [],
        "no package": ["--list", str(tmp_path / "empty.txt")],
        "UTF-8": ["--list", str(tmp_path / "odd.txt")],
        "can't be read": ["--list", str(tmp_path / "missing.txt")],
        "at most 100": [f"p{number}@1.0.0" for number in range(101)],
    }
    for sentence, call in calls.items():
        with pytest.raises(SystemExit) as stop:
            newer.main(call)
        assert stop.value.code == 2
        assert sentence in capsys.readouterr().err
    assert registry.requests == []


def test_a_hundred_packages_are_accepted(newer):
    entries = [f"p{number}@1.0.0" for number in range(100)]
    assert newer.read_entries(newer.make_parser(), [*entries, "p1@2.0.0"])


def test_ctrl_c_ends_it_quietly(newer, registry, monkeypatch, capsys):
    def stop(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr(newer.Registry, "latest", stop)
    assert newer.main([GOOD]) == 130
    assert capsys.readouterr().out == "Stopped.\n"


# The list and the README


def test_the_list_has_what_the_readme_shows(newer):
    text = README.read_text("utf-8")
    entries = newer.read_list(HERE / "packages.txt")
    assert any(entry.startswith("@") for entry in entries)
    [output] = re.findall(r"```text\n(.*?)```", text, re.S)
    lines = output.splitlines()
    assert newer.BIG in output and newer.SMALL in output
    assert [line.split(": ")[0] for line in lines[: len(entries)]] == [
        " ".join(newer.split(entry)) for entry in entries
    ]


def test_the_commands_of_the_readme_are_accepted(newer):
    blocks = re.findall(r"```sh\n(.*?)```", README.read_text("utf-8"), re.S)
    commands = [shlex.split(line) for block in blocks for line in block.splitlines()]
    assert len(commands) >= 2
    for python, program, *call in commands:
        assert (python, ROOT / program) == ("python", HERE / "newer.py")
        chosen = newer.make_parser().parse_args(call)
        assert all(newer.split(entry) for entry in chosen.packages)
        assert chosen.list is None or (ROOT / chosen.list).is_file()


def test_the_readme_names_the_terms_and_the_limits_of_the_program():
    text = " ".join(README.read_text("utf-8").split())
    for page in ("terms", "open-source-terms", "crawlers"):
        assert f"(https://docs.npmjs.com/policies/{page})" in text
    assert "read on December 27, 2026" in text
    assert "isn't from npm" in text
    assert "at least 13" in text.split("```sh")[0]
    assert "It changes nothing" in text


def test_the_readme_explains_every_sentence(newer):
    """The sentences in the table are the start of what the program really says."""
    text = " ".join(README.read_text("utf-8").split())
    program = " ".join((HERE / "newer.py").read_text("utf-8").split())
    rows = re.findall(r'\| "([^"]+)\.\.\." \|', text)
    assert len(rows) >= 10
    assert [row for row in rows if row not in program] == []
