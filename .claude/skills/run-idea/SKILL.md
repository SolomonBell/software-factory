---
name: run-idea
description: Turns an issue labeled idea into a small finished app on one branch, with hidden tests and one pull request at the end. Use when run-task meets an issue with the idea label, or when asked to build an idea.
---

# Build an idea

This is `/run-task` for an issue with the `idea` label. Everything in that skill
still applies, including its rules, its checks, recording progress and when to
stop. Only the differences are here.

The owner decides twice: on the plan, and on the finished app. In between, every
step goes on the one branch `claude/factory-N`, so nothing waits for a merge.

## Keep the stories hidden

The plan contains stories that act as hidden tests. Give the builder only the
output of `factory plan --step`, never the plan, the stories or the issue. Tell
the builder and the reviewer not to read the issue or its comments. Give the
tester only the output of `factory plan --stories`.

## Steps

1. **Check the idea** as in `/run-task`, and look for earlier work.
2. **Make the plan**, unless you already posted one on the issue. Give the idea, the
   project and a new file path outside the project to the `idea-planner`.
   - `QUESTIONS`: stop as `/run-task` describes.
   - `PLAN`: run `factory plan` on the file. If it isn't valid, send the problems
     back. Then add the `needs-owner` label first, and post the plan as a comment
     after that. In this order, a run that is cut off can't leave a plan that
     looks approved. The comment starts with the plan's title. Below the plan,
     add the line `_End of the plan_`, and after it tell the owner to edit it if they like and to remove
     the label to approve it. Record `needs-owner`, and stop.
3. **Read the approved plan.** Get the plan comment again, because the owner may
   have edited it. Leave out the line `_End of the plan_` and what follows it, save the
   rest outside the project and run `factory plan` on it. Stop if it isn't valid.
4. **Build each step** that has no "Step K is done" comment yet, in order:
   - Give the `builder` the output of `factory plan --step K`. The plan has no sizes,
     so don't choose a lighter model. It names no specialists either: look at
     `factory specialists --root PROJECT_FOLDER` and pick none, one or two for this step, as the `planner`
     would. Use them as `/run-task` says.
   - Check, push and review it as `/run-task` does in its steps 5 to 7. As the
     base for the review, use the last commit of the step before.
   - After `APPROVE`, comment "Step K is done" with the commit.
5. **Test the app** with the `tester` once all steps are done. Give it a copy, and use
   `factory unchanged` afterwards, as `/run-task` does for the reviewer.
   - `PASS`: go on.
   - `FAIL`: give the builder only the part under "Fix", check, push and review
     it, then test again with a new tester. After two rounds of fixes, stop.
6. **Open one pull request** as `/run-task` does, with pictures if the app can be
   seen in a browser. A fix made because of a picture counts as a round of fixes in
   step 5, and needs a new tester too. Under "How it was checked", list
   each story and what the tester saw. Show how to try the app.
