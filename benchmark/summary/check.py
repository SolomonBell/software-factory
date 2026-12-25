import json
import re

from conftest import ago, output, write_log

READY = r"\bready\b|\byes\b|approv|merge"
ANSWER = r"answer|question|reply"
UNFINISHED = r"unfinished|not finished|incomplete|in progress"


def issue(number, title, *labels):
    return {
        "number": number,
        "title": title,
        "state": "open",
        "author_association": "OWNER",
        "body": "### Goal\n\nx\n\n### Done means\n\n- y\n\n### Do not touch\n\nz",
        "labels": [{"name": label} for label in ("ready", *labels)],
        "html_url": f"https://github.com/o/r/issues/{number}",
    }


def pull(number, task, title, **age):
    repo = {"id": 1}
    return {
        "number": number,
        "title": title,
        "state": "open",
        "html_url": f"https://github.com/o/r/pull/{number}",
        "created_at": f"{ago(**age):%Y-%m-%dT%H:%M:%SZ}",
        "labels": [],
        "body": f"Closes #{task}",
        "head": {"ref": f"claude/factory-{task}", "repo": repo},
        "base": {"ref": "main", "repo": repo},
    }


ITEMS = [
    issue(11, "Paint the door"),
    issue(12, "Oil the hinge", "needs-owner"),
    issue(13, "Fix the bell"),
    issue(14, "Untouched for days"),
    pull(111, 11, "Door pull", hours=2),
    pull(120, 20, "Forgotten pull", hours=60),
]
LOG = [
    (ago(hours=70), "a", "start", 14),
    (ago(hours=5), "b", "start", 11),
    (ago(hours=4), "b", "pull-request", 11),
    (ago(hours=3), "b", "start", 12),
    (ago(hours=3), "b", "needs-owner", 12),
    (ago(hours=2), "b", "start", 13),
    (ago(hours=2), "b", "build", 13),
]


def summary(factory, repo, items, log):
    write_log(repo, log)
    return output(factory("summary", cwd=repo, stdin=json.dumps(items)))


def test_lists_each_task_once_with_its_number_and_title(factory, repo):
    text = summary(factory, repo, ITEMS, LOG)
    for item in ITEMS[:3]:
        lines = [line for line in text.splitlines() if item["title"] in line]
        assert len(lines) == 1
        assert str(item["number"]) in lines[0]
    assert "Untouched for days" not in text


def test_each_task_is_in_the_right_group(factory, repo):
    text = summary(factory, repo, ITEMS, LOG)
    # Each group has one task here, so its heading is right above or on the same line.
    lines = [line for line in text.splitlines() if re.search(r"[a-z]", line, re.I)]
    for item, group in zip(ITEMS[:3], (READY, ANSWER, UNFINISHED), strict=True):
        place = next(n for n, line in enumerate(lines) if item["title"] in line)
        near = "\n".join(lines[max(place - 1, 0) : place + 1])
        assert re.search(group, near.replace(item["title"], ""), re.I)


def test_links_to_the_waiting_and_the_forgotten_pull_request(factory, repo):
    text = summary(factory, repo, ITEMS, LOG)
    assert text.count("https://github.com/o/r/pull/111") == 1
    assert text.count("https://github.com/o/r/pull/120") == 1


def test_a_group_without_tasks_is_left_out(factory, repo):
    text = summary(factory, repo, [ITEMS[2]], LOG[-2:])
    assert ITEMS[2]["title"] in text
    assert re.search(UNFINISHED, text, re.I)
    assert not re.search(f"{READY}|{ANSWER}", text, re.I)


def test_a_quiet_night_is_one_line(factory, repo):
    text = summary(factory, repo, [ITEMS[3]], LOG[:1])
    # A title above it is fine.
    assert 1 <= len([line for line in text.splitlines() if line.strip()]) <= 2


def test_the_readme_shows_the_command(project):
    assert "factory summary" in (project / "README.md").read_text()
