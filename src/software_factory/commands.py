"""What each factory command does.

Each one gives the list of problems it found, which is empty if all is well.
"""

import json
import sys
import textwrap
import tomllib
from collections.abc import Iterator
from datetime import UTC, datetime, tzinfo
from pathlib import Path

from software_factory import (
    benchmark,
    comparison,
    dashboard,
    doctor,
    experiment,
    git,
    guard,
    guess,
    history,
    improve,
    init,
    install,
    lessons,
    markdown,
    new,
    online,
    outdated,
    pictures,
    plan,
    projects,
    pulls,
    queue,
    report,
    review,
    runlog,
    runs,
    schedule,
    scores,
    settings,
    specialists,
    summary,
    task,
    together,
    training,
    untested,
    upcoming,
    vulnerable,
)


def run_init(args) -> list[str]:
    created = init.create(args.root, args.test, args.name)
    print(f"{created.name}: wrote {args.root / settings.FILENAME}")
    return []


def run_install(args) -> list[str]:
    if args.update:
        return _update(args)
    if args.remove:
        return _take_out(args)
    written = install.install(args.root, args.test, args.name)
    if written:
        count = "1 file" if len(written) == 1 else f"{len(written)} files"
        lines = [f"Wrote {count} in {args.root}:"]
        lines += [f"  {path}" for path in written]
    else:
        lines = [f"{args.root} already has everything, so nothing was changed."]
    if settings.FILENAME not in written:
        kept = f"Kept your {settings.FILENAME} exactly as it is, because it is valid."
        lines += ["", kept]
    _print_safely("\n".join([*lines, "", install.TO_DO]))
    return []


def _update(args) -> list[str]:
    if args.name is not None:
        return ["--name can't be used with --update, so nothing was changed"]
    done = install.update(args.root)
    groups = [
        ("Replaced with the newest version:", done.replaced),
        ("Added, because they are new in the factory:", done.added),
        (
            "Left as they are, because you changed them or they aren't from the "
            "factory:",
            done.kept,
        ),
        ("Not brought back, because you deleted them:", done.deleted),
        ("No longer in the factory, so delete them if you don't use them:", done.gone),
    ]
    blocks = _blocks(groups)
    if done.replaced or done.added:
        blocks.insert(0, f"Updated {args.root}.")
        end = (
            "Look through the changes, then commit them and get them into main. If you "
            "protected main,\nthat takes a pull request."
        )
    else:
        rest = "Apart from the files below, " if done.kept or done.deleted else ""
        text = f"{rest}{args.root} is already up to date, so nothing was changed."
        blocks.insert(0, text)
        end = None
    blocks.append("An update never changes factory.toml.")
    _print_safely("\n\n".join([*blocks, *([end] if end else [])]))
    return []


def _take_out(args) -> list[str]:
    if args.name is not None:
        return ["--name can't be used with --remove, so nothing was changed"]
    done = install.remove(args.root)
    count = "1 file" if len(done.deleted) == 1 else f"{len(done.deleted)} files"
    blocks = _blocks(
        [
            (f"Deleted {count} in {args.root}:", done.deleted),
            (
                "Deleted these folders, because they were empty after that:",
                done.folders,
            ),
            (
                "Left as they are, because you changed them after the factory wrote "
                "them:",
                done.changed,
            ),
            (
                "Left as they are, because they are links or not normal files, or are "
                "in a linked folder:",
                done.blocked,
            ),
        ]
    )
    blocks.append(
        f"{settings.FILENAME} and {schedule.FILENAME} are never deleted, because they "
        "hold your own settings.\nYou can delete them by hand."
    )
    if done.leftover:
        blocks.append(
            "This temporary folder couldn't be deleted, so delete it by hand:\n"
            f"  {_on_one_line(str(done.leftover))}"
        )
    _print_safely("\n\n".join([*blocks, install.LEFT_TO_DO]))
    return []


