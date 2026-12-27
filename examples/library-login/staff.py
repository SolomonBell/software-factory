"""Keeps the accounts of the library's staff, and the key that protects them.

    python examples/library-login/staff.py key
    python examples/library-login/staff.py add NAME

Both write into data/, which Git ignores. The password is asked for and never shown.
"""

import argparse
import getpass
import hashlib
import hmac
import json
import os
import secrets
import sys
import tempfile
import unicodedata
import warnings
from pathlib import Path
from typing import NamedTuple

DATA = Path(__file__).resolve().parent / "data"
KEY_NAME = "LIBRARY_LOGIN_KEY"  # The variable. If it is set, data/key isn't read.
SHORTEST_KEY = 32  # Characters.
COMMAND = "python examples/library-login/staff.py"

LONGEST_NAME = 40
SHORTEST, LONGEST = 15, 128  # Characters of a password.
SALT_BYTES = 16
HASH_BYTES = 32
# The cost of one try: about 128 MB of memory and a good part of a second. With another
# cost, the saved hashes don't fit any more, and everybody has to be added again.
SCRYPT = {"n": 2**17, "r": 8, "p": 1, "maxmem": 256 * 1024 * 1024}

# Long ones that many people choose. Written small and without spaces.
COMMON = {
    "123456789012345",
    "1234567890123456",
    "12345678901234567890",
    "123123123123123",
    "123456123456123456",
    "abcdefghijklmno",
    "abcdefghijklmnop",
    "abcdefghijklmnopqrstuvwxyz",
    "administratoradministrator",
    "changemechangeme",
    "correcthorsebatterystaple",
    "iloveyouiloveyou",
    "letmeinletmeinletmein",
    "passwordpassword",
    "passwordpasswordpassword",
    "password12345678",
    "password123456789",
    "password1234567890",
    "qwertyqwertyqwerty",
    "qwertyuiopasdfgh",
    "qwertyuiopasdfghjkl",
    "qwertyuiopasdfghjklzxcvbnm",
    "thisismypassword",
}


class Refused(Exception):
    """The program can't do that, and has changed nothing."""


class Person(NamedTuple):
    name: str
    salt: bytes
    hash: bytes


# The key


def read_key() -> bytes:
    """From the environment, or else from the file. Nothing is built in."""
    key = os.environ.get(KEY_NAME)
    place = f"the variable {KEY_NAME}"
    if key is None:
        place = str(DATA / "key")
        try:
            key = (DATA / "key").read_text("utf-8", errors="surrogateescape")
        except FileNotFoundError:
            raise Refused(
                f"there is no key. Set the variable {KEY_NAME},"
                f" or make the file {place} with: {COMMAND} key"
            ) from None
    key = key.strip()
    if len(key) < SHORTEST_KEY:
        raise Refused(
            f"the key in {place} is too short."
            f" It needs at least {SHORTEST_KEY} characters"
        )
    return key.encode("utf-8", errors="surrogateescape")


def make_key() -> str:
    make_folder()
    path = DATA / "key"
    try:
        # Nobody else may read it, from its first moment on.
        file = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise Refused(f"{path} exists already, and it is never replaced") from None
    with open(file, "w", encoding="utf-8") as text:
        text.write(secrets.token_urlsafe(32) + "\n")
    return f"Made a new key in {path}. Never show it to anybody."


def make_folder() -> None:
    DATA.mkdir(mode=0o700, exist_ok=True)


# The passwords


def simple(text: str) -> str:
    """The same for all ways to write a name: ADA, ada, or with another kind of é."""
    return unicodedata.normalize("NFKC", text).casefold().strip()


def hashed(password: str, salt: bytes, key: bytes) -> bytes:
    text = unicodedata.normalize("NFKC", password).encode("utf-8", "surrogatepass")
    # Without the key, a stolen list of hashes isn't enough to try out passwords.
    return hashlib.scrypt(
        hmac.digest(key, text, "sha256"), salt=salt, dklen=HASH_BYTES, **SCRYPT
    )


def is_right(password: str, person: Person, key: bytes) -> bool:
    return hmac.compare_digest(hashed(password, person.salt, key), person.hash)


def make_nobody() -> Person:
    """Stands in for an unknown name, so that a try takes as long as with a real one."""
    return Person("", secrets.token_bytes(SALT_BYTES), secrets.token_bytes(HASH_BYTES))


