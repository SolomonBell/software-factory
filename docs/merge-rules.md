# Merge rules

`main` changes only through a pull request with passing tests and no open review
comments. Nobody is exempt, including the owner. The rules are in
[`.github/rulesets/main.json`](../.github/rulesets/main.json).

To turn them on, go to **Settings > Rules > Rulesets > New ruleset > Import a
ruleset** and choose that file. GitHub does not read the file by itself, so
import it again after changing it.

## Why no approval is required

Agents that run as Claude scheduled tasks act as the owner's GitHub account.
GitHub does not let people approve their own pull requests, so requiring an
approval would block every merge.

This leaves a gap: GitHub cannot tell the owner's merge from an agent's. Until
agents have their own GitHub identity, agents are told never to merge, and the
owner presses the button.
