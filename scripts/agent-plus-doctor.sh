#!/usr/bin/env sh
set -eu

DOCTOR_ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)

agent_plus_check_manifest() {
  [ "$#" -eq 1 ] || {
    printf '%s\n' 'Usage: agent_plus_check_manifest DIRECTORY' >&2
    return 2
  }
  TARGET_DIR="$1" python3 - <<'PY'
import hashlib
import json
import os
import stat
from pathlib import Path, PurePosixPath

root = Path(os.environ["TARGET_DIR"])
legacy_schema = "agent-plus-install/v1"
current_schema = "agent-plus-install/v2"
legacy_set_id = "agent-plus-releases-0.2.0-0.3.0"
active_chain_set_id = "agent-plus-active-chain-v1"
current_set_id = "agent-plus-security-review-v1"
base_keys = {
    "schema_version",
    "agent_plus_version",
    "profile",
    "source_repository",
    "managed_files",
}
legacy_files = {
    "AGENTS.md",
    "CLAUDE.md",
    "AI_WORKFLOW.md",
    "AI_AGENT_OUTPUT_POLICY.md",
    "ESSENTIAL_WORK_PROTOCOL.md",
    ".cursor/rules/agent-plus-output.mdc",
    ".agent-plus/PROFILE.md",
    ".planning/templates/ESSENTIAL-TASK.md",
    "scripts/ai-context.sh",
    "scripts/anti_loop_guard.py",
    "scripts/interface_consumer_guard.py",
    "scripts/agent-plus-doctor.sh",
    "tests/test_interface_consumer_guard.py",
}
active_chain_files = legacy_files | {
    ".agent-plus/active-chain-example.json",
    "scripts/active_chain_guard.py",
}
managed_sets = {
    legacy_set_id: legacy_files,
    active_chain_set_id: active_chain_files,
    current_set_id: active_chain_files | {
        ".agent-plus/SECURITY.md",
        ".agent-plus/security-defaults.json",
        ".claude/agents/agent-plus-security.md",
        ".codex/agents/agent-plus-security.toml",
        "scripts/web_checks.py",
        "scripts/security_review.py",
    },
}
required_executables = {
    "scripts/ai-context.sh",
    "scripts/agent-plus-doctor.sh",
    "scripts/active_chain_guard.py",
    "scripts/security_review.py",
}

def no_duplicates(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON object key")
        value[key] = item
    return value

agent = root / ".agent-plus"
manifest_path = agent / "install-manifest.json"
for name in ("upgrade-transaction.json", "upgrade-transaction.pending"):
    marker = agent / name
    if marker.exists() or marker.is_symlink():
        raise SystemExit("Pending Agent+ transaction; run recover --target")
if agent.is_symlink() or not agent.is_dir():
    raise SystemExit("Agent+ directory is missing or unsafe")
if manifest_path.is_symlink() or not manifest_path.is_file():
    raise SystemExit("Install manifest is missing or unsafe")
try:
    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates
    )
except (OSError, UnicodeDecodeError, ValueError, RecursionError, OverflowError) as exc:
    raise SystemExit(f"Invalid install manifest: {exc}") from exc
if not isinstance(manifest, dict):
    raise SystemExit("Invalid install manifest")
schema = manifest.get("schema_version")
if schema == legacy_schema:
    if set(manifest) != base_keys:
        raise SystemExit("Unsupported install manifest")
    if manifest.get("agent_plus_version") not in {"0.2.0", "0.3.0"}:
        raise SystemExit("Unsupported legacy install manifest version")
    managed_set_id = legacy_set_id
elif schema == current_schema:
    if set(manifest) != base_keys | {"managed_set_id"}:
        raise SystemExit("Unsupported install manifest")
    managed_set_id = manifest.get("managed_set_id")
    if not isinstance(managed_set_id, str) or managed_set_id not in managed_sets:
        raise SystemExit("Unknown Agent+ managed-set identity")
else:
    raise SystemExit("Unsupported install manifest")
version = manifest.get("agent_plus_version")
if not isinstance(version, str) or not version or any(character.isspace() for character in version):
    raise SystemExit("Invalid Agent+ install version")
if manifest.get("profile") not in {"research", "product", "scouting"}:
    raise SystemExit("Invalid Agent+ install profile")
if manifest.get("source_repository") != "https://github.com/traftonobrien/agent-plus":
    raise SystemExit("Invalid Agent+ source identity")
managed = manifest.get("managed_files")
if not isinstance(managed, dict) or set(managed) != managed_sets[managed_set_id]:
    raise SystemExit("Install manifest managed-file set is not exact")
for relative, expected in managed.items():
    if not isinstance(expected, str):
        raise SystemExit(f"Invalid managed digest: {relative}")
    if len(expected) != 64 or any(character not in "0123456789abcdef" for character in expected):
        raise SystemExit(f"Invalid managed digest: {relative}")
    path = root
    parts = PurePosixPath(relative).parts
    try:
        for index, part in enumerate(parts):
            path /= part
            details = path.lstat()
            if stat.S_ISLNK(details.st_mode):
                raise SystemExit(f"Unsafe or missing managed file: {relative}")
            if index < len(parts) - 1 and not stat.S_ISDIR(details.st_mode):
                raise SystemExit(f"Unsafe or missing managed file: {relative}")
        if not stat.S_ISREG(details.st_mode):
            raise SystemExit(f"Unsafe or missing managed file: {relative}")
        if relative in required_executables and not os.access(path, os.X_OK, effective_ids=True):
            raise SystemExit(f"Managed command is not executable: {relative}")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as exc:
        raise SystemExit(f"Unsafe or missing managed file: {relative}") from exc
    if actual != expected:
        raise SystemExit(f"Managed file drift: {relative}")
PY
}

