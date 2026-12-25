"""Finds links and factory commands in a project's Markdown that do not exist."""

import functools
import html
import os
import re
import unicodedata
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

from software_factory import git

SUFFIXES = (".md", ".markdown")
SHELLS = {"", "sh", "bash", "zsh", "shell", "console", "shell-session", "shellsession"}

# How a line can start, after its indent.
_QUOTE = re.compile(r"(?:\s*> ?)+")
_ITEM = re.compile(r"(?:[-*+]|\d{1,9}[.)])(?:\s+|$)")
_RULE = re.compile(r"([-*_])(?:\s*\1){2,}\s*$")
_UNDERLINE = re.compile(r"(?:=+|-+)$")
_HEADING = re.compile(r"#{1,6}(?:\s+(.*?))??(?:\s+#+)?$")
_FENCE = re.compile(r"(`{3,}(?=[^`]*$)|~{3,})\s*([^\s{,]*)")
_STARTS = (_ITEM, _RULE, _HEADING, _FENCE, re.compile("<!--"))

# A code span, or what only looks like the start of one.
_SPAN = re.compile(r"\\.|(?P<ticks>`++)(?P<code>.+?)(?<!`)(?P=ticks)(?!`)|`+", re.S)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_TAG = re.compile(
    r"""(?<!\\)</?[a-z][\w-]*(?:\s(?:"[^"]*"|'[^']*'|[^<>"'])*)?/?>""", re.I
)
_ATTRIBUTE = re.compile(
    r"""\s(?P<name>[\w:-]+)\s*=\s*(?P<value>"[^"]*"|'[^']*'|[^\s"'>]+)"""
)
_HTML_HEADING = re.compile(r"<h([1-6])(?:\s[^>]*)?>(.*?)</h\1>", re.I | re.S)

_TARGET = r"<(?P<angle>[^<>\n]*)>"
_TITLE = r"""(?:\s+(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^()\\])*\)))?"""
_PLAIN = r"(?:\\.|[^\s()\\])"
_LINK = re.compile(
    rf"\\.|\[|\](?P<link>\(\s*(?:{_TARGET}|(?P<plain>(?:{_PLAIN}|\({_PLAIN}*\))*))"
    rf"{_TITLE}\s*\))?",
    re.S,
)
_DEFINITION = re.compile(
    rf"\s*\[(?!\^)[^\[\]]+\]:\s*(?:{_TARGET}|(?P<plain>[^\s<]\S*)){_TITLE}[^\S\n]*(?:\n|$)",
    re.S,
)
_LINK_TEXT = re.compile(r"\[([^\[\]]*)\](?:\((?:[^()]|\([^()]*\))*\)|\[[^\[\]]*\])")
_ELSEWHERE = re.compile(r"[a-z][a-z0-9+.-]*:|//", re.I)

# What can stand before a command: a prompt, a keyword or a variable setting.
_SETTING = (
    r"""\w+=(?:"[^"\n]*"|'[^'\n]*'|\$\([^()\n]*\)|\$\{[^{}\n]*\}|[^\s"'|&;(){}])*"""
)
_BEFORE = rf"(?:\$|!|sudo|if|then|elif|else|while|until|do|{_SETTING})[^\S\n]+"
# Looks ahead, so that a command inside a variable setting is found as well.
_COMMAND = re.compile(
    rf"(?:^|[|&;({{])(?=[^\S\n]*(?:{_BEFORE})*(?P<start>factory)"
    r"[^\S\n]+(?P<name>[a-z][\w-]*)(?:[^\S\n]+(?P<part>[a-z][\w-]*))?)",
    re.M,
)


@dataclass
class Block:
    """A paragraph, heading or piece of code, and the line it starts on."""

    line: int
    kind: str  # text, heading, html, shell or code
    text: str


def problems(root: Path, commands: set[str]) -> list[str]:
    """List the broken links and unknown commands in the Markdown git tracks.

    Commands holds each command's name, and "name part" if it has parts.
    """
    root = root.resolve()
    top = Path(git.run(root, "rev-parse", "--show-toplevel").removesuffix("\n"))
    patterns = [f":(icase)*{suffix}" for suffix in SUFFIXES]
    names = git.run(root, "ls-files", "-z", "--", *patterns).split("\0")
    anchors = functools.cache(_anchors)
    found = []
    for name in sorted({name for name in names if (root / name).is_file()}):
        problems = []
        for block in _blocks(_read(root / name)):
            for line, target in _links(block):
                problem = _link_problem(root, top, name, target, anchors)
                problems.append((line, problem))
            for line, command in _commands(block):
                if problem := _command_problem(command, commands):
                    problems.append((line, problem))
        problems.sort(key=lambda each: each[0])
        found += [f"{name}:{line}: {text}" for line, text in problems if text]
    return found


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def _link_problem(root: Path, top: Path, name: str, target: str, anchors) -> str | None:
    if _ELSEWHERE.match(target):
        return None
    rest, _, heading = target.partition("#")
    link, _, query = rest.partition("?")
    link, heading = unquote(link), unquote(heading)
    if link.startswith("/"):
        path = Path(os.path.normpath(top / link.lstrip("/")))
    elif link:
        path = Path(os.path.normpath((root / name).parent / link))
    else:
        path = root / name
    if not path.is_relative_to(top):
        return None
    shown = Path(os.path.relpath(path, root)).as_posix()
    if not os.path.exists(path):
        return f"no file {shown}"
    # With a query such as ?plain=1, GitHub shows the source, without headings.
    if not heading or query or not path.is_file():
        return None
    if path.suffix.lower() not in SUFFIXES:
        return None
    # Browsers go to the start of any page for #top.
    if heading.lower() == "top" or heading in anchors(path):
        return None
    return f"no heading #{heading} in {shown}"


