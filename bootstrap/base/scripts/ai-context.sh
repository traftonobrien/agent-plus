#!/usr/bin/env sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
ROOT_DIR="$ROOT_DIR" exec python3 - "$@" <<'PY'
import os
import stat
import subprocess
import sys
from pathlib import Path

root = Path(os.environ["ROOT_DIR"])
agent = root / ".agent-plus"
state_files = (".claude-memory.md", ".planning/STATE.md")
procedures = ("AI_WORKFLOW.md", "ESSENTIAL_WORK_PROTOCOL.md")


def read_document(relative):
    path = root / relative
    if path.parent != root and path.parent.is_symlink():
        raise SystemExit(f"Managed context parent is unsafe: {relative}")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "r", encoding="utf-8") as source:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise OSError("not a regular file")
            if relative not in state_files:
                content = source.read()
                if not content.strip():
                    raise SystemExit(f"Managed context file is empty: {relative}")
                return content

            current = []
            for line in source:
                if line == "## Historical records\n":
                    # Validate the archive's UTF-8 without keeping a second copy in memory.
                    while source.read(65536):
                        pass
                    prefix = "\n" if current else "\n\n"
                    current.append(
                        f"{prefix}Retained history: {relative} under `## Historical records`. "
                        "Read only when relevant.\n"
                    )
                    break
                current.append(line)
            return "".join(current)
    except (OSError, UnicodeError) as exc:
        if relative in procedures:
            raise SystemExit(f"Required procedure missing or unsafe: {relative}") from exc
        raise SystemExit(f"Cannot read managed context: {relative}") from exc


def check_installation(legacy):
    # The copied doctor owns the manifest, legacy declaration and required hook.
    doctor = root / "scripts/agent-plus-doctor.sh"
    check = "agent_plus_check_legacy_adoption" if legacy else "agent_plus_check_manifest"
    result = subprocess.run([
        "/bin/sh", "-ec",
        'AGENT_PLUS_DOCTOR_SOURCE_ONLY=1 . "$0"\n"$2" "$1"',
        str(doctor), str(root), check,
    ])
    if result.returncode:
        raise SystemExit(result.returncode)


def run_startup_hook():
    hook = agent / "project-startup-check.sh"
    try:
        fd = os.open(hook, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except FileNotFoundError:
        return
    except OSError as exc:
        raise SystemExit(f"Cannot securely open project startup check: {exc}") from exc
    try:
        details = os.fstat(fd)
        if not stat.S_ISREG(details.st_mode):
            raise SystemExit("Project startup check must be a regular file")
        if not os.access(hook, os.X_OK, effective_ids=True) or not os.path.samestat(details, hook.lstat()):
            raise SystemExit("Project startup check must be executable")
        result = subprocess.run(["/bin/sh", f"/dev/fd/{fd}"], cwd=root, pass_fds=(fd,))
    finally:
        os.close(fd)
    if result.returncode:
        raise SystemExit(f"Project startup check failed with exit status {result.returncode}")


def workspace_identity():
    git = ["git", "-C", str(root)]
    head = subprocess.run([*git, "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    dirty = subprocess.run([*git, "status", "--porcelain"], capture_output=True)
    if dirty.returncode:
        raise SystemExit("Cannot determine workspace identity: git status failed")
    version = (root / "VERSION").read_text().strip() if (root / "VERSION").is_file() else "unavailable"
    return (f"## Workspace identity\nVERSION={version}; HEAD={head.stdout.strip() or 'unavailable'}; "
            f"dirty={bool(dirty.stdout)}. Version labels do not certify current bytes.\n")


def main():
    arguments = sys.argv[1:]
    if arguments and arguments != ["--instructions-loaded"]:
        print("Usage: ai-context.sh [--instructions-loaded]", file=sys.stderr)
        raise SystemExit(2)

    for name in ("upgrade-transaction.json", "upgrade-transaction.pending"):
        marker = agent / name
        if marker.exists() or marker.is_symlink():
            raise SystemExit("Pending Agent+ transaction; run recover --target")

    for relative in procedures:
        read_document(relative)

    # An opting-in host supplies current instructions. A hook can update them.
    loaded_instructions = read_document("AGENTS.md") if arguments else None

    adoption = agent / "legacy-adoption.json"
    legacy = adoption.exists() or adoption.is_symlink()
    manifest = agent / "install-manifest.json"
    if legacy or manifest.exists() or manifest.is_symlink() or (agent / "project.yaml").is_file():
        check_installation(legacy)
    if legacy:
        legacy = adoption.exists()
    else:
        run_startup_hook()

    # Both startup routes can rewrite procedures after the initial checks.
    for relative in procedures:
        read_document(relative)

    # Buffer the complete packet so a late failure never emits partial instructions.
    packet = []
    for relative in ("AGENTS.md", "AI_AGENT_OUTPUT_POLICY.md", *state_files):
        path = root / relative
        if legacy and relative in state_files and not path.exists() and not path.is_symlink():
            continue
        content = read_document(relative)
        if relative == "AGENTS.md" and loaded_instructions is not None:
            if content == loaded_instructions:
                continue
        packet.append(f"## {relative}\n{content.rstrip()}\n")
    packet.append("## Procedure references\nRead ESSENTIAL_WORK_PROTOCOL.md for implementation and verification. "
                  "Read AI_WORKFLOW.md before model assignment, a formal chain, review, or unattended execution. "
                  "Both remain binding. Read the exact active artifact named above.\n")
    if (root / ".git").exists():
        packet.insert(0, workspace_identity())
    print("\n".join(packet))


main()
PY
