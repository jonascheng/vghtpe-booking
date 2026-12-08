#!/bin/bash
set -u

DIR=$(cd "$(dirname "$0")" && pwd -P)

"$DIR/down.sh" "$@" || exit $?

ARGS=()
for arg in "$@"; do
  if [ "$arg" != "--force" ]; then
    ARGS[${#ARGS[@]}]="$arg"
  fi
done

exec "$DIR/up.sh" ${ARGS[@]+"${ARGS[@]}"}
