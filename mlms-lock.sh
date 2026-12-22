#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
TARGET_DIR=${1:-.}
check_only=false
if [ "$#" -eq 2 ] && [ "$2" = --check-runtime ]; then
  check_only=true
elif [ "$#" -lt 3 ] || [ "$2" != -- ]; then
  echo "usage: mlms-lock.sh <app-checkout> -- <command> [args...]" >&2
  exit 2
fi
shift 2
RESOLVED=$("$SCRIPT_DIR/resolve-project.sh" "$TARGET_DIR") || exit $?
MLMS_ROOT=$(printf '%s\n' "$RESOLVED" | sed -n 's/^mlms_root=//p')
[ -n "$MLMS_ROOT" ] || { echo "mlms-lock: resolver returned no MLMS root" >&2; exit 1; }
APP=$(printf '%s\n' "$RESOLVED" | sed -n 's/^application_root=//p')
WORKTREE=$(printf '%s\n' "$RESOLVED" | sed -n 's/^worktree_root=//p')
if [ "$check_only" = false ]; then
  if [ "${MLMS_ROLE:-}" != coordinator ] ||
     { [ "$MLMS_ROOT" = "$APP/.mlms" ] && [ "$WORKTREE" != "$APP" ]; }; then
    echo "mlms-lock: shared updates require MLMS_ROLE=coordinator and the primary checkout" >&2
    exit 1
  fi
fi
LOCK_DIR="$MLMS_ROOT.update-lock"
if [ "$MLMS_ROOT" = "$APP/.mlms" ]; then
  LOCK_DIR="$MLMS_ROOT/.update-lock"
  tracked=$(git -C "$APP" ls-files -- .mlms/orchestration .mlms/executions .mlms.sup .mlms/.update-lock)
  [ -z "$tracked" ] || { echo "mlms-lock: runtime files must be untracked" >&2; exit 1; }
  if [ "$check_only" = true ] || [ "$1" != "$SCRIPT_DIR/init-project-memory.sh" ]; then
    for path in .mlms.sup .mlms/orchestration .mlms/executions .mlms/.update-lock; do
      git -C "$APP" check-ignore -q -- "$path/probe" || {
        echo "mlms-lock: Git must ignore $path. Run init-project-memory.sh in this clone first" >&2
        exit 1
      }
    done
  fi
fi
# The advisory check must never create a directory, acquire a lock or run a command.
if [ "$check_only" = true ]; then
  exit 0
fi
mkdir -p "$MLMS_ROOT"
if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  echo "mlms-lock: update lock already exists at $LOCK_DIR" >&2
  if [ -f "$LOCK_DIR/owner" ]; then
    cat "$LOCK_DIR/owner" >&2
  else
    echo "owner metadata unavailable; inspect lock and remove it manually only after confirming no updater is running" >&2
  fi
  exit 75
fi
printf 'pid=%s\nworktree=%s\n' "$$" "$TARGET_DIR" > "$LOCK_DIR/owner"
cleanup() {
  owner_pid=$(sed -n 's/^pid=//p' "$LOCK_DIR/owner" 2>/dev/null || true)
  if [ "$owner_pid" = "$$" ]; then
    rm -f "$LOCK_DIR/owner"
    rmdir "$LOCK_DIR" 2>/dev/null || true
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
MLMS_LOCKED_ROOT="$MLMS_ROOT" "$@"
