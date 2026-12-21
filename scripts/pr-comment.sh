#!/usr/bin/env bash
# Used by action.yml: keep one comment on the pull request in step with the diagrams.
set -euo pipefail

if [ -z "$PR" ]; then
  echo "::error::This action only works on pull_request events"
  exit 1
fi

body="$RUNNER_TEMP/noit-comment.md"
if ! "$RUNNER_TEMP/noit/bin/noit-diagram-rollup" check --base "origin/$BASE" >"$body"; then
  cat "$body"
  echo "::error::The diagram check could not run. Does actions/checkout use 'fetch-depth: 0'?"
  exit 1
fi
cat "$body" >>"$GITHUB_STEP_SUMMARY"

marker="<!-- noit-stale-diagrams -->"
stale=false
if grep -qF "$marker" "$body"; then stale=true; fi

sync_comment() {
  local comments="repos/$GITHUB_REPOSITORY/issues/$PR/comments" old
  old=$(gh api --paginate "$comments" --jq \
    ".[] | select(.user.login == \"github-actions[bot]\" and (.body | startswith(\"$marker\"))) | .id") || return 1
  old=${old%%$'\n'*}
  if [ "$stale" = true ] && [ -n "$old" ]; then
    gh api -X PATCH "repos/$GITHUB_REPOSITORY/issues/comments/$old" -F "body=@$body" --silent
  elif [ "$stale" = true ]; then
    gh api "$comments" -F "body=@$body" --silent
  elif [ -n "$old" ]; then
    gh api -X DELETE "repos/$GITHUB_REPOSITORY/issues/comments/$old" --silent
  fi
}

# Pull requests from forks get a read-only token, so the comment is best effort.
if ! sync_comment; then
  echo "::warning::Could not comment on the pull request (needs 'pull-requests: write'). See the job summary."
fi

if [ "$stale" = true ] && [ "$FAIL" = true ]; then
  echo "::error::Some diagrams were left behind. See the job summary."
  exit 1
fi
