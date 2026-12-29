"""Checks the example in examples/chat, with real connections on this computer."""

import ast
import asyncio
import importlib.util
import os
import re
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
from contextlib import contextmanager
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
FOLDER = ROOT / "examples" / "chat"
LIMIT = 30  # Seconds. Only a test that fails gets there.

spec = importlib.util.spec_from_file_location("chat", FOLDER / "chat.py")
chat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chat)

FULL_LINE = b"SAY " + b"x" * 996  # Exactly 1000 bytes.


class Room:
    """A server in this process, and all who are connected to it."""

    def __init__(self):
        self.server = chat.Server()
        self.port = self.server.open(0)
        self.connections = []

    async def connect(self):
        reader, writer = await asyncio.open_connection(chat.HOST, self.port)
        self.connections.append(writer)
        return Person(reader, writer)

    async def join(self, name):
        person = await self.connect()
        person.send(f"HELLO 1 {name}\n".encode())
        assert await person.line() == "WELCOME 1"
        return person

    def plain_socket(self, name):
        """A person who reads nothing, with little room for what comes."""
        plain = socket.socket()
        self.connections.append(plain)
        plain.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
        plain.connect((chat.HOST, self.port))
        plain.sendall(f"HELLO 1 {name}\n".encode())
        return plain


class Person:
    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer

    def send(self, data):
        self.writer.write(data)

    def say(self, text):
        self.send(f"SAY {text}\n".encode())

    async def line(self):
        """The next line, or an empty text at the end."""
        return (await self.reader.readline()).decode().removesuffix("\n")

    async def lines_until(self, last):
        found = []
        while (line := await self.line()) != last:
            assert line, f"The end came before {last!r}, after {found[-3:]}"
            found.append(line)
        return found


def in_room(scenario):
    async def run():
        async with asyncio.timeout(LIMIT):
            room = Room()
            try:
                await scenario(room)
            finally:
                await room.server.close()
                for connection in room.connections:
                    connection.close()
            assert not room.server.people and not room.server.tasks

    asyncio.run(run())


# Messages that come in pieces, or together


def test_a_message_that_comes_one_byte_at_a_time_arrives_whole_and_blocks_nobody():
    async def scenario(room):
        anna, bob = await room.join("anna"), await room.join("bob")
        third = await room.join("third")
        assert await bob.line() == "JOIN third"
        # Two of the letters have two bytes, and the last character has four.
        for number, byte in enumerate("SAY Grüße \U0001d11e".encode()):
            anna.send(bytes([byte]))
            third.say(number)
            assert await bob.line() == f"MSG third {number}"
        anna.send(b"\n")
        assert await bob.line() == "MSG anna Grüße \U0001d11e"

    in_room(scenario)


def test_two_messages_at_once_stay_two():
    async def scenario(room):
        anna, bob = await room.join("anna"), await room.join("bob")
        anna.send(b"SAY one\nSAY two\n")
        assert [await bob.line(), await bob.line()] == ["MSG anna one", "MSG anna two"]

    in_room(scenario)


def test_somebody_who_sends_thousands_at_once_does_not_hold_up_the_others():
    async def scenario(room):
        anna, bob = await room.join("anna"), await room.join("bob")
        third = await room.join("third")
        assert await bob.line() == "JOIN third"
        anna.send(b"".join(b"SAY %d\n" % number for number in range(3000)))
        assert await bob.line() == "MSG anna 0"
        third.say("me too")
        before = await bob.lines_until("MSG third me too")
        assert len(before) < 2000
        after = await bob.lines_until("MSG anna 2999")
        expected = [f"MSG anna {number}" for number in range(1, 2999)]
        assert before + after == expected

    in_room(scenario)


# Messages that break the rules