# This function is also sourced by copied context scripts. Keep the legacy
# verifier in one place so every copied consumer enforces the same contract.
agent_plus_check_legacy_adoption() {
  [ "$#" -eq 1 ] || {
    printf '%s\n' 'Usage: agent_plus_check_legacy_adoption DIRECTORY' >&2
    return 2
  }
  agent_plus_check_manifest "$1"
  TARGET_DIR="$1" python3 - <<'PY'
import json
import os
import stat
import subprocess
from pathlib import Path

root = Path(os.environ["TARGET_DIR"])
agent = root / ".agent-plus"
declaration_path = agent / "legacy-adoption.json"

def no_duplicates(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON object key")
        value[key] = item
    return value

if agent.is_symlink() or not agent.is_dir():
    raise SystemExit("Agent+ legacy adoption directory is not a regular directory")
if declaration_path.is_symlink() or not declaration_path.is_file():
    raise SystemExit("Legacy adoption declaration must be a regular file")
try:
    declaration = json.loads(
        declaration_path.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates
    )
except (OSError, UnicodeDecodeError, ValueError, RecursionError, OverflowError) as exc:
    raise SystemExit(f"Invalid legacy adoption declaration: {exc}") from exc
if not isinstance(declaration, dict):
    raise SystemExit("Invalid legacy adoption declaration")
if set(declaration) != {"schema_version", "mode", "profile", "startup_check_path"}:
    raise SystemExit("Invalid legacy adoption declaration fields")
if declaration.get("schema_version") != "agent-plus-legacy-adoption/v1":
    raise SystemExit("Unsupported legacy adoption declaration")
if declaration.get("mode") != "legacy-adopted":
    raise SystemExit("Invalid legacy adoption mode")
if declaration.get("profile") not in {"research", "product", "scouting"}:
    raise SystemExit("Invalid legacy adoption profile")
if declaration.get("startup_check_path") != ".agent-plus/project-startup-check.sh":
    raise SystemExit("Legacy adoption startup-check path is not fixed")

manifest_path = root / ".agent-plus" / "install-manifest.json"
if manifest_path.is_symlink() or not manifest_path.is_file():
    raise SystemExit("Legacy adoption manifest is missing or unsafe")
try:
    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates
    )
except (OSError, UnicodeDecodeError, ValueError, RecursionError, OverflowError) as exc:
    raise SystemExit(f"Invalid install manifest: {exc}") from exc
if not isinstance(manifest, dict):
    raise SystemExit("Invalid install manifest")
if manifest.get("profile") != declaration["profile"]:
    raise SystemExit("Legacy adoption profile does not match install manifest")

hook = root / ".agent-plus" / "project-startup-check.sh"
try:
    hook_fd = os.open(
        hook,
        os.O_RDONLY
        | os.O_NONBLOCK
        | os.O_NOFOLLOW
        | getattr(os, "O_CLOEXEC", 0),
    )
except OSError as exc:
    raise SystemExit("Legacy adoption requires the fixed project startup check") from exc
try:
    details = os.fstat(hook_fd)
    if not stat.S_ISREG(details.st_mode):
        raise SystemExit("Project startup check must be a regular file")
    if not os.access(hook, os.X_OK, effective_ids=True) or not os.path.samestat(details, hook.lstat()):
        raise SystemExit("Project startup check must be executable")
    try:
        result = subprocess.run(
            ["/bin/sh", f"/dev/fd/{hook_fd}"],
            cwd=root,
            check=False,
            pass_fds=(hook_fd,),
        )
    except OSError as exc:
        raise SystemExit("Cannot execute project startup check") from exc
finally:
    os.close(hook_fd)
if result.returncode != 0:
    raise SystemExit(f"Project startup check failed with exit status {result.returncode}")
PY
}