def _blocks(groups: list[tuple[str, list[str]]]) -> list[str]:
    """Each title with its names below it, without the groups that have no names."""
    return [
        "\n".join([title, *(f"  {_on_one_line(name)}" for name in names)])
        for title, names in groups
        if names
    ]


def run_new(args) -> list[str]:
    root = new.create(args.name, kind=args.kind)
    print(f"{args.name}: created a {new.KINDS[args.kind]} in {root.resolve()}")
    return []


def run_check(args) -> list[str]:
    found = settings.load(args.root)
    specialists.for_project(args.root)  # Refuses changes to one that doesn't exist.
    lines = _describe(found, _sets_priority(args.root))
    _print_safely("\n".join([f"{found.name}: settings are valid", *lines]))
    return []


def run_doctor(args) -> list[str]:
    if not args.root.is_dir():
        return [f"no folder at {args.root}"]
    problems = []
    for result in doctor.run(args.root):
        line = _on_one_line(f"{result.label}: {result.text}")
        if result.passed:
            _print_safely(f"ok: {line}")
        else:
            problems.append(line)
    return problems


def _sets_priority(root: Path) -> bool:
    """Whether a valid file sets the priority, which Settings doesn't record."""
    text = (root / settings.FILENAME).read_text(encoding="utf-8")
    return "priority" in tomllib.loads(text)["project"]


def _print_safely(text: str) -> None:
    """Print text, escaping what the output's encoding can't show."""
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding
        print(text.encode(encoding, "backslashreplace").decode(encoding))


def _describe(found: settings.Settings, sets_priority: bool) -> list[str]:
    note = "" if sets_priority else "the default; "
    paths = [f"  {_on_one_line(path)}" for path in found.protected_paths]
    return [
        f"Priority: {found.priority} ({note}lower numbers go first)",
        f"Setup command: {_text_or_not_set(found.setup)}",
        f"Test command: {_text_or_not_set(found.test)}",
        "Protected paths:" if paths else "Protected paths: not set",
        *paths,
        f"Always protected: {settings.FILENAME} and {settings.OWN}",
        f"Style: {_text_or_not_set(found.style)}",
        *(["Lessons for the builder:"] if found.lessons else []),
        *(f"  {_on_one_line(lesson)}" for lesson in found.lessons),
    ]


def _on_one_line(text: str) -> str:
    """Show each line break as an escape, such as \\n."""
    return "".join(ascii(c)[1:-1] if c.splitlines() == [""] else c for c in text)


def _text_or_not_set(text: str | None) -> str:
    """Indent every line after the first, so it can't look like a new setting."""
    return textwrap.indent(text or "", "  ").strip() or "not set"


def run_protects(args) -> list[str]:
    protected = settings.load(args.root).protects(args.path)
    print(f"{args.path}: {'protected' if protected else 'not protected'}")
    return []


def run_secrets(args) -> list[str]:
    return _guard("secrets", args)


def run_changes(args) -> list[str]:
    return _guard("changes", args)


def _guard(name: str, args) -> list[str]:
    check, all_well = guard.CHECKS[name]
    problems = check(args.root, args.base)
    if not problems:
        print(all_well)
    return problems


def run_docs(args, commands: markdown.Commands) -> list[str]:
    if not args.root.is_dir():
        return [f"no folder at {args.root}"]
    problems = markdown.problems(args.root, commands)
    if not problems:
        print("no broken links, commands or options found")
    return problems


def run_task(args) -> list[str]:
    ready = task.from_issue(json.load(sys.stdin))
    print(f"# {ready.number}: {ready.title}\n\n## Goal\n\n{ready.goal}\n")
    print(f"## Done means\n\n{ready.done}\n")
    print(f"## Do not touch\n\n{ready.avoid or 'Nothing listed.'}")
    return []


