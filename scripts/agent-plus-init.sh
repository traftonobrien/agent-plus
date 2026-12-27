#!/usr/bin/env sh
set -eu

usage() {
  printf '%s\n' 'Usage: scripts/agent-plus-init.sh --target DIRECTORY --profile research|product|scouting --brain-note NOTE [--github-actions]'
  exit 2
}

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TARGET_DIR=''
PROFILE=''
BRAIN_NOTE=''
WITH_GITHUB_ACTIONS=false

while [ "$#" -gt 0 ]; do
  case "$1" in
    --target) [ "$#" -ge 2 ] || usage; TARGET_DIR=$2; shift 2 ;;
    --profile) [ "$#" -ge 2 ] || usage; PROFILE=$2; shift 2 ;;
    --brain-note) [ "$#" -ge 2 ] || usage; BRAIN_NOTE=$2; shift 2 ;;
    --github-actions) WITH_GITHUB_ACTIONS=true; shift ;;
    *) usage ;;
  esac
done

[ -n "$TARGET_DIR" ] && [ -n "$PROFILE" ] && [ -n "$BRAIN_NOTE" ] || usage
[ -d "$TARGET_DIR" ] || { printf 'Target directory does not exist: %s\n' "$TARGET_DIR" >&2; exit 1; }
case "$PROFILE" in research|product|scouting) ;; *) printf 'Unknown profile: %s\n' "$PROFILE" >&2; exit 1;; esac

TARGET_DIR=$(CDPATH= cd -- "$TARGET_DIR" && pwd)
case "$TARGET_DIR" in /|"$HOME") printf 'Refusing broad target: %s\n' "$TARGET_DIR" >&2; exit 1;; esac

for directory in scripts tests .claude .claude/agents .codex .codex/agents; do
  if [ -L "$TARGET_DIR/$directory" ]; then
    printf 'Refusing symlinked target directory: %s\n' "$directory" >&2
    exit 1
  fi
done
if [ "$WITH_GITHUB_ACTIONS" = true ] && {
  [ -L "$TARGET_DIR/.github" ] || [ -L "$TARGET_DIR/.github/workflows" ];
}; then
  printf '%s\n' 'Refusing symlinked GitHub workflow directory.' >&2
  exit 1
fi

for control in AGENTS.md CLAUDE.md AI_WORKFLOW.md AI_AGENT_OUTPUT_POLICY.md ESSENTIAL_WORK_PROTOCOL.md .cursor .claude-memory.md .agent-plus .planning scripts/ai-context.sh scripts/anti_loop_guard.py scripts/interface_consumer_guard.py scripts/agent-plus-doctor.sh tests/test_interface_consumer_guard.py scripts/security_review.py scripts/web_checks.py .claude/agents/agent-plus-security.md .codex/agents/agent-plus-security.toml; do
  if [ -e "$TARGET_DIR/$control" ] || [ -L "$TARGET_DIR/$control" ]; then
    printf 'Refusing to overwrite existing control: %s\n' "$control" >&2
    exit 1
  fi
done

GITHUB_FILES='workflows/agent-plus-doctor.yml workflows/agent-plus-security.yml security-ruleset.json'
if [ "$WITH_GITHUB_ACTIONS" = true ]; then
  for file in $GITHUB_FILES; do
    if [ -e "$TARGET_DIR/.github/$file" ] || [ -L "$TARGET_DIR/.github/$file" ]; then
      printf 'Refusing to overwrite existing GitHub control: .github/%s\n' "$file" >&2
      exit 1
    fi
  done
fi

STAGE_DIR=$(mktemp -d "$TARGET_DIR/.agent-plus-init.XXXXXX")
cleanup() {
  exit_code=$?
  trap - EXIT HUP INT TERM
  rm -rf "$STAGE_DIR"
  exit "$exit_code"
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

# Build every control in a private staging directory. The target is changed only
# after all copies, substitutions, manifest checks, and optional files succeed.
cp -R "$ROOT_DIR/bootstrap/base/." "$STAGE_DIR/"
cp "$ROOT_DIR/bootstrap/profiles/$PROFILE/PROFILE.md" "$STAGE_DIR/.agent-plus/PROFILE.md"
cp "$ROOT_DIR/scripts/agent-plus-doctor.sh" "$STAGE_DIR/scripts/agent-plus-doctor.sh"
chmod +x "$STAGE_DIR/scripts/ai-context.sh" "$STAGE_DIR/scripts/agent-plus-doctor.sh"

TODAY=$(date +%F)
for state_file in "$STAGE_DIR/.claude-memory.md" "$STAGE_DIR/.planning/STATE.md"; do
  sed "s/YYYY-MM-DD/$TODAY/g" "$state_file" > "$state_file.tmp"
  mv "$state_file.tmp" "$state_file"
done

PROJECT_NAME=$(basename "$TARGET_DIR")
PROJECT_NAME="$PROJECT_NAME" PROFILE="$PROFILE" BRAIN_NOTE="$BRAIN_NOTE" \
  python3 - "$STAGE_DIR/.agent-plus/project.yaml" <<'PY'
import json
import os
import sys
from pathlib import Path

path = Path(sys.argv[1])
values = {
    "project_name": os.environ["PROJECT_NAME"],
    "profile": os.environ["PROFILE"],
    "brain_note": os.environ["BRAIN_NOTE"],
    "data_classification": "private",
    "claim_ceiling": "future_prediction",
}
path.write_text(
    "".join(f"{key}: {json.dumps(value, ensure_ascii=False)}\n" for key, value in values.items()),
    encoding="utf-8",
)
PY

python3 "$ROOT_DIR/scripts/agent_plus_manager.py" record \
  --target "$STAGE_DIR" \
  --profile "$PROFILE"

if [ "$WITH_GITHUB_ACTIONS" = true ]; then
  mkdir -p "$STAGE_DIR/.github/workflows"
  for file in $GITHUB_FILES; do
    cp "$ROOT_DIR/bootstrap/github/$file" "$STAGE_DIR/.github/$file"
  done
fi

# Replace the shell so signals sent to the initializer reach the commit process.
exec python3 "$ROOT_DIR/scripts/agent_plus_init_commit.py" "$STAGE_DIR" "$TARGET_DIR" "$PROFILE"
