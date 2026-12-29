# Compare one agent with the factory

Use this offline tool to plan an experiment and summarize independently graded
outcomes. It runs no agents and makes no network requests. Keep the six existing
historical tasks for regression. Use fresh, human-verified tasks for comparisons.

## Try a simulated study

In a new temporary folder with the package installed, save this as study.json.
The names and commits here are placeholders.

```json
{"study":"simulated","seed":17,"repeats":1,"model":"fixture","seconds_limit":900,"tokens_limit":2000,
 "tasks":{"calendar-boundary":"snapshot-A","export-order":"snapshot-B"}}
```

```sh
python -m software_factory.paired study.json --out plan.jsonl
python - <<'PY'
import json
with open("plan.jsonl") as plan, open("observed.jsonl", "x") as observations:
    for line in plan:
        row = json.loads(line)
        missed = row["arm"] == "baseline" and row["task"] == "export-order"
        row.update(outcome="fail" if missed else "pass", elapsed_ms=1200, tokens=450)
        print(json.dumps(row), file=observations)
PY
python -m software_factory.paired study.json observed.jsonl
```

The fixture produces one factory win and one tie, a gain of 0.5 and a two-sided
sign-test p-value of 1. These artificial results say nothing about agent quality.

## Run a fair trial

1. Freeze the study ID, model version, task IDs, input revisions, independent tests,
   allowed tools, wall-clock and total token limits, repeats and decision rule.
   Use unique IDs across projects. A useful pilot has 12 tasks in two repositories,
   evenly split across fixes, features and refactors. Preserve the generated plan.
2. Run each line in order on a clean copy. The baseline gets one model session.
   The factory gets the same model and total budget across all agents. Alternate
   the starting arm. Reset files and conversation state between attempts. Keep
   grader files and earlier solutions outside the workspace.
3. Have an independent grader record pass only when the hidden behavior, existing
   tests and scope checks all pass. Append outcome (pass, fail, timeout or error),
   elapsed_ms and optional tokens to each original row. Capture failures too.
   Use null for unobserved usage. Do not include private prompts in the data.
4. Compare only complete studies. The tool validates row identity and budgets
   recorded in the plan. The operator enforces resource limits and verifies the
   supplied observations. Missing pairs and duplicate rows stop the analysis.

The gain is the mean across tasks of factory minus baseline pass fractions.
A sign test uses one direction per distinct task and drops ties. With no
discordant tasks its value is null. Related tasks may violate independence.
Report the task mix, repeats and raw counts. Token cost per pass includes failed
attempts and stays null for incomplete usage or zero passes. The p95 is the
nearest-rank observation. Keep aggregate held-back results in the original
benchmark system and do not expose individual held-back answers here.

## Check the token budget

An optional positive integer `tokens_limit` sets the same cap for each attempt in
both arms. For the factory, sum usage across roles in the attempt. A pass at the
limit is valid. A pass above it or without measured usage stops the comparison.
Keep failures even when usage was missing or over budget. The tool checks saved
observations offline. It cannot stop a provider call or enforce billing settings.
Omit the field in both the study and rows to reproduce older uncapped studies.

## Continue from partial observations

Keep the original study file unchanged. If collection stops, run

```sh
python -m software_factory.paired study.json observed.jsonl --remaining --out remaining.jsonl
```

Use a new filename for each export. The optional `--out` works for plans,
remaining trials and JSON or HTML reports. It writes a private temporary file
in the destination directory and links it into place only after writing succeeds.
It requires hard link support and refuses to replace an existing file. A failed
command may leave an older file at the requested path, so check the exit status.

Without `--out`, output goes to stdout. Shell redirection truncates its target
before the command starts and can destroy saved observations. The tool validates
all saved rows first, then prints only missing attempts in the original order.
Recorded failures, timeouts and errors count as completed attempts. An empty
observation file returns the whole plan. A complete file produces no rows.
Reconcile any interrupted work that may have finished without a saved record
before starting a replacement. Append verified observations to the original
results file. Omit `--remaining` for scoring, which still requires all rows.

## Identify a saved study

Preserve the generated `plan_id` on each observation. It covers the complete
study JSON and shuffled assignment, so a changed seed, repeat count or task
list invalidates even a partially collected file. Whitespace and object key
order do not matter. Store changing notes separately. The identifier detects
accidental mismatches. It cannot certify that a trial was run honestly.

Older files lack this identifier. For a complete, entirely untagged study,
verify its original configuration independently, then use
`python -m software_factory.paired study.json observed.jsonl --legacy`.
The report returns a null `plan_id` because the assignment cannot be verified.
Partial legacy files cannot be resumed automatically. Never add a new plan ID
to old observations or combine rows from different plans.

## Read a private comparison offline

After completing the simulated study above, run

```sh
python -m software_factory.paired study.json observed.jsonl --html --out comparison.html
```

Choose a new output filename and check the exit status before opening it.
The self-contained page shows aggregate outcomes, timing, token coverage and
the task-level sign test. Wins and ties count distinct tasks. The table counts
each attempt once as a pass, failure, timeout or error. Pass rates use all
attempts in that arm and show two decimal places so one timeout stays visible
even at 10,000 pairs. The page omits study identifiers, task text, prompts and
model names. Keep the page private because aggregate results can be sensitive.

Set `"simulated": true` in new synthetic studies **before** generating the plan.
The example study names `simulated` and `synthetic` and the model name `fixture`
also trigger the simulation notice, ignoring capitalization and surrounding
whitespace. The JSON report records the same classification in `origin`, either
`"simulated"` or `"unverified"`. This applies to legacy reports too, where
`plan_id` remains null. A matching plan ID cannot prove that a provider ran.
Keep these fields with the metrics when exporting results.
