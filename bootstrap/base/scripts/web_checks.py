#!/usr/bin/env python3
"""Check committed web projects using trusted tests and a disposable copy of tracked files."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = re.compile(
    r"(?i)(^|/)(package\.json|index\.html?|manage\.py|composer\.json|config\.ru|"
    r"next\.config\.[^/]+|vercel\.json|Dockerfile|app\.py|server\.py|(?:server|index|app)\.[cm]?[jt]s$|routes/|api/|"
    r"[^/]+\.(?:tsx|jsx|vue|svelte|php|html?))"
)
DEPENDENCY = re.compile(
    r"(?i)(^|/)(package(-lock)?\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|"
    r"requirements[^/]*\.txt|pyproject\.toml|poetry\.lock|uv\.lock|Pipfile(\.lock)?|"
    r"composer\.(json|lock)|go\.(mod|sum)|Cargo\.(lock|toml)|Gemfile(\.lock)?|"
    r"pom\.xml|build\.gradle(\.kts)?|[^/]+\.csproj)$"
)
PAYMENT = re.compile(r"payment|checkout|billing|refund|stripe|webhook", re.IGNORECASE)
SECRET = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|(?:gh[pousr]_|sk_live_|github_pat_)[a-zA-Z0-9_]{16,}|"
    rb"AKIA[A-Z0-9]{16}|(?i:\b(?:api[_-]?key|password|access[_-]?token|client[_-]?secret)"
    rb"[\"']?\s*[:=]\s*([\"'])(?!\1)[^\r\n]+?\1)"
)
UNSAFE = re.compile(
    rb"\beval\s*\(|\.innerHTML\s*=(?!=)|\bdangerouslySetInnerHTML\s*=|"
    rb"\b(?:verify|rejectUnauthorized)\s*[:=]\s*(?:false|False)\b"
)
SOURCE = re.compile(r"\.(?:[cm]?[jt]sx?|py|php|html?|vue|svelte)$", re.IGNORECASE)
PERMISSIONS = {"owner", "other", "anonymous", "revoked", "write"}
READINESS = {"auth", "api", "backup", "restore"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "Duplicate field.")
    return dict(pairs)


def git(repo, *args, data=None):
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", *args],
        cwd=repo,
        env={
            "PATH": os.defpath,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_ALLOW_PROTOCOL": "",
        },
        capture_output=True,
        check=False,
        timeout=45,
        input=data,
    )
    require(result.returncode == 0, "Cannot read full local Git history.")
    return result.stdout


def controls(root):
    paths = [root / ".agent-plus" / name for name in ("web.json", "web_tests.py")]
    for path in paths:
        require(
            path.resolve() == path and path.is_file() and path.stat().st_nlink == 1,
            "Missing or linked web.json or web_tests.py. Configure the site checks.",
        )
    config, tests = [path.read_bytes() for path in paths]
    policy = json.loads(config, object_pairs_hook=unique)
    require(
        isinstance(policy, dict)
        and set(policy) in ({"payments", "dependencies"}, {"payments", "dependencies", "combined"})
        and type(policy.get("combined", False)) is bool
        and type(policy["payments"]) is bool
        and policy["dependencies"] in ("npm", "project", "none"),
        "Set payments and dependencies in web.json. Optional combined must be boolean.",
    )
    key = hashlib.sha256(config + b"\0" + tests).hexdigest()
    return policy, tests, key


def run_check(argv, cwd, env, label, *, source=b""):
    try:
        result = subprocess.run(
            argv,
            cwd=cwd,
            env=env,
            input=source,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=120,
            check=False,
        )
        require(result.returncode == 0, "failed")
        return json.loads(result.stdout, object_pairs_hook=unique)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise ValueError(
            f"{label} check failed or unavailable. Inspect privately."
        ) from exc


def exercise(site, policy, tests, paths):
    work = site.parent
    home = work / "home"
    home.mkdir()
    env = {"HOME": str(home), "PATH": os.defpath, "TMPDIR": str(home), "CI": "true"}
    checks = {"permissions": PERMISSIONS, "readiness": READINESS}
    if policy["payments"] or any(PAYMENT.search(name) for name in paths):
        checks["readiness"] = READINESS | {"payments"}
    mode = policy["dependencies"]
    manifests = {name for name in paths if DEPENDENCY.search(name)}
    if mode == "none":
        require(not manifests, "Dependency manifests require a scanner.")
    elif mode == "npm":
        require(
            manifests == {"package.json", "package-lock.json"},
            "Use project audit for mixed or nested dependencies.",
        )
        # Only the two manifests enter the npm working directory. No candidate npm settings.
        audit = work / "audit"
        audit.mkdir()
        for name in manifests:
            (audit / name).write_bytes((site / name).read_bytes())
        manifest = json.loads(
            (audit / "package.json").read_bytes(), object_pairs_hook=unique
        )
        lock = json.loads(
            (audit / "package-lock.json").read_bytes(), object_pairs_hook=unique
        )
        packages = lock.get("packages", {})
        root = packages.get("")
        require(
            lock.get("lockfileVersion") in (2, 3)
            and isinstance(root, dict)
            and isinstance(manifest, dict)
            and not manifest.get("workspaces")
            and all(
                isinstance(entry, dict)
                and entry.get("version")
                and not entry.get("link")
                for path, entry in packages.items()
                if path
            )
            and all(
                root.get(field, {}) == manifest.get(field, {})
                for field in (
                    "dependencies",
                    "devDependencies",
                    "optionalDependencies",
                    "peerDependencies",
                )
            ),
            "Refresh the npm lockfile or use a project scanner.",
        )
        # npm ls tolerates absent optional packages. Any declared install needs a lock entry.
        for path, entry in packages.items():
            prefix = path
            missing = set(entry.get("dependencies", {})) | set(
                entry.get("optionalDependencies", {})
            )
            if not path:
                missing.update(entry.get("devDependencies", {}))
            while missing:
                base = f"{prefix}/node_modules/" if prefix else "node_modules/"
                missing = {name for name in missing if base + name not in packages}
                if not prefix:
                    break
                prefix = prefix.rpartition("/node_modules/")[0]
            require(not missing, "Incomplete npm dependency tree.")
        # npm audit alone can report zero findings for an incomplete tree.
        npm_env = {
            **env,
            "PATH": os.environ["PATH"],
            "NPM_CONFIG_USERCONFIG": os.devnull,
        }
        flags = ["--json", "--ignore-scripts", "--package-lock-only"]
        tree = run_check(
            ["npm", "ls", "--offline", "--all", *flags],
            audit,
            npm_env,
            "npm dependency tree",
        )
        require(
            isinstance(tree, dict) and not tree.get("problems") and "error" not in tree,
            "Incomplete npm dependency tree.",
        )
        npm = run_check(
            ["npm", "audit", *flags],
            audit,
            npm_env,
            "npm audit",
        )
        require(
            npm.get("auditReportVersion") == 2
            and npm["metadata"]["vulnerabilities"]["total"] == 0
            and npm["vulnerabilities"] == {}
            and "error" not in npm,
            "Dependency audit incomplete.",
        )
    else:
        checks["dependencies"] = {"dependencies"}
    # Only a trusted driver with one complete rehearsal can share these observations.
    runs = checks
    if policy.get("combined"):
        runs = {"permissions-readiness": checks["permissions"] | checks["readiness"]}
        if "dependencies" in checks:
            runs["dependencies"] = checks["dependencies"]
    for name, required in runs.items():
        # Feed the pinned bytes anew. No shared driver file or previous group's scratch files.
        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch).resolve()
            checkout = shutil.copytree(site, folder / "site")
            data = run_check(
                [sys.executable, "-I", "-B", "-", name],
                checkout,
                {**env, "HOME": str(folder), "TMPDIR": str(folder)},
                name,
                source=tests,
            )
        require(
            isinstance(data, dict)
            and (data.keys() == required if name == "permissions-readiness" else required <= data.keys())
            and all(x is True for x in data.values()),
            f"Missing or failed {name} checks.",
        )
    evidence = {name: sorted(required) for name, required in checks.items()}
    return {"checks": evidence, "dependency_scan": mode}


def blobs(repo, ids):
    # Bound each response and ignore commit/tree objects listed by rev-list.
    ordered = sorted(ids)
    for start in range(0, len(ordered), 512):
        batch = ordered[start : start + 512]
        info = git(
            repo, "cat-file", "--batch-check", data=("\n".join(batch) + "\n").encode()
        ).splitlines()
        pending = []
        total = 0
        for oid, row in zip(batch, info, strict=True):
            name, kind, size = row.decode().split()
            require(name == oid, "Git object mismatch.")
            if kind != "blob":
                require(kind in ("tree", "commit"), "Incomplete history.")
                continue
            require(
                int(size) <= 64 * 1024 * 1024, "Large file needs separate inspection."
            )
            pending.append(oid)
            total += int(size)
            if total >= 16 * 1024 * 1024:
                yield from contents(repo, pending)
                pending = []
                total = 0
        if pending:
            yield from contents(repo, pending)


def contents(repo, ids):
    payload = git(repo, "cat-file", "--batch", data=("\n".join(ids) + "\n").encode())
    pos = 0
    for oid in ids:
        end = payload.index(b"\n", pos)
        name, kind, size = payload[pos:end].decode().split()
        pos = end + 1
        end = pos + int(size)
        require(
            name == oid and kind == "blob" and payload[end : end + 1] == b"\n",
            "Incomplete Git content.",
        )
        yield oid, payload[pos:end]
        pos = end + 1
    require(pos == len(payload), "Unexpected Git output.")


def check(repo, base, *, local=False, approval=None):
    require(
        re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", base), "Use a full base commit ID."
    )
    require(
        git(repo, "rev-parse", "--is-shallow-repository").strip() == b"false",
        "Full history required.",
    )
    head = git(repo, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    git(repo, "merge-base", base, head)
    files = {}
    for entry in git(repo, "ls-tree", "-rz", head).split(b"\0"):
        if entry:
            meta, path = entry.split(b"\t", 1)
            mode, _, oid = meta.decode().split()
            files[path.decode()] = (mode, oid)
    outgoing = git(
        repo,
        "log",
        "--format=",
        "--root",
        "-m",
        "--no-renames",
        "--name-only",
        "-z",
        f"{base}..{head}",
    )
    names = set(files) | {n.decode() for n in outgoing.split(b"\0") if n}
    if (
        local
        and not os.path.lexists(approval)
        and not any(
            os.path.lexists(ROOT / ".agent-plus" / n)
            for n in ("web.json", "web_tests.py")
        )
        and not any(WEB.search(n) for n in names)
    ):
        return None
    messages = git(repo, "log", "--format=%B", "-z", f"{base}..{head}")
    require(
        not SECRET.search(messages)
        and not any(SECRET.search(n.encode()) for n in names),
        "Possible secret in outgoing metadata. Inspect privately.",
    )
    policy, tests, key = controls(ROOT)
    if local:
        require(
            approval
            and approval.resolve() == approval
            and approval.is_file()
            and approval.read_text() == key,
            "Review the local site tests and register their fingerprint first.",
        )
    by_id = {}
    for name, (mode, oid) in files.items():
        require(
            mode in ("100644", "100755"),
            "Linked files and submodules need separate inspection.",
        )
        by_id.setdefault(oid, []).append(name)
    extra = git(repo, "rev-list", "--objects", "--no-object-names", f"{base}..{head}")
    with tempfile.TemporaryDirectory() as tmp:
        site = Path(tmp).resolve() / "site"
        site.mkdir()
        for oid, data in blobs(repo, set(by_id) | set(extra.decode().splitlines())):
            require(
                not SECRET.search(data),
                "Possible secret in tracked or outgoing content. Inspect privately.",
            )
            for name in by_id.get(oid, []):
                require(
                    not SOURCE.search(name) or not UNSAFE.search(data),
                    "Unsafe code pattern. Inspect privately.",
                )
                path = site / name
                require(
                    site in path.resolve().parents
                    and ".." not in Path(name).parts
                    and not Path(name).is_absolute(),
                    "Unsafe filename.",
                )
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as output:
                    output.write(data)
                path.chmod(0o755 if files[name][0] == "100755" else 0o644)
        evidence = exercise(site, policy, tests, files)
    require(
        git(repo, "rev-parse", "HEAD").decode().strip() == head
        and controls(ROOT)[2] == key,
        "Changed during checks.",
    )
    return {"head": head, "base": base, "policy": key, "scan": "passed", **evidence}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--base", required=True)
    args = parser.parse_args()
    try:
        repo = args.repo.resolve(strict=True)
        require(
            repo != ROOT and ROOT not in repo.parents,
            "CI requires separate trusted and candidate checkouts.",
        )
        print(json.dumps(check(repo, args.base), sort_keys=True))
        return 0
    except (
        ValueError,
        TypeError,
        AttributeError,
        KeyError,
        OSError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as exc:
        print(
            "HOLD",
            exc if type(exc) is ValueError else "Cannot verify web checks.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
