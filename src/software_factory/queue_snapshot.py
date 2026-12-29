"""Validate the open GitHub lists before factory next can repair a receipt."""

from software_factory import projects, queue, schedule
from software_factory.settings import SettingsError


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
    for item in items:
        if "head" in item or "base" in item:
            _pull(item, project)
        elif "labels" not in item:
            raise SettingsError("expected a GitHub issue or pull request")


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
