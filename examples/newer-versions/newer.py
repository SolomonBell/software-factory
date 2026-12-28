"""Asks the public registry of npm which packages in a list have a newer version.

It needs only Python itself, no account and no key. It only reads. The README next to it
names the terms of the registry.
"""

import argparse
import http.client
import json
import math
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote

MOST_PACKAGES = 100

# Versions, by the rules on https://semver.org

NUMBER = r"(?:0|[1-9]\d*)"
WORD = r"(?:0|[1-9]\d*|\d*[a-z-][0-9a-z-]*)"
VERSION = re.compile(
    rf"({NUMBER})\.({NUMBER})\.({NUMBER})"
    rf"(?:-({WORD}(?:\.{WORD})*))?"
    r"(?:\+[0-9a-z-]+(?:\.[0-9a-z-]+)*)?",
    re.ASCII | re.IGNORECASE,
)
LONGEST_VERSION = 256

UP_TO_DATE = "up to date"
SMALL = "behind by a small step"
BIG = "behind by a big step"
AHEAD = "newer than the latest"
UNCLEAR = "unclear"
UNANSWERED = "without an answer"
KINDS = (BIG, SMALL, UP_TO_DATE, AHEAD, UNCLEAR, UNANSWERED)


def is_version(text: object) -> bool:
    if not isinstance(text, str) or len(text) > LONGEST_VERSION:
        return False
    return VERSION.fullmatch(text) is not None


def numbers(version: str) -> tuple[int, ...]:
    return tuple(int(number) for number in VERSION.fullmatch(version).groups()[:3])


def is_test(version: str) -> bool:
    return VERSION.fullmatch(version)[4] is not None


def order(version: str) -> tuple:
    """Newer versions have a larger one. The part after a + doesn't count."""
    words = (VERSION.fullmatch(version)[4] or "").split(".")
    marks = tuple((0, int(w), "") if w.isdigit() else (1, 0, w) for w in words)
    return numbers(version), not is_test(version), marks


def compare(mine: str, latest: str) -> str:
    """One of KINDS."""
    if is_test(latest):
        return UNCLEAR
    if order(mine) == order(latest):
        return UP_TO_DATE
    if order(mine) > order(latest):
        return AHEAD
    # Before 1.0.0, the second number says what the first one says later.
    leading = 2 if numbers(latest)[0] == 0 else 1
    return BIG if numbers(mine)[:leading] != numbers(latest)[:leading] else SMALL


# The registry. Only this part knows its address and the fields of its answers.

REGISTRY = "https://registry.npmjs.org"
HEADERS = {"Accept": "application/json", "User-Agent": "newer-versions-example/1"}
PAUSE = 1  # Seconds between two requests.
SILENCE = 10  # Seconds without any data before it gives up.
LONGEST = 20  # Seconds for the content of one answer.
LARGEST = 5_000_000  # Bytes of one answer.
TRY_LATER = (429, 500, 502, 503, 504)
SECOND_TRY = 2  # Seconds before it, if the registry names no time.
LONGEST_WAIT = 10  # If the registry wants more seconds, there is no second try.

PART = r"[a-z0-9][a-z0-9._~-]*"
NAME = re.compile(rf"(?:@{PART}/)?{PART}", re.ASCII | re.IGNORECASE)
LONGEST_NAME = 214


class NoAnswer(Exception):
    """One package can't be looked up. Says why, for a beginner."""


class TryLater(NoAnswer):
    """The registry may answer soon. `wait` is None if it didn't say when."""

    def __init__(self, reason: str, wait: float | None) -> None:
        when = "in a few minutes" if wait is None else f"in about {in_words(wait)}"
        super().__init__(f"{reason} Try again {when}.")
        self.wait = wait


class NoRedirects(urllib.request.HTTPRedirectHandler):
    """No answer can lead to another address. A redirect becomes an HTTPError."""

    def http_error_302(self, *_: object) -> None:
        return None

    http_error_301 = http_error_303 = http_error_302
    http_error_307 = http_error_308 = http_error_302


def is_name(text: str) -> bool:
    return len(text) <= LONGEST_NAME and NAME.fullmatch(text) is not None


def in_words(seconds: float) -> str:
    for size, word in ((3600, "hour"), (60, "minute"), (1, "second")):
        if seconds > size or size == 1:
            count = max(math.ceil(seconds / size), 1)
            return f"{count} {word}{'' if count == 1 else 's'}"