if [ "${AGENT_PLUS_DOCTOR_SOURCE_ONLY-}" = '1' ]; then
  return 0 2>/dev/null || exit 0
fi

# The canonical checkout routes doctor through the Python lifecycle manager. A
# copied project doctor has no canonical manager beside it and uses the
# standalone checks below.
if [ "${AGENT_PLUS_DOCTOR_FALLBACK-}" != '1' ] && [ -f "$DOCTOR_ROOT_DIR/scripts/agent_plus_manager.py" ] && [ -f "$DOCTOR_ROOT_DIR/bootstrap/base/scripts/ai-context.sh" ]; then
  exec python3 "$DOCTOR_ROOT_DIR/scripts/agent_plus_manager.py" doctor "$@"
fi

usage() {
  printf '%s\n' 'Usage: scripts/agent-plus-doctor.sh --target DIRECTORY [--readiness]'
  exit 2
}

TARGET_DIR=''
READINESS=false
while [ "$#" -gt 0 ]; do
  case "$1" in
    --target) [ "$#" -ge 2 ] || usage; TARGET_DIR=$2; shift 2 ;;
    --readiness) READINESS=true; shift ;;
    *) usage ;;
  esac
done

[ -n "$TARGET_DIR" ] || usage
[ -d "$TARGET_DIR" ] || { printf 'Target directory does not exist: %s\n' "$TARGET_DIR" >&2; exit 1; }
TARGET_DIR=$(CDPATH= cd -- "$TARGET_DIR" && pwd)

# Legacy-adopted projects intentionally do not need initializer-only examples.
# Keep this route strict: the declaration, manifest, managed regular files, and
# required fixed startup seam must all be valid before doctor can pass.
if [ -e "$TARGET_DIR/.agent-plus/legacy-adoption.json" ] || [ -L "$TARGET_DIR/.agent-plus/legacy-adoption.json" ]; then
  if [ "$READINESS" = true ]; then
    agent_plus_check_manifest "$TARGET_DIR"
    "$TARGET_DIR/scripts/ai-context.sh" >/dev/null
  else
    agent_plus_check_legacy_adoption "$TARGET_DIR"
  fi
  printf 'Agent+ doctor: PASS (%s) [legacy-adopted]\n' "$TARGET_DIR"
  exit 0
fi

agent_plus_check_manifest "$TARGET_DIR"

TARGET_DIR="$TARGET_DIR" python3 - <<'PY'
import os
import stat
from pathlib import Path

hook = Path(os.environ["TARGET_DIR"]) / ".agent-plus" / "project-startup-check.sh"
if hook.exists() or hook.is_symlink():
    details = hook.lstat()
    if stat.S_ISLNK(details.st_mode) or not stat.S_ISREG(details.st_mode):
        raise SystemExit("Project startup check must be a regular file")
    if not os.access(hook, os.X_OK, effective_ids=True) or not os.path.samestat(details, hook.lstat()):
        raise SystemExit("Project startup check must be executable")
PY

for file in AGENTS.md CLAUDE.md AI_WORKFLOW.md AI_AGENT_OUTPUT_POLICY.md ESSENTIAL_WORK_PROTOCOL.md .cursor/rules/agent-plus-output.mdc .claude-memory.md .agent-plus/project.yaml .agent-plus/PROFILE.md .agent-plus/PROJECT.md .agent-plus/install-manifest.json .agent-plus/claim-evidence-register.md .agent-plus/engineering-boundaries.json .agent-plus/engineering-closure-example.json .agent-plus/interface-consumer-closure-example.json scripts/anti_loop_guard.py scripts/interface_consumer_guard.py tests/test_interface_consumer_guard.py .planning/PROJECT.md .planning/ROADMAP.md .planning/STATE.md .planning/templates/ESSENTIAL-TASK.md scripts/ai-context.sh; do
  [ -f "$TARGET_DIR/$file" ] || { printf 'Missing required control: %s\n' "$file" >&2; exit 1; }
done

