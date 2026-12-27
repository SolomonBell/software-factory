#!/usr/bin/env bash
# Fails if a commit that is new on main, from BEFORE to AFTER, wasn't put there by merging a
# pull request whose newest commit had passed the check "tests".
# Usage: came_through_a_pull_request.sh BEFORE AFTER
set -euo pipefail
before=$1 after=$2 bad=0

complain() {
  echo "::error::$1"
  bad=1
}

if ! git merge-base --is-ancestor "$before" "$after"; then
  complain "The history of main was rewritten. $before isn't part of it any more"
  before=$after^
fi
for commit in $(git rev-list --first-parent "$before..$after"); do
  head=$(gh api "repos/$GITHUB_REPOSITORY/commits/$commit/pulls" --jq "
    [.[] | select(.merged_at and .base.ref == \"main\" and .merge_commit_sha == \"$commit\")]
    | .[0].head.sha // empty")
  if [ -z "$head" ]; then
    complain "$commit reached main without a pull request"
    continue
  fi
  passed=$(gh api "repos/$GITHUB_REPOSITORY/commits/$head/check-runs?check_name=tests" --jq '
    any(.check_runs[]; .app.slug == "github-actions" and .conclusion == "success")')
  if [ "$passed" != true ]; then
    complain "$commit was merged, but its pull request hadn't passed the tests"
  fi
done
exit $bad
