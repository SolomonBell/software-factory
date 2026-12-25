import json

from conftest import ago, output, write_log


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


def test_the_three_groups_are_apart(factory, repo):
    lines = summary(factory, repo, ITEMS, LOG).splitlines()
    places = sorted(
        next(n for n, line in enumerate(lines) if item["title"] in line)
        for item in ITEMS[:3]
    )
    # Between two tasks of different groups there is at least a heading.
    for first, second in zip(places, places[1:], strict=False):
        assert any(line.strip() for line in lines[first + 1 : second])


def test_links_to_the_waiting_and_the_forgotten_pull_request(factory, repo):
    text = summary(factory, repo, ITEMS, LOG)
    assert text.count("https://github.com/o/r/pull/111") == 1
    assert text.count("https://github.com/o/r/pull/120") == 1


def test_a_group_without_tasks_is_left_out(factory, repo):
    text = summary(factory, repo, [ITEMS[2]], LOG[-2:])
    assert len([line for line in text.splitlines() if line.strip()]) == 2


def test_a_quiet_night_is_one_line(factory, repo):
    text = summary(factory, repo, [ITEMS[3]], LOG[:1])
    assert len(text.strip().splitlines()) == 1


def test_the_readme_shows_the_command(project):
    assert "factory summary" in (project / "README.md").read_text()