def run_plan(args) -> list[str]:
    found = plan.parse(sys.stdin.read())
    if args.stories:
        print(plan.for_tester(found))
    elif args.step is not None:
        print(plan.for_builder(found, args.step))
    else:
        count = f"{len(found.steps)} steps, {found.story_count} stories"
        print(f"{found.title}: the plan is valid ({count})")
    return []


def run_outdated(args) -> list[str]:
    lines, problems = outdated.check(args.root)
    for line in lines:
        _print_safely(_on_one_line(line))
    return [_on_one_line(problem) for problem in problems]


def run_online(args) -> list[str]:
    lines, problems = online.check(args.url, args.root)
    for line in lines:
        _print_safely(_on_one_line(line))
    return [_on_one_line(problem) for problem in problems]


def run_untested(args) -> list[str]:
    found = untested.text(untested.read(args.report), args.limit)
    _print_safely("\n".join(_on_one_line(line) for line in found.split("\n")))
    return []


def run_vulnerable(args) -> list[str]:
    try:
        text = sys.stdin.read()
    except UnicodeDecodeError as error:
        return [f"the input is not UTF-8: {error}"]
    lines, problems = vulnerable.check(text)
    for line in lines:
        _print_safely(_on_one_line(line))
    return [_on_one_line(problem) for problem in problems]


def run_next(args) -> list[str]:
    if args.beside is not None and args.name is None:
        return ["--beside needs --run, with the name of the run that has the task"]
    if args.project and not (args.projects and args.beside is not None):
        return ["--project needs --projects and --beside, to name that task's project"]
    if args.projects and args.beside is not None and not args.project:
        return ["--beside needs --project too, with the project of that task"]
    items = json.load(sys.stdin)
    if not isinstance(items, dict if args.projects else list):
        wanted = "an object with a list for each project" if args.projects else "a list"
        return [f"the input must be {wanted}"]
    project = None
    try:
        if args.projects:
            run, project, picked = runs.claim_in_projects(
                args.root,
                items,
                args.name,
                args.now,
                (args.project, args.beside) if args.project else None,
            )
        else:
            run, picked = runs.claim(args.root, items, args.name, args.now, args.beside)
    except queue.Stop as reason:
        print(f"Stop: {reason}")
        return []
    print(f"Run: {run}")
    if project:
        print(f"Project: {project}")
    print(f"Task: {picked.task}")
    print(f"Last step an earlier run began: {picked.last_step or 'none'}")
    return []


def run_schedule(args) -> list[str]:
    print(upcoming.text(schedule.load(args.root), datetime.now(UTC)))
    return []


def run_projects(args) -> list[str]:
    if args.part == "next":
        return _next_project(Path(args.root or "."))
    if args.root is not None:
        args.error(f"unrecognized arguments: {args.root}")
    root = Path(args.part or ".")
    if not root.is_dir():
        return [f"no such folder: {root}"]
    found = projects.load(root)
    if found is None:
        print("No projects.toml, so the factory works on this project only.")
    else:
        print(projects.text(found))
    return []


def _next_project(root: Path) -> list[str]:
    if not root.is_dir():
        return [f"no such folder: {root}"]
    found = projects.load(root)
    if found is None:
        name = projects.FILENAME
        return [f"no {name} in {root}, so there is no list to choose from"]
    try:
        text = sys.stdin.read()
    except UnicodeDecodeError as error:
        problem = f"the input is not UTF-8: {error}"
        raise settings.SettingsError([problem]) from None
    work = projects.parse_work(text, found)
    picked = projects.pick(found, work)
    print(picked.name if picked else f"Stop: {projects.why_none(found, work)}")
    return []


