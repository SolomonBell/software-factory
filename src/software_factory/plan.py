"""Reads the plan for an idea, and shows each agent only its own part.

A plan is Markdown:

    # Name of the app
    ## Summary
    ## Stories
    ## Step 1: Title
    ### Goal
    ### Done means
    ### Do not touch
    ## Step 2: Title
    ...

The stories are the hidden tests. The builder gets one step at a time, without them.
"""

import re
from dataclasses import dataclass

MAX_STEPS = 10  # A longer plan should be split into two ideas.


class PlanError(Exception):
    """The plan can't be used. Lists every problem found."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


@dataclass(frozen=True)
class Step:
    title: str
    goal: str
    done: str
    avoid: str


@dataclass(frozen=True)
class Plan:
    title: str
    summary: str
    stories: str
    story_count: int
    steps: tuple[Step, ...]


def parse(text: str) -> Plan:
    """Read a plan. Text that would reach nobody is a problem, not ignored."""
    head, *blocks = re.split(r"^## ", text.replace("\r\n", "\n"), flags=re.MULTILINE)
    problems, parts, steps = [], {}, []
    title = re.fullmatch(r"# +(\S.*)", head.strip())
    if not title:
        problems.append("the plan must start with its title, and nothing else")

    # The plan is posted with a note below such a line, so it must not hold one.
    if re.search(r"^\s*([-*_])(\s*\1){2,}\s*$", text, re.MULTILINE):
        problems.append("the plan must not contain dividers such as ---")

    for block in blocks:
        name, _, body = block.partition("\n")
        name = name.strip()
        found = re.fullmatch(r"Step (\d+): (.+)", name)
        if found:
            number = len(steps) + 1
            if int(found[1]) != number:
                problems.append(f"expected step {number}, found step {found[1]}")
            step, wrong = _step(found[2], body)
            steps.append(step)
            problems += [f"step {number}: {problem}" for problem in wrong]
        elif name in ("Summary", "Stories") and name not in parts:
            parts[name] = body.strip()
            if _has_heading(body):
                problems.append(f"{name} must not contain headings")
        else:
            problems.append(f"unexpected section: {name}")

    stories = parts.get("Stories", "")
    count = _count(stories)
    if not parts.get("Summary"):
        problems.append("Summary is empty")
    if not count:
        problems.append(
            "Stories must be a list numbered 1. 2. 3. and so on, "
            "with the other lines of a story indented"
        )
    if not 1 <= len(steps) <= MAX_STEPS:
        problems.append(
            f"the plan needs 1 to {MAX_STEPS} steps, and it has {len(steps)}"
        )
    if problems:
        raise PlanError(problems)
    return Plan(title[1], parts["Summary"], stories, count, tuple(steps))


def _count(stories: str) -> int:
    """How many stories there are, or 0 if the list is not numbered in order."""
    count = 0
    for line in stories.splitlines():
        next_item = rf"{count + 1}\. +\S"
        if re.match(next_item, line):
            count += 1
        elif re.match(r"\d+[.)]\s", line):
            return 0
        elif count and re.match(rf"\S|\s+{count + 1}[.)]\s", line):
            return 0  # After the first story, other lines must be indented.
    return count


def _has_heading(text: str) -> bool:
    """Whether a line could be read as a heading. Those may only be the plan's own."""
    return re.search(r"^\s*#", text, re.MULTILINE) is not None


def _step(title: str, body: str) -> tuple[Step, list[str]]:
    """The step, and what is wrong with it."""
    start, *blocks = re.split(r"^### ", body, flags=re.MULTILINE)
    problems = ["text before its first section"] if start.strip() else []
    fields = dict.fromkeys(("Goal", "Done means", "Do not touch"))
    for block in blocks:
        name, _, text = block.partition("\n")
        name = name.strip()
        if name not in fields:
            problems.append(f"unexpected section: {name}")
        elif fields[name] is not None:
            problems.append(f"{name} appears twice")
        else:
            fields[name] = text.strip()
            if _has_heading(text):
                problems.append(f"{name} must not contain headings")
    for name in ("Goal", "Done means"):
        if not fields[name]:
            problems.append(f"{name} is empty")
    goal, done, avoid = (text or "" for text in fields.values())
    return Step(title, goal, done, avoid), problems


def for_builder(plan: Plan, number: int) -> str:
    """One step, with the names of the others for context, but no stories."""
    if not 1 <= number <= len(plan.steps):
        raise PlanError([f"there is no step {number}"])
    step = plan.steps[number - 1]
    outline = [f"{n}. {other.title}" for n, other in enumerate(plan.steps, 1)]
    return "\n\n".join(
        [
            f"# {plan.title}, step {number}: {step.title}",
            f"## The app\n\n{plan.summary}",
            "## All steps\n\n" + "\n".join(outline),
            f"## Goal\n\n{step.goal}",
            f"## Done means\n\n{step.done}",
            f"## Do not touch\n\n{step.avoid or 'Nothing listed.'}",
        ]
    )


def for_tester(plan: Plan) -> str:
    """The stories, without how the app was split into steps."""
    return f"# {plan.title}\n\n{plan.summary}\n\n## Stories\n\n{plan.stories}"