def seconds_until(text: str | None) -> float | None:
    """Reads Retry-After: a number of seconds or a date. None if it's neither."""
    text = (text or "").strip()
    if re.fullmatch(r"[0-9]{1,9}", text):
        return int(text)
    try:
        moment = parsedate_to_datetime(text)
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=UTC)
        return max((moment - datetime.now(UTC)).total_seconds(), 0)
    except (ValueError, TypeError, OverflowError):
        return None


def refusal(status: int, retry_after: str | None) -> NoAnswer:
    """The sentence for every status that isn't 200."""
    if status == 404:
        return NoAnswer("The registry doesn't know this package. Check the spelling.")
    if status == 429:
        reason = "The registry got too many requests from your internet connection."
        return TryLater(reason, seconds_until(retry_after))
    if status >= 500:
        reason = f"The registry has a problem of its own (error {status})."
        return TryLater(reason, seconds_until(retry_after))
    if 300 <= status < 400:
        return NoAnswer(
            "The answer pointed to another address, and this program doesn't go there. "
            "If your wifi has a sign-in page, sign in first."
        )
    return NoAnswer(
        f"The registry refused the request (status {status}). "
        "If this happens again, the program may need a change."
    )


def unreachable(reason: object) -> NoAnswer:
    if isinstance(reason, TimeoutError):
        return too_slow()
    if isinstance(reason, ssl.SSLCertVerificationError):
        return NoAnswer(
            "Python couldn't check that this is really the registry, so it stopped. "
            "Check the clock of your computer and the certificates of Python."
        )
    return NoAnswer(
        "The registry can't be reached. Check your internet connection and try again."
    )


def too_slow() -> NoAnswer:
    return NoAnswer("The answer took too long. Try again later.")


def cut_off() -> NoAnswer:
    return NoAnswer("The answer was cut off or damaged on the way. Try again.")


def read_all(answer: http.client.HTTPResponse) -> bytes:
    """The whole content, within the limits for its time and size."""
    until = time.monotonic() + LONGEST
    expected = answer.length  # From Content-Length. None if the answer has none.
    content = bytearray()
    # read() could wait much longer than LONGEST, because it wants all bytes at once.
    while part := answer.read1(1 << 16):
        content += part
        if len(content) > LARGEST:
            raise NoAnswer("The answer was far too large, so the program stopped it.")
        if time.monotonic() > until:
            raise too_slow()
    if expected is not None and len(content) != expected:
        raise cut_off()  # read1() doesn't report this.
    return bytes(content)


def read_version(content: bytes, name: str) -> str:
    try:
        found = json.loads(content.decode("utf-8"))
    except (ValueError, RecursionError):
        raise NoAnswer(
            "The answer wasn't in the format JSON, which the registry uses. "
            "Maybe something in between answered, such as the sign-in page of a wifi."
        ) from None
    if (
        not isinstance(found, dict)
        or found.get("name") != name
        or not is_version(found.get("version"))
    ):
        raise NoAnswer(
            "The answer didn't have the expected content. "
            "If this happens again, the program may need a change."
        )
    return found["version"]


class Registry:
    """Asks for one package at a time, with a pause in between."""

    def __init__(self) -> None:
        self.opener = urllib.request.build_opener(NoRedirects)
        self.pause = 0.0

    def latest(self, name: str) -> str:
        """The version that `npm install` would take, or NoAnswer."""
        try:
            return self._ask(name)
        except TryLater as problem:
            wait = SECOND_TRY if problem.wait is None else problem.wait
            if wait > LONGEST_WAIT:
                raise
            self.pause = max(wait, PAUSE)
        return self._ask(name)

    def _ask(self, name: str) -> str:
        if self.pause:
            time.sleep(self.pause)
        self.pause = PAUSE
        address = f"{REGISTRY}/{quote(name, safe='@')}/latest"
        request = urllib.request.Request(address, headers=HEADERS)
        try:
            with self.opener.open(request, timeout=SILENCE) as answer:
                if answer.status != 200:
                    raise refusal(answer.status, None)
                content = read_all(answer)
        except urllib.error.HTTPError as problem:
            with problem:
                raise refusal(
                    problem.code, problem.headers.get("Retry-After")
                ) from None
        except urllib.error.URLError as problem:
            raise unreachable(problem.reason) from None
        except TimeoutError:
            raise too_slow() from None
        except (OSError, http.client.HTTPException):
            raise cut_off() from None
        return read_version(content, name)


