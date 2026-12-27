import json
import os
import re
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = (
    "workflows/agent-plus-doctor.yml",
    "workflows/agent-plus-security.yml",
    "security-ruleset.json",
)
WORKFLOW = ROOT / "bootstrap/github" / ASSETS[1]


def initialize(repo, *args):
    return subprocess.run(
        ["sh", str(ROOT / "scripts/agent-plus-init.sh"), "--target", str(repo),
         "--profile", "product", "--brain-note", "Synthetic", *args],
        capture_output=True, text=True, check=False, timeout=20,
    )


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Synthetic", "-c",
         "user.email=test@example.com", "-c", "commit.gpgsign=false", *args],
        capture_output=True, text=True, check=True, timeout=20,
    ).stdout.strip()


class GitHubSecurityTests(unittest.TestCase):
    def security_job(self, workflow):
        # Match the canonical workflow's indentation without adding a YAML dependency.
        jobs = re.search(r"(?m)^jobs:\n((?:^  .*\n|\n)+)", workflow)
        self.assertIsNotNone(jobs, "Missing workflow jobs")
        job = re.search(r"(?m)^  security:\n((?:^    .*\n|\n)+)", jobs[1])
        self.assertIsNotNone(job, "Missing jobs.security")
        return job[1]

    def test_installs_github_assets_only_when_requested(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            for options in ((), ("--github-actions",)):
                with self.subTest(options=options):
                    repo = workspace / ("opt-in" if options else "default")
                    workflows = repo / ".github/workflows"
                    workflows.mkdir(parents=True)
                    owner_workflow = workflows / "owner.yml"
                    owner_workflow.write_text("owner workflow")
                    result = initialize(repo, *options)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(owner_workflow.read_text(), "owner workflow")
                    for asset in ASSETS:
                        installed = repo / ".github" / asset
                        self.assertEqual(installed.exists(), bool(options), asset)
                        if options:
                            self.assertEqual(
                                installed.read_bytes(), (ROOT / "bootstrap/github" / asset).read_bytes()
                            )

    def test_github_collisions_preserve_owner_files_and_prevent_partial_install(self):
        for asset in ASSETS:
            for kind in ("file", "directory", "dangling symlink"):
                with self.subTest(asset=asset, kind=kind), tempfile.TemporaryDirectory() as directory:
                    repo = Path(directory)
                    path = repo / ".github" / asset
                    path.parent.mkdir(parents=True)
                    if kind == "file":
                        path.write_text("owner file")
                    elif kind == "directory":
                        path.mkdir()
                        (path / "owner.txt").write_text("owner directory")
                    else:
                        path.symlink_to("missing-owner-target")
                    before = sorted(repo.rglob("*"))
                    result = initialize(repo, "--github-actions")
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(f".github/{asset}", result.stderr)
                    self.assertEqual(sorted(repo.rglob("*")), before)
                    if kind == "file":
                        self.assertEqual(path.read_text(), "owner file")
                    elif kind == "directory":
                        self.assertEqual((path / "owner.txt").read_text(), "owner directory")
                    else:
                        self.assertEqual(path.readlink(), Path("missing-owner-target"))

    def test_workflow_and_ruleset_agree_on_required_job_and_trigger_boundaries(self):
        workflow = WORKFLOW.read_text()
        job = self.security_job(workflow)
        self.assertIn("on:\n  pull_request:\n  merge_group:\n    types: [checks_requested]\n", workflow)
        self.assertIn("permissions:\n  contents: read\n", workflow)
        self.assertNotIn("secrets.", workflow)
        self.assertIn("github.event.pull_request.base.sha || github.event.merge_group.base_sha", job)
        self.assertIn("CANDIDATE_SHA: ${{ github.sha }}", job)
        self.assertIn("ref: ${{ env.BASE_SHA }}\n          path: trusted", job)
        self.assertIn("ref: ${{ env.CANDIDATE_SHA }}\n          path: candidate\n          fetch-depth: 0", job)
        self.assertEqual(job.count("persist-credentials: false"), 2)
        ruleset = json.loads((ROOT / "bootstrap/github" / ASSETS[2]).read_text())
        rules = {rule["type"]: rule["parameters"] for rule in ruleset["rules"]}
        context = rules["required_status_checks"]["required_status_checks"][0]["context"]
        self.assertEqual(re.findall(r"(?m)^    name: (.+)$", job), [context])
        self.assertEqual(ruleset["enforcement"], "disabled")
        self.assertEqual(ruleset["bypass_actors"], [])
        self.assertTrue(rules["pull_request"]["require_code_owner_review"])
        self.assertTrue(rules["pull_request"]["dismiss_stale_reviews_on_push"])

    def test_checks_only_run_from_exact_base_with_clean_environment(self):
        job = self.security_job(WORKFLOW.read_text())
        step = re.search(
            r"(?m)^      - name: Run checks from trusted base\n"
            r"(?:^        .*\n)*?^        run: \|\n((?:^          .*\n|\n)+)",
            job,
        )
        self.assertIsNotNone(step, "Missing trusted base check step in jobs.security")
        script = textwrap.dedent(step[1])
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            candidate = workspace / "candidate"
            candidate.mkdir()
            git(candidate, "init", "-q", "-b", "main")
            (candidate / "scripts").mkdir()
            (candidate / ".agent-plus").mkdir()
            (candidate / ".agent-plus/web.json").write_text("{}\n")
            (candidate / ".agent-plus/web_tests.py").write_text("# trusted driver\n")
            checker = candidate / "scripts/web_checks.py"
            checker.write_text(textwrap.dedent(r"""
                import os
                import sys
                from pathlib import Path

                assert sys.flags.isolated and sys.dont_write_bytecode
                assert "SYNTHETIC_SENTINEL" not in os.environ
                assert "GITHUB_EVENT_NAME" not in os.environ
                assert "BASE_SHA" not in os.environ
                assert os.environ["PATH"] == "/usr/bin:/bin:/usr/local/bin"
                assert not any(Path(os.environ["HOME"]).iterdir())
                assert sys.argv[1:4] == ["--repo", "candidate", "--base"]
                assert Path("candidate/scripts/web_checks.py").read_text() == "# proposed checker\n"
                print(f"checked {sys.argv[4]}")
                """))
            git(candidate, "add", ".")
            git(candidate, "commit", "-qm", "trusted base")
            base_sha = git(candidate, "rev-parse", "HEAD")
            git(workspace, "clone", "-q", str(candidate), "trusted")
            git(candidate, "switch", "-qc", "feature")
            checker.write_text("# proposed checker\n")
            git(candidate, "commit", "-qam", "proposed change")
            git(candidate, "switch", "-q", "main")
            git(candidate, "merge", "--no-ff", "-qm", "proposed merge", "feature")
            for event in ("pull_request", "merge_group"):
                with self.subTest(event=event):
                    if event == "merge_group":
                        git(candidate, "commit", "--allow-empty", "-qm", "further queued change")
                    result = subprocess.run(
                        ["bash", "-e", "-o", "pipefail", "-c", script], cwd=workspace,
                        env={**os.environ, "BASE_SHA": base_sha,
                             "CANDIDATE_SHA": git(candidate, "rev-parse", "HEAD"),
                             "GITHUB_EVENT_NAME": event, "SYNTHETIC_SENTINEL": "cleared"},
                        capture_output=True, text=True, check=False, timeout=20,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.strip(), f"checked {base_sha}")
            rejected = subprocess.run(
                ["bash", "-e", "-o", "pipefail", "-c", script], cwd=workspace,
                env={**os.environ, "BASE_SHA": base_sha, "CANDIDATE_SHA": base_sha},
                capture_output=True, text=True, check=False, timeout=20,
            )
            self.assertNotEqual(rejected.returncode, 0)
            self.assertEqual(rejected.stdout, "")


if __name__ == "__main__":
    unittest.main()
