from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SECURITY_FILES = {
    ".agent-plus/SECURITY.md",
    ".agent-plus/security-defaults.json",
    ".claude/agents/agent-plus-security.md",
    ".codex/agents/agent-plus-security.toml",
    "scripts/web_checks.py",
    "scripts/security_review.py",
}
MANIFEST = ".agent-plus/install-manifest.json"
JOURNAL = ".agent-plus/upgrade-transaction.json"
PROJECT_SETTINGS = {
    ".codex/config.toml": b'model = "owner-choice"\n',
    ".codex/agents/custom.toml": b'name = "owner-agent"\n',
    ".claude/settings.json": b'{"ownerSetting":true}\n',
    ".claude/agents/custom.md": b"Owner agent\n",
}


class SecurityLifecycleTests(unittest.TestCase):
    def run_cli(self, target, *arguments, expected=0, command=ROOT / "scripts/agent-plus", env=None):
        result = subprocess.run(
            [str(command), *arguments, "--target", str(target)],
            capture_output=True,
            text=True,
            check=False,
            env=env,
            timeout=15,
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def initialize(self, target, profile="product", **options):
        return self.run_cli(target, "init", "--profile", profile, "--brain-note", "Synthetic", **options)

    def manifest(self, target):
        return json.loads((target / MANIFEST).read_bytes())

    def model_v060_installation(self, target):
        self.initialize(target)
        prior = self.manifest(target)
        for relative in SECURITY_FILES:
            (target / relative).unlink()
            del prior["managed_files"][relative]
        for namespace in (".claude", ".codex"):
            (target / namespace / "agents").rmdir()
            (target / namespace).rmdir()
        prior["agent_plus_version"] = "0.6.0"
        prior["managed_set_id"] = "agent-plus-active-chain-v1"
        (target / MANIFEST).write_text(json.dumps(prior, indent=2, sort_keys=True) + "\n")
        return prior

    def write_project_settings(self, target):
        for relative, content in PROJECT_SETTINGS.items():
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)

    def assert_settings_preserved(self, target):
        for relative, expected in PROJECT_SETTINGS.items():
            self.assertEqual((target / relative).read_bytes(), expected, relative)

    def test_review_roles_and_automatic_startup(self):
        base = ROOT / "bootstrap/base"
        for name in ("AGENTS.md", "CLAUDE.md"):
            instructions = (base / name).read_text()
            self.assertIn("automatically dispatch agent-plus-security", instructions)
            self.assertIn("`Before the first edit` section in `.agent-plus/SECURITY.md`", instructions)
            self.assertIn("fresh independent final", instructions)
            self.assertIn("scripts/security_review.py check", instructions)
        codex = (base / ".codex/agents/agent-plus-security.toml").read_text()
        claude = (base / ".claude/agents/agent-plus-security.md").read_text()
        self.assertIn("tools: Read, Grep, Glob\n", claude)
        self.assertEqual(claude.split("---", 2)[2].strip(), codex.split('"""')[1].strip())
        for key in ("shell_tool", "apps", "plugins", "memories", "request_permissions_tool"):
            self.assertIn(f"{key} = false\n", codex)

    def test_all_profiles_install_and_verify_security_files_with_existing_settings(self):
        for profile in ("research", "product", "scouting"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as directory:
                target = Path(directory)
                self.write_project_settings(target)
                self.initialize(target, profile)
                receipt = self.manifest(target)
                self.assertEqual(receipt["agent_plus_version"], (ROOT / "VERSION").read_text().strip())
                self.assertEqual(receipt["profile"], profile)
                self.assertEqual(receipt["managed_set_id"], "agent-plus-security-review-v1")
                self.assertEqual(len(receipt["managed_files"]), 21)
                self.assertTrue(SECURITY_FILES <= receipt["managed_files"].keys())
                self.assertTrue(PROJECT_SETTINGS.keys().isdisjoint(receipt["managed_files"]))
                for relative in SECURITY_FILES:
                    expected = (ROOT / "bootstrap/base" / relative).read_bytes()
                    self.assertEqual((target / relative).read_bytes(), expected, relative)
                    self.assertEqual(receipt["managed_files"][relative], hashlib.sha256(expected).hexdigest())
                self.assertIn("AGENT_PLUS_CURRENT", self.run_cli(target, "status"))
                self.assertIn("AGENT_PLUS_STARTUP_PASS", self.run_cli(target, "doctor", "--readiness"))
                self.assertIn("AGENT_PLUS_STRUCTURE_PASS", self.run_cli(
                    target, command=target / "scripts/agent-plus-doctor.sh",
                ))
                before = (target / MANIFEST).read_bytes()
                self.initialize(target, profile, expected=1)
                self.assertEqual((target / MANIFEST).read_bytes(), before)
                self.assert_settings_preserved(target)

    def test_upgrade_from_060_creates_missing_parents_and_preserves_existing_settings(self):
        for settings in (False, True):
            with self.subTest(settings=settings), tempfile.TemporaryDirectory() as directory:
                target = Path(directory)
                prior = self.model_v060_installation(target)
                if settings:
                    self.write_project_settings(target)
                self.assertIn("UPDATE_AVAILABLE", self.run_cli(target, "status", expected=3))
                self.run_cli(target, "doctor")
                self.run_cli(target, "upgrade")
                installed = self.manifest(target)
                self.assertEqual(installed["managed_files"].keys() - prior["managed_files"].keys(), SECURITY_FILES)
                before = (target / MANIFEST).read_bytes()
                self.run_cli(target, "upgrade")
                self.assertEqual((target / MANIFEST).read_bytes(), before)
                self.run_cli(target, "doctor", "--readiness")
                self.assertIn("AGENT_PLUS_CURRENT", self.run_cli(target, "status"))
                if settings:
                    self.assert_settings_preserved(target)
                else:
                    self.assertFalse((target / ".codex/config.toml").exists())

    def test_failed_upgrade_removes_new_files_and_restores_prior_manifest(self):
        spec = importlib.util.spec_from_file_location(
            "security_lifecycle_manager", ROOT / "scripts/agent_plus_manager.py",
        )
        manager = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(manager)

        def fail_at_manifest(*arguments):
            if arguments[5].relative == MANIFEST:
                raise manager.ManagerError("injected manifest publication failure")
            return replace(*arguments)

        replace = manager._replace_for_upgrade
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            prior = self.model_v060_installation(target)
            self.write_project_settings(target)
            files = {*prior["managed_files"], MANIFEST}
            before = {name: (target / name).read_bytes() for name in files}
            with (
                patch.object(manager, "_replace_for_upgrade", side_effect=fail_at_manifest),
                self.assertRaisesRegex(manager.ManagerError, "recover --target"),
            ):
                manager.upgrade(target)
            self.assertTrue((target / JOURNAL).is_file())
            self.assertTrue(all((target / name).is_file() for name in SECURITY_FILES))
            self.run_cli(target, "recover")
            self.assertEqual({name: (target / name).read_bytes() for name in files}, before)
            self.assertFalse((target / JOURNAL).exists())
            self.assertTrue(all(not (target / name).exists() for name in SECURITY_FILES))
            self.assert_settings_preserved(target)
            self.run_cli(target, "doctor", "--readiness")
            self.run_cli(target, "upgrade")

    def test_security_drift_blocks_status_doctor_and_upgrade(self):
        for relative in sorted(SECURITY_FILES):
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as directory:
                target = Path(directory)
                self.initialize(target)
                path = target / relative
                if relative == "scripts/security_review.py":
                    path.chmod(0o644)
                else:
                    path.write_text("owner change\n")
                self.assertIn(relative, self.run_cli(target, "status", expected=1))
                self.assertIn(relative, self.run_cli(target, "doctor", expected=1))
                self.assertIn(relative, self.run_cli(target, "upgrade", expected=1))
                self.assertFalse((target / JOURNAL).exists())

    def test_security_namespace_symlinks_fail_before_init_or_upgrade_writes(self):
        for operation in ("init", "upgrade"):
            with self.subTest(operation=operation), tempfile.TemporaryDirectory() as directory:
                base = Path(directory)
                target = base / "project"
                target.mkdir()
                outside = base / "outside"
                outside.mkdir()
                sentinel = outside / "owner.txt"
                sentinel.write_bytes(b"owner state")
                if operation == "upgrade":
                    self.model_v060_installation(target)
                namespace = target / ".codex"
                namespace.mkdir()
                (namespace / "agents").symlink_to(outside, target_is_directory=True)
                if operation == "init":
                    self.assertIn(".codex/agents", self.initialize(target, expected=1))
                    self.assertFalse((target / MANIFEST).exists())
                else:
                    before = (target / MANIFEST).read_bytes()
                    self.assertIn("destination parent agents", self.run_cli(target, "upgrade", expected=1))
                    self.assertEqual((target / MANIFEST).read_bytes(), before)
                    self.assertFalse((target / JOURNAL).exists())
                self.assertEqual(list(outside.iterdir()), [sentinel])
                self.assertEqual(sentinel.read_bytes(), b"owner state")

    def test_init_rejects_collision_during_publication_and_preserves_owner_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            target.mkdir()
            self.write_project_settings(target)
            harness = target.parent / "sitecustomize.py"
            harness.write_text(
                "import os, sys\n"
                "from pathlib import Path\n"
                "if Path(sys.argv[0]).name == 'agent_plus_init_commit.py':\n"
                "    original = os.link\n"
                "    def collide(source, name, **kwargs):\n"
                "        if name == 'agent-plus-security.toml':\n"
                "            owner = Path(sys.argv[2]) / '.codex/agents' / name\n"
                "            owner.write_text('owner collision')\n"
                "        return original(source, name, **kwargs)\n"
                "    os.link = collide\n"
            )
            output = self.initialize(
                target, expected=1, env={**os.environ, "PYTHONPATH": str(harness.parent)},
            )
            self.assertIn("already exists", output)
            self.assert_settings_preserved(target)
            collision = target / ".codex/agents/agent-plus-security.toml"
            self.assertEqual(collision.read_text(), "owner collision")
            remaining = {path.relative_to(target).as_posix() for path in target.rglob("*") if path.is_file()}
            self.assertEqual(remaining, {*PROJECT_SETTINGS, collision.relative_to(target).as_posix()})
            collision.unlink()
            self.initialize(target)
            self.assert_settings_preserved(target)


if __name__ == "__main__":
    unittest.main()