python3 "$TARGET_DIR/scripts/anti_loop_guard.py" \
  --ledger "$TARGET_DIR/.agent-plus/engineering-boundaries.json" \
  --packet "$TARGET_DIR/.agent-plus/engineering-closure-example.json" >/dev/null 2>&1 || {
  printf '%s\n' 'Invalid engineering closure example or engineering boundary ledger.' >&2
  exit 1
}
# This example has two source inputs. Give the real guard only that example's tree.
TARGET_DIR="$TARGET_DIR" python3 - <<'PY'
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(os.environ["TARGET_DIR"])
with tempfile.TemporaryDirectory() as temporary:
    example = Path(temporary)
    for relative in ("scripts/interface_consumer_guard.py", "tests/test_interface_consumer_guard.py"):
        path = example / relative
        path.parent.mkdir()
        shutil.copyfile(root / relative, path)
    result = subprocess.run(
        [sys.executable, str(example / "scripts/interface_consumer_guard.py"), "--root", str(example),
         "--receipt", str(root / ".agent-plus/interface-consumer-closure-example.json")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    if result.returncode:
        raise SystemExit("Invalid interface-consumer closure example")
PY

grep -qE '^Updated: [0-9]{4}-[0-9]{2}-[0-9]{2}$' "$TARGET_DIR/.claude-memory.md" || {
  printf '%s\n' 'Hot memory must contain an ISO Updated date.' >&2
  exit 1
}
grep -qE '^profile: "(research|product|scouting)"$' "$TARGET_DIR/.agent-plus/project.yaml" || {
  printf '%s\n' 'Project profile is missing or invalid.' >&2
  exit 1
}
grep -q '^claim_ceiling:' "$TARGET_DIR/.agent-plus/project.yaml" || {
  printf '%s\n' 'Project claim ceiling is missing.' >&2
  exit 1
}

TARGET_DIR="$TARGET_DIR" python3 - <<'PY'
import json
import os
import re
from pathlib import Path
from string import punctuation

root = Path(os.environ["TARGET_DIR"])
managed = json.loads((root / ".agent-plus/install-manifest.json").read_text())["managed_files"]
sensitive = re.compile(r"/[U]sers/|/[L]ibrary/Application Support/|sk-[A-Za-z0-9]{20,}|AIza[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}")
opening_link = re.compile(r"\]\(\s*")
# Title text may span lines. Consume escaped delimiters as a single unit.
title = r"""(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^()\\])*\))"""
closing_link = re.compile(rf"(?:\s+{title})?\s*\)", re.DOTALL)
# A backslash before ASCII punctuation makes one literal character.
path_token = re.compile(rf"\\[{re.escape(punctuation)}]|.")


def inline_destinations(text):
    # An unfinished title cannot consume links in another paragraph.
    for paragraph in re.split(r"\n[ \t]*\n", text):
        yield from paragraph_destinations(paragraph)


def paragraph_destinations(text):
    next_link = 0
    for opening in opening_link.finditer(text):
        if opening.start() < next_link:
            continue
        end = opening.end()
        angled = text.startswith("<", end)
        if angled:
            end += 1
        depth = 0
        destination = []
        while token := path_token.match(text, end):
            literal = token[0]
            if literal in "<>\r" or (not angled and literal.isspace()):
                break
            if not angled:
                if literal == "(":
                    depth += 1
                elif literal == ")":
                    if depth == 0:
                        break
                    depth -= 1
            destination.append(literal[-1])
            end = token.end()
        if angled:
            if not text.startswith(">", end):
                continue
            end += 1
        elif depth or not destination:
            continue
        closing = closing_link.match(text, end)
        if closing:
            next_link = closing.end()
            yield "".join(destination)


for relative in sorted(managed):
    path = root / relative
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise SystemExit(f"Cannot read managed control: {relative}")
    if sensitive.search(content):
        raise SystemExit(f"Safety scan failed in {relative}: [REDACTED]")
    if path.suffix == ".md":
        for destination in inline_destinations(content):
            target = destination.split('#', 1)[0]
            if target and '://' not in target and not target.startswith('mailto:'):
                if not (path.parent / target).exists():
                    raise SystemExit(f"Broken local link in {relative}: [REDACTED]")
print("Internal Markdown link paths: PASS")
PY

if [ "$READINESS" = true ]; then
  "$TARGET_DIR/scripts/ai-context.sh" >/dev/null
  printf 'AGENT_PLUS_STARTUP_PASS (%s)\n' "$TARGET_DIR"
else
  printf 'AGENT_PLUS_STRUCTURE_PASS (%s); startup not executed. Use --readiness for startup checks.\n' "$TARGET_DIR"
fi
