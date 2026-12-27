"""The factory command. Every check exits with 1 when it does not pass."""

import argparse
import sys
from collections.abc import Callable
from importlib import metadata
from pathlib import Path

from software_factory import (
    commands,
    git,
    improve,
    lessons,
    markdown,
    new,
    runlog,
    settings,
    specialists,
)
from software_factory.errors import FactoryError

# Adds a command with its name, the function that runs it, and its help.
Add = Callable[[str, Callable | None, str], argparse.ArgumentParser]


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        problems = args.run(args)
    except git.GitError as error:
        problems = [f"git failed, so nothing was checked or saved: {error}"]
    except FactoryError as error:
        problems = error.problems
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
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add(name, run, help):
        command = subparsers.add_parser(name, help=help)
        command.set_defaults(run=run)
        return command

    _add_setup(add)
    _add_checks(add)
    _add_work(add)
    _add_log(add)
    _add_experiment(add)
    _add_benchmark(add)
    return parser


def _add_setup(add: Add) -> None:
    """Set up a project."""
    start = add("init", commands.run_init, "write a starter factory.toml for a project")
    _add_root(start)
    start.add_argument("--test", required=True, help="command that runs the tests")
    start.add_argument("--name", help="project name (default: the folder's name)")

    setup = add(
        "install", commands.run_install, "put the factory's files in another git repo"
    )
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

    fresh = add(
        "new", commands.run_new, "start a Python project or web page in a new folder"
    )
    fresh.add_argument("name", help="name of the project and its folder")
    fresh.add_argument(
        "--kind",
        choices=list(new.KINDS),
        default="python",
        help="what to create (default: %(default)s)",
    )

    _add_root(add("check", commands.run_check, "validate a project's factory.toml"))

    _add_root(
        add("doctor", commands.run_doctor, "find what is wrong with a project's setup")
    )


def _add_checks(add: Add) -> None:
    """Look for problems in a project, a change or a website."""
    protects = add("protects", commands.run_protects, "say if a path is off limits")
    protects.add_argument("path")
    _add_root(protects)

    scan = add(
        "secrets", commands.run_secrets, "find passwords and keys in new commits"
    )
    _add_root(scan)
    _add_base(scan)

    changed = add(
        "changes", commands.run_changes, "fail if a branch changes protected files"
    )
    _add_root(changed)
    _add_base(changed)

    _add_root(
        add(
            "docs",
            lambda args: commands.run_docs(args, _command_options(_parser())),
            "find broken links, commands and options in Markdown files",
        )
    )

    _add_root(
        add(
            "outdated",
            commands.run_outdated,
            "compare a Python project's packages with PyPI",
        )
    )

    website = add(
        "online",
        commands.run_online,
        "check a website after its launch, against the project's files",
    )
    website.add_argument("url", metavar="URL", help="the website's address")
    _add_root(website)

    lacking = add("untested", commands.run_untested, "list the lines that no test ran")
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
        commands.run_vulnerable,
        "find known security problems in the output of pip freeze on stdin",
    )


