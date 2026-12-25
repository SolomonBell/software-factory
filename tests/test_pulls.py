import json
from datetime import UTC, datetime

import pytest

from software_factory.cli import main
from software_factory.pulls import Pull, PullsError, load

MERGED = "2027-01-05T10:00:00Z"
NOT_A_PULL = "it isn't from GitHub's list of pull requests"


def pull(number=1, branch="claude/factory-7", repo=1, **changes):
    head = {"ref": branch, "repo": repo and {"id": repo}}
    return {
        "number": number,
        "state": "closed",
        "merged_at": None,
        "head": head,
        "base": {"repo": {"id": 1}},
    } | changes


def read(tmp_path, items):
    file = tmp_path / "pulls.json"
    file.write_text(json.dumps(items))
    return load(file)


def test_open_merged_and_closed(tmp_path):
    items = [
        pull(1, state="open"),
        pull(2, merged_at=MERGED),
        pull(3),
    ]
    assert read(tmp_path, items) == [
        Pull(True, None),
        Pull(False, datetime(2027, 1, 5, 10, tzinfo=UTC)),
        Pull(False, None),
    ]


@pytest.mark.parametrize("branch", ["claude/factory-7", "claude/factory-undo-30"])
def test_the_factorys_branches_count(tmp_path, branch):
    assert len(read(tmp_path, [pull(branch=branch)])) == 1


@pytest.mark.parametrize(
    "item",
    [
        pull(branch="fix"),
        pull(branch="my/claude/factory-8"),
        pull(branch="claude/factoryx"),
        pull(repo=2),
        pull(repo=None),
    ],
)
def test_other_pull_requests_dont_count(tmp_path, item):
    assert read(tmp_path, [item]) == []


def test_a_number_counts_once_and_the_last_one_wins(tmp_path):
    items = [pull(state="open"), pull(merged_at=MERGED)]
    assert [found.is_open for found in read(tmp_path, items)] == [False]


def without(key):
    item = pull()
    del item[key]
    return item


ITEMS = {
    "a list": ([], NOT_A_PULL),
    "not an object": (None, NOT_A_PULL),
    "an issue": ({"number": 1, "state": "open"}, NOT_A_PULL),
    "no head": (without("head"), NOT_A_PULL),
    "no base": (without("base"), NOT_A_PULL),
    "no number": (without("number"), "number must be"),
    "number 0": (pull(0), "number must be"),
    "number true": (pull(True), "number must be"),
    "number text": (pull("1"), "number must be"),
    "no state": (without("state"), "state must be"),
    "other state": (pull(state="merged"), "state must be"),
    "no merged_at": (without("merged_at"), "merged_at is missing"),
    "merged but open": (pull(state="open", merged_at=MERGED), "it is open"),
    "merged a number": (pull(merged_at=5), "merged_at must be"),
    "merged no time": (pull(merged_at="soon"), "merged_at must be"),
    "no time zone": (pull(merged_at="2027-01-05T10:00:00"), "merged_at must be"),
    "too early": (pull(merged_at="0001-01-01T00:00:00Z"), "merged_at must be"),
    "too late": (pull(merged_at="9999-12-31T23:59:59Z"), "merged_at must be"),
    "head null": (pull(head=None), "head.ref must be"),
    "no ref": (pull(head={"repo": None}), "head.ref must be"),
    "ref a number": (pull(branch=7), "head.ref must be"),
    "no head repo": (pull(head={"ref": "x"}), "head.repo must be"),
    "head repo text": (pull(head={"ref": "x", "repo": "y"}), "head.repo must be"),
    "head id true": (pull(repo=True), "head.repo must be"),
    "base null": (pull(base=None), "base.repo.id must be"),
    "no base repo": (pull(base={}), "base.repo.id must be"),
    "base repo null": (pull(base={"repo": None}), "base.repo.id must be"),
    "base id text": (pull(base={"repo": {"id": "1"}}), "base.repo.id must be"),
}


@pytest.mark.parametrize(("item", "reason"), ITEMS.values(), ids=ITEMS)
def test_a_wrong_item_is_named(tmp_path, item, reason):
    # The first item is fine, and doesn't count either way.
    with pytest.raises(PullsError) as caught:
        read(tmp_path, [pull(branch="fix"), item])
    assert str(caught.value).startswith(f"{tmp_path / 'pulls.json'}, item 2: {reason}")


FILES = {
    "missing": (None, "can't read {}: No such file or directory"),
    "folder": ("folder", "can't read {}: Is a directory"),
    "bad UTF-8": (b"\xff[]", "{}: not valid JSON in UTF-8"),
    "broken": (b"[", "{}: not valid JSON in UTF-8"),
    "very deep": (b"[" * 100_000, "{}: not valid JSON in UTF-8"),
    "two lists": (b"[]\n[]", "{}: not valid JSON in UTF-8"),
    "null": (b"null", "{}: it must be one list of pull requests"),
    "error": (b'{"message": "x"}', "{}: it must be one list of pull requests"),
    "pages": (b"[[], []]", "{}, item 1: " + NOT_A_PULL),
}


@pytest.mark.parametrize(("content", "reason"), FILES.values(), ids=FILES)
def test_a_file_that_doesnt_fit_is_an_error(tmp_path, capsys, content, reason):
    file = tmp_path / "pulls.json"
    if content == "folder":
        file.mkdir()
    elif content is not None:
        file.write_bytes(content)
    out = tmp_path / "page.html"
    code = main(["dashboard", "--pulls", str(file), "--out", str(out), str(tmp_path)])
    printed, errors = capsys.readouterr()
    assert (code, printed) == (1, "")
    assert errors.startswith(f"error: {reason.format(file)}")
    assert errors.count("\n") == 1
    assert not out.exists()