def _command_problem(command: tuple[str, str | None], known: set[str]) -> str | None:
    name, part = command
    if name not in known:
        return f"no command factory {name}"
    has_parts = any(each.startswith(f"{name} ") for each in known)
    if part and has_parts and f"{name} {part}" not in known:
        return f"no command factory {name} {part}"
    return None


def _links(block: Block) -> Iterator[tuple[int, str]]:
    """Give the line and target of each link and image in a block."""
    if block.kind not in ("text", "heading", "html"):
        return
    text = _without_code(block.text)
    for position, target in _attributes(text, {"href", "src"}):
        yield _line(block, position), target
    if block.kind == "html":
        return
    matches = []
    end = 0
    while definition := _DEFINITION.match(text, end):
        matches.append(definition)
        end = definition.end()
    depth = 0
    for match in _LINK.finditer(text, end):
        if match[0] == "[":
            depth += 1
        elif match[0].startswith("]"):
            if match["link"] and depth:
                matches.append(match)
            depth = max(0, depth - 1)
    for match in matches:
        target = match["plain"] if match["angle"] is None else match["angle"]
        yield _line(block, match.start()), html.unescape(_unescape(target))


def _attributes(text: str, names: set[str]) -> Iterator[tuple[int, str]]:
    """Give the position and value of each HTML attribute with one of the names."""
    for tag in _TAG.finditer(text):
        for match in _ATTRIBUTE.finditer(tag[0]):
            if match["name"].lower() in names:
                value = html.unescape(match["value"].strip("\"'")).strip()
                yield tag.start() + match.start("name"), value


def _commands(block: Block) -> Iterator[tuple[int, tuple[str, str | None]]]:
    """Give the line, name and next word of each factory command in a block."""
    if block.kind == "shell":
        pieces = [(0, block.text)]
    elif block.kind in ("code", "html"):
        pieces = []
    else:
        spans = [span for span in _SPAN.finditer(block.text) if span["code"]]
        pieces = [(s.start("code"), s["code"].replace("\n", " ")) for s in spans]
    for start, code in pieces:
        for match in _COMMAND.finditer(code):
            line = _line(block, start + match.start("start"))
            yield line, (match["name"], match["part"])


def _line(block: Block, position: int) -> int:
    return block.line + block.text.count("\n", 0, position)


def _without_code(text: str) -> str:
    """Blank out code spans and comments, keeping every position the same."""

    def blank(match: re.Match) -> str:
        return re.sub(r"[^\n]", " ", match[0])

    text = _SPAN.sub(lambda m: blank(m) if m["code"] else m[0], text)
    return _COMMENT.sub(blank, text)


def _unescape(text: str) -> str:
    return re.sub(r"\\([!-/:-@\[-`{-~])", r"\1", text)


def _anchors(path: Path) -> set[str]:
    """Every #part that a link to this file can use, by GitHub's rules."""
    anchors = set()
    seen = Counter()
    for block in _blocks(_read(path)):
        if block.kind not in ("text", "heading", "html"):
            continue
        text = _without_code(block.text)
        anchors.update(value for _, value in _attributes(text, {"id", "name"}))
        headings = [block.text]
        if block.kind != "heading":
            text = _COMMENT.sub("", block.text)
            headings = [match[2] for match in _HTML_HEADING.finditer(text)]
        for heading in headings:
            slug = _slug(heading)
            anchors.add(f"{slug}-{seen[slug]}" if seen[slug] else slug)
            seen[slug] += 1
    return anchors


def _slug(heading: str) -> str:
    text = _visible(heading).lower()
    kept = (c for c in text if c in " -" or _is_word(c))
    return "".join(kept).replace(" ", "-")


def _is_word(character: str) -> bool:
    category = unicodedata.category(character)
    return category[0] in "LM" or category in ("Nd", "Pc")