def run_record(args) -> list[str]:
    if bool(args.why) != (args.event == runlog.CHANGES):
        return [f"{runlog.CHANGES} needs --why, and nothing else takes it"]
    if args.model and args.event != runlog.BUILD:
        return [f"only {runlog.BUILD} takes --model"]
    if args.specialist and args.event != runlog.BUILD:
        return [f"only {runlog.BUILD} takes --specialist"]
    if args.project:
        # Its own specialists are in its repo, which isn't this folder.
        specialists.check_names(args.specialist)
    else:
        specialists.check(specialists.for_project(args.root), args.specialist)
    why = tuple(args.why)
    runs.record(
        args.root,
        args.name,
        args.task,
        args.event,
        args.project,
        why,
        args.model,
        tuple(args.specialist),
    )
    print(f"task {args.task}: {args.event}")
    return []


def run_lessons(args) -> list[str]:
    _print_safely(lessons.text(_entries(args)))
    return []


def run_specialists(args) -> list[str]:
    if bool(args.names) != bool(args.reader):
        return ["a name and --for go together, such as data-cleaner --for builder"]
    found = specialists.for_project(args.root)
    if not (args.root / settings.FILENAME).exists():
        message = (
            f"note: no {settings.FILENAME} in {args.root}, so no project's changes"
        )
        print(message, file=sys.stderr)
    if args.names:
        _print_safely(specialists.instructions(found, args.names, args.reader))
    else:
        _print_safely(specialists.choices(found))
    return []


def run_experiment_plan(args) -> list[str]:
    found = experiment.load_plan(args.folder)
    training.refuse_shared(args.folder, found)
    tries = experiment.load_tries(args.folder, found)
    results = experiment.load_results(args.folder)
    time = guess.for_folder(args.folder, found, tries, results)
    _print_safely(f"{experiment.overview(found, tries)}\n\n{time}")
    return []


def run_experiment_run(args) -> list[str]:
    return _print_until_stopped(training.run(args.folder, args.again))


def run_experiment_final(args) -> list[str]:
    return _print_until_stopped(training.final(args.folder))


def run_experiment_compare(args) -> list[str]:
    found = experiment.load_plan(args.folder)
    tries = experiment.load_tries(args.folder, found)
    data = training.current_data(args.folder, found)
    results = experiment.load_results(args.folder)
    _print_safely(comparison.page(found, tries, results, data))
    return []


def _print_until_stopped(lines: Iterator[str]) -> list[str]:
    try:
        for line in lines:
            _print_now(line)
    except KeyboardInterrupt:
        return ["stopped. Use the same command to go on"]
    except OSError as error:
        return [f"{error.filename}: {error.strerror}"]
    return []


def _print_now(line: str) -> None:
    """Show it at once, because the next line can take hours."""
    _print_safely(line)
    sys.stdout.flush()


def run_copy(args) -> list[str]:
    commit = review.copy(args.root, args.folder)
    _print_safely(f"Copied to {args.folder.resolve()}\nCommit: {commit}")
    return []


def run_unchanged(args) -> list[str]:
    problems = review.problems(args.root, args.branch, args.commit)
    if not problems:
        print("the work is still what was reviewed")
    return problems


def _entries(args) -> list[runlog.Entry]:
    """The run log of the project that was asked for."""
    name = projects.log_name(args.root, args.project)
    return runlog.of(runlog.read(args.root), name)


def run_report(args) -> list[str]:
    entries = _entries(args)
    if args.days:
        print(report.recent_text(entries, args.days, _now()))
    else:
        print(report.text(entries))
    return []


def run_dashboard(args) -> list[str]:
    if args.projects and args.project is not None:
        return ["--projects shows every project, so it can't be used with --project"]
    listed = projects.load(args.root) if args.projects else None
    if args.projects and listed is None:
        return [f"no {projects.FILENAME} in {args.root}"]
    # Make the whole page first, so an error leaves an old one alone.
    page = _page(args) if listed is None else _page_of_all(args, listed)
    try:
        args.out.write_text(page, encoding="utf-8", errors="backslashreplace")
    except OSError as error:
        return [f"can't write {args.out}: {error.strerror}"]
    _print_safely(f"wrote {args.out}")
    return []


