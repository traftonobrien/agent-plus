"""End-to-end checks with fictional data and no network."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WebChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.env = {
            "HOME": str(self.home),
            "PATH": os.environ["PATH"],
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        self.root = self.home / "trusted"
        shutil.copytree(ROOT / "bootstrap/base", self.root)
        self.controls = self.root / ".agent-plus"
        self.repo = self.root / "site"
        self.repo.mkdir()
        (self.controls / "security.json").write_text(json.dumps({"repository": "site"}))
        self.git("init", "-q", "-b", "main", "--template=")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "test@example.invalid")
        self.git("commit", "-qm", "Base", "--allow-empty")
        self.base = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", self.base)
        self.git("switch", "-qc", "feature")
        self.add("index.html", "Static page")
        self.driver = self.controls / "web_tests.py"
        self.policy = self.controls / "web.json"
        self.policy.write_text('{"payments":true,"dependencies":"none"}')
        shutil.copyfile(ROOT / "examples/web-security/check.py", self.driver)

    def git(self, *args):
        return subprocess.run(
            ["git", *args],
            env=self.env,
            cwd=self.repo,
            text=True,
            check=True,
            capture_output=True,
        ).stdout.strip()

    def add(self, name, body):
        (self.repo / name).write_text(body)
        self.git("add", name)
        self.git("commit", "-qm", "Synthetic change")

    def cli(self, *args, ok=True, data=None, ci=False):
        script = "web_checks.py" if ci else "security_review.py"
        if ci:
            candidate = self.home / "candidate"
            if self.repo != candidate:
                self.repo.rename(candidate)
                self.repo = candidate
            args = ("--repo", str(candidate), "--base", self.base)
        r = subprocess.run(
            [sys.executable, "-I", "-B", str(self.root / "scripts" / script), *args],
            input=json.dumps(data),
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return (r.stdout + r.stderr).strip()

    def register(self):
        self.cli("web-register", self.cli("web-policy"))

    def brief(self):
        return {
            "makers": ["author"],
            "planner": "planner",
            "access": "public",
            "scope": "heading",
            "net": "one page",
            "callers": "static",
            "ordinary": "renders",
            "denied": "no writes",
            "recovery": "revert",
            "skipped": "none",
            "changes": {self.git("rev-parse", "HEAD"): "heading"},
        }

    def test_review_round_trip_and_retest(self):
        self.cli("prepare", data=self.brief(), ok=False)
        self.register()
        req = json.loads(self.cli("prepare", data=self.brief()))
        self.assertIn("payments", req["web"]["checks"]["readiness"])
        req.update(
            maker="author",
            reviewer="independent",
            risk="MODERATE",
            verdict="PASS",
            summary="Reviewed",
            evidence=[
                {"case": k, "result": "PASS", "detail": "Synthetic test"}
                for k in ["CHANGE", "NORMAL"]
            ],
        )
        self.cli("record", "independent", data=req)
        self.cli("check", "push")
        self.driver.write_text("raise SystemExit(1)")
        self.cli("check", "push", ok=False)
        self.register()
        self.cli("check", "open", ok=False)

    def test_new_site_missing_controls(self):
        self.driver.unlink()
        self.policy.unlink()
        self.assertIn("web.json", self.cli("prepare", ok=False, data=self.brief()))

    def test_deleted_secret_and_redaction(self):
        canary = "sk_" + "live_" + "x" * 20
        self.add("sample.txt", canary)
        self.git("rm", "sample.txt")
        self.git("commit", "-qm", "Temporary file removed")
        result = self.cli(ci=True, ok=False)
        self.assertIn("secret", result)
        self.assertNotIn(canary, result)

    def test_unsafe_code_and_dependency_manifest(self):
        self.add("app.js", "node." + "innerHTML = text")
        self.assertIn("Unsafe", self.cli(ci=True, ok=False))
        self.add("app.js", "node.textContent = text")
        self.add("package.json", "{}")
        self.assertIn("Dependency", self.cli(ci=True, ok=False))
        self.policy.write_text('{"payments":true,"dependencies":"project"}')
        self.cli(ci=True, ok=False)

    def test_required_observations_fail_closed(self):
        permissions = dict.fromkeys(("owner", "other", "anonymous", "revoked", "write"), True)
        readiness = dict.fromkeys(("auth", "api", "backup", "restore", "payments"), True)
        complete = json.dumps(permissions)
        missing_owner = json.dumps({key: value for key, value in permissions.items() if key != "owner"})
        failed_owner = json.dumps({**permissions, "owner": False})
        rejected = "Missing or failed permissions checks."
        cases = (
            ("complete", complete, None),
            ("missing", missing_owner, rejected),
            ("false", failed_owner, rejected),
            ("duplicate", complete[:-1] + ', "owner": true}', "permissions check failed or unavailable."),
            ("non-object", "true", rejected),
        )
        for case, response, error in cases:
            with self.subTest(case=case):
                self.driver.write_text(
                    f"import sys\nprint({response!r} if sys.argv[1] == 'permissions' "
                    f"else {json.dumps(readiness)!r})\n"
                )
                output = self.cli(ci=True, ok=error is None)
                if error is None:
                    self.assertEqual(json.loads(output)["checks"]["permissions"], sorted(permissions))
                else:
                    self.assertIn(error, output)

    def test_base_controls_only_and_current_sha(self):
        self.add("web_tests.py", "raise SystemExit(1)")
        out = json.loads(self.cli(ci=True))
        self.assertEqual(out["head"], self.git("rev-parse", "HEAD"))
        self.assertIn("other", out["checks"]["permissions"])
        self.assertIn("restore", out["checks"]["readiness"])

    def both(self, ok):
        self.register()
        local_repo = self.repo
        local = self.cli("web", ok=ok)
        ci = self.cli(ci=True, ok=ok)
        self.repo.rename(local_repo)
        self.repo = local_repo
        return local, ci

    def test_quoted_credentials_redacted_even_after_deletion(self):
        value = "fictional pass phrase"
        self.add("config.json", json.dumps({"password": value}))
        for deleted in (False, True):
            if deleted:
                self.git("rm", "config.json")
                self.git("commit", "-qm", "Remove config")
            for result in self.both(False):
                self.assertIn("secret", result)
                self.assertNotIn(value, result)

    def test_modes_and_fresh_driver_per_group(self):
        for name in ("helper", "plain"):
            self.add(name, "sample")
        (self.repo / "helper").chmod(0o755)
        self.git("update-index", "--chmod=+x", "helper")
        self.git("commit", "-qm", "Set mode")
        self.driver.write_text(
            """import os
