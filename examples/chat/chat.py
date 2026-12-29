"""A tiny chat between several windows on one computer: the server and the client.

    python examples/chat/chat.py server
    python examples/chat/chat.py join anna

The rules of the messages, in short. The README has them in full.

A message is one line of UTF-8 text that ends with a line feed (byte 10). The client
speaks first:

    client: HELLO 1 anna   (1 is the version of these rules)
    server: WELCOME 1
    client: SAY text
    server: MSG bob text, JOIN bob, LEFT bob, ERROR reason

After any error, the server sends ERROR and the reason, and ends only this connection.
Nothing of the wrong line is passed on. Lines that were complete before stay valid.
"""

import argparse
import asyncio
import os
import re
import signal
import socket
import sys
import threading
import traceback
import unicodedata

HOST = "127.0.0.1"  # Only this computer can reach it. The README says why.
PORT = 5208
VERSION = "1"
LONGEST = 1000  # Bytes in a line to the server, without the line feed.
LONGEST_ANSWER = 1100  # The same for a line from the server, which adds a name.
MOST_PEOPLE = 150  # Connections at once.
MOST_WAITING = 256 * 1024  # Bytes that wait for one slow reader.
HELLO_SECONDS = 10
GOODBYE_SECONDS = 1
CAN_BLOCK = hasattr(signal, "pthread_sigmask")  # Not on Windows.
NAME = re.compile(r"[\w-]{1,20}")

# Every reason that the server gives, and what the client says about it.
ERRORS = {
    "too-long": f"a line had more than {LONGEST} bytes",
    "letters": "a line was not UTF-8 text",
    "unknown": "the server didn't understand a line",
    "version": "the server uses another version of the rules",
    "name": "a name needs 1 to 20 letters, digits, _ or -",
    "name-taken": "somebody already uses this name. Choose another one",
    "full": "the chat is full. Try again later",
    "too-slow": "the greeting took too long. Try again",
}


class Refused(Exception):
    """The program can't go on, and says why."""


class Broken(Exception):
    """Somebody broke the rules of the messages. It holds the reason, from ERRORS."""


class CtrlC:
    """Lets only the first Ctrl+C count. Every later one does nothing.

    By default, each Ctrl+C raises KeyboardInterrupt wherever Python is at that moment.
    The second one hits the cleanup after the first one, often in Python's own code,
    where no `try` of this program can catch it. So this handler stays until the end.

    It also blocks the signal, because at the very end Python takes all handlers away,
    and then a Ctrl+C would kill the program. The block alone is not enough either: a
    Ctrl+C that came just before it still calls the handler, and Windows has no block.
    """

    def __init__(self, action=None, even_if_ignored: bool = False) -> None:
        self.pressed = False
        self.action = action
        self.even_if_ignored = even_if_ignored

    def __call__(self, number, frame) -> None:
        if self.pressed:
            return
        self.pressed = True
        if CAN_BLOCK:
            signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
        if self.action:
            self.action()

    def __enter__(self) -> "CtrlC":
        self.before = signal.getsignal(signal.SIGINT)
        if self.even_if_ignored or self.before is signal.default_int_handler:
            signal.signal(signal.SIGINT, self)
        return self

    def __exit__(self, *problem) -> None:
        if not self.pressed:
            signal.signal(signal.SIGINT, self.before)


# The server. Everything runs in one thread and changes hands only at an `await`. So
# what stands between two of them happens in one go, and needs no lock.


