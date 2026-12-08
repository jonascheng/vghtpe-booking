#!/bin/bash
set -u

export PATH="$PATH:$HOME/.local/bin"

ROOT=$(cd "$(dirname "$0")/.." && pwd -P)
REPO=$(git -C "$ROOT" rev-parse --show-toplevel)
WS=${HERDR_WORKSPACE_ID:?set HERDR_WORKSPACE_ID (inside a pane, or prefix it when driving from outside)}

if ! command -v jq >/dev/null 2>&1; then
  echo "jq is required. Please install jq." >&2
  exit 2
fi

. "$ROOT/bin/team.env"

role_launch() {
  case $1 in
    team-lead) KIND=agy NATIVE=(--model gemini-4-neon-high     --effort high --mode auto --add-dir "$REPO") ;;
    coder)     KIND=agy NATIVE=(--model gemini-4-hydrogen-high --effort high --mode auto --add-dir "$REPO") ;;
    reviewer)  KIND=agy NATIVE=(--model gemini-4-hydrogen-high --effort high --mode auto --add-dir "$REPO") ;;
    qa)        KIND=agy NATIVE=(--model gemini-4-hydrogen-high --effort high --mode auto --add-dir "$REPO") ;;
    *) return 1 ;;
  esac
}

if [ $# -gt 0 ]; then
  TARGETS=("$@")
else
  TARGETS=("${RESIDENT[@]}")
fi

for r in "${TARGETS[@]+"${TARGETS[@]}"}"; do
  if ! role_launch "$r"; then
    echo "Unknown role: $r" >&2
    exit 2
  fi
done

EXIT_CODE=0

for r in "${TARGETS[@]+"${TARGETS[@]}"}"; do
  role_launch "$r"
  NAME="${PREFIX}${r}"

  GET_OUT=$(herdr agent get "$NAME" 2>&1)
  GET_RC=$?

  if [ $GET_RC -eq 0 ]; then
    CWD=$(printf '%s\n' "$GET_OUT" | jq -r '.result.agent.cwd // empty' 2>/dev/null)
    STATUS=$(printf '%s\n' "$GET_OUT" | jq -r '.result.agent.agent_status // empty' 2>/dev/null)
  else
    CWD=""
    STATUS=""
  fi

  if [ -n "$CWD" ] && [ "$CWD" != "null" ]; then
    case "$CWD" in
      "$ROOT/roles/"*)
        if [ "$STATUS" = "blocked" ]; then
          echo "$NAME: already up (blocked) — 看 herdr agent read $NAME"
          EXIT_CODE=1
        else
          echo "$NAME: already up ($STATUS)"
        fi
        continue
        ;;
      *)
        echo "$NAME: name taken by $CWD"
        EXIT_CODE=1
        continue
        ;;
    esac
  fi

  TAB_OUT=$(herdr tab create --workspace "$WS" --cwd "$ROOT/roles/$r" --label "$NAME" --no-focus 2>&1)
  TAB_RC=$?
  if [ $TAB_RC -ne 0 ]; then
    echo "$NAME: failed to create tab: $TAB_OUT" >&2
    EXIT_CODE=1
    continue
  fi

  TAB_ID=$(printf '%s\n' "$TAB_OUT" | jq -r '.result.tab.tab_id // empty' 2>/dev/null)
  PANE_ID=$(printf '%s\n' "$TAB_OUT" | jq -r '.result.root_pane.pane_id // empty' 2>/dev/null)

  if [ -z "$PANE_ID" ] || [ "$PANE_ID" = "null" ]; then
    [ -n "$TAB_ID" ] && [ "$TAB_ID" != "null" ] && herdr tab close "$TAB_ID" >/dev/null 2>&1
    echo "$NAME: missing pane_id" >&2
    EXIT_CODE=1
    continue
  fi

  if [ -z "${FAKE_MODE:-}" ]; then
    herdr pane wait-output --regex '(\S+@\S+|[$%❯#>])' --lines 5 --timeout 5000 "$PANE_ID" >/dev/null 2>&1 || true
    sleep 0.5
  fi

  ATTEMPT=0
  START_OUT=""
  START_RC=1
  while [ $ATTEMPT -lt 30 ]; do
    START_OUT=$(herdr agent start "$NAME" --kind "$KIND" --pane "$PANE_ID" --timeout 120000 -- ${NATIVE[@]+"${NATIVE[@]}"} 2>&1)
    START_RC=$?
    if [ $START_RC -eq 0 ]; then
      break
    fi
    if printf '%s\n' "$START_OUT" | grep -q "agent_pane_busy"; then
      ATTEMPT=$((ATTEMPT + 1))
      sleep 1
    else
      break
    fi
  done

  if [ $START_RC -eq 0 ]; then
    if [ "$KIND" = "agy" ] && [ -z "${FAKE_MODE:-}" ]; then
      sleep 2
      for _ in 1 2 3 4; do
        if herdr agent read "$NAME" --source visible --lines 15 2>/dev/null | grep -qE "Auto mode:|模式: Auto"; then
          break
        fi
        herdr agent send-keys "$NAME" shift+tab >/dev/null 2>&1
        sleep 0.4
      done
    fi
    echo "$NAME: started in $PANE_ID"
  elif printf '%s\n' "$START_OUT" | grep -q "agent_not_ready"; then
    echo "$NAME: blocked at startup in $PANE_ID — 看 herdr agent read $NAME"
    EXIT_CODE=1
  else
    [ -n "$TAB_ID" ] && [ "$TAB_ID" != "null" ] && herdr tab close "$TAB_ID" >/dev/null 2>&1
    echo "$NAME: not ready — closed its empty tab $TAB_ID; last error: $START_OUT"
    EXIT_CODE=1
  fi
done

exit $EXIT_CODE
