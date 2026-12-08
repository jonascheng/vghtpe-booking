#!/bin/bash
set -u

export PATH="$PATH:$HOME/.local/bin"

ROOT=$(cd "$(dirname "$0")/.." && pwd -P)

if ! command -v jq >/dev/null 2>&1; then
  echo "jq is required. Please install jq." >&2
  exit 2
fi

. "$ROOT/bin/team.env"

FORCE=0
if [ "${1:-}" = "--force" ]; then
  FORCE=1
  shift
fi

if [ $# -gt 0 ]; then
  TARGETS=("$@")
else
  TARGETS=("${RESIDENT[@]}")
fi

EXIT_CODE=0

for r in "${TARGETS[@]+"${TARGETS[@]}"}"; do
  NAME="${PREFIX}${r}"

  GET_OUT=$(herdr agent get "$NAME" 2>&1)
  GET_RC=$?
  if [ $GET_RC -ne 0 ]; then
    echo "$NAME: already down"
    continue
  fi

  TAB_ID=$(printf '%s\n' "$GET_OUT" | jq -r '.result.agent.tab_id // empty' 2>/dev/null)
  STATUS=$(printf '%s\n' "$GET_OUT" | jq -r '.result.agent.agent_status // empty' 2>/dev/null)

  if [ -z "$TAB_ID" ] || [ "$TAB_ID" = "null" ]; then
    echo "$NAME: missing tab_id" >&2
    EXIT_CODE=1
    continue
  fi

  if [ $FORCE -eq 0 ] && { [ "$STATUS" = "working" ] || [ "$STATUS" = "blocked" ]; }; then
    echo "$NAME: $STATUS — left running (use --force to close anyway)"
    EXIT_CODE=1
    continue
  fi

  if herdr tab close "$TAB_ID" >/dev/null 2>&1; then
    echo "$NAME: closed tab $TAB_ID"
  else
    echo "$NAME: failed to close tab $TAB_ID" >&2
    EXIT_CODE=1
  fi
done

exit $EXIT_CODE