@pytest.mark.parametrize(
    "wrong, reason",
    [
        (FULL_LINE + b"x\n", "too-long"),
        (b"SAY " + b"x" * 3_000_000, "too-long"),
        (b"SAY secret \xff\n", "letters"),
        (b"SAY half a letter \xc3\n", "letters"),
        (b"SHOUT secret\n", "unknown"),
        (b"SAY \n", "unknown"),
        (b"SAY\n", "unknown"),
        (b"\n", "unknown"),
        (b"HELLO 1 anna\n", "unknown"),
    ],
)
def test_a_wrong_line_ends_only_the_connection_of_its_sender(wrong, reason):
    async def scenario(room):
        anna, bob = await room.join("anna"), await room.join("bob")
        assert await anna.line() == "JOIN bob"
        anna.send(FULL_LINE + b"\n" + wrong)
        assert await anna.line() == f"ERROR {reason}"
        assert await anna.line() == ""
        assert await bob.line() == "MSG anna " + "x" * 996
        assert await bob.line() == "LEFT anna"
        again = await room.join("anna")
        again.say("back")
        assert await bob.lines_until("MSG anna back") == ["JOIN anna"]

    in_room(scenario)


@pytest.mark.parametrize(
    "hello, reason",
    [
        ("HELLO 2 bob", "version"),
        ("HELLO 1", "name"),
        ("HELLO 1 ", "name"),
        ("HELLO 1 two words", "name"),
        ("HELLO 1 a\x1b[2J", "name"),
        ("HELLO 1 " + "b" * 21, "name"),
        ("HELLO 1 Anna", "name-taken"),
        ("SAY hi", "unknown"),
        ("HELLO 1 " + "b" * 1000, "too-long"),
    ],
)
def test_a_wrong_greeting_is_refused_and_nobody_else_hears_of_it(hello, reason):
    async def scenario(room):
        anna = await room.join("anna")
        stranger = await room.connect()
        stranger.send(f"{hello}\nSAY secret\n".encode())
        assert await stranger.line() == f"ERROR {reason}"
        assert await stranger.line() == ""
        await room.join("b" * 20)
        assert await anna.line() == "JOIN " + "b" * 20

    in_room(scenario)


def test_the_same_name_written_in_two_ways_is_one_name():
    async def scenario(room):
        await room.join("J\u00fcrgen")
        other = await room.connect()
        other.send("HELLO 1 ju\u0308rgen\n".encode())
        assert await other.line() == "ERROR name-taken"

    in_room(scenario)


def test_a_greeting_that_never_ends_is_cut_off(monkeypatch):
    async def scenario(room):
        anna = await room.join("anna")
        monkeypatch.setattr(chat, "HELLO_SECONDS", 0.05)
        slow = await room.connect()
        slow.send(b"HELLO 1 sl")
        assert await slow.line() == "ERROR too-slow"
        assert await slow.line() == ""
        anna.say("still here")
        monkeypatch.undo()
        await room.join("bob")
        assert await anna.line() == "JOIN bob"

    in_room(scenario)


def test_a_full_chat_refuses_the_next_one_until_somebody_leaves(monkeypatch):
    monkeypatch.setattr(chat, "MOST_PEOPLE", 2)

    async def scenario(room):
        anna, bob = await room.join("anna"), await room.join("bob")
        third = await room.connect()
        assert await third.line() == "ERROR full"
        assert await third.line() == ""
        third.writer.close()
        anna.writer.close()
        assert await bob.line() == "LEFT anna"
        # The server may still be closing the two for a moment.
        answer = "ERROR full"
        while answer == "ERROR full":
            third = await room.connect()
            third.send(b"HELLO 1 third\n")
            answer = await third.line()
            if answer == "ERROR full":
                third.writer.close()
        assert answer == "WELCOME 1"

    in_room(scenario)


def test_a_mistake_in_the_program_is_printed_and_ends_one_connection(
    monkeypatch, capsys
):
    async def scenario(room):
        anna = await room.join("anna")
        monkeypatch.setattr(chat, "NAME", None)
        unlucky = await room.connect()
        unlucky.send(b"HELLO 1 bob\n")
        assert await unlucky.line() == ""
        monkeypatch.undo()
        await room.join("bob")
        assert await anna.line() == "JOIN bob"

    in_room(scenario)
    assert "AttributeError" in capsys.readouterr().err


# People who vanish, or never read


def test_somebody_who_vanishes_in_the_middle_of_a_message_has_left():
    async def scenario(room):
        bob = await room.join("bob")
        anna = await room.join("anna")
        anna.send(b"SAY hal")
        anna.writer.close()
        assert await bob.lines_until("LEFT anna") == ["JOIN anna"]

        anna = room.plain_socket("anna")
        anna.sendall(b"SAY hal")
        assert await bob.line() == "JOIN anna"
        # With this, the end is a reset, as after a crash.
        anna.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        anna.close()
        assert await bob.line() == "LEFT anna"
        await room.join("anna")
        assert await bob.line() == "JOIN anna"

    in_room(scenario)


