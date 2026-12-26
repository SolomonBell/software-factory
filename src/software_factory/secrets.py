"""Finds passwords and keys in commits that have not been pushed to main yet.

It reads every commit and its message, not just the final files, because a key that was
added and then deleted is still visible in the history of a public repo.
"""

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from software_factory import git

# Most repeats have a limit, or one long line of a file could take hours.
PATTERNS = {
    "private key": r"-----BEGIN (?:[A-Z]{1,20} ){0,5}PRIVATE KEY",
    "Anthropic key": r"\bsk-ant-[\w-]{20,}",
    "OpenAI key": r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_\w{40,})",
    "AWS key": r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "Google key": r"\bAIza[\w-]{35}",
    "Slack token": r"\bxox[abeoprs]-[\w-]{10,}",
    "Stripe key": r"\b[rs]k_live_[A-Za-z0-9]{16,}",
    "password in a URL": r"\b[a-z][a-z0-9+.-]{0,30}://[^\s:/@]{1,200}:[^\s/@{}$<>]{6,200}@",
    # A quoted value of 12 or more characters with a letter and a digit.
    "password or key": (
        # A file in JSON, such as a notebook, has a backslash before each quote.
        r"(?i)(?:password|passwd|secret|token|api_?-?key)[\w-]{0,80}\\*[\"']?\s*[:=]\s*"
        # These don't count as a part of the value, so it is as long as in plain text.
        r"\\*[\"'](?=[^\"']*\d)(?=[^\"']*[a-z])(?:\\*[^\"'\s${}<>\\]){12,}\\*[\"']"
    ),
}
COMPILED = {kind: re.compile(pattern) for kind, pattern in PATTERNS.items()}
MESSAGE = "the commit message"
SAFE_ENV_FILES = {".env.example", ".env.sample", ".env.template"}


@dataclass(frozen=True)
class Finding:
    """Where a secret is. Never holds the secret, so it is safe to print."""

    kind: str
    path: str
    line: int
    commit: str


def scan(root: Path, base: str) -> list[Finding]:
    """Check every commit that is on HEAD but not on base."""
    # Git reads an empty base as HEAD, and then there would be nothing to check.
    wanted = ("--verify", "--end-of-options", f"{base}^{{commit}}")
    base = git.run(root, "rev-parse", *wanted).strip()
    log = git.run(
        root,
        *("-c", "core.quotePath=false", "log", "--patch", "--unified=0"),
        *("--inter-hunk-context=0", "--no-show-signature"),
        *("--text", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames"),
        *("--diff-merges=first-parent", "--src-prefix=a/", "--dst-prefix=b/"),
        *("--format=commit %H", "--end-of-options", f"{base}..HEAD", "--"),
    )
    return scan_log(log) + _scan_messages(root, base)


def _scan_messages(root: Path, base: str) -> list[Finding]:
    """A message goes to GitHub too, and stays in the history."""
    form = ("-z", "--no-show-signature", "--format=%H%n%B")
    log = git.run(root, "log", *form, "--end-of-options", f"{base}..HEAD", "--")
    findings = []
    for entry in log.split("\0"):
        commit, *lines = entry.split("\n")
        for number, text in enumerate(lines, start=1):
            if kind := in_text(text):
                findings.append(Finding(kind, MESSAGE, number, commit[:10]))
    return findings


def scan_log(log: str) -> list[Finding]:
    findings = []
    commit = path = ""
    line = 0
    in_hunk = False
    for text in log.split("\n"):
        if text.startswith("@@ "):
            line = int(re.search(r"\+(\d+)", text)[1])
            in_hunk = True
        elif in_hunk and text.startswith("+"):
            kind = in_text(text[1:])
            if kind:
                findings.append(Finding(kind, path, line, commit))
            line += 1
        elif in_hunk and text.startswith(("-", "\\")):
            continue
        else:
            in_hunk = False
            if text.startswith("commit "):
                commit = text.removeprefix("commit ")[:10]
            elif text.startswith("+++ b/"):
                path = text.removeprefix("+++ b/").rstrip("\t")
                if _is_env_file(path):
                    findings.append(Finding("environment file", path, 1, commit))
    return findings


def in_text(text: str) -> str | None:
    """The kind of secret in one line, if there is one."""
    return next((k for k, pattern in COMPILED.items() if pattern.search(text)), None)


def _is_env_file(path: str) -> bool:
    name = PurePosixPath(path).name
    is_env = name == ".env" or name.startswith(".env.")
    return is_env and name not in SAFE_ENV_FILES
