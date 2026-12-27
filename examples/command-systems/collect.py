"""Collects one sentence about each terminal command from the tldr pages.

It downloads one fixed release once, checks it, and writes `commands.csv`. It needs only
Python itself. The large file stays in `data/`, which isn't part of the repo.
"""

import argparse
import csv
import hashlib
import http.client
import io
import json
import random
import re
import sys
import time
import urllib.error
import urllib.request
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).parent
SAVED = HERE / "data" / "tldr.zip"
TABLE = HERE / "commands.csv"

RELEASE = "v2.2"
ADDRESS = f"https://github.com/tldr-pages/tldr/releases/download/{RELEASE}/tldr.zip"
SHA256 = "c37c9baa9618c69e9ddfba2f497e3501530c5666be9faa1dbb8eebb5b29d347f"
SIZE = 12_558_519

SILENCE = 60  # Seconds without any data before it gives up.
LONGEST = 600  # Seconds for the whole download.

LICENSE_NAME = "Creative Commons Attribution 4.0 International License"
LICENSE_LINK = "creativecommons.org/licenses/by/4.0/"

GROUPS = ("common", "linux", "osx", "windows")
DRAWN = "common"  # The only group that is too large to keep every row.
LIMIT = 4000
SEED = "commands"

PAGE = re.compile(rf"pages\.en/({'|'.join(GROUPS)})/[^/]+\.md")
# Such a page only names another command. "may be" stands on two pages for Windows.
ALIAS = re.compile(r"\bthis command (is|may be) an alias of\b", re.IGNORECASE)
# The end of a sentence: a sign, maybe a closing one, and then a new beginning.
END = re.compile(r"[.!?][\"`)*]*(?=\s+[A-Z`(*])")
SHORT = re.compile(r"\b(e\.g|i\.e|etc|vs)\.[\"`)*]*$", re.IGNORECASE)

Row = tuple[str, str, str]  # Command, sentence, group.


class CannotCollect(Exception):
    """The file didn't arrive, or it isn't what this program was made for."""


def checksum(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def replace(path: Path, data: bytes) -> None:
    """All or nothing: half a file never replaces a good one."""
    unfinished = path.with_name(path.name + ".new")
    unfinished.write_bytes(data)
    unfinished.replace(path)


def receive() -> bytes:
    """One request. It never takes more than the known size, or longer than LONGEST."""
    request = urllib.request.Request(ADDRESS, headers={"User-Agent": "small-example/1"})
    until = time.monotonic() + LONGEST
    data = bytearray()
    try:
        with urllib.request.urlopen(request, timeout=SILENCE) as answer:
            while part := answer.read(1 << 16):
                data += part
                if len(data) > SIZE:
                    raise CannotCollect(f"more than the expected {SIZE:,} bytes came")
                if time.monotonic() > until:
                    raise CannotCollect(f"it took longer than {LONGEST} seconds")
    except urllib.error.HTTPError as problem:
        wait = problem.headers.get("Retry-After")
        later = f". Try again after: {wait}" if wait else ""
        raise CannotCollect(f"the answer was {problem.code}{later}") from problem
    except (OSError, http.client.HTTPException) as problem:
        raise CannotCollect(f"the download failed: {problem}") from problem
    return bytes(data)


def check(data: bytes) -> None:
    if len(data) != SIZE:
        raise CannotCollect(f"{len(data):,} bytes came instead of {SIZE:,}")
    if checksum(data) != SHA256:
        raise CannotCollect("the file has another checksum, so it was changed")


def download() -> bytes:
    """The release file. It is only fetched if the right one isn't there yet."""
    if SAVED.exists():
        data = SAVED.read_bytes()
        if checksum(data) == SHA256:
            print(f"{SAVED.name} is already there, so nothing is downloaded")
            return data
    data = receive()
    check(data)
    note = {
        "address": ADDRESS,
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "sha256": SHA256,
    }
    SAVED.parent.mkdir(exist_ok=True)
    replace(SAVED, data)
    text = json.dumps(note, indent=1) + "\n"
    replace(SAVED.with_name("source.json"), text.encode())
    print(f"Downloaded {len(data):,} bytes from {ADDRESS}")
    return data


def check_license(pages: zipfile.ZipFile) -> None:
    try:
        text = " ".join(pages.read("LICENSE.md").decode().split())
    except KeyError:
        raise CannotCollect("the file has no LICENSE.md") from None
    if LICENSE_NAME not in text or LICENSE_LINK not in text:
        raise CannotCollect(f"LICENSE.md doesn't name the {LICENSE_NAME}")


def first_sentence(text: str) -> str:
    for end in END.finditer(text):
        if not SHORT.search(text[: end.end()]):
            return text[: end.end()]
    return text


def read_page(text: str) -> tuple[str, str]:
    """The command and the first line of its description."""
    lines = text.splitlines()
    title = next((line[2:].strip() for line in lines if line.startswith("# ")), "")
    about = next((line[2:].strip() for line in lines if line.startswith("> ")), "")
    if not title or not about:
        raise CannotCollect(f"a page has no title or no description: {text[:60]!r}")
    return title, about


def read_rows(pages: zipfile.ZipFile) -> tuple[list[Row], list[Row]]:
    """The rows of all pages in the four groups, and those that are only an alias."""
    rows, aliases = [], []
    for name in sorted(pages.namelist()):
        if found := PAGE.fullmatch(name):
            command, about = read_page(pages.read(name).decode())
            kind = aliases if ALIAS.search(about) else rows
            kind.append((command, first_sentence(about), found[1]))
    return rows, aliases


def unique(rows: list[Row]) -> list[Row]:
    """Each row once, sorted by group and command."""
    return sorted(set(rows), key=lambda row: (GROUPS.index(row[2]), row))


def choose(rows: list[Row]) -> list[Row]:
    """Every row of the smaller groups, filled up with `common` ones at random."""
    kept = [row for row in rows if row[2] != DRAWN]
    many = [row for row in rows if row[2] == DRAWN]
    room = max(LIMIT - len(kept), 0)
    drawn = random.Random(SEED).sample(many, min(room, len(many)))
    return sorted(drawn) + kept


def as_csv(rows: list[Row]) -> bytes:
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(("command", "sentence", "group"))
    writer.writerows(rows)
    return text.getvalue().encode()


def count(what: str, rows: list[Row]) -> str:
    groups = Counter(group for *_, group in rows)
    each = ", ".join(f"{groups[group]:,} {group}" for group in GROUPS)
    return f"{what:22} {len(rows):5,}: {each}"


def collect() -> None:
    with zipfile.ZipFile(io.BytesIO(download())) as pages:
        check_license(pages)
        rows, aliases = read_rows(pages)
    different = unique(rows)
    chosen = choose(different)
    print(count("English pages", rows + aliases))
    print(count("Only an alias", aliases))
    print(count("With a description", rows))
    print(count("Without exact copies", different))
    print(count("Chosen for the table", chosen))
    replace(TABLE, as_csv(chosen))


def make_parser() -> argparse.ArgumentParser:
    return argparse.ArgumentParser(
        description=f"Download the tldr pages {RELEASE} once and write {TABLE.name}."
    )


def main(arguments: list[str] | None = None) -> None:
    make_parser().parse_args(arguments)
    try:
        collect()
    except CannotCollect as problem:
        sys.exit(f"Stopped: {problem}")


if __name__ == "__main__":
    main()
