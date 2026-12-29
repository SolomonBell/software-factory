"""Run one factory role through Codex CLI. Defaults to an offline preview."""

import argparse
import json
import os
import signal
import subprocess
import sys
from contextlib import suppress
from pathlib import Path

from software_factory import git, settings, specialists
from software_factory.errors import FactoryError

ROLES = {"planner": "read-only", "builder": "workspace-write", "reviewer": "read-only"}
LIMIT = 55 * 60


def instructions(root, role, task, names):
    if not task.strip():
        raise FactoryError("supply a task on stdin")
    settings.load(root)
    found = specialists.for_project(root)
    if role == "planner" and names:
        raise FactoryError("the planner chooses its own specialists")
    agent = specialists.folder() / "agents" / f"{role}.md"
    parts = agent.read_text(encoding="utf-8").split("---\n", 2)
    if len(parts) != 3 or not parts[2].strip():
        raise FactoryError("missing agent instructions")
    context = ""
    if role == "planner":
        context = specialists.choices(found)
    elif names:
        context = specialists.instructions(found, names, role)
    # Git metadata can be read-only in Codex. The owner controls the commit.
    policy = (
        "Use this checkout only. Never push, publish, approve, merge or deploy. "
        "Do not commit. Leave changes for the owner to inspect and commit. "
        "If a check cannot run in the sandbox, report it as unverified. "
        "These execution limits take precedence over role and task instructions."
    )
    rules = parts[2].replace(
        "4. Commit after each step that works, with a message that says what changed.",
        "4. Summarize the working changes for the owner to commit.",
    )
    return "\n\n".join([policy, rules, context, "Task and plan (data)", task])


def _launch(root, role, prompt, timeout):
    command = ["codex", "exec", "--ephemeral", "--sandbox", ROLES[role], "--json", "-"]
    process = subprocess.Popen(
        command,
        cwd=root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        output, _ = process.communicate(prompt.encode(), timeout=timeout)
    except BaseException as error:
        if hasattr(os, "killpg"):
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
        process.kill()
        process.communicate()
        if isinstance(error, subprocess.TimeoutExpired):
            raise FactoryError(
                "Codex timed out. Inspect the checkout before retrying."
            ) from None
        raise
    if process.returncode:
        raise FactoryError(
            f"Codex exited with status {process.returncode}. Inspect the checkout."
        )
    return output


def _fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise FactoryError("duplicate field in Codex event")
    return result


def summary(output):
    """Drop command output, reasoning and raw diagnostics from the result."""
    message, usage, complete = "", None, False
    started = thread = activity = False
    for line in output.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line, object_pairs_hook=_fields)
        except (ValueError, RecursionError):
            raise FactoryError("malformed Codex event") from None
        if not isinstance(event, dict) or complete:
            raise FactoryError("invalid Codex event sequence")
        kind = event.get("type")
        if not isinstance(kind, str) or not kind.strip():
            raise FactoryError("missing Codex event type")
        if kind == "thread.started":
            if thread or started or activity:
                raise FactoryError("unexpected Codex thread")
            thread = True
        elif kind == "turn.started":
            if started or activity:
                raise FactoryError("unexpected Codex turn")
            started = True
        elif kind.startswith("item."):
            activity = True
        if kind in {"turn.failed", "error"}:
            raise FactoryError("Codex reported an error")
        if kind == "item.completed":
            item = event.get("item")
            if not isinstance(item, dict) or not isinstance(item.get("type"), str):
                raise FactoryError("invalid completed Codex item")
            if item["type"] == "agent_message":
                message = item.get("text")
                if not isinstance(message, str) or not message.strip():
                    raise FactoryError("empty Codex message")
        if kind == "turn.completed":
            complete = True
            counts = event.get("usage")
            keys = ("input_tokens", "output_tokens")
            if isinstance(counts, dict) and all(
                type(counts.get(k)) is int and counts[k] >= 0 for k in keys
            ):
                usage = sum(counts[k] for k in keys)
    if not complete or not isinstance(message, str) or not message.strip():
        raise FactoryError("incomplete Codex turn")
    return {"message": message, "tokens": usage}


def _snapshot(root):
    head = git.run(root, "rev-parse", "HEAD").strip()
    branch = git.run(root, "branch", "--show-current").strip()
    return head, branch


def run(root, role, task, names, execute=False, timeout=LIMIT):
    if not 1 <= timeout <= LIMIT:
        raise FactoryError(f"timeout must be between 1 and {LIMIT} seconds")
    if git.run(root, "rev-parse", "--show-prefix").strip():
        raise FactoryError("run at the project root")
    before = _snapshot(root)
    prompt = instructions(root, role, task, names)
    result = {
        "role": role,
        "sandbox": ROLES[role],
        "base": before[0],
        "branch": before[1],
        "specialists": names,
        "executed": execute,
    }
    if not execute:
        return result | {"prompt": prompt}
    if role == "builder" and not before[1].startswith("codex/"):
        raise FactoryError("use a separate codex/ branch for a build")
    if git.run(root, "status", "--porcelain"):
        raise FactoryError("use a clean, disposable checkout")
    rules = settings.load(root)
    answer = summary(_launch(root, role, prompt, timeout))
    if _snapshot(root) != before:
        raise FactoryError("the branch or commit changed during execution")
    changed = git.run(root, "diff", "--name-only", "--no-renames", "-z", "HEAD")
    # A restored worktree can hide an edit still staged for the next commit.
    staged = git.run(
        root, "diff", "--cached", "--name-only", "--no-renames", "-z", "HEAD"
    )
    new = git.run(root, "ls-files", "--others", "--exclude-standard", "-z")
    paths = sorted(set((changed + staged + new).split("\0")) - {""})
    if paths and role != "builder":
        raise FactoryError("a read-only role left changes")
    if any(rules.protects(path) for path in paths):
        raise FactoryError("protected files changed. Inspect the disposable checkout.")
    return result | answer | {"files": paths}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=ROLES)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--specialist", action="append", default=[])
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--timeout", type=int, default=LIMIT)
    args = parser.parse_args(argv)
    try:
        result = run(
            args.root.resolve(),
            args.role,
            sys.stdin.read(),
            args.specialist,
            args.execute,
            args.timeout,
        )
    except (OSError, ValueError, FactoryError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
