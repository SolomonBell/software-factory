"""Finds passwords and keys in commits that have not been pushed to main yet.

It reads every commit, not just the final files, because a key that was added
and then deleted is still visible in the history of a public repo.
"""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

PATTERNS = {
    "private key": r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY",
    "Anthropic key": r"\bsk-ant-[\w-]{20,}",
    "OpenAI key": r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_\w{40,})",
    "AWS key": r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "Google key": r"\bAIza[\w-]{35}",
    "Slack token": r"\bxox[abeoprs]-[\w-]{10,}",
    "Stripe key": r"\b[rs]k_live_[A-Za-z0-9]{16,}",
    "password in a URL": r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:[^\s/@{}$<>]{6,}@",
    # A quoted value of 12 or more characters with a letter and a digit.
    "password or key": (
        r"(?i)(?:password|passwd|secret|token|api_?-?key)[\w-]*[\"']?\s*[:=]\s*"
        r"[\"'](?=[^\"']*\d)(?=[^\"']*[a-z])[^\"'\s${}<>]{12,}[\"']"
    ),
}
COMPILED = {kind: re.compile(pattern) for kind, pattern in PATTERNS.items()}
SAFE_ENV_FILES = {".env.example", ".env.sample", ".env.template"}


class GitError(Exception):
    """Git could not list the commits, so nothing was checked."""


@dataclass(frozen=True)
class Finding:
    """Where a secret is. Never holds the secret, so it is safe to print."""

    kind: str
    path: str
    line: int
    commit: str


def scan(root: Path, base: str) -> list[Finding]:
    """Check every commit that is on HEAD but not on base."""
    command = [
        *("git", "-c", "core.quotePath=false", "log", "--patch", "--unified=0"),
        *("--text", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames"),
        *("--diff-merges=first-parent", "--src-prefix=a/", "--dst-prefix=b/"),
        *("--format=commit %H", "--end-of-options", f"{base}..HEAD", "--"),
    ]
    result = subprocess.run(command, cwd=root, capture_output=True)
    if result.returncode:
        raise GitError(result.stderr.decode(errors="replace").strip())
    return scan_log(result.stdout.decode(errors="replace"))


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
            kind = _secret_in(text[1:])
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


def _secret_in(text: str) -> str | None:
    return next((k for k, pattern in COMPILED.items() if pattern.search(text)), None)


def _is_env_file(path: str) -> bool:
    name = PurePosixPath(path).name
    is_env = name == ".env" or name.startswith(".env.")
    return is_env and name not in SAFE_ENV_FILES
