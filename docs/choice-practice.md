# Check planner choices offline

From the development checkout, run `python tools/score_choices.py` to print 11
synthetic prompts. Give a planner only those prompts and the catalog from
`factory specialists`. The five newer roles require the expanded 37-role catalog.
Keep the answer key in the script out of the planner's workspace.

Save its responses as a JSON list. For example, this deliberately incomplete
fixture answers just two cases.

```json
[
  {"id": "typo", "roles": []},
  {"id": "handoff", "roles": ["observability-engineer", "chart-maker"]}
]
```

Run `python tools/score_choices.py choices.json` with that file. Expect 2 answered,
1 exact match, 9 missing roles and 1 unexpected role. The empty list is a deliberate
choice. An omitted case always misses, even when the key expects no role.
Role order does not matter. Unknown but well-formed names count as unexpected.

Compare the same prompts across versions and inspect disagreements individually.
The key expresses a preferred routing decision. Other assignments can be defensible.
This public exercise tests agreement with that key, not downstream solution quality.
It is separate from the [hidden checks](benchmark.md) and calls no model.

## Exercise the full catalog

Use `python tools/score_choices.py --version v2` to print 42 synthetic prompts.
Score the saved list with `python tools/score_choices.py --version v2 choices.json`.
This set includes the original 11 cases and 31 additional prompts. Every one of
the 37 shipped roles appears in the answer key. Some tasks need two roles and
some need none. Compare query optimization with correcting a wrong total, or
designing a server endpoint with connecting to someone else's service.

The default remains v1. Keep the version fixed across a comparison. Both
versions reject repeated JSON fields. Version v2 checks its answer key against
the installed factory catalog, independent of project-specific overrides.