def test_somebody_who_never_reads_is_cut_off_and_holds_up_nobody():
    async def scenario(room):
        anna, bob = await room.join("anna"), await room.join("bob")
        room.plain_socket("mute")
        assert await bob.line() == "JOIN mute"
        waiting = room.server.people["mute"].transport
        most = 0
        for number in range(5000):
            text = f"{number} " + "x" * 900
            anna.say(text)
            line = await bob.line()
            left = line == "LEFT mute"
            if left:
                line = await bob.line()
            assert line == f"MSG anna {text}"
            most = max(most, waiting.get_write_buffer_size())
            if left or "mute" not in room.server.people:
                break
        else:
            pytest.fail("Nobody cut off the one who never reads.")
        if not left:
            assert await bob.line() == "LEFT mute"
        assert 0 < most <= chat.MOST_WAITING

    in_room(scenario)


def test_the_server_ends_although_somebody_does_not_take_their_messages(monkeypatch):
    monkeypatch.setattr(chat, "GOODBYE_SECONDS", 0.05)

    async def scenario(room):
        anna, bob = await room.join("anna"), await room.join("bob")
        room.plain_socket("mute")
        assert await bob.line() == "JOIN mute"
        waiting = room.server.people["mute"].transport
        while not waiting.get_write_buffer_size():
            anna.say("x" * 900)
            await bob.line()
        await room.server.close()
        assert not room.server.tasks

    in_room(scenario)


# Many at once


def test_100_people_get_every_message_of_the_others_once_and_in_order():
    said = [*map(str, range(10)), "done"]

    async def scenario(room):
        names = [f"p{number}" for number in range(100)]
        people = await asyncio.gather(*map(room.join, names))

        async def talk(person):
            for text in said:
                person.say(text)
                await asyncio.sleep(0)  # The others get their turn in between.

        async def listen(person):
            heard, done = {}, 0
            while done < 99:
                kind, name, *text = (await person.line()).split(" ")
                assert kind in ("JOIN", "MSG")
                if kind == "MSG":
                    heard.setdefault(name, []).append(text[0])
                    done += text[0] == "done"
            return heard

        async with asyncio.TaskGroup() as group:
            for person in people:
                group.create_task(talk(person))
            listening = [group.create_task(listen(person)) for person in people]
        await room.join("last")
        for name, person, task in zip(names, people, listening, strict=True):
            assert task.result() == {other: said for other in names if other != name}
            # Something before this line would be a message that came twice.
            assert await person.line() == "JOIN last"

    in_room(scenario)


# Real programs, as in a terminal


@contextmanager
def started(*arguments, before=()):
    command = [*before, sys.executable, str(FOLDER / "chat.py"), *map(str, arguments)]
    pipe = subprocess.PIPE
    with subprocess.Popen(
        command,
        stdin=pipe,
        stdout=pipe,
        stderr=pipe,
        # Strict about broken letters, like an ordinary terminal.
        env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8:strict"},
    ) as process:
        too_late = threading.Timer(LIMIT, process.kill)
        too_late.start()
        try:
            yield process
        finally:
            too_late.cancel()
            process.kill()


def next_line(process):
    return process.stdout.readline().decode().removesuffix(os.linesep)


def type_in(process, data):
    process.stdin.write(data)
    process.stdin.flush()


def port_of(server):
    found = re.fullmatch(
        r"Listening on 127\.0\.0\.1, port (\d+)\. End it with Ctrl\+C\.",
        next_line(server),
    )
    return int(found[1]) if found else None