class Server:
    def __init__(self) -> None:
        self.people: dict[str, asyncio.StreamWriter] = {}
        self.tasks: set[asyncio.Task] = set()  # One for each connection.
        self.ending = False

    def open(self, port: int) -> int:
        """Start to listen, and give back the real port."""
        self.door = socket.socket()
        try:
            if os.name == "nt":  # There, SO_REUSEADDR lets two servers share a port.
                self.door.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:  # Without it, the port stays blocked for a minute after the end.
                self.door.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.door.bind((HOST, port))
            self.door.listen(MOST_PEOPLE)
        except OSError:
            self.door.close()
            raise
        self.door.setblocking(False)
        self.accepting = asyncio.create_task(self.accept())
        return self.door.getsockname()[1]

    async def accept(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            try:
                connection, _ = await loop.sock_accept(self.door)
            except OSError:  # Such as too many open files.
                await asyncio.sleep(0.1)
                continue
            if self.ending:
                connection.close()
                return
            task = asyncio.create_task(self.serve(connection))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)
            # A task that is cancelled before its first step can't close anything.
            task.add_done_callback(lambda _, ended=connection: ended.close())

    async def serve(self, connection: socket.socket) -> None:
        """One connection from start to end. Its errors end nothing else."""
        writer = None
        try:
            # Otherwise, Linux keeps some more megabytes for each slow reader.
            connection.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 64 * 1024)
            reader, writer = await asyncio.open_connection(
                sock=connection, limit=LONGEST
            )
            await self.talk(reader, writer)
        except OSError:
            pass  # The other side vanished.
        except Exception:
            traceback.print_exc()
        finally:
            if writer:
                await hang_up(writer)

    async def talk(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            if len(self.tasks) > MOST_PEOPLE:  # This connection is one of them.
                raise Broken("full")
            try:
                async with asyncio.timeout(HELLO_SECONDS):
                    hello = await read_line(reader)
            except TimeoutError:
                raise Broken("too-slow") from None
            if hello is not None:
                await self.chat(read_name(hello), reader, writer)
        except Broken as problem:
            self.send(writer, f"ERROR {problem}")
            # Closing with unread bytes would reset the connection, and the reason
            # might never arrive. So what still comes is thrown away for a moment.
            writer.write_eof()
            async with asyncio.timeout(GOODBYE_SECONDS):
                while await reader.read(65536):
                    pass

    async def chat(
        self, name: str, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        # No `await` until the person is in the list. So nobody else can take the name,
        # and whoever has read WELCOME misses nothing.
        key = name.casefold()
        if key in self.people:
            raise Broken("name-taken")
        self.tell(f"JOIN {name}")
        self.people[key] = writer
        try:
            self.send(writer, f"WELCOME {VERSION}")
            while (line := await read_line(reader)) is not None:
                kind, _, text = line.partition(" ")
                if kind != "SAY" or not text:
                    raise Broken("unknown")
                self.tell(f"MSG {name} {text}", but=writer)
                # Reading doesn't wait while complete lines are there. Without this,
                # somebody who sends thousands at once would hold up all others.
                await asyncio.sleep(0)
        finally:
            del self.people[key]
            self.tell(f"LEFT {name}")

    def tell(self, line: str, but: asyncio.StreamWriter | None = None) -> None:
        """Send a line to everybody in one go, so that all get the same order."""
        for writer in list(self.people.values()):
            if writer is not but:
                self.send(writer, line)

    def send(self, writer: asyncio.StreamWriter, line: str) -> None:
        """Never waits. What the other side doesn't take yet waits in the writer."""
        transport = writer.transport
        if transport.is_closing():
            return
        writer.write(line.encode() + b"\n")
        if transport.get_write_buffer_size() > MOST_WAITING:
            transport.abort()  # Its task notices, and tells the others.

    async def close(self) -> None:
        # Cancelling a waiting sock_accept printed an error on Python 3.11 and 3.12 if
        # somebody connected at that moment. So accept is woken up by a connection, and
        # sees the flag. It is cancelled only if that fails.
        self.ending = True
        try:
            socket.create_connection(self.door.getsockname(), timeout=1).close()
            await asyncio.wait([self.accepting], timeout=1)
        except OSError:
            pass
        self.accepting.cancel()  # Does nothing if it has ended.
        await asyncio.wait([self.accepting])
        self.door.close()
        for task in self.tasks:
            task.cancel()
        if self.tasks:
            await asyncio.wait(self.tasks)


async def read_line(reader: asyncio.StreamReader) -> str | None:
    """The next complete line, or None at the end. An unfinished line is dropped."""
    try:
        line = await reader.readuntil(b"\n")
    except asyncio.IncompleteReadError:
        return None
    except asyncio.LimitOverrunError:
        raise Broken("too-long") from None
    try:
        return line[:-1].decode()
    except UnicodeDecodeError:
        raise Broken("letters") from None


def read_name(hello: str) -> str:
    kind, _, rest = hello.partition(" ")
    version, _, name = rest.partition(" ")
    if kind != "HELLO":
        raise Broken("unknown")
    if version != VERSION:
        raise Broken("version")
    # An u with dots can be one character or two. After this, it is always one.
    name = unicodedata.normalize("NFC", name)
    if not NAME.fullmatch(name):
        raise Broken("name")
    return name


async def hang_up(writer: asyncio.StreamWriter) -> None:
    writer.close()  # Still sends what waits, but not forever.
    try:
        async with asyncio.timeout(GOODBYE_SECONDS):
            await writer.wait_closed()
    except OSError:  # Also the end of the time.
        pass
    finally:
        writer.transport.abort()  # Does nothing if it is closed.


async def run_server(port: int, ctrl_c: CtrlC) -> None:
    loop, task = asyncio.get_running_loop(), asyncio.current_task()
    ctrl_c.action = lambda: loop.call_soon_threadsafe(task.cancel)
    if ctrl_c.pressed:  # Before there was an action.
        ctrl_c.action()
    try:
        await listen(port)
    finally:
        ctrl_c.action = None  # It would fail after the end of the loop.


async def listen(port: int) -> None:
    server = Server()
    try:
        port = server.open(port)
    except OSError as problem:
        raise Refused(
            f"can't listen on port {port}: {problem.strerror}."
            " Choose another one with --port"
        ) from None
    try:
        print(f"Listening on {HOST}, port {port}. End it with Ctrl+C.", flush=True)
        # Ctrl+C normally wakes the loop immediately. Bound the idle selector
        # wait too, so a missed wakeup cannot strand a queued cancellation.
        # wait leaves accept alive for close() to wake and drain safely.
        while not server.accepting.done():
            await asyncio.wait([server.accepting], timeout=1)
        server.accepting.result()  # Propagate an unexpected accept failure.
    finally:
        await server.close()


def serve(port: int) -> None:
    # A program that a script starts in the background can inherit "ignore Ctrl+C".
    with CtrlC(even_if_ignored=True) as ctrl_c:
        try:
            asyncio.run(run_server(port, ctrl_c))
        except asyncio.CancelledError:
            print("The server has ended.")


# The client. The main thread waits for typed lines and is the only one that sends. A
# second thread is the only one that reads from the server. So they need no lock.


def shown(text: str) -> str:
    """Without the characters that could change the colours, clear the screen, ring, or
    turn the direction of the text."""
    return "".join(
        c if c.isprintable() else " " if c.isspace() else "\ufffd" for c in text
    )


def show(text: str) -> None:
    # Both threads print. In one piece with its end, no line gets into another.
    print(shown(text) + "\n", end="", flush=True)


def read_answer(lines) -> tuple[str, str] | None:
    line = lines.readline(LONGEST_ANSWER + 1)
    if not line.endswith(b"\n"):  # The end, or too long.
        return None
    kind, _, rest = line[:-1].decode(errors="replace").partition(" ")
    return kind, rest


def receive(lines, leaving: threading.Event) -> None:
    try:
        while answer := read_answer(lines):
            kind, rest = answer
            if kind == "MSG":
                name, _, text = rest.partition(" ")
                show(f"{name}: {text}")
            elif kind == "JOIN":
                show(f"* {rest} is here")
            elif kind == "LEFT":
                show(f"* {rest} has left")
            elif kind == "ERROR":
                show(f"* Error: {ERRORS.get(rest, rest)}.")
    except OSError:
        pass
    if leaving.is_set():
        return
    try:
        show("* The server has ended the conversation.")
    finally:
        # The main thread waits in input(), and nothing else ends that on every system.
        os._exit(1)


def connect(name: str, port: int):
    """The connection and its lines, after the server has said WELCOME."""
    if not NAME.fullmatch(unicodedata.normalize("NFC", name)):
        raise Refused(ERRORS["name"])
    try:
        connection = socket.create_connection((HOST, port), timeout=5)
    except OSError:
        raise Refused(
            f"nobody listens on port {port}. Start the server first:"
            " python examples/chat/chat.py server"
        ) from None
    try:
        connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        lines = connection.makefile("rb")
        connection.sendall(f"HELLO {VERSION} {name}\n".encode())
        answer = read_answer(lines)
    except OSError:
        answer = None
    if answer != ("WELCOME", VERSION):
        connection.close()
        kind, reason = answer or ("", "")
        if kind == "ERROR":
            raise Refused(shown(ERRORS.get(reason, reason)))
        raise Refused(f"the program on port {port} doesn't answer like this chat")
    connection.settimeout(None)
    return connection, lines


def send_typed_lines(connection: socket.socket) -> None:
    while True:
        text = input()
        if not text:
            continue
        try:
            line = f"SAY {text}".encode()
        except UnicodeEncodeError:
            show("* Not sent: it has broken letters.")
            continue
        if len(line) > LONGEST:
            show(f"* Not sent: it is too long. {LONGEST - 4} bytes are the most.")
            continue
        connection.sendall(line + b"\n")


def interrupt() -> None:
    raise KeyboardInterrupt


def start(thread: threading.Thread) -> None:
    """Ctrl+C waits until the thread runs, and never goes to the thread itself."""
    if not CAN_BLOCK:
        thread.start()
        return
    before = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
    try:
        thread.start()  # It inherits the block.
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, before)


def join(name: str, port: int) -> None:
    connection, lines = connect(name, port)
    sys.stdout.reconfigure(errors="replace")  # For a terminal that lacks a letter.
    # Broken bytes come through here, and send_typed_lines refuses them.
    sys.stdin.reconfigure(errors="surrogateescape")
    leaving = threading.Event()
    thread = threading.Thread(target=receive, args=(lines, leaving), daemon=True)
    try:
        show(f"* You are in, {name}. Write a line and press Enter. Ctrl+C ends it.")
        start(thread)
        send_typed_lines(connection)
    except (EOFError, KeyboardInterrupt):
        leaving.set()
        try:
            connection.shutdown(socket.SHUT_WR)  # The server still reads all lines.
        except OSError:
            pass
    except OSError:
        if thread.ident is None:
            raise  # Nobody can read the greeting.
        # Else the connection broke. The thread says so and ends the program.
    if thread.ident is None:  # Ctrl+C came before its start.
        return
    thread.join(2)
    if thread.is_alive():  # Such as a paused terminal, which would block a normal end.
        os._exit(0 if leaving.is_set() else 1)


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="A tiny chat on one computer.")
    commands = parser.add_subparsers(dest="command", required=True)
    server = commands.add_parser("server", help="start the server")
    client = commands.add_parser("join", help="take part")
    client.add_argument("name", help="1 to 20 letters, digits, _ or -")
    for command in (server, client):
        command.add_argument(
            "--port", type=int, default=PORT, help=f"{PORT} if you leave it out"
        )
    return parser


def main(arguments: list[str] | None = None) -> None:
    options = make_parser().parse_args(arguments)
    try:
        if not 0 <= options.port <= 65535:
            raise Refused(f"--port needs 0 to 65535, not {options.port}")
        if options.command == "server":
            serve(options.port)
        else:
            with CtrlC(interrupt):
                join(options.name, options.port)
    except Refused as problem:
        sys.exit(f"Stopped: {problem}")
    except KeyboardInterrupt:
        pass  # Ctrl+C while joining or leaving.


if __name__ == "__main__":
    main()