def _visible(text: str) -> str:
    """The text a reader sees, without the marks for links, code and so on."""
    codes = []

    def hide(match: re.Match) -> str:
        if not match["code"]:
            return match[0]
        codes.append(match["code"].strip())
        return f"\ue000{len(codes) - 1}\ue001"

    text = _SPAN.sub(hide, text.replace("\n", " "))
    text = _TAG.sub("", _COMMENT.sub("", text))
    text = re.sub(r"!\[[^\[\]]*\]\([^()]*\)", "", text)
    text = _LINK_TEXT.sub(r"\1", text)
    text = re.sub(r"(?<![\w\\])(_+)(?=\S)(.+?)(?<=[^\s\\])\1(?!\w)", r"\2", text)
    text = html.unescape(_unescape(text))
    return re.sub("\ue000(\\d+)\ue001", lambda match: codes[int(match[1])], text)


def _blocks(text: str) -> list[Block]:
    reader = _Reader()
    for number, line in enumerate(text.split("\n"), 1):
        reader.read(number, line.expandtabs(4))
    return reader.blocks


@dataclass
class _Fence:
    """Code between two marks. It also ends where the list or quote around it does."""

    end: re.Pattern
    indent: int
    quoted: bool


class _Reader:
    """Splits Markdown into blocks, line by line."""

    def __init__(self):
        self.blocks: list[Block] = []
        self.fence: _Fence | None = None
        self.in_text = False  # the next line can continue a paragraph
        self.quoted = False
        # How far the text of each open list item is indented, outside and in quotes.
        self.items: dict[bool, list[int]] = {False: [], True: []}

    def read(self, number: int, line: str) -> None:
        if self.fence and self._continue_fence(line):
            return
        if not line.strip():
            self.in_text = False
            return
        was_quoted = self.quoted
        quote = _QUOTE.match(line)
        self.quoted = bool(quote and (self.in_text or self._depth(line) < 4))
        if self.quoted:
            line = line[quote.end() :]
            if not was_quoted:
                self.in_text = False
                self.items[True].clear()
            if not line.strip():
                self.in_text = False
                return
        self._read_line(number, line, same_quote=self.quoted == was_quoted)

    def _continue_fence(self, line: str) -> bool:
        if self.fence.quoted:
            quote = _QUOTE.match(line)
            line = line[quote.end() :] if quote else ""
            if not quote:
                self.fence = None
                return False
        if line.strip() and _indent(line) < self.fence.indent:
            self.fence = None
            return False
        ended = self.fence.end.match(line)
        # Tags can follow the end of a comment on its last line.
        if not ended or self.blocks[-1].kind == "html":
            self.blocks[-1].text += f"\n{line}"
        if ended:
            self.fence = None
        return True

    def _container(self) -> int:
        items = self.items[self.quoted]
        return items[-1] if items else 0

    def _depth(self, line: str) -> int:
        return _indent(line) - self._container()

    def _leave_items(self, line: str) -> None:
        while self._depth(line) < 0:
            self.items[self.quoted].pop()

    def _read_line(self, number: int, line: str, same_quote: bool = True) -> None:
        body = line.strip()
        item = _ITEM.match(body)
        depth = self._depth(line)
        # Text can continue a list item's paragraph without being indented.
        if not self.in_text or any(start.match(body) for start in _STARTS):
            self._leave_items(line)
        if self._depth(line) >= 4:
            if self.in_text:
                self._add_text(number, body)
            else:
                self.blocks.append(Block(number, "shell", body))
        elif self.in_text and same_quote and depth >= 0 and _UNDERLINE.match(body):
            self.blocks[-1].kind = "heading"
            self.in_text = False
        elif _RULE.match(body):
            self.in_text = False
        elif item:
            self._read_item(number, line, item)
        elif fence := _FENCE.match(body):
            mark = fence[1]
            end = rf" {{0,{self._container() + 3}}}{mark[0]}{{{len(mark)},}}\s*$"
            kind = "shell" if fence[2].lower() in SHELLS else "code"
            self._open_fence(Block(number, kind, ""), end)
        elif body.startswith("<!--"):
            self._open_fence(Block(number, "html", body), r".*-->")
            if "-->" in body:
                self.fence = None
        elif heading := _HEADING.match(body):
            self.blocks.append(Block(number, "heading", heading[1] or ""))
            self.in_text = False
        else:
            self._add_text(number, body)

    def _read_item(self, number: int, line: str, item: re.Match) -> None:
        self.in_text = False
        start = _indent(line)
        mark = len(item[0].rstrip())
        rest = line.strip()[item.end() :]
        spaces = item.end() - mark
        if not rest or spaces > 4:
            self.items[self.quoted].append(start + mark + 1)
        else:
            self.items[self.quoted].append(start + item.end())
        if rest:
            self._read_line(number, " " * (start + item.end()) + rest)

    def _open_fence(self, block: Block, end: str) -> None:
        self.blocks.append(block)
        self.fence = _Fence(re.compile(end), self._container(), self.quoted)
        self.in_text = False

    def _add_text(self, number: int, body: str) -> None:
        # Each row of a table stands alone.
        if self.in_text and not body.startswith("|"):
            self.blocks[-1].text += f"\n{body}"
        else:
            self.blocks.append(Block(number, "text", body))
        self.in_text = True


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())
