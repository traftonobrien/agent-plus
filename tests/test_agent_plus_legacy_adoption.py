from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
COMMAND = ROOT / "scripts" / "agent-plus"


class AgentPlusLegacyAdoptionTests(unittest.TestCase):
    def run_command(
        self,
        *arguments: str,
        expected: int = 0,
        timeout: float | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return self.run_target_command(
            ROOT, [str(COMMAND), *arguments], expected=expected, timeout=timeout,
        )

    def run_target_command(
        self,
        target: Path,
        command: list[str],
        *,
        expected: int = 0,
        timeout: float | None = None,
        env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        try:
            result = subprocess.run(
                command,
                cwd=target,
                env=env,
                text=True,
                capture_output=True,
                check=False,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            self.fail(f"command exceeded {timeout} seconds: {command}: {exc}")
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def test_canonical_doctor_preserves_relative_target(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "initialized project"
            target.mkdir()
            self.run_command(
                "init", "--target", str(target), "--profile", "research",
                "--brain-note", "Synthetic",
            )
            for cwd, relative in ((target, "."), (target.parent, target.name)):
                with self.subTest(relative=relative):
                    result = self.run_target_command(
                        cwd, [str(COMMAND), "doctor", "--target", relative],
                    )
                    self.assertIn(str(target.resolve()), result.stdout)

    def test_shell_init_ignores_cdpath_for_relative_target(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "project with spaces"
            alternate = root / "alternate" / target.name
            target.mkdir()
            alternate.mkdir(parents=True)
            self.run_target_command(
                root,
                [str(COMMAND), "init", "--target", target.name, "--profile", "research",
                 "--brain-note", "Synthetic"],
                env={**os.environ, "CDPATH": str(alternate.parent)},
            )
            self.assertTrue((target / ".agent-plus/install-manifest.json").is_file())
            self.assertEqual(list(alternate.iterdir()), [])

    def test_copied_doctor_ignores_cdpath_for_relative_target(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "project with spaces"
            alternate = root / "alternate" / target.name
            target.mkdir()
            alternate.mkdir(parents=True)
            self.run_command(
                "init", "--target", str(target), "--profile", "research", "--brain-note", "Synthetic",
            )
            result = self.run_target_command(
                root,
                [str(target / "scripts/agent-plus-doctor.sh"), "--target", target.name],
                env={**os.environ, "CDPATH": str(alternate.parent)},
            )
            self.assertIn(f"AGENT_PLUS_STRUCTURE_PASS ({target.resolve()})", result.stdout)

    def test_shell_commands_print_usage_for_missing_values(self) -> None:
        for flag in ("--target", "--profile", "--brain-note"):
            with self.subTest(flag=flag):
                result = self.run_command("init", flag, expected=2)
                self.assertIn("Usage: scripts/agent-plus-init.sh", result.stdout)
        result = self.run_target_command(
            ROOT, [str(ROOT / "scripts/agent-plus-doctor.sh"), "--target"], expected=2,
            env={**os.environ, "AGENT_PLUS_DOCTOR_FALLBACK": "1"},
        )
        self.assertIn("Usage: scripts/agent-plus-doctor.sh", result.stdout)
        self.assertIn("[--readiness]", result.stdout)

    def test_init_prints_working_doctor_command_for_quoted_target(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "project \"quoted\" and 'sample'"
            target.mkdir()
            result = self.run_command(
                "init", "--target", str(target), "--profile", "research", "--brain-note", "Synthetic",
            )
            next_command = next(line[6:] for line in result.stdout.splitlines() if line.startswith("Next: "))
            doctor = self.run_target_command(root, ["/bin/sh", "-c", next_command])
            self.assertIn(f"AGENT_PLUS_STRUCTURE_PASS ({target.resolve()})", doctor.stdout)

    def test_copied_doctor_checks_titled_local_links_and_balanced_destinations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            self.run_command(
                "init", "--target", str(target), "--profile", "research", "--brain-note", "Synthetic",
            )
            managed = target / "AGENTS.md"
            original = managed.read_text(encoding="utf-8")
            manifest_path = target / ".agent-plus/install-manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            (target / "target(a(b)c)(d).md").write_text("Target.\n", encoding="utf-8")
            (target / "missing(a(b").write_text("A different path.\n", encoding="utf-8")
            (target / "sample (pic).png").touch()
            (target / "open(.md").touch()
            (target / "close).md").touch()
            (target / "balance().md").touch()
            (target / "angle > (part).md").touch()
            (target / "back\\(part.md").touch()
            for link, expected in (
                ('[example](CLAUDE.md "Link title")', 0),
                ('[example](missing.md "Link title")', 1),
                ('[example](target(a(b)c)(d).md#anchor "Link title")', 0),
                ('[example](missing(a(b)c)(d).md#anchor "Link title")', 1),
                ('![example](<sample (pic).png>)', 0),
                (r'[example](missing.md "An \"escaped\" title")', 1),
                ("[example](missing.md 'Two\nlines')", 1),
                (r"[example](missing.md (An \(aside\)))", 1),
                (r'[example](CLAUDE.md "An \"escaped\" title")', 0),
                ('[x](CLAUDE.md "unfinished\n\n[y](missing.md)\n\n")', 1),
                (r'[example](open\(.md)', 0),
                (r'[example](missing\(.md)', 1),
                (r'[example](close\).md)', 0),
                (r'[example](missing\).md)', 1),
                (r'[example](balance\(\).md "Title")', 0),
                (r'[example](<angle \> \(part\).md> "Title")', 0),
                (r'[example](back\\\(part.md)', 0),
            ):
                with self.subTest(link=link):
                    managed.write_text(original + f"\n{link}\n", encoding="utf-8")
                    manifest["managed_files"]["AGENTS.md"] = hashlib.sha256(managed.read_bytes()).hexdigest()
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                    result = self.run_target_command(
                        target, [str(target / "scripts/agent-plus-doctor.sh"), "--target", "."], expected=expected,
                    )
                    if expected:
                        self.assertIn("Broken local link in AGENTS.md: [REDACTED]", result.stderr)
                    else:
                        self.assertIn("Internal Markdown link paths: PASS", result.stdout)

    def make_fifo_hook(self, target: Path) -> None:
        hook = target / ".agent-plus/project-startup-check.sh"
        hook.unlink()
        os.mkfifo(hook)

    def make_context_copies(self, target: Path) -> tuple[Path, Path]:
        canonical = target / "scripts/canonical-ai-context.sh"
        bootstrap = target / "scripts/bootstrap-ai-context.sh"
        shutil.copyfile(ROOT / "scripts/ai-context.sh", canonical)
        shutil.copyfile(ROOT / "bootstrap/base/scripts/ai-context.sh", bootstrap)
        canonical.chmod(0o755)
        bootstrap.chmod(0o755)
        return canonical, bootstrap

    def make_legacy_target(self, temporary: Path) -> Path:
        source = temporary / "initialized source"
        target = temporary / "legacy target with spaces"
        source.mkdir()
        target.mkdir()
        self.run_command(
            "init",
            "--target",
            str(source),
            "--profile",
            "research",
            "--brain-note",
            "Synthetic",
        )
        manifest = json.loads(
            (source / ".agent-plus/install-manifest.json").read_text(encoding="utf-8")
        )
        for relative in manifest["managed_files"]:
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / relative, destination)
        hook = target / ".agent-plus/project-startup-check.sh"
        hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        hook.chmod(0o755)
        (target / ".claude-memory.md").write_text("legacy-memory-sentinel\n", encoding="utf-8")
        (target / ".planning/STATE.md").write_text("legacy-state-sentinel\n", encoding="utf-8")
        (target / "project-owned.txt").write_text("preserve\n", encoding="utf-8")
        return target

    def make_v1_adopted_target(self, temporary: Path) -> Path:
        target = temporary / "v1 adopted target"
        target.mkdir()
        self.run_command(
            "init",
            "--target",
            str(target),
            "--profile",
            "research",
            "--brain-note",
            "Synthetic",
        )
        manifest_path = target / ".agent-plus/install-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for relative in (
            ".agent-plus/active-chain-example.json",
            ".agent-plus/SECURITY.md",
            ".agent-plus/security-defaults.json",
            ".claude/agents/agent-plus-security.md",
            ".codex/agents/agent-plus-security.toml",
            "scripts/web_checks.py",
            "scripts/active_chain_guard.py",
            "scripts/security_review.py",
        ):
            (target / relative).unlink()
            manifest["managed_files"].pop(relative)
        manifest["schema_version"] = "agent-plus-install/v1"
        manifest["agent_plus_version"] = "0.3.0"
        manifest.pop("managed_set_id")
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        (target / ".agent-plus/legacy-adoption.json").write_text(
            json.dumps(
                {
                    "schema_version": "agent-plus-legacy-adoption/v1",
                    "mode": "legacy-adopted",
                    "profile": "research",
                    "startup_check_path": ".agent-plus/project-startup-check.sh",
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        hook = target / ".agent-plus/project-startup-check.sh"
        hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        hook.chmod(0o755)
        return target

    def load_manager(self) -> Any:
        spec = importlib.util.spec_from_file_location(
            "agent_plus_manager_legacy_test", ROOT / "scripts/agent_plus_manager.py"
        )
        if spec is None or spec.loader is None:
            raise AssertionError("Cannot load Agent+ manager")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_exact_adoption_preserves_owned_files_and_runs_fixed_hook_before_context(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = self.make_legacy_target(Path(directory))
            owned_files = [target / name for name in (".claude-memory.md", ".planning/STATE.md")]
            owned_before = [path.read_bytes() for path in owned_files]
            self.run_command("adopt", "--target", str(target), "--profile", "research")
            self.assertEqual([path.read_bytes() for path in owned_files], owned_before)
            declaration = json.loads(
                (target / ".agent-plus/legacy-adoption.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                declaration,
                {
                    "schema_version": "agent-plus-legacy-adoption/v1",
                    "mode": "legacy-adopted",
                    "profile": "research",
                    "startup_check_path": ".agent-plus/project-startup-check.sh",
                },
            )
            hook = target / ".agent-plus/project-startup-check.sh"
            hook.write_text("#!/bin/sh\nprintf 'HOOK_OK\\n'\n", encoding="utf-8")
            hook.chmod(0o755)
            doctor = self.run_command("doctor", "--target", str(target))
            self.assertIn("legacy-adopted", doctor.stdout)
            self.run_command("status", "--target", str(target))
            context = subprocess.run(
                [str(target / "scripts/ai-context.sh")],
                cwd=target,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(context.returncode, 0, context.stderr)
            self.assertTrue(context.stdout.startswith("HOOK_OK\n## AGENTS.md"))
            self.assertIn("## .claude-memory.md", context.stdout)
            self.assertIn("legacy-memory-sentinel", context.stdout)
            self.assertIn("## .planning/STATE.md", context.stdout)
            self.assertIn("legacy-state-sentinel", context.stdout)
            self.assertEqual((target / "project-owned.txt").read_text(), "preserve\n")
            self.assertFalse((target / ".agent-plus/project.yaml").exists())

    def test_doctor_requires_hook_exit_zero_in_canonical_and_copied_routes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = self.make_legacy_target(Path(directory))
            self.run_command("adopt", "--target", str(target), "--profile", "research")
            hook = target / ".agent-plus/project-startup-check.sh"
            hook.write_text("#!/bin/sh\nexit 7\n", encoding="utf-8")
            hook.chmod(0o755)
            canonical = self.run_command("doctor", "--target", str(target), expected=1)
            self.assertIn("exit status 7", canonical.stderr)
            copied = subprocess.run(
                [str(target / "scripts/agent-plus-doctor.sh"), "--target", str(target)],
                cwd=target,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(copied.returncode, 1, copied.stdout + copied.stderr)
            self.assertIn("exit status 7", copied.stderr)
            context = subprocess.run(
                [str(target / "scripts/ai-context.sh")],
                cwd=target,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(context.returncode, 1, context.stdout + context.stderr)
            self.assertNotIn("## AGENTS.md", context.stdout)

    def test_legacy_context_safely_omits_absent_memory_and_state(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = self.make_legacy_target(Path(directory))
            (target / ".claude-memory.md").unlink()
            (target / ".planning/STATE.md").unlink()
            self.run_command("adopt", "--target", str(target), "--profile", "research")
            context = subprocess.run(
                [str(target / "scripts/ai-context.sh")],
                cwd=target,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(context.returncode, 0, context.stderr)
            self.assertNotIn("## .claude-memory.md", context.stdout)
            self.assertNotIn("## .planning/STATE.md", context.stdout)

    def test_divergent_managed_bytes_do_not_create_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = self.make_legacy_target(Path(directory))
            with (target / "AGENTS.md").open("a", encoding="utf-8") as handle:
                handle.write("drift\n")
            result = self.run_command(
                "adopt", "--target", str(target), "--profile", "research", expected=1
            )
            self.assertIn("managed bytes differ", result.stderr)
            self.assertFalse((target / ".agent-plus/install-manifest.json").exists())

    def test_symlink_startup_check_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = self.make_legacy_target(Path(directory))
            agent = target / ".agent-plus"
            (agent / "outside.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            (agent / "project-startup-check.sh").unlink()
            (agent / "project-startup-check.sh").symlink_to(agent / "outside.sh")
            result = self.run_command(
                "adopt", "--target", str(target), "--profile", "research", expected=1
            )
            self.assertIn("Unsafe optional target file", result.stderr)
            self.assertFalse((target / ".agent-plus/install-manifest.json").exists())

    def test_missing_startup_check_blocks_adoption(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = self.make_legacy_target(Path(directory))
            (target / ".agent-plus/project-startup-check.sh").unlink()
            result = self.run_command(
                "adopt", "--target", str(target), "--profile", "research", expected=1
            )
            self.assertIn("requires the fixed project startup check", result.stderr)
            self.assertFalse((target / ".agent-plus/install-manifest.json").exists())

    def test_upgrade_preserves_adoption_declaration_and_startup_seam(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = self.make_legacy_target(Path(directory))
            self.run_command("adopt", "--target", str(target), "--profile", "research")
            declaration_before = (target / ".agent-plus/legacy-adoption.json").read_bytes()
            hook_before = (target / ".agent-plus/project-startup-check.sh").read_bytes()
            self.run_command("upgrade", "--target", str(target))
            self.assertEqual(
                (target / ".agent-plus/legacy-adoption.json").read_bytes(), declaration_before
            )
            self.assertEqual((target / ".agent-plus/project-startup-check.sh").read_bytes(), hook_before)
            self.run_command("doctor", "--target", str(target))
            self.run_command("status", "--target", str(target))

    def test_v1_legacy_adoption_upgrades_to_current_managed_set(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = self.make_v1_adopted_target(Path(directory))
            declaration_before = (target / ".agent-plus/legacy-adoption.json").read_bytes()
            hook_before = (target / ".agent-plus/project-startup-check.sh").read_bytes()
            status = self.run_command("status", "--target", str(target), expected=3)
            self.assertIn("UPDATE_AVAILABLE", status.stdout)
            self.run_command("doctor", "--target", str(target))
            self.run_command("upgrade", "--target", str(target))
            self.assertEqual(
                (target / ".agent-plus/legacy-adoption.json").read_bytes(), declaration_before
            )
            self.assertEqual((target / ".agent-plus/project-startup-check.sh").read_bytes(), hook_before)
            manifest = json.loads(
                (target / ".agent-plus/install-manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["schema_version"], "agent-plus-install/v2")
            self.assertEqual(manifest["managed_set_id"], "agent-plus-security-review-v1")
            self.assertTrue((target / "scripts/active_chain_guard.py").is_file())
            self.assertTrue((target / ".agent-plus/active-chain-example.json").is_file())
            for relative in (
                "scripts/ai-context.sh",
                "scripts/agent-plus-doctor.sh",
                "scripts/active_chain_guard.py",
            ):
                self.assertTrue((target / relative).stat().st_mode & 0o111, relative)
            copied_doctor = self.run_target_command(
                target,
                [str(target / "scripts/agent-plus-doctor.sh"), "--target", str(target)],
            )
            self.assertIn("legacy-adopted", copied_doctor.stdout)
            self.run_command("doctor", "--target", str(target))
            self.run_command("status", "--target", str(target))

    def test_audit_doctor_readiness_uses_actual_context_once(self) -> None:
        for adopted in (False, True):
            with self.subTest(adopted=adopted), tempfile.TemporaryDirectory() as directory:
                if adopted:
                    root = self.make_legacy_target(Path(directory))
                    self.run_command("adopt", "--target", str(root), "--profile", "research")
                else:
                    root = Path(directory)
                    self.run_command("init", "--target", str(root), "--profile", "research", "--brain-note", "Synthetic")
                hook = root / ".agent-plus/project-startup-check.sh"
                hook.write_text("#!/bin/sh\nprintf x >> hook-count\n")
                hook.chmod(0o755)
                agent = root / ".agent-plus"
                count = root / "hook-count"
                state = root / ".planning/STATE.md"
                control = root / "AGENTS.md"
                original_state = state.read_bytes()
                original_control = control.read_bytes()
                for fault in ("healthy", "upgrade-transaction.json", "upgrade-transaction.pending", "drift", "unreadable"):
                    if fault.startswith("upgrade-"):
                        (agent / fault).touch()
                    elif fault == "drift":
                        control.write_bytes(original_control + b"changed")
                    elif fault == "unreadable":
                        state.write_bytes(b"\xff")
                    routes = [
                        (("startup",), [str(root / "scripts/ai-context.sh")], True),
                        *((("canonical" if driver.parent.parent == ROOT else "copied", readiness),
                           [str(driver), "--target", str(root), *(["--readiness"] if readiness else [])], readiness)
                          for driver in (ROOT / "scripts/agent-plus-doctor.sh", root / "scripts/agent-plus-doctor.sh")
                          for readiness in (False, True)),
                    ]
                    for route, command, startup in routes:
                        with self.subTest(route=route, fault=fault):
                            count.unlink(missing_ok=True)
                            result = subprocess.run(command, cwd=root, capture_output=True, timeout=8, check=False)
                            executes = (adopted or startup) and fault in {"healthy", "unreadable"}
                            self.assertEqual(count.read_bytes() if count.exists() else b"", b"x" if executes else b"")
                            passes = fault == "healthy" or (fault == "unreadable" and not startup)
                            self.assertEqual(result.returncode == 0, passes, result.stderr)
                            if not passes:
                                self.assertNotIn(b"## AGENTS.md", result.stdout)
                    if fault.startswith("upgrade-"):
                        (agent / fault).unlink()
                    state.write_bytes(original_state)
                    control.write_bytes(original_control)

    def test_reset_permissions_agree_with_current_user_execution(self) -> None:
        for installation in ("initialized", "adopted", "v1-adopted"):
            with self.subTest(installation=installation), tempfile.TemporaryDirectory() as directory:
                if installation == "initialized":
                    root = Path(directory)
                    self.run_command("init", "--target", str(root), "--profile", "research", "--brain-note", "Synthetic")
                elif installation == "adopted":
                    root = self.make_legacy_target(Path(directory))
                    self.run_command("adopt", "--target", str(root), "--profile", "research")
                else:
                    root = self.make_v1_adopted_target(Path(directory))
                startup = root / "scripts/ai-context.sh"
                hook = root / ".agent-plus/project-startup-check.sh"
                hook.write_text("#!/bin/sh\nexit 0\n")
                hook.chmod(0o755)
                probe = root / "mode-probe"
                probe.write_text("#!/bin/sh\nexit 0\n")
                for path in (startup, hook):
                    for mode in (0o645, 0o644, 0o755):
                        path.chmod(mode)
                        probe.chmod(mode)
                        try:
                            executable = subprocess.run([str(probe)], check=False).returncode == 0
                        except PermissionError:
                            executable = False
                        self.assertEqual(os.access(path, os.X_OK, effective_ids=True), executable)
                        commands = [[str(startup)]]
                        for doctor in (ROOT / "scripts/agent-plus-doctor.sh", root / "scripts/agent-plus-doctor.sh"):
                            commands.extend(([str(doctor), "--target", str(root)],
                                             [str(doctor), "--target", str(root), "--readiness"]))
                        # Status verifies managed commands and the mandatory adopted hook.
                        if path == startup or installation != "initialized":
                            commands.append([str(COMMAND), "status", "--target", str(root)])
                        for command in commands:
                            with self.subTest(command=command, path=path.name, mode=oct(mode)):
                                try:
                                    result = subprocess.run(command, cwd=root, capture_output=True, check=False)
                                except PermissionError:
                                    self.assertFalse(executable)
                                else:
                                    passing = (0, 3) if "status" in command else (0,)
                                    self.assertEqual(result.returncode in passing, executable, result.stderr)

    def test_removed_startup_check_blocks_declared_adoption(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = self.make_legacy_target(Path(directory))
            self.run_command("adopt", "--target", str(target), "--profile", "research")
            (target / ".agent-plus/project-startup-check.sh").unlink()
            self.run_command("status", "--target", str(target), expected=1)
            self.run_command("doctor", "--target", str(target), expected=1)

    def test_hook_path_replacement_after_validation_does_not_change_executed_bytes(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as directory:
            target = self.make_legacy_target(Path(directory))
            self.run_command("adopt", "--target", str(target), "--profile", "research")
            hook = target / ".agent-plus/project-startup-check.sh"
            replacement = target / ".agent-plus/replacement.sh"
            replacement.write_text("#!/bin/sh\nexit 7\n", encoding="utf-8")
            replacement.chmod(0o755)
            real_run = manager.subprocess.run

            def swap_path(command: Any, *args: Any, **kwargs: Any) -> Any:
                hook.rename(target / ".agent-plus/original.sh")
                replacement.rename(hook)
                return real_run(command, *args, **kwargs)

            with mock.patch.object(manager.subprocess, "run", side_effect=swap_path):
                manager.doctor(target)
            self.assertEqual((target / ".agent-plus/original.sh").read_text(), "#!/bin/sh\nexit 0\n")

    def test_fifo_startup_hook_rejects_without_writer_within_two_seconds(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            adopt_target = self.make_legacy_target(temporary)
            self.make_fifo_hook(adopt_target)
            self.run_command(
                "adopt",
                "--target",
                str(adopt_target),
                "--profile",
                "research",
                expected=1,
                timeout=2,
            )

            valid_root = temporary / "valid"
            valid_root.mkdir()
            target = self.make_legacy_target(valid_root)
            self.run_command("adopt", "--target", str(target), "--profile", "research")
            canonical_context, bootstrap_context = self.make_context_copies(target)
            checks = [
                (
                    "status",
                    [str(COMMAND), "status", "--target", str(target)],
                ),
                (
                    "canonical doctor",
                    [str(COMMAND), "doctor", "--target", str(target)],
                ),
                (
                    "copied doctor",
                    [str(target / "scripts/agent-plus-doctor.sh"), "--target", str(target)],
                ),
                ("canonical context", [str(canonical_context)]),
                ("bootstrap context", [str(bootstrap_context)]),
            ]
            # Establish that each fresh entry point works before measuring
            # how quickly the same command rejects a hook with no writer.
            for _, command in checks:
                self.run_target_command(target, command, timeout=10)
            self.make_fifo_hook(target)
            for label, command in checks:
                result = self.run_target_command(
                    target,
                    command,
                    expected=1,
                    timeout=2,
                )
                self.assertNotIn("## AGENTS.md", result.stdout, label)

    def test_subset_manifest_rejects_first_middle_last_without_context_header(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = self.make_legacy_target(Path(directory))
            self.run_command("adopt", "--target", str(target), "--profile", "research")
            canonical_context, bootstrap_context = self.make_context_copies(target)
            manager_error = "Managed-file set does not match its Agent+ identity"
            copied_error = "Install manifest managed-file set is not exact"
            checks = (
                ([str(COMMAND), "status", "--target", str(target)], manager_error),
                ([str(COMMAND), "doctor", "--target", str(target)], manager_error),
                ([str(target / "scripts/agent-plus-doctor.sh"), "--target", str(target)], copied_error),
                ([str(canonical_context)], copied_error),
                ([str(bootstrap_context)], copied_error),
            )
            for command, _ in checks:
                self.run_target_command(target, command)

            manifest_path = target / ".agent-plus/install-manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            complete_files = manifest["managed_files"]
            names = list(complete_files)
            for omitted in (names[0], names[len(names) // 2], names[-1]):
                manifest["managed_files"] = complete_files.copy()
                del manifest["managed_files"][omitted]
                manifest_path.write_text(
                    json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                for command, diagnostic in checks:
                    with self.subTest(omitted=omitted, command=command):
                        result = self.run_target_command(target, command, expected=1)
                        self.assertIn(diagnostic, result.stderr)
                        self.assertNotIn("## AGENTS.md", result.stdout)


if __name__ == "__main__":
    unittest.main()