def test_two_people_talk_in_a_terminal():
    with started("server", "--port", 0) as server:
        port = port_of(server)
        with (
            started("join", "anna", "--port", port) as anna,
            started("join", "bob", "--port", port) as bob,
        ):
            welcomes = {next_line(anna)[:18], next_line(bob)[:18]}
            assert welcomes == {"* You are in, anna", "* You are in, bob."}
            # One of the two was there first and sees the other come.
            type_in(anna, "Grüße\n".encode())
            seen = next_line(bob)
            if seen == "* anna is here":
                seen = next_line(bob)
            assert seen == "anna: Grüße"

            type_in(bob, "hi \x1b[2J\x07\u202e!\n".encode())
            seen = next_line(anna)
            if seen == "* bob is here":
                seen = next_line(anna)
            assert seen == "bob: hi \ufffd[2J\ufffd\ufffd!"

            # Nothing of these three is sent, and bob stays in.
            type_in(bob, b"\n" + b"x" * 997 + b"\n\xff\n" + b"x" * 996 + b"\nbye\n")
            assert next_line(bob) == (
                "* Not sent: it is too long. 996 bytes are the most."
            )
            assert next_line(bob) == "* Not sent: it has broken letters."
            assert next_line(anna) == "bob: " + "x" * 996
            assert next_line(anna) == "bob: bye"

            # The end of the input. Nobody ever saw their own lines.
            assert bob.communicate(timeout=LIMIT) == (b"", b"")
            assert bob.returncode == 0
            assert next_line(anna) == "* bob has left"


@pytest.mark.skipif(os.name == "nt", reason="Windows can't send Ctrl+C to one program")
def test_ctrl_c_ends_the_server_cleanly_and_the_port_is_free_at_once():
    # The server is started with "ignore Ctrl+C", as in the background of a script.
    ignoring = [shutil.which("sh"), "-c", 'trap "" INT; exec "$@"', "sh"]
    for _ in range(3):  # Another program could grab the port in between.
        with started("server", "--port", 0, before=ignoring) as server:
            port = port_of(server)
            with (
                started("join", "anna", "--port", port) as anna,
                socket.create_connection((chat.HOST, port)),
            ):
                assert next_line(anna).startswith("* You are in")
                server.send_signal(signal.SIGINT)
                out, err = server.communicate(timeout=LIMIT)
                assert (server.returncode, out, err) == (
                    0,
                    b"The server has ended.\n",
                    b"",
                )
                # Her input is still open, and her program ends all the same.
                assert next_line(anna) == "* The server has ended the conversation."
                assert anna.wait(LIMIT) == 1
                assert anna.stderr.read() == b""
        with started("server", "--port", port) as server:
            if port_of(server) == port:
                server.send_signal(signal.SIGINT)
                assert server.wait(LIMIT) == 0
                return
    pytest.fail("The port was never free after the end of the server.")


@pytest.mark.skipif(os.name == "nt", reason="Windows can't send Ctrl+C to one program")
def test_ctrl_c_lets_a_person_leave_without_an_error():
    async def scenario(room):
        bob = await room.join("bob")
        with started("join", "anna", "--port", room.port) as anna:
            assert await bob.line() == "JOIN anna"
            greeting = await asyncio.to_thread(next_line, anna)
            assert greeting.startswith("* You are in, anna.")
            type_in(anna, b"hi\n")  # After this line, she waits for typed lines.
            assert await bob.line() == "MSG anna hi"
            anna.send_signal(signal.SIGINT)
            assert await bob.line() == "LEFT anna"
            result = await asyncio.to_thread(anna.communicate, timeout=LIMIT)
            assert (anna.returncode, *result) == (0, b"", b"")

    in_room(scenario)


@pytest.mark.skipif(os.name == "nt", reason="Windows can't send Ctrl+C to one program")
@pytest.mark.parametrize("times", [1, 2, 8])
def test_quick_ctrl_c_end_the_server_like_a_single_one(times):
    for _ in range(3):  # Another program could grab the port in between.
        with started("server", "--port", 0) as server:
            port = port_of(server)
            for _ in range(times):
                server.send_signal(signal.SIGINT)
            result = server.communicate(timeout=LIMIT)
            assert (server.returncode, *result) == (0, b"The server has ended.\n", b"")
        with started("server", "--port", port) as server:
            if port_of(server) == port:
                return
    pytest.fail("The port was never free after the end of the server.")


@pytest.mark.skipif(os.name == "nt", reason="Windows can't send Ctrl+C to one program")
@pytest.mark.parametrize("times", [1, 2, 8])
def test_quick_ctrl_c_end_the_client_like_a_single_one(times):
    with started("server", "--port", 0) as server:
        with started("join", "anna", "--port", port_of(server)) as anna:
            assert next_line(anna).startswith("* You are in")
            for _ in range(times):
                anna.send_signal(signal.SIGINT)
            result = anna.communicate(timeout=LIMIT)
            assert (anna.returncode, *result) == (0, b"", b"")


