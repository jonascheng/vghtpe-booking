#!/bin/bash
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd -P)
TMP=$(mktemp -d "$ROOT/data/test.XXXXXX")
trap 'rm -rf "$TMP"' EXIT

cat > "$TMP/herdr" << 'EOF'
#!/bin/bash
cmd="${1:-}"
sub="${2:-}"
case "$cmd:$sub" in
  agent:get)
    name="${3:-}"
    mode="${FAKE_MODE:-down}"
    if [ "$mode" = "down" ]; then
      echo '{"error":{"code":"agent_not_found","message":"not found"}}' >&2
      exit 1
    elif [ "$mode" = "up_idle" ]; then
      echo "{\"result\":{\"agent\":{\"name\":\"$name\",\"cwd\":\"$FAKE_ROOT/roles/$name\",\"tab_id\":\"w2:t2\",\"agent_status\":\"idle\"}}}"
      exit 0
    elif [ "$mode" = "up_blocked" ]; then
      echo "{\"result\":{\"agent\":{\"name\":\"$name\",\"cwd\":\"$FAKE_ROOT/roles/$name\",\"tab_id\":\"w2:t2\",\"agent_status\":\"blocked\"}}}"
      exit 0
    elif [ "$mode" = "taken" ]; then
      echo "{\"result\":{\"agent\":{\"name\":\"$name\",\"cwd\":\"/other/path\",\"tab_id\":\"w2:t2\",\"agent_status\":\"idle\"}}}"
      exit 0
    fi
    ;;
  tab:create)
    echo '{"result":{"tab":{"tab_id":"w2:t9"},"root_pane":{"pane_id":"w2:p9"}}}'
    exit 0
    ;;
  agent:start)
    start_mode="${FAKE_START:-ok}"
    if [ "$start_mode" = "ok" ]; then
      echo '{"result":{"status":"started"}}'
      exit 0
    elif [ "$start_mode" = "not_ready" ]; then
      echo '{"error":{"code":"agent_not_ready"}}' >&2
      exit 1
    else
      echo '{"error":{"code":"spawn_failed"}}' >&2
      exit 1
    fi
    ;;
  tab:close)
    echo '{"result":{"closed":true}}'
    exit 0
    ;;
esac
exit 0
EOF
chmod +x "$TMP/herdr"

export PATH="$TMP:$PATH"
export HERDR_WORKSPACE_ID="w2"
export FAKE_ROOT="$ROOT"

# 1. up.sh when down -> started
OUT=$(FAKE_MODE=down FAKE_START=ok /bin/bash "$ROOT/bin/up.sh" team-lead)
echo "$OUT" | grep -q "team-lead: started in w2:p9"

# 2. up.sh when already up (idle) -> already up
OUT=$(FAKE_MODE=up_idle /bin/bash "$ROOT/bin/up.sh" team-lead)
echo "$OUT" | grep -q "team-lead: already up (idle)"

# 3. up.sh when already up (blocked) -> exit 1
if OUT=$(FAKE_MODE=up_blocked /bin/bash "$ROOT/bin/up.sh" team-lead); then
  echo "Expected non-zero for blocked" >&2
  exit 1
fi
echo "$OUT" | grep -q "already up (blocked)"

# 4. up.sh when name taken -> exit 1
if OUT=$(FAKE_MODE=taken /bin/bash "$ROOT/bin/up.sh" team-lead); then
  echo "Expected non-zero for taken" >&2
  exit 1
fi
echo "$OUT" | grep -q "name taken by /other/path"

# 5. down.sh when blocked without --force -> exit 1
if OUT=$(FAKE_MODE=up_blocked /bin/bash "$ROOT/bin/down.sh" team-lead); then
  echo "Expected non-zero for down blocked" >&2
  exit 1
fi
echo "$OUT" | grep -q "left running"

# 6. down.sh with --force -> closed
OUT=$(FAKE_MODE=up_blocked /bin/bash "$ROOT/bin/down.sh" --force team-lead)
echo "$OUT" | grep -q "closed tab w2:t2"

# 7. down.sh when already down -> already down
OUT=$(FAKE_MODE=down /bin/bash "$ROOT/bin/down.sh" team-lead)
echo "$OUT" | grep -q "team-lead: already down"

echo "TEST-SCRIPTS-OK"
