"""The factory command. Every check exits with 1 when it does not pass."""

import argparse
import json
import sys
import textwrap
import tomllib
from collections.abc import Iterator
from datetime import UTC, datetime, tzinfo
from importlib import metadata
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

# What factory new can create, and what to call it.
KINDS = {"python": "Python project", "web": "web page"}


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        problems = args.run(args)
    except settings.SettingsError as error:
        problems = error.problems
    except (plan.PlanError, pictures.PictureError, together.TogetherError) as error:
        problems = error.problems
    except task.NotReady as error:
        problems = error.reasons
    except git.GitError as error:
        problems = [f"git failed, so nothing was checked or saved: {error}"]
    except (queue.Stop, runlog.LogError, history.NoHistory) as error:
        problems = [str(error)]
    except (improve.NotComparable, experiment.ExperimentError) as error:
        problems = error.problems
    except (
        benchmark.BenchmarkError,
        online.OnlineError,
        outdated.OutdatedError,
        review.ReviewError,
        specialists.SpecialistError,
        pulls.PullsError,
        untested.UntestedError,
    ) as error:
        problems = [str(error)]
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    return 1 if problems else 0


class _Version(argparse.Action):
    """Looks the version up only when asked, so other commands can't fail on it."""

    def __call__(self, parser, *_):
        print(f"factory {metadata.version('software-factory')}")
        parser.exit()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory")
    parser.add_argument(
        "--version",
        action=_Version,
        nargs=0,
        default=argparse.SUPPRESS,
        help="show the installed version and exit",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name, run, help):
        command = commands.add_parser(name, help=help)
        command.set_defaults(run=run)
        return command

    def add_root(command):
        command.add_argument("root", nargs="?", type=Path, default=Path("."))

    def add_project(command):
        command.add_argument(
            "--project",
            metavar="OWNER/REPO",
            help="another project from projects.toml (default: this repo)",
        )

    def add_base(command):
        command.add_argument("--base", default="origin/main", help="compare with this")

    start = add("init", _init, "write a starter factory.toml for a project")
    add_root(start)
    start.add_argument("--test", required=True, help="command that runs the tests")
    start.add_argument("--name", help="project name (default: the folder's name)")

    setup = add("install", _install, "put the factory's files in another git repo")
    setup.add_argument("root", type=Path, metavar="folder", help="the repo's folder")
    action = setup.add_mutually_exclusive_group()
    action.add_argument(
        "--test",
        help=f"command that runs the tests, only if there is no {settings.FILENAME}",
    )
    action.add_argument(
        "--update",
        action="store_true",
        help="bring the files up to date, but keep the ones you changed",
    )
    action.add_argument(
        "--remove",
        action="store_true",
        help="take the factory's files out again, but keep the ones you changed",
    )
    setup.add_argument(
        "--name",
        help=f"project name for a new {settings.FILENAME} (default: the folder's name)",
    )

    fresh = add("new", _new, "start a Python project or web page in a new folder")
    fresh.add_argument("name", help="name of the project and its folder")
    fresh.add_argument(
        "--kind",
        choices=list(KINDS),
        default="python",
        help="what to create (default: %(default)s)",
    )

    add_root(add("check", _check, "validate a project's factory.toml"))

    add_root(add("doctor", _doctor, "find what is wrong with a project's setup"))

    protects = add("protects", _protects, "say if a path is off limits")
    protects.add_argument("path")
    add_root(protects)

    scan = add("secrets", _secrets, "find passwords and keys in new commits")
    add_root(scan)
    add_base(scan)

    changed = add("changes", _changes, "fail if a branch changes protected files")
    add_root(changed)
    add_base(changed)

    add_root(
        add("docs", _docs, "find broken links, commands and options in Markdown files")
    )

    add("task", _task, "read an issue as JSON on stdin and say if it may start")

    idea = add("plan", _plan, "check an idea's plan on stdin, or show one part of it")
    part = idea.add_mutually_exclusive_group()
    part.add_argument("--step", type=int, help="show one step, for the builder")
    part.add_argument("--stories", action="store_true", help="show the hidden tests")

    add_root(
        add("outdated", _outdated, "compare a Python project's packages with PyPI")
    )

    website = add(
        "online",
        _online,
        "check a website after its launch, against the project's files",
    )
    website.add_argument("url", metavar="URL", help="the website's address")
    add_root(website)

    lacking = add("untested", _untested, "list the lines that no test ran")
    lacking.add_argument(
        "report", type=Path, metavar="REPORT", help="a coverage report in LCOV format"
    )
    lacking.add_argument(
        "--limit",
        type=_one_or_more,
        default=10,
        metavar="N",
        help="show at most N files (default: %(default)s); totals cover all files",
    )

    add(
        "vulnerable",
        _vulnerable,
        "find known security problems in the output of pip freeze on stdin",
    )

    pick = add(
        "next",
        _next,
        "claim the next task, given GitHub's issues and pull requests on stdin",
    )
    add_root(pick)
    pick.add_argument(
        "--run", dest="name", help="this run's name, if it already has one"
    )
    pick.add_argument("--now", action="store_true", help="ignore the schedule")
    pick.add_argument(
        "--beside",
        type=int,
        metavar="TASK",
        help="claim another task, while this run still works on this one",
    )

    pick.add_argument(
        "--projects",
        action="store_true",
        help="choose from all of projects.toml, given a JSON object with each "
        "project's name and its issues and pull requests",
    )
    add_project(pick)

    add_root(
        add("schedule", _schedule, "show the next seven nights the factory may work")
    )

    several = add(
        "projects",
        _projects,
        "list the projects in the order of work, or with next, pick one",
    )
    # Not subparsers: the folder must also work without a word in front of it.
    several.add_argument(
        "part",
        nargs="?",
        metavar="next",
        help="pick a project, given waiting tasks as JSON on stdin; "
        "a folder may also stand here, alone",
    )
    several.add_argument("root", nargs="?", metavar="folder", help="default: .")
    several.set_defaults(error=several.error)

    record = add("record", _record, "add a step or a result to the run log")
    record.add_argument("name", metavar="run")
    record.add_argument("task", type=int)
    events = (*runlog.STEPS, runlog.CHANGES, *runlog.RESULTS)
    record.add_argument("event", choices=events)
    record.add_argument(
        "--why",
        action="append",
        type=_reason,
        default=[],
        metavar='"KIND: TEXT"',
        help=f"for {runlog.CHANGES}, one for each point of the reviewer. "
        f"Kinds: {', '.join(lessons.KINDS)}",
    )
    about = f"for {runlog.BUILD}: the model that the builder runs on"
    record.add_argument("--model", choices=runlog.MODELS, help=about)
    record.add_argument(
        "--specialist",
        action="append",
        default=[],
        metavar="NAME",
        help=f"for {runlog.BUILD}: a specialist whose instructions the builder has. "
        "Use it again for a second one",
    )
    add_root(record)
    add_project(record)

    reasons = add("lessons", _lessons, "show why the reviewer sent work back")
    add_root(reasons)
    add_project(reasons)

    knows = add("specialists", _specialists, "list the specialists, or show some")
    knows.add_argument("names", nargs="*", metavar="name")
    about = "whose part of the instructions to show"
    knows.add_argument("--for", dest="reader", choices=specialists.READERS, help=about)

    own = add("copy", _copy, "copy the last commit to a new folder, for a review")
    own.add_argument("folder", type=Path)
    add_root(own)

    same = add("unchanged", _unchanged, "fail if the work isn't what was reviewed")
    same.add_argument("branch", help="the branch that was reviewed")
    same.add_argument("commit", help="the full commit that factory copy printed")
    add_root(same)

    search = add("experiment", None, "find the best machine learning model")
    parts = search.add_subparsers(dest="part", required=True)
    for name, run, about in (
        (
            "plan",
            _experiment_plan,
            "check the plan, show what will be tried and guess how long it takes",
        ),
        ("run", _experiment_run, "do every training that has no result yet"),
        ("final", _experiment_final, "test the best models once on kept-aside data"),
        ("compare", _experiment_compare, "show the best models side by side"),
    ):
        part = parts.add_parser(name, help=about)
        part.set_defaults(run=run)
        part.add_argument("folder", type=Path, help="the folder with plan.toml")
        if name == "run":
            about = "also do failed trainings once more"
            part.add_argument("--again", action="store_true", help=about)

    shown = add("report", _report, "show the run log as a table with totals")
    shown.add_argument(
        "--days",
        type=_one_or_more,
        metavar="N",
        help="show only tasks with work in the last N days",
    )
    add_root(shown)
    add_project(shown)

    about = "write the run log and benchmark scores as a web page"
    web = add("dashboard", _dashboard, about)
    web.add_argument("--out", type=Path, required=True, help="the HTML file to write")
    web.add_argument(
        "--pulls",
        type=Path,
        metavar="FILE",
        help="GitHub's list of open and closed pull requests, as JSON. With "
        "--projects, an object with such a list for each project",
    )
    add_root(web)
    add_project(web)
    web.add_argument(
        "--projects",
        action="store_true",
        help="show every project in projects.toml on one page",
    )

    about = "sum up the last day, given GitHub's issues and pull requests on stdin"
    day = add("summary", _summary, about)
    add_root(day)
    add_project(day)
    day.add_argument(
        "--projects",
        action="store_true",
        help="sum up all of projects.toml, given the same JSON object as "
        "next --projects",
    )
    show = add("pictures", _pictures, "put pictures online for a pull request")
    show.add_argument("repo", metavar="OWNER/REPO")
    show.add_argument("task", type=int)
    show.add_argument("files", nargs="+", type=Path, metavar="file")
    show.add_argument("--root", type=Path, default=Path("."), help="the project")

    steps = add("history", _history, "show what happened to one task")
    steps.add_argument("task", type=int)
    add_root(steps)
    add_project(steps)

    add(
        "together",
        _together,
        "show which tasks could be built at once, given their files as JSON on stdin",
    )

    measure = add("benchmark", _benchmark, "score the factory on its own past tasks")
    measure.add_argument("--root", type=Path, default=Path("."), help="the factory")
    parts = measure.add_subparsers(dest="part", required=True)
    parts.add_parser("list", help="show the tasks")
    for part, help in (
        ("prepare", "put a task's starting point in a new folder"),
        ("score", "try the committed work in a folder against the hidden checks"),
    ):
        command = parts.add_parser(part, help=help)
        command.add_argument("task")
        command.add_argument("folder", type=Path)
        if part == "score":
            _add_model(command)
    held = parts.add_parser("score-held-back", help="score the held-back tasks as one")
    held.add_argument("folder", type=Path, help="has a folder for each of them")
    _add_model(held)
    versus = parts.add_parser("compare", help="say if new instructions are better")
    versus.add_argument("old", help="branch or commit with the old instructions")
    versus.add_argument("new", help="branch or commit with the new ones")
    versus.add_argument(
        "--rules", action="store_true", help="only check what the change touches"
    )
    proof = parts.add_parser("verify", help="check that the tasks themselves work")
    proof.add_argument("tasks", nargs="*", metavar="task", help="default: all of them")
    return parser


