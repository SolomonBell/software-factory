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

from software_factory import task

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
    stories: tuple[str, ...]
    steps: tuple[Step, ...]


def parse(text: str) -> Plan:
    head, *blocks = re.split(r"^## ", text.replace("\r\n", "\n"), flags=re.MULTILINE)
    title = re.search(r"^# (.+)$", head, re.MULTILINE)
    problems = [] if title else ["the plan has no title"]

    parts, steps = {}, []
    for block in blocks:
        name, _, body = block.partition("\n")
        name = name.strip()
        found = re.fullmatch(r"Step (\d+): (.+)", name)
        if found:
            if int(found[1]) != len(steps) + 1:
                problems.append(
                    f"expected step {len(steps) + 1}, found step {found[1]}"
                )
            steps.append(_step(found[2], body))
        elif name in ("Summary", "Stories") and name not in parts:
            parts[name] = body.strip()
        else:
            problems.append(f"unexpected section: {name}")

    stories = _stories(parts.get("Stories", ""))
    if not parts.get("Summary"):
        problems.append("Summary is empty")
    if not stories:
        problems.append("Stories must be a list numbered 1, 2, 3 and so on")
    if not 1 <= len(steps) <= MAX_STEPS:
        problems.append(
            f"the plan needs 1 to {MAX_STEPS} steps, and it has {len(steps)}"
        )
    for number, step in enumerate(steps, 1):
        if not step.goal:
            problems.append(f"step {number}: Goal is empty")
        if not step.done:
            problems.append(f"step {number}: Done means is empty")
    if problems:
        raise PlanError(problems)
    return Plan(title[1].strip(), parts["Summary"], tuple(stories), tuple(steps))


def _stories(text: str) -> list[str]:
    """Empty if any text would be left out, so that no story gets lost."""
    start, *parts = re.split(r"^(\d+)\. ", text, flags=re.MULTILINE)
    numbers, stories = parts[::2], [story.strip() for story in parts[1::2]]
    in_order = numbers == [str(n) for n in range(1, len(numbers) + 1)]
    return stories if in_order and all(stories) and not start.strip() else []


def _step(title: str, body: str) -> Step:
    fields = task.split_sections(body)
    return Step(
        title=title,
        goal=fields.get("Goal", ""),
        done=fields.get("Done means", ""),
        avoid=fields.get("Do not touch", ""),
    )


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
    stories = [f"{n}. {story}" for n, story in enumerate(plan.stories, 1)]
    return f"# {plan.title}\n\n{plan.summary}\n\n## Stories\n\n" + "\n".join(stories)
