#!/usr/bin/env python3
"""Local independent review receipts. Use only trusted project controls and local Git."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import runpy
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RISKS = ("LOW", "MODERATE", "HIGH", "CRITICAL")
ALLOW = ("PASS", "PASS WITH NOTES")
FIELDS = {
    "maker": "",
    "reviewer": "",
    "risk": "",
    "verdict": "",
    "summary": "",
    "evidence": [],
    "findings": [],
    "follow_up": [],
}
OPERATIONS = ("prepare-pr", "push", "open", "update", "incoming")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "Duplicate JSON key.")
    return dict(pairs)


def read(path):
    require(
        path.resolve() == path and path.is_file() and path.stat().st_nlink == 1,
        "Missing, linked or pending review input.",
    )
    data = path.read_bytes()
    require(data.strip(), "Empty review input.")
    return data


def parse(data):
    return json.loads(data, object_pairs_hook=unique)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False).encode()


def write(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def text(value):
    return isinstance(value, str) and value.strip().casefold() not in (
        "",
        "todo",
        "tbd",
        "unknown",
        "n/a",
        "...",
    )


def strings(values):
    return isinstance(values, list) and values and all(map(text, values)) and len(set(values)) == len(values)


def project_path(value):
    require(
        text(value) and not Path(value).is_absolute() and ".." not in Path(value).parts,
        "Expected a project-relative path.",
    )
    path = ROOT / value
    require(path.resolve() == path, "Linked project input.")
    return path


def settings():
    files = [
        "scripts/security_review.py",
        "scripts/web_checks.py",
        ".agent-plus/SECURITY.md",
        ".agent-plus/security-defaults.json",
        ".codex/agents/agent-plus-security.toml",
        ".claude/agents/agent-plus-security.md",
        "AGENTS.md",
        "CLAUDE.md",
        "AI_WORKFLOW.md",
    ]
    for name in (".agent-plus/web.json", ".agent-plus/web_tests.py"):
        if os.path.lexists(ROOT / name):
            files.append(name)
    inputs = {name: read(project_path(name)) for name in files}
    cfg = parse(inputs[".agent-plus/security-defaults.json"])
    local = ".agent-plus/security.json"
    if os.path.lexists(ROOT / local):
        inputs[local] = read(project_path(local))
        overrides = parse(inputs[local])
        require(isinstance(overrides, dict) and overrides.keys() <= cfg.keys(), "Invalid project adapter.")
        cfg.update(overrides)
    for key in ("protected", "guides", "operations", "required"):
        require(strings(cfg[key]), "Invalid adapter list.")
    require(set(cfg["operations"]) <= set(OPERATIONS), "Invalid operation.")
    require(
        text(cfg["base"]) and cfg["base"].startswith(("refs/heads/", "refs/remotes/")),
        "Use a full local base reference.",
    )
    catalog = cfg["catalog"]
    require(
        isinstance(catalog, dict)
        and len(catalog) >= 4
        and all(map(text, catalog))
        and all(map(text, catalog.values()))
        and set(cfg["required"]) <= catalog.keys(),
        "Invalid catalog.",
    )
    require(isinstance(cfg["rules"], list) and cfg["rules"], "Missing risk rules.")
    for rule in cfg["rules"]:
        require(isinstance(rule, list) and len(rule) == 3, "Invalid risk rule.")
        level, pattern, group = rule
        require(
            level in RISKS and text(pattern) and strings(group) and set(group) <= catalog.keys(),
            "Invalid risk or case group.",
        )
        re.compile(pattern, re.IGNORECASE)
    paths = cfg["final_only_paths"]
    require(paths == [] or strings(paths), "Use a list of approved static files.")
    for name in cfg["guides"]:
        inputs[name] = read(project_path(name))
    repo = project_path(cfg["repository"])
    require(text(cfg["archive"]), "Missing archive.")
    archive = Path(cfg["archive"]).expanduser()
    require(
        archive.is_absolute()
        and archive.resolve() == archive
        and archive != repo
        and repo not in archive.parents,
        "Use an unlinked absolute archive outside the checkout.",
    )
    identity = digest(encode([str(ROOT), str(repo)]))
    return cfg, repo, archive / identity, digest(encode({k: digest(v) for k, v in inputs.items()}))


def git(repo, *args, stdin=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_OPTIONAL_LOCKS="0",
        GIT_NO_LAZY_FETCH="1",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_TERMINAL_PROMPT="0",
        GIT_ALLOW_PROTOCOL="",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
    )
    result = subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", *args],
        cwd=repo,
        env=env,
        input=stdin,
        check=False,
        capture_output=True,
        timeout=30,
    )
    require(result.returncode == 0, "Cannot verify local Git history, checkout or base.")
    return result.stdout.decode().rstrip("\n")


def final_only_candidate(cfg, repo, files, commits, start, risk):
    # This only establishes eligibility for review. The reviewer judges meaning and effects.
    if risk or len(files) != 1 or files[0] not in cfg["final_only_paths"]:
        return False
    name = files[0]
    if name in cfg["guides"] or not re.fullmatch(
        r"README[.]md|docs/(?:[\w-]+/)*[\w-]+[.](?:md|txt)|(?:[\w-]+/)*[\w-]+[.]module[.]css", name
    ):
        return False
    if re.search(r"agent|claude|policy|rules|workflow|security|permission|template|generated|vendor", name, re.IGNORECASE):
        return False
    # Bind each edit to its single parent. Git adds summary rows for
    # creations, deletions and mode changes. Binary rows have no line counts.
    rows = git(
        repo, "diff-tree", "--stdin", "--root", "-r", "-m", "--format=%H:%P",
        "--no-renames", "--no-ext-diff", "--no-textconv", "--numstat", "--summary",
        stdin=("\n".join(commits) + "\n").encode(),
    ).splitlines()
    expected = []
    parent = start
    for commit in commits:
        expected.extend([f"{commit}:{parent}", f"1\t1\t{name}"])
        parent = commit
    return (
        [row for row in rows if row] == expected
        and git(repo, "ls-tree", commits[-1], "--", name).startswith("100644 blob ")
    )


def snapshot(config):
    cfg, repo, archive, policy = config

    def run(*args, **kwargs):
        return git(repo, *args, **kwargs)

    require(Path(run("rev-parse", "--show-toplevel")).resolve() == repo, "Unexpected checkout.")
    flags = run("ls-files", "-v", "-z").split("\0")
    require(
        all(row.startswith("H ") for row in flags if row),
        "Resolve hidden index flags or conflicts before review.",
    )
    ref = run("symbolic-ref", "HEAD")
    require(ref.startswith("refs/heads/"), "Use a named feature branch.")
    branch = ref[len("refs/heads/") :]
    require(branch not in cfg["protected"] and ref not in cfg["protected"], "Protected branch.")
    require(run("rev-parse", "--is-shallow-repository") == "false", "Complete history required.")
    require(
        not run("status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none"),
        "Resolve tracked and untracked changes first.",
    )
    run("check-ref-format", cfg["base"])
    head = run("rev-parse", "--verify", "HEAD^{commit}")
    base = run("show-ref", "--verify", "--hash", cfg["base"])
    start = run("merge-base", "--all", base, head)
    require(start and "\n" not in start, "Ambiguous merge base.")
    commits = run("rev-list", "--reverse", f"{base}..{head}").splitlines()
    require(commits, "No outgoing commits.")
    net = run("diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", start, head, "--")
    paths = run(
        "diff-tree",
        "--stdin",
        "--root",
        "-r",
        "-m",
        "--no-commit-id",
        "--name-only",
        "--no-renames",
        "-z",
        stdin=("\n".join(commits) + "\n").encode(),
    )
    files = sorted(set((net + paths).split("\0")) - {""})
    require(files, "No changed paths.")
    risk = 0
    groups = [[case] for case in cfg["required"]]
    for name in files:
        if not name.lower().endswith((".md", ".txt", ".css")):
            risk = max(risk, 1)
        for level, pattern, group in cfg["rules"]:
            if re.search(pattern, name, re.IGNORECASE):
                risk = max(risk, RISKS.index(level))
                if group not in groups:
                    groups.append(group)
    return {
        "worktree": archive.name,
        "branch": branch,
        "head": head,
        "base": base,
        "base_ref": cfg["base"],
        "merge_base": start,
        "files": files,
        "commits": commits,
        "minimum_risk": RISKS[risk],
        "final_only_candidate": final_only_candidate(cfg, repo, files, commits, start, risk),
        "required_groups": groups,
        "policy": policy,
        "validator": digest(read(Path(__file__).resolve())),
    }


def identity(value):
    require(text(value) and re.fullmatch(r"[A-Za-z0-9_./:@+-]+", value), "Invalid session ID.")
    return value.casefold()


def validate_brief(brief, state):
    fields = {"scope", "access", "net", "callers", "ordinary", "denied", "recovery", "skipped"}
    require(
        isinstance(brief, dict)
        and set(brief) == fields | {"makers", "planner", "changes"}
        and all(text(brief[k]) for k in fields),
        "Supply the complete redacted brief.",
    )
    require(strings(brief["makers"]), "List all maker and repair sessions.")
    makers = set(map(identity, brief["makers"]))
    if brief["planner"] is None:
        require(state["final_only_candidate"], "Planning required. Reassess scope before continuing.")
    else:
        require(identity(brief["planner"]) not in makers, "Use a separate planning reviewer.")
    changes = brief["changes"]
    require(
        isinstance(changes, dict)
        and set(changes) == set(state["commits"])
        and all(map(text, changes.values())),
        "Supply evidence for every outgoing commit.",
    )


def validate(data, request, reviewer, catalog):
    require(isinstance(data, dict) and set(data) == set(request) | set(FIELDS), "Invalid response fields.")
    require(all(encode(data[k]) == encode(v) for k, v in request.items()), "Request mismatch.")
    brief = request["brief"]
    require(data["maker"] == brief["makers"][0] and text(data["summary"]), "Identify maker and result.")
    excluded = set(map(identity, brief["makers"]))
    if brief["planner"] is not None:
        excluded.add(identity(brief["planner"]))
    require(
        identity(reviewer) not in excluded and reviewer == data["reviewer"], "Independent dispatch required."
    )
    risk, verdict = data["risk"], data["verdict"]
    require(risk in RISKS and RISKS.index(risk) >= RISKS.index(request["minimum_risk"]), "Invalid risk.")
    require(verdict in ALLOW + ("HOLD", "BLOCK"), "Unknown verdict.")
    for field in ("findings", "follow_up"):
        require(isinstance(data[field], list) and all(map(text, data[field])), "Invalid findings or notes.")
    require(isinstance(data["evidence"], list), "Evidence must be a list.")
    seen = set()
    for row in data["evidence"]:
        require(
            isinstance(row, dict) and set(row) == {"case", "result", "detail"} and text(row["detail"]),
            "Each case needs a result and observed detail.",
        )
        case = row["case"]
        require(text(case) and case in catalog and case not in seen, "Unknown or duplicate case.")
        seen.add(case)
        require(row["result"] in ("PASS", "FAIL", "SKIP", "PENDING"), "Unknown case result.")
        require(verdict not in ALLOW or row["result"] == "PASS", "Incomplete evidence.")
    if verdict in ALLOW:
        require(brief["planner"] is not None or risk == "LOW", "Risk increased. Obtain planning review.")
        require(brief["skipped"] == "none", "Resolve skipped checks.")
        require(not data["findings"], "Unresolved findings cannot pass.")
        require(bool(data["follow_up"]) == (verdict == "PASS WITH NOTES"), "Check nonblocking notes.")
        require(all(seen.intersection(g) for g in request["required_groups"]), "Missing case group.")
        require(len(seen) > RISKS.index(risk), "Insufficient distinct cases.")
    else:
        require(data["findings"], "Record the reason for HOLD or BLOCK.")


def now():
    return datetime.now(timezone.utc).isoformat()


def current(archive, *, replacing=False):
    pointer = parse(read(archive / "CURRENT"))
    key = pointer["review_id"]
    require(re.fullmatch("[a-f0-9]{32}", key), "Invalid review ID.")
    folder = archive / key
    require(
        folder.resolve() == folder and (replacing or not os.path.lexists(folder / "superseded")),
        "Linked or superseded review.",
    )
    raw = read(folder / "request.json")
    require(digest(raw) == pointer["sha256"], "Changed request.")
    request = parse(raw)
    require(request["review_id"] == key, "Wrong review.")
    return folder, request


def prepare(archive, state, brief):
    key = uuid.uuid4().hex
    folder = archive / key
    folder.mkdir()
    request = dict(state, review_id=key, prepared_at=now(), brief=brief)
    raw = encode(request)
    write(folder / "request.json", raw)
    pointer = folder / "pointer"
    write(pointer, encode({"review_id": key, "sha256": digest(raw)}))
    if os.path.lexists(archive / "CURRENT"):
        previous, _ = current(archive, replacing=True)
        if not os.path.lexists(previous / "superseded"):
            write(previous / "superseded", key.encode())
    pointer.replace(archive / "CURRENT")
    return request


def report(raw, request, reviewer, catalog):
    data = parse(raw)
    if isinstance(data, dict) and set(data) == set(FIELDS) | {"review_id", "head"}:
        data = {**request, **data}
    validate(data, request, reviewer, catalog)
    return data


def run(args):
    config = settings()
    cfg, repo, archive, _ = config
    web = runpy.run_path(str(ROOT / "scripts/web_checks.py"))
    approval = archive / "web-approval"
    if args.action == "web-policy":
        print(web["controls"](ROOT)[2])
        return 0
    if args.action == "policy":
        print(json.dumps(cfg, indent=2))
        return 0
    if args.action == "inspect":
        print(json.dumps(dict(snapshot(config), catalog=cfg["catalog"]), indent=2))
        return 0
    if args.action == "check":
        require(args.operation in cfg["operations"], "Operation outside approved policy.")
    raw = sys.stdin.buffer.read() if args.action in ("prepare", "record") else None
    require(archive.resolve() == archive, "Linked archive.")
    if args.action in ("prepare", "web-register"):
        archive.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(
        archive.is_dir() and archive.stat().st_uid == os.getuid() and archive.stat().st_mode & 0o077 == 0,
        "Missing or nonprivate archive.",
    )
    fd = os.open(archive, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if args.action == "web-register":
            key = web["controls"](ROOT)[2]
            require(args.fingerprint == key, "Web test fingerprint changed.")
            tmp = archive / uuid.uuid4().hex
            write(tmp, key.encode())
            tmp.replace(approval)
            print("Web tests registered for this checkout.")
            return 0
        state = snapshot(config)
        if args.action == "prepare":
            brief = parse(raw)
            validate_brief(brief, state)
        if args.action in ("prepare", "check", "web"):
            result = web["check"](repo, state["base"], local=True, approval=approval)
            if args.action == "web":
                require(result is not None, "Configure the web checks first.")
                require(state == snapshot(settings()), "State changed during web checks.")
                print(json.dumps(result, sort_keys=True))
                return 0
            if result:
                require(result["head"] == state["head"], "Web checks ran on a different revision.")
                state["web"] = result
        if args.action == "prepare":
            request = prepare(archive, state, brief)
        folder, request = current(archive)
        if args.action == "record" and "web" in request:
            state["web"] = request["web"]
        expected = dict(
            state, review_id=request["review_id"], prepared_at=request["prepared_at"], brief=request["brief"]
        )
        require(encode(request) == encode(expected), "Stale review. Prepare again.")
        validate_brief(request["brief"], state)
        if args.action == "check" and args.operation == "incoming":
            require(request["brief"]["planner"] is not None, "Incoming work requires planning review.")
        if args.action == "record":
            report(raw, request, args.reviewer, cfg["catalog"])
            # Reserve a fresh session once per worktree, including after a negative verdict.
            require(not os.path.lexists(folder / "report.json"), "Already recorded.")
            reviewers = archive / "sessions"
            reviewers.mkdir(exist_ok=True)
            require(reviewers.resolve() == reviewers, "Linked session directory.")
            write(reviewers / digest(identity(args.reviewer).encode()), request["review_id"].encode())
            write(folder / "report.json", raw)
            write(
                folder / "receipt.json",
                encode(
                    {
                        "recorded_at": now(),
                        "sha256": digest(raw),
                        "reviewer": args.reviewer,
                        "request": digest(encode(request)),
                    }
                ),
            )
        if args.action != "prepare":
            saved = read(folder / "report.json")
            stamp = parse(read(folder / "receipt.json"))
            require(
                stamp["sha256"] == digest(saved)
                and stamp["request"] == digest(encode(request))
                and text(stamp["recorded_at"]),
                "Receipt mismatch.",
            )
            token = digest(identity(stamp["reviewer"]).encode())
            require(
                read(archive / "sessions" / token) == request["review_id"].encode(),
                "Missing independent session record.",
            )
            data = report(saved, request, stamp["reviewer"], cfg["catalog"])
        require(
            current(archive) == (folder, request)
            and {k: v for k, v in state.items() if k != "web"} == snapshot(settings()),
            "State changed during review.",
        )
        if args.action == "prepare":
            print(json.dumps(dict(request, **FIELDS), indent=2))
            return 0
        print(
            data["verdict"],
            data["risk"],
            state["head"],
            "review",
            request["review_id"],
            args.operation if args.action == "check" else "recorded",
        )
        return 0 if data["verdict"] in ALLOW else 1
    finally:
        os.close(fd)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = cli.add_subparsers(dest="action", required=True)
    actions.add_parser("web-policy")
    actions.add_parser("web-register").add_argument("fingerprint")
    actions.add_parser("web")
    actions.add_parser("policy")
    actions.add_parser("inspect")
    actions.add_parser("prepare")
    actions.add_parser("record").add_argument("reviewer")
    actions.add_parser("check").add_argument("operation", choices=OPERATIONS)
    os.umask(0o077)
    return run(cli.parse_args())


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        ValueError,
        KeyError,
        AttributeError,
        TypeError,
        OSError,
        RuntimeError,
        re.error,
        subprocess.SubprocessError,
    ) as exc:
        print(
            "HOLD",
            exc if type(exc) is ValueError else "Invalid or unavailable review state.",
            file=sys.stderr,
        )
        sys.exit(2)