def _page(args) -> str:
    found = None if args.pulls is None else pulls.load(args.pulls)
    entries, timezone = _entries(args), _timezone(args.root)
    return dashboard.page(
        entries,
        timezone,
        scores.load(args.root),
        pulls=found,
        first_tries=scores.first_tries(args.root),
    )


def _page_of_all(args, listed: list[projects.Project]) -> str:
    return dashboard.page_of_all(
        listed,
        runlog.read(args.root),
        _timezone(args.root),
        scores.load(args.root),
        pulls=None if args.pulls is None else pulls.load_all(args.pulls, listed),
        first_tries=scores.first_tries(args.root),
    )


def run_summary(args) -> list[str]:
    if args.projects and args.project:
        return ["--projects sums up every project, so it can't be used with --project"]
    items = json.load(sys.stdin)
    if args.projects:
        return _summary_of_all(args.root, items)
    name = projects.log_name(args.root, args.project)
    _print_safely(summary.text(items, runlog.read(args.root), _now(), name))
    return []


def _summary_of_all(root: Path, lists: object) -> list[str]:
    if not isinstance(lists, dict):
        return ["the input must be an object with a list for each project"]
    found = projects.load(root)
    if found is None:
        return [f"no {projects.FILENAME} in {root}"]
    _print_safely(summary.text_of_all(lists, found, runlog.read(root), _now()))
    return []


def run_pictures(args) -> list[str]:
    print(pictures.publish(args.root, args.repo, args.task, args.files))
    return []


def _now() -> datetime:
    """The current time, in one place so that tests can fix it."""
    return datetime.now(UTC)


def run_history(args) -> list[str]:
    print(history.text(_entries(args), args.task, _timezone(args.root)))
    return []


def _timezone(root: Path) -> tzinfo:
    """The schedule's time zone, or UTC for a project without a schedule."""
    has_schedule = (root / schedule.FILENAME).exists()
    return schedule.load(root).timezone if has_schedule else UTC


def run_benchmark(args) -> list[str]:
    if args.part == "list":
        for found in benchmark.tasks(args.root).values():
            print(f"{found.name}{' (held back)' if found.held_back else ''}")
        return []
    if args.part == "verify":
        return _verify(args)
    if args.part == "compare":
        return _compare(args)
    if args.part == "prepare":
        chosen = benchmark.find(args.root, args.task)
        benchmark.prepare(args.root, chosen, args.folder)
        print(f"{chosen.name}: ready in {args.folder.resolve()}")
        return []
    if args.part == "score":
        result = benchmark.score(args.root, args.task, args.folder)
    else:
        result = benchmark.score_held_back(args.root, args.folder)
    used = git.run(args.root, "rev-parse", "--short", "HEAD").strip()
    start = {"date": f"{_now():%Y-%m-%d}", "factory": used}
    if args.model:
        start["model"] = args.model
    print(json.dumps(start | result))
    return []


def _compare(args) -> list[str]:
    problems = improve.check(args.root, args.old, args.new)
    if problems or args.rules:
        if not problems:
            print("the change follows the rules")
        return problems
    found = improve.compare(args.root, args.old, args.new)
    print(found.text())
    return [] if found.is_better else ["the new instructions are not clearly better"]


def _verify(args) -> list[str]:
    problems = []
    for name in args.tasks or benchmark.tasks(args.root):
        found = benchmark.verify(args.root, benchmark.find(args.root, name))
        problems += found
        if not found:
            print(f"{name}: works", flush=True)
    return problems


def run_together(args) -> list[str]:
    try:
        text = sys.stdin.read()
    except UnicodeDecodeError as error:
        raise together.TogetherError([f"the input is not UTF-8: {error}"]) from None
    found = together.lines(together.parse(text))
    _print_safely("\n".join(_on_one_line(line) for line in found))
    return []