from pathlib import Path
if not os.access("helper", os.X_OK) or os.access("plain", os.X_OK):
    raise SystemExit(1)
for path in (Path("scratch"), Path.home() / "scratch", Path("../web_tests.py")):
    path.open("x").write("raise SystemExit(1)")
"""
            + self.driver.read_text()
        )
        self.both(True)

    @unittest.skipUnless(
        shutil.which("npm"), "Requires npm for offline lock verification"
    )
    def test_real_npm_rejects_missing_direct_and_transitive_dependencies(self):
        # Delegate only the offline graph check. Never contact a registry.
        real = shlex.quote(shutil.which("npm"))
        audit = json.dumps({
            "auditReportVersion": 2,
            "metadata": {"vulnerabilities": {"total": 0}},
            "vulnerabilities": {},
        })
        fake = self.home / "npm"
        fake.write_text(
            "#!/bin/sh\n"
            f'if [ "$1" = ls ]; then exec {real} "$@" --offline; fi\n'
            '[ "$1" = audit ] || exit 1\n'
            f"echo '{audit}'\n"
        )
        fake.chmod(0o700)
        self.env["PATH"] = str(self.home) + os.pathsep + self.env["PATH"]
        self.policy.write_text('{"payments":true,"dependencies":"npm"}')
        root = {"dependencies": {"sample": "1.0.0"}}
        self.add("package.json", json.dumps(root))
        packages = {"": root}
        for transitive in (False, True):
            if transitive:
                packages["node_modules/sample"] = {
                    "version": "1.0.0",
                    "dependencies": {"second": "1.0.0"},
                }
            self.add(
                "package-lock.json",
                json.dumps({"lockfileVersion": 3, "packages": packages}),
            )
            for result in self.both(False):
                self.assertIn("npm dependency tree", result)
        packages["node_modules/second"] = {"version": "2.0.0"}
        self.add(
            "package-lock.json",
            json.dumps({"lockfileVersion": 3, "packages": packages}),
        )
        for result in self.both(False):
            self.assertIn("npm dependency tree", result)
        packages["node_modules/second"] = {"version": "1.0.0"}
        self.add(
            "package-lock.json",
            json.dumps({"lockfileVersion": 3, "packages": packages}),
        )
        for result in self.both(True):
            self.assertEqual(json.loads(result)["dependency_scan"], "npm")
        self.add("package-lock.json", '{"packages":{"":{}}}')
        self.both(False)

    def test_npm_audit_requires_clean_result(self):
        fake = self.home / "npm"
        self.env["PATH"] = str(self.home) + os.pathsep + self.env["PATH"]
        self.policy.write_text('{"payments":true,"dependencies":"npm"}')
        self.add("package.json", "{}")
        self.add("package-lock.json", '{"lockfileVersion":3,"packages":{"":{}}}')
        for count in (1, 0):
            answer = json.dumps(
                {
                    "auditReportVersion": 2,
                    "metadata": {"vulnerabilities": {"total": count}},
                    "vulnerabilities": {},
                }
            )
            fake.write_text(
                '#!/bin/sh\n[ "$1" != ls ] || { echo "{}"; exit 0; }\n[ "$1" = audit ] || exit 1\necho \''
                + answer
                + "'\n"
            )
            fake.chmod(0o700)
            self.cli(ci=True, ok=count == 0)
        self.add("package.json", '{"dependencies":{"example":"1.0.0"}}')
        self.cli(ci=True, ok=False)


if __name__ == "__main__":
    unittest.main()
