import re

from conftest import ago, output, write_log


def work(task, minutes, result):
    start = ago(hours=50 - task)
    end = ago(hours=50 - task, minutes=-minutes)
    return [(start, f"run{task}", "start", task), (end, f"run{task}", result, task)]


def report(factory, repo, entries):
    write_log(repo, entries)
    lines = output(factory("report", cwd=repo)).splitlines()
    table = [line for line in lines if line.startswith("|")]
    return table, "\n".join(line for line in lines if not line.startswith("|"))


def count(label, text):
    """The numbers in the part of a sentence that has this label."""
    parts = re.split(
        r"[,;:]?\s+and\s+|[,;|\n]|\s-\s(?!\d+\s*(?:[,;|\n]|and\b|$))|\.(?!\d)", text
    )
    found = [re.findall(r"\d+", part) for part in parts if re.search(label, part, re.I)]
    return {int(number) for numbers in found for number in numbers}


def averages(text):
    return [
        line for line in text.splitlines() if re.search(r"average|mean\b", line, re.I)
    ]


def test_totals_and_average(factory, repo):
    entries = [
        *work(1, 10, "pull-request"),
        *work(2, 24, "pull-request"),
        *[e for n in (3, 4, 5) for e in work(n, 90, "needs-owner")],
        *[e for n in (6, 7, 8, 9) for e in work(n, 120, "build")],
    ]
    table, below = report(factory, repo, entries)
    assert len(table) == 11
    assert table[2].startswith("| #1 | pull-request | 10 min |")
    (average,) = averages(below)
    assert re.search(r"\b17(\.0+)?\b", average)
    totals = below.replace(average, "")
    assert 2 in count(r"pull.request|\bPRs?\b", totals)
    assert 3 in count(r"owner|\bback\b", totals)
    assert 4 in count(r"unfinished|not finished|incomplete|in progress", totals)


def test_no_average_without_a_pull_request(factory, repo):
    table, below = report(factory, repo, work(3, 90, "needs-owner"))
    assert len(table) == 3
    assert averages(below) == []
    assert 1 in count(r"owner|\bback\b", below)


def test_an_empty_log_says_so(factory, repo):
    text = output(factory("report", cwd=repo))
    assert "empty" in text
    assert len(text.strip().splitlines()) == 1


def test_the_readme_mentions_the_totals(project):
    text = (project / "README.md").read_text()
    around = text[text.index("factory report") :][:600].lower()
    assert "average" in around or "total" in around
