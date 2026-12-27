"""Checks that the commands guide has every command, in the right place."""

import re

import pytest
from conftest import guide_headings, guide_part

from software_factory.cli import _command_options, _parser

COMMANDS = sorted(name for name in _command_options(_parser()) if " " not in name)
FOR_AGENTS = "Commands for the agents"
AGENTS = {
    "task",
    "plan",
    "next",
    "together",
    "specialists",
    "record",
    "changes",
    "copy",
    "unchanged",
    "pictures",
}
GROUP_ROW = re.compile(r"\| \*\*\[(.+)\]\(#(.+)\)\*\* \| \|")
COMMAND_ROW = re.compile(r"\| \[`factory (\S+)`\]\(#(\S+)\) \| \S.* \|")


def table():
    """The commands in the table at the start, by group, in their order."""
    text, headings = guide_headings()
    rows = [r for r in text[: headings[0][0]].splitlines() if r.startswith("|")]
    assert rows[:2] == ["| Command | What it does |", "| --- | --- |"]
    groups = {}
    for row in rows[2:]:
        if group := GROUP_ROW.fullmatch(row):
            assert group[2] == group[1].lower().replace(" ", "-")
            assert group[1] not in groups
            names = groups[group[1]] = []
        else:
            command = COMMAND_ROW.fullmatch(row)
            assert command, row
            assert command[2] == f"factory-{command[1]}"
            names.append(command[1])
    return groups


def parts():
    """The commands that have a part, by the heading above them, in their order."""
    groups = {}
    for _, level, title in guide_headings()[1]:
        if level == "##":
            assert title not in groups
            names = groups[title] = []
        else:
            names.append(re.fullmatch(r"`factory (\S+)`", title)[1])
    return groups


def test_the_table_has_every_command_once():
    assert sorted(name for names in table().values() for name in names) == COMMANDS


def test_each_link_in_the_table_leads_to_a_part_in_that_group():
    assert table() == parts()


def test_the_commands_for_agents_have_a_group_of_their_own():
    assert set(table()[FOR_AGENTS]) == AGENTS
    assert set(parts()[FOR_AGENTS]) == AGENTS


@pytest.mark.parametrize("name", COMMANDS)
def test_each_part_says_what_the_command_is_for_and_shows_it(name):
    _, _, text = guide_part(name).partition("\n")
    assert re.match(r"\s*[A-Z]\w+ ", text.partition("```")[0])
    examples = re.findall(r"^```sh\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)
    assert re.search(rf"\bfactory {name}(\s|$)", "\n".join(examples))
