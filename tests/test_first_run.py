"""Exercise the first chat entry points in clean folders with no user state."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(target, action, *args):
    return subprocess.run(
        [str(ROOT / "scripts/agent-plus"), action, "--target", str(target), *args],
        cwd=ROOT, check=True, text=True, capture_output=True, timeout=30,
    ).stdout


class FirstRunTests(unittest.TestCase):
    def test_quick_start_routes_new_projects_to_init(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        quick = readme.split("## Quick start\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("scripts/agent-plus init", quick)
        self.assertIn("(docs/first-run.md#start-a-scratch-project)", quick)
        self.assertIn("scripts/ai-context.sh", quick)
        self.assertNotIn("command above", quick)
        guide = (ROOT / "docs/first-run.md").read_text(encoding="utf-8")
        setup = guide.split("## Start a scratch project\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn('scripts/agent-plus init --target "$project"', setup)
        self.assertNotIn("scripts/agent-plus adopt", setup)

    def test_demo_preserves_the_callers_workspace_and_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-O", str(ROOT / "examples/first_build.py")],
                env=dict(os.environ, HOME=tmp, USERPROFILE=tmp), cwd=tmp,
                capture_output=True, text=True, check=True, timeout=30,
            )
            self.assertEqual(list(Path(tmp).iterdir()), [])
            rows = [
                " ".join(line.split()) for line in result.stdout.splitlines()
                if line.startswith("Outing ") and " pitches)" in line
            ]
            empty = "Outing B (0 pitches) No sample"
            self.assertEqual(rows, [
                "Outing A (10 pitches) Fastballs 6/10 (60%), sliders 4/10 (40%)",
                empty,
                "Outing A (10 pitches) Fastballs 5/10 (50%), sliders 5/10 (50%)",
                empty,
            ])
            self.assertIn("Retained outing B", result.stdout)
            self.assertNotRegex(result.stdout + result.stderr, r"[0-9a-f]{32}")

    def test_fresh_projects_route_to_their_own_practice_task(self):
        for profile, title in (
            ("product", "Build a pitch mix card"),
            ("research", "Plan a pitch mix comparison"),
            ("scouting", "Write an observation note"),
        ):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / "first project"
                target.mkdir()

                run(target, "init", "--profile", profile, "--brain-note", "Practice/First build")
                self.assertIn("AGENT_PLUS_CURRENT", run(target, "status"))
                self.assertIn("AGENT_PLUS_STARTUP_PASS", run(target, "doctor", "--readiness"))
                self.assertIn(".agent-plus/PROFILE.md", (target / "AGENTS.md").read_text())
                local = target / ".agent-plus"
                self.assertIn(title, (local / "PROFILE.md").read_text())
                self.assertIn("Unconfirmed", (local / "PROJECT.md").read_text())