def _add_work(add: Add) -> None:
    """Choose the work, build it and review it."""
    add(
        "task",
        commands.run_task,
        "read an issue as JSON on stdin and say if it may start",
    )

    idea = add(
        "plan",
        commands.run_plan,
        "check an idea's plan on stdin, or show one part of it",
    )
    part = idea.add_mutually_exclusive_group()
    part.add_argument("--step", type=int, help="show one step, for the builder")
    part.add_argument("--stories", action="store_true", help="show the hidden tests")

    pick = add(
        "next",
        commands.run_next,
        "claim the next task, given GitHub's issues and pull requests on stdin",
    )
    _add_root(pick)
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
    _add_project(pick)

    _add_root(
        add(
            "schedule",
            commands.run_schedule,
            "show the next seven nights the factory may work",
        )
    )

    several = add(
        "projects",
        commands.run_projects,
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

    add(
        "together",
        commands.run_together,
        "show which tasks could be built at once, given their files as JSON on stdin",
    )

    knows = add(
        "specialists", commands.run_specialists, "list the specialists, or show some"
    )
    knows.add_argument("names", nargs="*", metavar="name")
    about = "whose part of the instructions to show"
    knows.add_argument("--for", dest="reader", choices=specialists.READERS, help=about)
    about = "the project's folder, for its own changes to them (default: here)"
    knows.add_argument("--root", type=Path, default=Path("."), help=about)

    record = add("record", commands.run_record, "add a step or a result to the run log")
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
    _add_root(record)
    _add_project(record)

    own = add(
        "copy", commands.run_copy, "copy the last commit to a new folder, for a review"
    )
    own.add_argument("folder", type=Path)
    _add_root(own)

    same = add(
        "unchanged", commands.run_unchanged, "fail if the work isn't what was reviewed"
    )
    same.add_argument("branch", help="the branch that was reviewed")
    same.add_argument("commit", help="the full commit that factory copy printed")
    _add_root(same)

    show = add(
        "pictures", commands.run_pictures, "put pictures online for a pull request"
    )
    show.add_argument("repo", metavar="OWNER/REPO")
    show.add_argument("task", type=int)
    show.add_argument("files", nargs="+", type=Path, metavar="file")
    show.add_argument("--root", type=Path, default=Path("."), help="the project")


def _add_log(add: Add) -> None:
    """Show what the run log knows."""
    shown = add(
        "report", commands.run_report, "show the run log as a table with totals"
    )
    shown.add_argument(
        "--days",
        type=_one_or_more,
        metavar="N",
        help="show only tasks with work in the last N days",
    )
    _add_root(shown)
    _add_project(shown)

    about = "write the run log and benchmark scores as a web page"
    web = add("dashboard", commands.run_dashboard, about)
    web.add_argument("--out", type=Path, required=True, help="the HTML file to write")
    web.add_argument(
        "--pulls",
        type=Path,
        metavar="FILE",
        help="GitHub's list of open and closed pull requests, as JSON. With "
        "--projects, an object with such a list for each project",
    )
    _add_root(web)
    _add_project(web)
    web.add_argument(
        "--projects",
        action="store_true",
        help="show every project in projects.toml on one page",
    )

    about = "sum up the last day, given GitHub's issues and pull requests on stdin"
    day = add("summary", commands.run_summary, about)
    _add_root(day)
    _add_project(day)
    day.add_argument(
        "--projects",
        action="store_true",
        help="sum up all of projects.toml, given the same JSON object as "
        "next --projects",
    )

    steps = add("history", commands.run_history, "show what happened to one task")
    steps.add_argument("task", type=int)
    _add_root(steps)
    _add_project(steps)

    reasons = add(
        "lessons", commands.run_lessons, "show why the reviewer sent work back"
    )
    _add_root(reasons)
    _add_project(reasons)


def _add_experiment(add: Add) -> None:
    """Search for the best machine learning model."""
    search = add("experiment", None, "find the best machine learning model")
    parts = search.add_subparsers(dest="part", required=True)
    for name, run, about in (
        (
            "plan",
            commands.run_experiment_plan,
            "check the plan, show what will be tried and guess how long it takes",
        ),
        (
            "run",
            commands.run_experiment_run,
            "do every training that has no result yet",
        ),
        (
            "final",
            commands.run_experiment_final,
            "test the best models once on kept-aside data",
        ),
        (
            "compare",
            commands.run_experiment_compare,
            "show the best models side by side",
        ),
    ):
        part = parts.add_parser(name, help=about)
        part.set_defaults(run=run)
        part.add_argument("folder", type=Path, help="the folder with plan.toml")
        if name == "run":
            about = "also do failed trainings once more"
            part.add_argument("--again", action="store_true", help=about)


def _add_benchmark(add: Add) -> None:
    """Score the factory itself."""
    measure = add(
        "benchmark", commands.run_benchmark, "score the factory on its own past tasks"
    )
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


def _add_root(command: argparse.ArgumentParser) -> None:
    command.add_argument("root", nargs="?", type=Path, default=Path("."))


def _add_project(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--project",
        metavar="OWNER/REPO",
        help="another project from projects.toml (default: this repo)",
    )


def _add_base(command: argparse.ArgumentParser) -> None:
    command.add_argument("--base", default="origin/main", help="compare with this")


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