def _add_model(command: argparse.ArgumentParser) -> None:
    about = "for a builder's first try: the model that did it, to save in the result"
    command.add_argument("--model", choices=improve.MODELS, help=about)


def _command_options(
    parser: argparse.ArgumentParser, before: str = ""
) -> markdown.Commands:
    """Every command's options, for those with parts also as "benchmark score"."""
    found = {}
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, command in action.choices.items():
                found[before + name] = {
                    option: each.nargs != 0
                    for each in command._actions
                    for option in each.option_strings
                }
                found |= _command_options(command, f"{before}{name} ")
    return found


def _reason(text: str) -> str:
    try:
        return lessons.reason(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def _one_or_more(text: str) -> int:
    try:
        number = int(text)
    except ValueError:
        number = 0
    if number < 1:
        message = f"must be a whole number, 1 or more, not '{text}'"
        raise argparse.ArgumentTypeError(message)
    return number


def _init(args) -> list[str]:
    created = init.create(args.root, args.test, args.name)
    print(f"{created.name}: wrote {args.root / settings.FILENAME}")
    return []


def _install(args) -> list[str]:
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
        end = "Look through the changes, then commit them and push them to main."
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


def _new(args) -> list[str]:
    root = new.create(args.name, kind=args.kind)
    print(f"{args.name}: created a {KINDS[args.kind]} in {root.resolve()}")
    return []


def _check(args) -> list[str]:
    found = settings.load(args.root)
    lines = _describe(found, _sets_priority(args.root))
    _print_safely("\n".join([f"{found.name}: settings are valid", *lines]))
    return []


def _doctor(args) -> list[str]:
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


def _protects(args) -> list[str]:
    protected = settings.load(args.root).protects(args.path)
    print(f"{args.path}: {'protected' if protected else 'not protected'}")
    return []


def _secrets(args) -> list[str]:
    return _guard("secrets", args)


def _changes(args) -> list[str]:
    return _guard("changes", args)


def _guard(name: str, args) -> list[str]:
    check, all_well = guard.CHECKS[name]
    problems = check(args.root, args.base)
    if not problems:
        print(all_well)
    return problems


def _docs(args) -> list[str]:
    if not args.root.is_dir():
        return [f"no folder at {args.root}"]
    problems = markdown.problems(args.root, _command_options(_parser()))
    if not problems:
        print("no broken links, commands or options found")
    return problems


def _task(args) -> list[str]:
    ready = task.from_issue(json.load(sys.stdin))
    print(f"# {ready.number}: {ready.title}\n\n## Goal\n\n{ready.goal}\n")
    print(f"## Done means\n\n{ready.done}\n")
    print(f"## Do not touch\n\n{ready.avoid or 'Nothing listed.'}")
    return []


def _plan(args) -> list[str]:
    found = plan.parse(sys.stdin.read())
    if args.stories:
        print(plan.for_tester(found))
    elif args.step is not None:
        print(plan.for_builder(found, args.step))
    else:
        count = f"{len(found.steps)} steps, {found.story_count} stories"
        print(f"{found.title}: the plan is valid ({count})")
    return []


def _outdated(args) -> list[str]:
    lines, problems = outdated.check(args.root)
    for line in lines:
        _print_safely(_on_one_line(line))
    return [_on_one_line(problem) for problem in problems]


def _online(args) -> list[str]:
    lines, problems = online.check(args.url, args.root)
    for line in lines:
        _print_safely(_on_one_line(line))
    return [_on_one_line(problem) for problem in problems]


def _untested(args) -> list[str]:
    found = untested.text(untested.read(args.report), args.limit)
    _print_safely("\n".join(_on_one_line(line) for line in found.split("\n")))
    return []


def _vulnerable(args) -> list[str]:
    try:
        text = sys.stdin.read()
    except UnicodeDecodeError as error:
        return [f"the input is not UTF-8: {error}"]
    lines, problems = vulnerable.check(text)
    for line in lines:
        _print_safely(_on_one_line(line))
    return [_on_one_line(problem) for problem in problems]


def _next(args) -> list[str]:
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


def _schedule(args) -> list[str]:
    print(upcoming.text(schedule.load(args.root), datetime.now(UTC)))
    return []


def _projects(args) -> list[str]:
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


def _record(args) -> list[str]:
    if bool(args.why) != (args.event == runlog.CHANGES):
        return [f"{runlog.CHANGES} needs --why, and nothing else takes it"]
    if args.model and args.event != runlog.BUILD:
        return [f"only {runlog.BUILD} takes --model"]
    if args.specialist and args.event != runlog.BUILD:
        return [f"only {runlog.BUILD} takes --specialist"]
    specialists.check(specialists.load(), args.specialist)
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


def _lessons(args) -> list[str]:
    _print_safely(lessons.text(_entries(args)))
    return []


def _specialists(args) -> list[str]:
    if bool(args.names) != bool(args.reader):
        return ["a name and --for go together"]
    found = specialists.load()
    if args.names:
        _print_safely(specialists.instructions(found, args.names, args.reader))
    else:
        _print_safely(specialists.choices(found))
    return []


def _experiment_plan(args) -> list[str]:
    found = experiment.load_plan(args.folder)
    training.refuse_shared(args.folder, found)
    tries = experiment.load_tries(args.folder, found)
    results = experiment.load_results(args.folder)
    time = guess.for_folder(args.folder, found, tries, results)
    _print_safely(f"{experiment.overview(found, tries)}\n\n{time}")
    return []


def _experiment_run(args) -> list[str]:
    return _print_until_stopped(training.run(args.folder, args.again))


def _experiment_final(args) -> list[str]:
    return _print_until_stopped(training.final(args.folder))


def _experiment_compare(args) -> list[str]:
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


def _copy(args) -> list[str]:
    commit = review.copy(args.root, args.folder)
    _print_safely(f"Copied to {args.folder.resolve()}\nCommit: {commit}")
    return []


def _unchanged(args) -> list[str]:
    problems = review.problems(args.root, args.branch, args.commit)
    if not problems:
        print("the work is still what was reviewed")
    return problems


def _entries(args) -> list[runlog.Entry]:
    """The run log of the project that was asked for."""
    name = projects.log_name(args.root, args.project)
    return runlog.of(runlog.read(args.root), name)


def _report(args) -> list[str]:
    entries = _entries(args)
    if args.days:
        print(report.recent_text(entries, args.days, _now()))
    else:
        print(report.text(entries))
    return []


def _dashboard(args) -> list[str]:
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


def _summary(args) -> list[str]:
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


def _pictures(args) -> list[str]:
    print(pictures.publish(args.root, args.repo, args.task, args.files))
    return []


def _now() -> datetime:
    """The current time, in one place so that tests can fix it."""
    return datetime.now(UTC)


def _history(args) -> list[str]:
    print(history.text(_entries(args), args.task, _timezone(args.root)))
    return []


def _timezone(root: Path) -> tzinfo:
    """The schedule's time zone, or UTC for a project without a schedule."""
    has_schedule = (root / schedule.FILENAME).exists()
    return schedule.load(root).timezone if has_schedule else UTC


def _benchmark(args) -> list[str]:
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


def _together(args) -> list[str]:
    try:
        text = sys.stdin.read()
    except UnicodeDecodeError as error:
        raise together.TogetherError([f"the input is not UTF-8: {error}"]) from None
    found = together.lines(together.parse(text))
    _print_safely("\n".join(_on_one_line(line) for line in found))
    return []