# Runs the program behind it, and presses Ctrl+C twice more at moments that quick
# presses hit only sometimes: when Python has begun to end, and at the very end, when
# it has taken all handlers away. Only a blocked signal does no harm there.
PRESS_AGAIN = """
import os, runpy, signal, sys, threading

end = threading._shutdown  # A private name. Python calls it at its end.

def press_and_end():
    os.kill(os.getpid(), signal.SIGINT)
    print("pressed again", flush=True)
    end()
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # As Python does a moment later.
    os.kill(os.getpid(), signal.SIGINT)

threading._shutdown = press_and_end
sys.argv = sys.argv[2:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


@pytest.mark.skipif(os.name == "nt", reason="Windows can't send Ctrl+C to one program")
def test_a_second_ctrl_c_while_python_ends_shows_no_error():
    again = [sys.executable, "-c", PRESS_AGAIN]
    with started("server", "--port", 0, before=again) as server:
        port = port_of(server)
        with started("join", "anna", "--port", port, before=again) as anna:
            assert next_line(anna).startswith("* You are in")
            anna.send_signal(signal.SIGINT)
            out, err = anna.communicate(timeout=LIMIT)
            assert err == b""
            assert out == b"pressed again\n", "Python no longer calls _shutdown?"
            assert anna.returncode == 0
        server.send_signal(signal.SIGINT)
        out, err = server.communicate(timeout=LIMIT)
        assert err == b""
        assert out == b"The server has ended.\npressed again\n"
        assert server.returncode == 0


def test_a_refused_command_leaves_ctrl_c_as_it_was():
    def own_handler(number, frame):
        pass

    before = signal.getsignal(signal.SIGINT)
    try:
        with socket.socket() as taken:
            taken.bind((chat.HOST, 0))
            taken.listen()
            port = taken.getsockname()[1]
            for handler in (own_handler, signal.default_int_handler):
                signal.signal(signal.SIGINT, handler)
                assert "can't listen" in stopped("server", "--port", port)
                assert signal.getsignal(signal.SIGINT) is handler
                assert "1 to 20 letters" in stopped("join", "a b", "--port", port)
                assert signal.getsignal(signal.SIGINT) is handler
    finally:
        signal.signal(signal.SIGINT, before)


# The client and the commands by themselves


def test_dangerous_characters_are_not_shown():
    assert chat.shown("Grüße, 你好 \U0001d11e!") == "Grüße, 你好 \U0001d11e!"
    assert chat.shown("a\tb\rc\u2028d\u00a0e") == "a b c d e"
    assert chat.shown("\x1b[31m\x07\u202e\x9b\x00") == "\ufffd[31m" + "\ufffd" * 4


def test_the_client_says_why_it_was_refused():
    async def scenario(room):
        await room.join("anna")
        with pytest.raises(chat.Refused, match="already uses this name"):
            await asyncio.to_thread(chat.connect, "Anna", room.port)
        with pytest.raises(chat.Refused, match="1 to 20 letters"):
            await asyncio.to_thread(chat.connect, "a\nSAY hi", room.port)

    in_room(scenario)


@pytest.mark.parametrize(
    "answer, said",
    [
        (b"ERROR \x1b[2J\n", "^\ufffd\\[2J$"),
        (b"HTTP/1.1 400 Bad Request\n", "doesn't answer like this chat"),
        (b"WELCOME 1" + b" " * 2000 + b"\n", "doesn't answer like this chat"),
    ],
)
def test_another_program_as_the_server_can_do_no_harm(answer, said):
    async def scenario():
        async def reply(reader, writer):
            await reader.readline()
            writer.write(answer)
            writer.close()

        async with asyncio.timeout(LIMIT):
            other = await asyncio.start_server(reply, chat.HOST, 0)
            port = other.sockets[0].getsockname()[1]
            with pytest.raises(chat.Refused, match=said):
                await asyncio.to_thread(chat.connect, "anna", port)
            other.close()

    asyncio.run(scenario())


def stopped(*arguments):
    with pytest.raises(SystemExit) as stop:
        chat.main(list(map(str, arguments)))
    return stop.value.code


def test_a_port_that_does_not_work_gets_a_clear_sentence():
    with socket.socket() as taken:
        taken.bind((chat.HOST, 0))
        port = taken.getsockname()[1]
        assert stopped("join", "anna", "--port", port) == (
            f"Stopped: nobody listens on port {port}. Start the server first:"
            " python examples/chat/chat.py server"
        )
        taken.listen()
        text = stopped("server", "--port", port)
        assert text.startswith(f"Stopped: can't listen on port {port}: ")
        assert text.endswith("Choose another one with --port")
    for port in (-1, 65536):
        text = f"Stopped: --port needs 0 to 65535, not {port}"
        assert stopped("server", "--port", port) == text


def test_only_this_computer_can_reach_the_server(capsys):
    async def scenario(room):
        assert room.server.door.getsockname() == ("127.0.0.1", room.port)

    in_room(scenario)
    assert stopped("server", "--help") == 0
    options = set(re.findall(r"--\w+", capsys.readouterr().out))
    assert options == {"--help", "--port"}


def test_only_pythons_own_modules_are_used():
    tree = ast.parse((FOLDER / "chat.py").read_text(encoding="utf-8"))
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            used |= {name.name.partition(".")[0] for name in node.names}
        elif isinstance(node, ast.ImportFrom):
            used.add(node.module.partition(".")[0])
    assert "socket" in used
    assert used <= sys.stdlib_module_names


# What a reader sees


def readme():
    return (FOLDER / "README.md").read_text(encoding="utf-8")


def test_the_readme_names_the_rules_that_the_program_keeps():
    rules = readme().split("## The rules of the messages")[1].split("\n## ")[0]
    rules = " ".join(rules.split())
    for text in (
        f"at most {chat.LONGEST} bytes",
        f"at most {chat.LONGEST_ANSWER} bytes",
        f"{chat.LONGEST - 4} bytes",
        f"more than {chat.MOST_PEOPLE} connections",
        f"{chat.HELLO_SECONDS} seconds",
        f"{chat.MOST_WAITING // 1024} KB",
        "1 to 20 letters",
        f"`HELLO {chat.VERSION} anna`",
        f"`WELCOME {chat.VERSION}`",
        "`SAY hello`",
        "`MSG anna hello`",
        "`JOIN anna`",
        "`LEFT anna`",
        "`ERROR name-taken`",
    ):
        assert text in rules, text
    assert set(re.findall(r"^\| `([a-z-]+)` \|", readme(), re.M)) == set(chat.ERRORS)


def test_the_commands_in_the_readme_are_understood():
    commands = "\n".join(re.findall(r"^ *```sh\n(.*?)\n *```$", readme(), re.M | re.S))
    commands = [shlex.split(line) for line in commands.splitlines()]
    parsed = []
    for python, path, *arguments in commands:
        assert python == "python" and ROOT / path == FOLDER / "chat.py"
        parsed.append(vars(chat.make_parser().parse_args(arguments)))
    assert parsed[:3] == [
        {"command": "server", "port": chat.PORT},
        {"command": "join", "name": "anna", "port": chat.PORT},
        {"command": "join", "name": "bob", "port": chat.PORT},
    ]
    assert len(parsed) == 5 and parsed[3]["port"] == parsed[4]["port"] != chat.PORT


def test_idle_server_shutdown_survives_a_lost_loop_wakeup(monkeypatch):
    """Queue cancellation just as an idle selector enters its blocking wait."""
    loop = asyncio.new_event_loop()
    if not isinstance(loop, asyncio.SelectorEventLoop):
        loop.close()
        pytest.skip("needs a selector")
    ctrl = chat.CtrlC()
    selector = loop._selector
    select = selector.select
    deadlines = []

    def before_wait(timeout=None):
        if not deadlines and (timeout is None or timeout > 0):
            deadlines.append(timeout)
            # Exercise the queued callback without its normal self-pipe signal.
            # Return at once so a regression never blocks the test itself.
            ctrl.action()
            return []
        return select(timeout)

    monkeypatch.setattr(selector, "select", before_wait)
    monkeypatch.setattr(loop, "_write_to_self", lambda: None)
    try:
        with pytest.raises(asyncio.CancelledError):
            loop.run_until_complete(chat.run_server(0, ctrl))
    finally:
        loop.close()
    assert len(deadlines) == 1
    assert deadlines[0] is not None and deadlines[0] <= 1