# The list, and what the person sees


class BadEntry(Exception):
    """One entry of the list can't be used. Says why."""


def shown(text: str) -> str:
    """Safe to print in every terminal, also if somebody typed something odd."""
    text = text if len(text) <= 80 else text[:80] + "..."
    return text if text.isascii() and text.isprintable() else ascii(text)


def split(entry: str) -> tuple[str, str]:
    """The name and the version of an entry such as @types/node@20.1.0."""
    name, _, version = entry.rpartition("@")
    if not name:
        raise BadEntry("The version is missing. Write it like lodash@4.17.20.")
    if not is_name(name):
        raise BadEntry("This isn't a package name that the program can ask for.")
    if not is_version(version):
        raise BadEntry("Write one exact version, such as 4.17.20, and not a range.")
    return name, version


def read_list(path: Path) -> list[str]:
    lines = [line.strip() for line in path.read_text("utf-8-sig").splitlines()]
    return [line for line in lines if line and not line.startswith("#")]


def different_names(entries: list[str]) -> set[str]:
    names = set()
    for entry in entries:
        try:
            names.add(split(entry)[0])
        except BadEntry:
            pass
    return names


def sentence(kind: str, latest: str) -> str:
    if kind in (BIG, SMALL):
        return f"{kind}. The latest version is {latest}."
    if kind == AHEAD:
        return f"{kind} version that npm names, {latest}."
    if kind == UNCLEAR:
        return (
            f"{kind}. The latest version that npm names is only a test version, "
            f"{latest}. The program can't tell if there is a newer finished one."
        )
    return f"{kind}."


def look_up(entries: list[str]) -> Counter:
    """Prints a line for each entry as soon as it is known, and counts the kinds."""
    registry = Registry()
    answers: dict[str, str | NoAnswer] = {}
    kinds = Counter()
    for entry in entries:
        try:
            name, version = split(entry)
            if name not in answers:
                try:
                    answers[name] = registry.latest(name)
                except NoAnswer as problem:
                    answers[name] = problem
            latest = answers[name]
            if isinstance(latest, NoAnswer):
                raise latest
            kind = compare(version, latest)
            line = f"{name} {version}: {sentence(kind, latest)}"
        except (BadEntry, NoAnswer) as problem:
            kind = UNANSWERED
            line = f"{shown(entry)}: no answer. {problem}"
        kinds[kind] += 1
        print(line, flush=True)
    return kinds


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ask the public registry of npm which packages have a newer "
        "version. It only reads and changes nothing.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "packages",
        nargs="*",
        metavar="name@version",
        help="a package and the exact version you have, such as lodash@4.17.20",
    )
    parser.add_argument(
        "--list",
        type=Path,
        metavar="FILE",
        help="a file with one name@version per line",
    )
    return parser


def read_entries(
    parser: argparse.ArgumentParser, arguments: list[str] | None
) -> list[str]:
    """All entries. A wrong call ends the program with code 2, before any request."""
    chosen = parser.parse_args(arguments)
    entries = list(chosen.packages)
    if chosen.list:
        try:
            entries += read_list(chosen.list)
        except OSError:
            parser.error(f"the file {shown(str(chosen.list))} can't be read")
        except UnicodeDecodeError:
            parser.error(f"save {shown(str(chosen.list))} as text in the format UTF-8")
    if not entries:
        parser.error(
            "there is no package to ask for. Name one, such as lodash@4.17.20, "
            "or give a file with --list"
        )
    if len(different_names(entries)) > MOST_PACKAGES:
        parser.error(f"at most {MOST_PACKAGES} different packages at once, please")
    return entries


def main(arguments: list[str] | None = None) -> int:
    entries = read_entries(make_parser(), arguments)
    try:
        kinds = look_up(entries)
    except KeyboardInterrupt:
        print("Stopped.")
        return 130
    parts = [f"{kinds[kind]} {kind}" for kind in KINDS if kinds[kind]]
    print(f"\nIn the list: {len(entries)}. {', '.join(parts)}.")
    return 1 if kinds[UNANSWERED] else 0


if __name__ == "__main__":
    sys.exit(main())
