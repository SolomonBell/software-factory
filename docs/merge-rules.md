# Merge rules

`main` changes only through a pull request with passing tests and no open review
comments. Nobody is exempt, including the owner. The rules are not on yet. They are in
[`.github/rulesets/main.json`](../.github/rulesets/main.json).

To turn them on, go to **Settings > Rules > Rulesets > New ruleset > Import a
ruleset** and choose that file. GitHub does not read the file by itself, so
import it again after changing it.

GitHub only enforces these rules in a public repo, or with a paid plan. Until then, merge
only when the checks are green. GitHub's check on `main` also fails afterwards if a change came
without a pull request, or if that hadn't passed the tests. That is an alarm and not a lock, and somebody
who wants to can [get around it](how-it-works.md#what-is-enforced-and-what-is-only-asked).

## Why no approval is required

Agents that run as Claude scheduled tasks act as the owner's GitHub account.
GitHub does not let people approve their own pull requests, so requiring an
approval would block every merge.

This leaves a gap: GitHub cannot tell the owner's merge from an agent's. Until
agents have their own GitHub identity, agents are told never to merge during a run.
The owner presses the button. For now, the owner also lets Claude merge finished work
from the project's outline, outside the runs, once the tests and the reviewer pass it.
[Using the factory](using-it.md#what-still-needs-the-owners-yes) says which choices still need the owner.
