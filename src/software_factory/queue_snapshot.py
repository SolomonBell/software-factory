"""Validate the open GitHub lists before factory next can repair a receipt."""

import json

from software_factory import projects, queue, schedule
from software_factory.settings import SettingsError


def _unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError
    return fields


def _reject_constant(value):
    # Python otherwise accepts NaN and infinities, which GitHub JSON cannot contain.
    raise ValueError


def read(stream):
    """Reject ambiguous keys before a later value can erase a pause."""
    try:
        return json.load(
            stream, object_pairs_hook=_unique, parse_constant=_reject_constant
        )
    except (ValueError, RecursionError):
        raise SettingsError(
            "invalid JSON or duplicate field; refresh GitHub lists"
        ) from None


def _issue(item):
    labels = item["labels"]
    if (
        item.get("state") != "open"
        or not isinstance(item.get("title"), str)
        or not item["title"].strip()
        or not isinstance(labels, list)
        or any(
            not isinstance(label, dict)
            or not isinstance(label.get("name"), str)
            or not label["name"].strip()
            for label in labels
        )
        or not isinstance(item.get("author_association"), str)
        or not item["author_association"].strip()
        or type(item.get("number")) is not int
        or item["number"] <= 0
        or "body" not in item
        or (item["body"] is not None and not isinstance(item["body"], str))
    ):
        raise SettingsError("invalid issue data; refresh GitHub lists")


def _pull(item, project):
    try:
        head, base = item["head"], item["base"]
        repos = [base["repo"]]
        if head["repo"] is not None:  # A deleted fork has no repository.
            repos.append(head["repo"])
        for repo in repos:
            if type(repo["id"]) is not int or repo["id"] <= 0:
                raise ValueError
        for ref in (head["ref"], base["ref"]):
            if not isinstance(ref, str) or not ref.strip():
                raise ValueError
        if item["state"] != "open" or type(item["draft"]) is not bool:
            raise ValueError
        if project and base["repo"]["full_name"].lower() != project.lower():
            raise ValueError
    except (AttributeError, KeyError, TypeError, ValueError):
        raise SettingsError(
            "invalid open pull request data; refresh GitHub lists"
        ) from None


def _validate(items, project):
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise SettingsError("expected a list of GitHub items")
    issues = {}
    pulls = {}
    for item in items:
        if "head" in item or "base" in item:
            _pull(item, project)
            if "number" in item:
                number = item["number"]
                if type(number) is not int or number <= 0:
                    raise SettingsError(
                        "invalid pull request number; refresh GitHub lists"
                    )
                if pulls.setdefault(number, item) != item:
                    raise SettingsError(
                        "conflicting pull requests; refresh GitHub lists"
                    )
        elif "labels" not in item:
            raise SettingsError(
                "expected a GitHub issue or pull request; refresh GitHub lists"
            )
        else:
            _issue(item)
            if issues.setdefault(item["number"], item) != item:
                raise SettingsError("conflicting issue records; refresh GitHub lists")

    # GitHub lists PRs in both endpoints. Only compare fields shared by the stub.
    for number in pulls.keys() & issues.keys():
        stub = issues[number]
        if "pull_request" not in stub or (
            "draft" in stub and stub["draft"] is not pulls[number]["draft"]
        ):
            raise SettingsError("conflicting pull request data; refresh GitHub lists")


def prepare(root, items, now, fresh):
    """Preserve the queue's global and per-project pause boundaries."""
    multiple = isinstance(items, dict)
    listed = projects.load(root) or []
    home = next((p.name.lower() for p in listed if p.home), None)
    lists = items if multiple else {home: items}
    if multiple:
        known = {p.name.lower() for p in listed}
        names = {name.lower() for name in lists}
        if not listed:
            raise SettingsError(f"no {projects.FILENAME} in {root}")
        if len(names) != len(lists):
            raise SettingsError("a project is given twice")
        if names - known:
            raise SettingsError(f"not in {projects.FILENAME}: {min(names - known)}")
    for name, group in lists.items():
        _validate(group, name)

    # Existing runs use normal queue stop handling so their claims get released.
    if not fresh or not any("head" in i for group in lists.values() for i in group):
        return items
    hours = schedule.load(root) if (root / schedule.FILENAME).exists() else None
    eligible = {}
    for name, group in lists.items():
        try:
            queue._check_pause([i for i in group if "head" not in i], now, hours)
            queue._check_undo({queue.branch_of(i) for i in group if "head" in i})
        except queue.Stop:
            if not multiple or name.lower() == home:
                raise
            # An omitted project is ineligible for both repair and new work.
            continue
        eligible[name] = group
    return eligible if multiple else items