def check_new_password(password: str, name: str) -> None:
    password = unicodedata.normalize("NFKC", password)
    try:
        password.encode()
    except UnicodeEncodeError:
        raise Refused("the password has letters that can't be read") from None
    if not SHORTEST <= len(password) <= LONGEST:
        raise Refused(f"the password needs {SHORTEST} to {LONGEST} characters")
    plain = "".join(password.casefold().split())
    if len(set(plain.replace("".join(simple(name).split()), ""))) < 2:
        raise Refused("the password can't be just the name or one repeated character")
    if plain in COMMON:
        raise Refused("too many people use this password. Choose another one")


# The accounts


def read_people() -> dict[str, Person]:
    """Everybody by simple name. Empty if nobody was added yet."""
    path = DATA / "staff.json"
    try:
        rows = json.loads(path.read_bytes().decode("utf-8"))
        people = [
            Person(row["name"], bytes.fromhex(row["salt"]), bytes.fromhex(row["hash"]))
            for row in rows
        ]
        found = {simple(person.name): person for person in people}
        sizes = {(len(person.salt), len(person.hash)) for person in people}
        if len(found) < len(people) or sizes - {(SALT_BYTES, HASH_BYTES)}:
            raise ValueError
    except FileNotFoundError:
        return {}
    except (ValueError, TypeError, KeyError, RecursionError):
        raise Refused(
            f"{path} is broken. Put back a copy, or delete it and add everybody"
            f" again with: {COMMAND} add NAME"
        ) from None
    return found


def read_staff() -> dict[str, Person]:
    """What the server needs: at least one person."""
    if people := read_people():
        return people
    raise Refused(
        f"nobody can sign in yet, because {DATA / 'staff.json'} has no staff."
        f" Add somebody with: {COMMAND} add NAME"
    )


def save(people: dict[str, Person]) -> None:
    rows = [
        {"name": name, "salt": salt.hex(), "hash": digest.hex()}
        for name, salt, digest in people.values()
    ]
    make_folder()
    # mkstemp lets nobody else read the file. It gets its real name when it is complete.
    file, new = tempfile.mkstemp(dir=DATA, prefix="staff-")
    try:
        with open(file, "w", encoding="utf-8") as text:
            json.dump(rows, text, ensure_ascii=False, indent=2)
            text.flush()
            os.fsync(file)
        os.replace(new, DATA / "staff.json")
    except BaseException:
        os.unlink(new)
        raise


def check_new_name(name: str) -> str:
    name = unicodedata.normalize("NFKC", name).strip()
    if not name.isprintable() or not 1 <= len(name) <= LONGEST_NAME:
        raise Refused(f"a name needs 1 to {LONGEST_NAME} characters that can be seen")
    if simple(name) in read_people():
        raise Refused(f"{name} exists already")
    return name


def ask(question: str) -> str:
    """Python would show the password if it can't hide it. Then this stops instead."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            return getpass.getpass(question)
    except getpass.GetPassWarning:
        raise Refused("this terminal can't hide the password") from None
    except EOFError:
        raise Refused("no password was typed") from None


def add(name: str) -> str:
    key = read_key()
    name = check_new_name(name)
    if not sys.stdin.isatty():
        raise Refused("the password has to be typed in a terminal")
    password = ask(f"Password for {name}, at least {SHORTEST} characters: ")
    check_new_password(password, name)
    if ask("The same again: ") != password:
        raise Refused("the two passwords weren't the same")
    salt = secrets.token_bytes(SALT_BYTES)
    person = Person(name, salt, hashed(password, salt, key))
    # Read again, because somebody else can have been added while this one was typing.
    check_new_name(name)
    save({**read_people(), simple(name): person})
    return f"Added {name}. If the server is running, start it again."


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="The staff of the made-up library.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("key", help="make the key that protects the passwords")
    adding = commands.add_parser("add", help="add a person, and ask for a password")
    adding.add_argument("name", metavar="NAME")
    return parser


def main(arguments: list[str] | None = None) -> None:
    options = make_parser().parse_args(arguments)
    try:
        print(make_key() if options.command == "key" else add(options.name))
    except (Refused, OSError) as problem:
        sys.exit(f"Stopped: {problem}")
    except KeyboardInterrupt:
        sys.exit("\nStopped: nothing was changed")


if __name__ == "__main__":
    main()
