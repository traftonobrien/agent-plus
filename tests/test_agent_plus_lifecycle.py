from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
COMMAND = ROOT / "scripts" / "agent-plus"


class AgentPlusLifecycleTests(unittest.TestCase):
    def run_command(
        self, *arguments: str, expected: int = 0, command: Path = COMMAND, timeout: float | None = None
    ) -> Any:
        result = subprocess.run(
            [str(command), *arguments],
            cwd=ROOT,
            check=False,
            text=True,
            capture_output=True,
            timeout=timeout,
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def registry_command(self, base: Path, entries: dict[str, Any]) -> Path:
        distribution = base / "distribution"
        (distribution / "scripts").mkdir(parents=True)
        (distribution / ".agent-plus").mkdir()
        for name in ("agent-plus", "agent_plus_manager.py"):
            shutil.copy2(ROOT / "scripts" / name, distribution / "scripts" / name)
        (distribution / ".agent-plus/local-projects.json").write_text(
            json.dumps({"projects": entries}), encoding="utf-8"
        )
        return distribution / "scripts/agent-plus"

    def test_projects_lists_sorted_roles_and_roots(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            entries = {
                "zulu": {"root": str(base / "z project"), "role": "producer"},
                "alpha": {"root": str(base / "a project")},
            }
            command = self.registry_command(base, entries)
            result = self.run_command("projects", command=command)
            self.assertEqual(result.stdout.splitlines(), [
                f"alpha\tconsumer\t{base / 'a project'}",
                f"zulu\tproducer\t{base / 'z project'}",
            ])

    def test_context_uses_project_directory_and_forwards_exit_status(self) -> None:
        for code in (0, 7):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as directory:
                base = Path(directory)
                project = base / "consumer with spaces"
                (project / "scripts").mkdir(parents=True)
                startup = project / "scripts/ai-context.sh"
                startup.write_text(f"#!/bin/sh\npwd\nexit {code}\n", encoding="utf-8")
                startup.chmod(0o755)
                command = self.registry_command(base, {"fixture": {"root": str(project)}})
                result = self.run_command("context", "fixture", expected=code, command=command)
                self.assertEqual(result.stdout.strip(), str(project.resolve()))
                self.assertNotIn("Traceback", result.stderr)

    def test_registry_commands_report_missing_registry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            command = self.registry_command(Path(directory), {})
            (command.parent.parent / ".agent-plus/local-projects.json").unlink()
            for arguments in (("projects",), ("context", "fixture")):
                result = self.run_command(*arguments, expected=1, command=command)
                self.assertIn("AGENT_PLUS_ERROR Local project registry", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_registry_commands_reject_bad_entries_and_unknown_projects(self) -> None:
        cases = (
            (("projects",), {"fixture": None}, "Invalid local project entry"),
            (("context", "fixture"), {"fixture": {"root": 7}}, "Invalid local project entry"),
            (("context", "fixture"), {}, "Unknown local project"),
        )
        for arguments, entries, error in cases:
            with self.subTest(arguments=arguments, entries=entries), tempfile.TemporaryDirectory() as directory:
                command = self.registry_command(Path(directory), entries)
                result = self.run_command(*arguments, expected=1, command=command)
                self.assertIn(f"AGENT_PLUS_ERROR {error}", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_registry_retired_root_keeps_healthy_alias_usable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            good = base / "Good"
            (good / "scripts").mkdir(parents=True)
            startup = good / "scripts/ai-context.sh"
            startup.write_text("#!/bin/sh\necho workspace-ok\n")
            startup.chmod(0o755)
            retired = base / "retired/Project"
            retired.mkdir(parents=True)
            entries = {"active": {"root": str(good)}, "retired": {"root": str(retired)}}
            command = self.registry_command(base, entries)
            expected = [f"active\tconsumer\t{good}", f"retired\tconsumer\t{retired}"]

            for state in ("registered", "missing leaf", "missing ancestor", "non-directory ancestor"):
                if state == "missing leaf":
                    retired.rmdir()
                elif state == "missing ancestor":
                    retired.parent.rmdir()
                elif state == "non-directory ancestor":
                    retired.parent.write_text("Owner placeholder")
                with self.subTest(state=state, route="projects"):
                    listing = self.run_command("projects", command=command)
                    self.assertEqual(listing.stdout.splitlines(), expected)
                with self.subTest(state=state, route="context active"):
                    context = self.run_command("context", "active", command=command)
                    self.assertEqual(context.stdout.strip(), "workspace-ok")
            self.assertEqual(retired.parent.read_text(), "Owner placeholder")

    def test_registry_rejects_denied_lookup_and_symlink_loop(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            good = base / "Good"
            (good / "scripts").mkdir(parents=True)
            startup = good / "scripts/ai-context.sh"
            startup.write_text("#!/bin/sh\necho workspace-ok\n")
            startup.chmod(0o755)
            parent = base / "restricted"
            root = parent / "Project"
            root.mkdir(parents=True)
            command = self.registry_command(base, {"active": {"root": str(good)}, "retired": {"root": str(root)}})
            for cause in ("permission denied", "symlink loop"):
                with self.subTest(cause=cause):
                    try:
                        if cause == "permission denied":
                            parent.chmod(0)
                            try:
                                root.stat()
                            except PermissionError:
                                pass
                            else:
                                self.skipTest("The executing identity can traverse the restricted directory")
                        else:
                            root.rmdir()
                            root.symlink_to(root.name)
                        for args in (("projects",), ("context", "active")):
                            result = self.run_command(*args, command=command, expected=1)
                            self.assertEqual(result.stdout, "")
                            self.assertIn("Invalid local project root: retired", result.stderr)
                    finally:
                        parent.chmod(0o755)

    def test_context_reports_missing_startup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            command = self.registry_command(base, {"fixture": {"root": str(base / "missing")}})
            result = self.run_command("context", "fixture", expected=1, command=command)
            self.assertIn("AGENT_PLUS_ERROR Project context command is missing", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_context_nonexecutable_startup_is_a_clear_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            project = base / "consumer"
            (project / "scripts").mkdir(parents=True)
            startup = project / "scripts/ai-context.sh"
            contents = "#!/bin/sh\necho unexpected-startup\n"
            startup.write_text(contents, encoding="utf-8")
            startup.chmod(0o644)
            command = self.registry_command(base, {"fixture": {"root": str(project)}})
            result = self.run_command("context", "fixture", expected=1, command=command)
            self.assertIn("AGENT_PLUS_ERROR Cannot run project context command", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual(startup.read_text(), contents)
            self.assertEqual(startup.stat().st_mode & 0o777, 0o644)

    def initialize(self, target: Path) -> None:
        self.run_command(
            "init",
            "--target",
            str(target),
            "--profile",
            "research",
            "--brain-note",
            "Example Project",
        )

    def downgrade_to_v1(self, target: Path, version: str = "0.3.0") -> None:
        manifest_path = target / ".agent-plus/install-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for relative in (
            ".agent-plus/active-chain-example.json",
            ".agent-plus/SECURITY.md",
            ".agent-plus/security-defaults.json",
            ".claude/agents/agent-plus-security.md",
            ".codex/agents/agent-plus-security.toml",
            "scripts/active_chain_guard.py",
            "scripts/security_review.py",
            "scripts/web_checks.py",
        ):
            (target / relative).unlink()
            manifest["managed_files"].pop(relative)
        manifest["schema_version"] = "agent-plus-install/v1"
        manifest["agent_plus_version"] = version
        manifest.pop("managed_set_id")
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def load_manager(self) -> Any:
        spec = importlib.util.spec_from_file_location(
            "agent_plus_manager_test", ROOT / "scripts" / "agent_plus_manager.py"
        )
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def installation_snapshot(self, target: Path) -> dict[str, bytes]:
        manifest_path = target / ".agent-plus" / "install-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        relatives = sorted(manifest["managed_files"])
        relatives.append(".agent-plus/install-manifest.json")
        return {relative: (target / relative).read_bytes() for relative in relatives}

    def seed_prior_file(self, target: Path, commit_index: int = 0) -> tuple[Path, bytes]:
        manifest_path = target / ".agent-plus/install-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        relative = sorted(manifest["managed_files"])[commit_index]
        path = target / relative
        candidate = path.read_bytes()
        prior = candidate + b"\nSynthetic prior release.\n"
        path.write_bytes(prior)
        manifest["managed_files"][relative] = hashlib.sha256(prior).hexdigest()
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        return path, candidate

    def assert_installation_snapshot(self, target: Path, snapshot: dict[str, bytes]) -> None:
        for relative, expected in snapshot.items():
            self.assertEqual((target / relative).read_bytes(), expected, relative)

    def journal(self, target: Path) -> dict[str, Any]:
        return json.loads(
            (target / ".agent-plus/upgrade-transaction.json").read_text(encoding="utf-8")
        )

    def induce_commit_failure(self, manager: Any, target: Path, fail_at: int) -> None:
        calls = 0
        real_replace = manager._replace_for_upgrade

        def fail_replace(
            source_fd: int,
            destination_parent_fd: int,
            destination_name: str,
            phase: str,
            expected: str,
            live: Any,
            workspace_fd: int,
        ) -> str:
            nonlocal calls
            calls += 1
            if calls == fail_at:
                raise manager.ManagerError("injected commit failure")
            return real_replace(source_fd, destination_parent_fd, destination_name, phase, expected, live, workspace_fd)

        with (
            mock.patch.object(manager, "_replace_for_upgrade", side_effect=fail_replace),
            self.assertRaises(manager.ManagerError) as raised,
        ):
            manager.upgrade(target)
        self.assertIn("recover --target", str(raised.exception))

    def test_audit_existing_destinations_preserve_later_edits(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.initialize(root)
            path = root / "AGENTS.md"
            prior = path.read_bytes()
            stage = manager._copy_stage

            def edit_after_snapshot(*args: Any) -> Any:
                result = stage(*args)
                path.write_bytes(b"owner edit")
                return result

            with (
                mock.patch.object(manager, "_copy_stage", side_effect=edit_after_snapshot),
                self.assertRaisesRegex(manager.ManagerError, "AGENTS.md"),
            ):
                manager.upgrade(root)
            self.assertEqual(path.read_bytes(), b"owner edit")
            with mock.patch.object(manager, "_copy_to_atomic_restore") as restore:
                with self.assertRaisesRegex(manager.ManagerError, "AGENTS.md"):
                    manager.recover(root)
                restore.assert_not_called()
            path.write_bytes(prior)
            real_restore = manager._copy_to_atomic_restore

            def edit_at_restore(*args: Any) -> Any:
                if args[2] == "AGENTS.md":
                    path.write_bytes(b"second edit")
                return real_restore(*args)

            with (
                mock.patch.object(manager, "_copy_to_atomic_restore", side_effect=edit_at_restore),
                self.assertRaisesRegex(manager.ManagerError, "AGENTS.md"),
            ):
                manager.recover(root)
            self.run_command("recover", "--target", str(root), expected=1)
            self.assertEqual(path.read_bytes(), b"second edit")
            path.write_bytes(prior)
            self.run_command("recover", "--target", str(root))
            self.run_command("status", "--target", str(root))

    def test_audit_interrupted_recovery_preserves_edit_before_first_restore(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.initialize(root)
            self.induce_commit_failure(manager, root, 2)
            edited = root / "tests/test_interface_consumer_guard.py"
            edited.write_bytes(b"owner changed this file after the interruption")
            before = self.installation_snapshot(root)
            result = self.run_command("recover", "--target", str(root), expected=1)
            self.assertIn("tests/test_interface_consumer_guard.py", result.stderr)
            self.assert_installation_snapshot(root, before)
            self.assertEqual(self.journal(root)["restored_files"], [])
            backup = root / ".agent-plus/.transactions" / self.journal(root)["transaction_id"] / "snapshot"
            self.assertTrue((backup / "tests/test_interface_consumer_guard.py").is_file())

    def test_audit_terminal_cleanup_restarts_and_checks_modes(self) -> None:
        manager = self.load_manager()
        for outcome in ("commit", "restore"):
            for interruption in ("before", "during", "after"):
                with self.subTest(outcome=outcome, interruption=interruption), tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    self.initialize(root)
                    if outcome == "restore":
                        self.induce_commit_failure(manager, root, 2)
                    cleanup = manager._cleanup_workspace

                    def interrupt(fs: Any, transaction_id: str, *, mode: str = interruption, project: Path = root, clean: Any = cleanup) -> None:
                        if mode == "during":
                            scratch = project / ".agent-plus/.transactions" / transaction_id
                            shutil.rmtree(scratch / "snapshot")
                        elif mode == "after":
                            clean(fs, transaction_id)
                        raise KeyboardInterrupt

                    operation = manager.recover if outcome == "restore" else manager.upgrade
                    with (
                        mock.patch.object(manager, "_cleanup_workspace", side_effect=interrupt),
                        self.assertRaises(KeyboardInterrupt),
                    ):
                        operation(root)
                    transaction = root / ".agent-plus/.transactions" / self.journal(root)["transaction_id"]
                    self.assertEqual(transaction.exists(), interruption != "after")
                    startup = root / "scripts/ai-context.sh"
                    startup.chmod(0o644)
                    self.run_command("recover", "--target", str(root), expected=1)
                    self.assertTrue(self.journal_path_exists(root))
                    startup.chmod(0o755)
                    result = self.run_command("recover", "--target", str(root))
                    self.assertIn("restored prior" if outcome == "restore" else "retained upgraded", result.stdout)
                    self.run_command("status", "--target", str(root))
                    self.assertFalse(self.journal_path_exists(root))
                    self.assertFalse(transaction.exists())

    def test_audit_interrupted_addition_distinguishes_owner_replacement(self) -> None:
        manager = self.load_manager()
        for change in ("unchanged", "replace", "edit", "legacy-unproven"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.initialize(root)
                self.downgrade_to_v1(root)
                create = manager._create_for_upgrade
                relative = ".agent-plus/active-chain-example.json"

                def interrupt(*args: Any, publish: Any = create, target_path: str = relative) -> None:
                    publish(*args)
                    if args[4] == target_path:
                        raise KeyboardInterrupt

                with (
                    mock.patch.object(manager, "_create_for_upgrade", side_effect=interrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    manager.upgrade(root)
                path = root / relative
                self.assertTrue(path.is_file())
                self.assertNotIn(relative, self.journal(root)["committed_files"])
                if change == "unchanged":
                    self.run_command("recover", "--target", str(root))
                    self.assertFalse(path.exists())
                    self.run_command("upgrade", "--target", str(root))
                else:
                    if change == "replace":
                        replacement = root / "replacement"
                        shutil.copy2(path, replacement)
                        replacement.replace(path)
                    elif change == "edit":
                        path.write_text("owner edit")
                    else:
                        transaction = root / ".agent-plus/.transactions" / self.journal(root)["transaction_id"]
                        (transaction / manager._witness_name("adding", relative)).unlink()
                    identity = path.stat().st_ino, path.read_bytes()
                    for _ in range(2):
                        self.run_command("recover", "--target", str(root), expected=1)
                        self.assertTrue(self.journal_path_exists(root))
                        self.assertEqual((path.stat().st_ino, path.read_bytes()), identity)

    def test_audit_doctor_checks_only_installation_and_redacts_matches(self) -> None:
        import hashlib

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.initialize(root)
            sentinel = "private-note-sentinel"
            fake_path = "/" + "Users/" + sentinel
            managed = root / "AGENTS.md"
            original = managed.read_text()
            manifest_path = root / ".agent-plus/install-manifest.json"
            cases = (
                ("draft.md", fake_path, "", ""),
                ("draft.md", "[draft](unpublished.md)", "", ""),
                ("other.py", "INTERFACE_" + "CONSUMER_SCHEMA_VERSION", "", ""),
                ("draft.md", "", fake_path, "Safety scan failed"),
                ("draft.md", "", "[draft](" + sentinel + ")", "Broken local link"),
            )
            for owner_name, private_text, managed_text, expected in cases:
                owner_file = root / owner_name
                owner_file.write_text(private_text)
                managed.write_text(original + "\n" + managed_text)
                manifest = json.loads(manifest_path.read_text())
                manifest["managed_files"]["AGENTS.md"] = hashlib.sha256(managed.read_bytes()).hexdigest()
                manifest_path.write_text(json.dumps(manifest))
                for driver in (ROOT / "scripts/agent-plus-doctor.sh", root / "scripts/agent-plus-doctor.sh"):
                    with self.subTest(owner=owner_name, expected=expected, driver=driver):
                        result = subprocess.run([str(driver), "--target", str(root)], capture_output=True, text=True, check=False)
                        output = result.stdout + result.stderr
                        self.assertNotIn(sentinel, output)
                        self.assertEqual(result.returncode, int(bool(expected)), output)
                        if expected:
                            self.assertIn(expected, output)
                            self.assertIn("AGENTS.md", output)
                            self.assertIn("[REDACTED]", output)
                owner_file.unlink()

    def test_audit_registry_rejects_ambiguous_scope_before_listing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            command = self.registry_command(base, {})
            registry = command.parent.parent / ".agent-plus/local-projects.json"
            entry = json.dumps({"root": str(base)})
            for body in ('"team":' + entry + ',"team":' + entry,
                         '"alpha":' + entry + ',"team":{"root":"relative"}'):
                registry.write_text('{"projects":{' + body + '}}')
                for arguments in (("projects",), ("context", "team")):
                    with self.subTest(registry=body, arguments=arguments):
                        result = self.run_command(*arguments, command=command, expected=1)
                        self.assertEqual(result.stdout, "")
                        self.assertNotIn("Traceback", result.stderr)
            for name in ("one", "two"):
                cwd = base / name
                startup = cwd / "relative/scripts/ai-context.sh"
                startup.parent.mkdir(parents=True)
                startup.write_text("#!/bin/sh\npwd\n")
                startup.chmod(0o755)
                with self.subTest(cwd=name):
                    result = subprocess.run([str(command), "context", "team"], cwd=cwd, capture_output=True, check=False)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, b"")
            registry.write_text(json.dumps({"projects": {"a": {"root": str(base)}, "b": {"root": str(base / "tmp/..")}}}))
            self.assertEqual(len(self.run_command("projects", command=command).stdout.splitlines()), 1)
            registry.unlink()
            target = base / "explicit"
            target.mkdir()
            self.initialize(target)
            self.run_command("status", "--target", str(target))
            self.run_command("doctor", "--readiness", "--target", str(target))

    def test_reset_recovery_authenticates_where_candidate_bytes_came_from(self) -> None:
        import hashlib

        manager = self.load_manager()
        first = ".agent-plus/PROFILE.md"
        later = "scripts/interface_consumer_guard.py"
        for case in ("later-owner", "next-owner", "interrupted-write", "equal-owner-replacement",
                     "missing-proof", "edited-after-restore", "unchanged-owner-object"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.initialize(root)
                manifest_path = root / ".agent-plus/install-manifest.json"
                manifest = json.loads(manifest_path.read_text())
                candidate = {name: (root / name).read_bytes() for name in (first, later)}
                prior = {name: data + b"\n# Synthetic earlier managed release\n" for name, data in candidate.items()}
                for name, data in prior.items():
                    (root / name).write_bytes(data)
                    manifest["managed_files"][name] = hashlib.sha256(data).hexdigest()
                manifest_path.write_text(json.dumps(manifest))
                publish = manager._replace_for_upgrade

                def interrupt(*args: Any, scenario: str = case, write: Any = publish) -> Any:
                    if scenario == "edited-after-restore":
                        if args[2] == "PROFILE.md":
                            return write(*args)
                    elif scenario in {"interrupted-write", "equal-owner-replacement", "missing-proof"}:
                        write(*args)
                    raise KeyboardInterrupt

                with (
                    mock.patch.object(manager, "_replace_for_upgrade", side_effect=interrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    manager.upgrade(root)
                journal = self.journal(root)
                self.assertEqual(journal["commit_files"][0], first)
                self.assertEqual(journal["committed_files"], [first] if case == "edited-after-restore" else [])
                path = root / (later if case == "later-owner" else first)
                if case in {"later-owner", "next-owner"}:
                    path.write_bytes(candidate[str(path.relative_to(root))])
                elif case == "equal-owner-replacement":
                    owner = root / "owner-copy"
                    owner.write_bytes(path.read_bytes())
                    owner.replace(path)
                elif case == "missing-proof":
                    scratch = root / ".agent-plus/.transactions" / journal["transaction_id"]
                    for witness in scratch.glob("replaced-*"):
                        witness.unlink()
                elif case == "edited-after-restore":
                    restore = manager._copy_to_atomic_restore

                    def pause_after_first(*args: Any, write: Any = restore) -> Any:
                        if args[2] == "PROFILE.md":
                            return write(*args)
                        raise KeyboardInterrupt

                    with (
                        mock.patch.object(manager, "_copy_to_atomic_restore", side_effect=pause_after_first),
                        self.assertRaises(KeyboardInterrupt),
                    ):
                        manager.recover(root)
                    self.assertEqual(self.journal(root)["restored_files"], [first])
                    self.assertEqual(path.read_bytes(), prior[first])
                    path.write_bytes(candidate[first])
                if case in {"interrupted-write", "unchanged-owner-object"}:
                    self.assertEqual(path.read_bytes(), candidate[first] if case == "interrupted-write" else prior[first])
                    inode = path.stat().st_ino
                    self.run_command("recover", "--target", str(root))
                    self.assertEqual(path.read_bytes(), prior[first])
                    if case == "unchanged-owner-object":
                        self.assertEqual(path.stat().st_ino, inode)
                else:
                    before = self.installation_snapshot(root)
                    progress = self.journal(root)["restored_files"]
                    for _ in range(2):
                        failure = self.run_command("recover", "--target", str(root), expected=1)
                        self.assertIn(str(path.relative_to(root)), failure.stderr)
                        self.assertEqual(self.journal(root)["restored_files"], progress)
                        self.assert_installation_snapshot(root, before)

    def test_reset_terminal_cleanup_requires_effective_execute_permission(self) -> None:
        manager = self.load_manager()
        for endpoint in ("commit", "restore"):
            with self.subTest(endpoint=endpoint), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.initialize(root)
                if endpoint == "restore":
                    self.induce_commit_failure(manager, root, 2)
                operation = manager.upgrade if endpoint == "commit" else manager.recover
                with (
                    mock.patch.object(manager, "_cleanup_workspace", side_effect=KeyboardInterrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    operation(root)
                path = root / "scripts/ai-context.sh"
                probe = root / "mode-probe"
                probe.write_text("#!/bin/sh\nexit 0\n")
                for mode in (0o644, 0o645, 0o755):
                    path.chmod(mode)
                    probe.chmod(mode)
                    try:
                        executable = subprocess.run([str(probe)], check=False).returncode == 0
                    except PermissionError:
                        executable = False
                    self.assertEqual(os.access(path, os.X_OK, effective_ids=True), executable)
                    self.run_command("recover", "--target", str(root), expected=0 if executable else 1)
                    self.assertEqual(self.journal_path_exists(root), not executable)
                    if executable:
                        self.run_command("status", "--target", str(root))
                        break

    def test_reset_registry_groups_existing_filesystem_objects(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            target = base / "Target"
            (target / "scripts").mkdir(parents=True)
            startup = target / "scripts/ai-context.sh"
            startup.write_text("#!/bin/sh\npwd\n")
            startup.chmod(0o755)
            alternate = base / "target"
            if alternate.exists():
                self.assertTrue(target.samefile(alternate))
            else:
                alternate.mkdir()
            link = base / "link"
            link.symlink_to(target, target_is_directory=True)
            absent = base / "absent"
            command = self.registry_command(base, {
                "a": {"root": str(target)}, "b": {"root": str(alternate)},
                "c": {"root": str(link)}, "d": {"root": str(absent)},
                "e": {"root": str(absent / "../absent")},
            })
            rows = self.run_command("projects", command=command).stdout.splitlines()
            self.assertEqual(rows[0], f"a\tconsumer\t{target}")
            self.assertEqual(len(rows), 2 if target.samefile(alternate) else 3)
            for name in ("a", "c", *(["b"] if target.samefile(alternate) else [])):
                result = self.run_command("context", name, command=command)
                self.assertTrue(Path(result.stdout.strip()).samefile(target))

    def test_init_doctor_status_and_safe_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / 'project "quoted" with spaces'
            target.mkdir()
            self.run_command(
                "init",
                "--target",
                str(target),
                "--profile",
                "research",
                "--brain-note",
                'Brain: "private"\\nnext',
            )
            self.run_command("doctor", "--target", str(target))
            result = self.run_command("status", "--target", str(target))
            self.assertIn("AGENT_PLUS_CURRENT", result.stdout)
            yaml_text = (target / ".agent-plus/project.yaml").read_text(encoding="utf-8")
            self.assertIn('project_name: "project \\\"quoted\\\" with spaces"', yaml_text)
            self.assertIn('brain_note: "Brain: \\\"private\\\"\\\\nnext"', yaml_text)

    def test_init_delivers_and_manages_active_chain_controls(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            manifest = json.loads(
                (target / ".agent-plus/install-manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["schema_version"], "agent-plus-install/v2")
            self.assertEqual(manifest["managed_set_id"], "agent-plus-security-review-v1")
            for relative in (
                ".agent-plus/active-chain-example.json",
                "scripts/active_chain_guard.py",
            ):
                self.assertIn(relative, manifest["managed_files"])
                self.assertTrue((target / relative).is_file(), relative)
            for relative in (
                "scripts/ai-context.sh",
                "scripts/agent-plus-doctor.sh",
                "scripts/active_chain_guard.py",
            ):
                self.assertTrue((target / relative).stat().st_mode & 0o111, relative)
            copied_doctor = subprocess.run(
                [str(target / "scripts/agent-plus-doctor.sh"), "--target", str(target)],
                cwd=target,
                check=False,
                text=True,
                capture_output=True,
            )
            self.assertEqual(copied_doctor.returncode, 0, copied_doctor.stderr)

    def test_historical_v1_manifests_are_exact_and_report_generation_update(self) -> None:
        for version in ("0.2.0", "0.3.0"):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as temporary:
                target = Path(temporary) / "project"
                target.mkdir()
                self.initialize(target)
                self.downgrade_to_v1(target, version)
                status = self.run_command("status", "--target", str(target), expected=3)
                self.assertIn("UPDATE_AVAILABLE", status.stdout)
                self.assertIn("managed_set=agent-plus-security-review-v1", status.stdout)
                self.run_command("doctor", "--target", str(target))
                copied_doctor = subprocess.run(
                    [str(target / "scripts/agent-plus-doctor.sh"), "--target", str(target)],
                    cwd=target,
                    check=False,
                    text=True,
                    capture_output=True,
                )
                self.assertEqual(copied_doctor.returncode, 0, copied_doctor.stderr)

    def test_historical_v1_subset_manifests_fail_across_consumers(self) -> None:
        for position in ("first", "middle", "last"):
            with self.subTest(position=position), tempfile.TemporaryDirectory() as temporary:
                target = Path(temporary) / "project"
                target.mkdir()
                self.initialize(target)
                self.downgrade_to_v1(target)
                manifest_path = target / ".agent-plus/install-manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                relatives = list(manifest["managed_files"])
                index = {"first": 0, "middle": len(relatives) // 2, "last": -1}[position]
                manifest["managed_files"].pop(relatives[index])
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                self.run_command("status", "--target", str(target), expected=1)
                self.run_command("doctor", "--target", str(target), expected=1)
                copied = subprocess.run(
                    [str(target / "scripts/agent-plus-doctor.sh"), "--target", str(target)],
                    cwd=target,
                    check=False,
                    text=True,
                    capture_output=True,
                )
                self.assertNotEqual(copied.returncode, 0, position)

    def test_unknown_manifest_generation_and_nonexact_sets_fail_closed(self) -> None:
        for case in ("legacy-version", "set-id", "subset", "superset"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temporary:
                target = Path(temporary) / "project"
                target.mkdir()
                self.initialize(target)
                manifest_path = target / ".agent-plus/install-manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if case == "legacy-version":
                    self.downgrade_to_v1(target, "9.9.9")
                elif case == "set-id":
                    manifest["managed_set_id"] = "unknown-managed-set"
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                elif case == "subset":
                    manifest["managed_files"].pop("scripts/active_chain_guard.py")
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                else:
                    manifest["managed_files"]["unmanaged.txt"] = "0" * 64
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                self.run_command("status", "--target", str(target), expected=1)
                self.run_command("doctor", "--target", str(target), expected=1)

    def test_manifest_set_id_helper_rejects_non_string_identity(self) -> None:
        manager = self.load_manager()
        with self.assertRaisesRegex(manager.ManagerError, r"Invalid Agent\+ managed-set identity"):
            manager._manifest_set_id(
                {"schema_version": manager.SCHEMA, "managed_set_id": []}
            )

    def test_doctor_rejects_missing_or_drifted_active_chain_controls(self) -> None:
        attacks = (
            ("missing-guard", "scripts/active_chain_guard.py", "unlink"),
            ("missing-example", ".agent-plus/active-chain-example.json", "unlink"),
            ("drift-guard", "scripts/active_chain_guard.py", "write"),
            ("drift-example", ".agent-plus/active-chain-example.json", "write"),
        )
        for label, relative, action in attacks:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                target = Path(temporary) / "project"
                target.mkdir()
                self.initialize(target)
                path = target / relative
                if action == "unlink":
                    path.unlink()
                else:
                    path.write_text("drift\n", encoding="utf-8")
                self.run_command("doctor", "--target", str(target), expected=1)
                copied = subprocess.run(
                    [str(target / "scripts/agent-plus-doctor.sh"), "--target", str(target)],
                    cwd=target,
                    check=False,
                    text=True,
                    capture_output=True,
                )
                self.assertNotEqual(copied.returncode, 0, label)

    def test_status_and_doctor_reject_managed_command_mode_drift(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            guard = target / "scripts/active_chain_guard.py"
            guard.chmod(0o644)
            status = self.run_command("status", "--target", str(target), expected=1)
            self.assertIn("LOCAL_DRIFT mode:scripts/active_chain_guard.py", status.stdout)
            self.run_command("doctor", "--target", str(target), expected=1)

    def test_additive_upgrade_from_v1_preserves_owned_state(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            self.downgrade_to_v1(target)
            owned = target / ".planning/STATE.md"
            owned.write_text("project-owned-state\n", encoding="utf-8")
            self.run_command("upgrade", "--target", str(target))
            manifest = json.loads(
                (target / ".agent-plus/install-manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["schema_version"], "agent-plus-install/v2")
            self.assertEqual(manifest["managed_set_id"], "agent-plus-security-review-v1")
            self.assertEqual(owned.read_text(encoding="utf-8"), "project-owned-state\n")
            self.assertTrue((target / "scripts/active_chain_guard.py").is_file())
            self.assertTrue((target / ".agent-plus/active-chain-example.json").is_file())
            for relative in (
                "scripts/ai-context.sh",
                "scripts/agent-plus-doctor.sh",
                "scripts/active_chain_guard.py",
            ):
                self.assertTrue((target / relative).stat().st_mode & 0o111, relative)
            copied_doctor = subprocess.run(
                [str(target / "scripts/agent-plus-doctor.sh"), "--target", str(target)],
                cwd=target,
                check=False,
                text=True,
                capture_output=True,
            )
            self.assertEqual(copied_doctor.returncode, 0, copied_doctor.stderr)
            self.run_command("doctor", "--target", str(target))

    def test_additive_upgrade_rejects_candidate_only_collision_before_journal(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            self.downgrade_to_v1(target)
            collision = target / "scripts/active_chain_guard.py"
            collision.write_text("project-owned\n", encoding="utf-8")
            result = self.run_command("upgrade", "--target", str(target), expected=1)
            self.assertIn("Refusing to overwrite unmanaged destination", result.stderr)
            self.assertEqual(collision.read_text(encoding="utf-8"), "project-owned\n")
            self.assertFalse((target / ".agent-plus/upgrade-transaction.json").exists())

    def test_candidate_only_race_is_preserved_during_recovery(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            self.downgrade_to_v1(target)
            collision = target / ".agent-plus/active-chain-example.json"
            real_preflight = manager._preflight_candidate_only_destinations

            def create_after_preflight(filesystem: Any, relatives: list[str]) -> None:
                real_preflight(filesystem, relatives)
                collision.write_text("concurrent-project-file\n", encoding="utf-8")

            with (
                mock.patch.object(
                    manager,
                    "_preflight_candidate_only_destinations",
                    side_effect=create_after_preflight,
                ),
                self.assertRaises(manager.ManagerError),
            ):
                manager.upgrade(target)
            journal = self.journal(target)
            self.assertNotIn(str(collision.relative_to(target)), journal["committed_files"])
            manager.recover(target)
            self.assertEqual(collision.read_text(encoding="utf-8"), "concurrent-project-file\n")
            self.assertFalse((target / ".agent-plus/upgrade-transaction.json").exists())

    def test_recovery_blocks_if_a_committed_candidate_only_file_changed(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            self.downgrade_to_v1(target)
            real_create = manager._create_for_upgrade

            def fail_active_chain_command(*args: Any) -> None:
                if args[4] == "scripts/active_chain_guard.py":
                    raise manager.ManagerError("injected candidate-only commit failure")
                real_create(*args)

            with (
                mock.patch.object(manager, "_create_for_upgrade", side_effect=fail_active_chain_command),
                self.assertRaises(manager.ManagerError),
            ):
                manager.upgrade(target)
            committed_addition = target / ".agent-plus/active-chain-example.json"
            committed_addition.write_text("external-replacement\n", encoding="utf-8")
            with self.assertRaisesRegex(
                manager.ManagerError, "Candidate-only recovery file changed"
            ):
                manager.recover(target)
            self.assertEqual(
                committed_addition.read_text(encoding="utf-8"), "external-replacement\n"
            )
            self.assertTrue((target / ".agent-plus/upgrade-transaction.json").is_file())

    def test_additive_journal_set_identity_forgery_is_rejected(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            self.downgrade_to_v1(target)
            with manager.TransactionFilesystem(target) as filesystem:
                manifest = manager._manifest(filesystem)
                candidate = manager._manifest_data(filesystem, "research")
            baseline = manager._journal_base("synthetic", "research", manifest, candidate)
            attacks = {
                "candidate-only-subset": lambda value: value.__setitem__(
                    "candidate_only_files", value["candidate_only_files"][:-1]
                ),
                "unknown-prior-set": lambda value: value.__setitem__(
                    "prior_managed_set_id", "unknown-managed-set"
                ),
                "unknown-candidate-set": lambda value: value.__setitem__(
                    "candidate_managed_set_id", "unknown-managed-set"
                ),
            }
            for label, mutate in attacks.items():
                with self.subTest(label=label):
                    forged = json.loads(json.dumps(baseline))
                    mutate(forged)
                    with self.assertRaises(manager.ManagerError):
                        manager._validate_journal(forged)

    def test_additive_upgrade_recovery_removes_candidate_only_files(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            self.downgrade_to_v1(target)
            before = self.installation_snapshot(target)
            real_create = manager._create_for_upgrade

            def fail_active_chain_command(*args: Any) -> None:
                if args[4] == "scripts/active_chain_guard.py":
                    raise manager.ManagerError("injected candidate-only commit failure")
                real_create(*args)

            with (
                mock.patch.object(manager, "_create_for_upgrade", side_effect=fail_active_chain_command),
                self.assertRaises(manager.ManagerError),
            ):
                manager.upgrade(target)
            journal = self.journal(target)
            self.assertEqual(journal["schema_version"], "agent-plus-upgrade-transaction/v3")
            self.assertEqual(
                journal["candidate_only_files"],
                [
                    ".agent-plus/SECURITY.md",
                    ".agent-plus/active-chain-example.json",
                    ".agent-plus/security-defaults.json",
                    ".claude/agents/agent-plus-security.md",
                    ".codex/agents/agent-plus-security.toml",
                    "scripts/active_chain_guard.py",
                    "scripts/security_review.py",
                    "scripts/web_checks.py",
                ],
            )
            self.assertTrue((target / ".agent-plus/active-chain-example.json").is_file())
            manager.recover(target)
            self.assert_installation_snapshot(target, before)
            self.assertFalse((target / ".agent-plus/active-chain-example.json").exists())
            self.assertFalse((target / "scripts/active_chain_guard.py").exists())
            for relative in ("scripts/ai-context.sh", "scripts/agent-plus-doctor.sh"):
                self.assertTrue((target / relative).stat().st_mode & 0o111, relative)
            self.assertFalse((target / ".agent-plus/upgrade-transaction.json").exists())

    def test_managed_file_removal_is_not_a_supported_migration(self) -> None:
        manager = self.load_manager()
        prior = {
            "schema_version": "agent-plus-install/v2",
            "agent_plus_version": "0.3.0",
            "managed_set_id": manager.CURRENT_MANAGED_SET_ID,
            "profile": "research",
            "source_repository": manager.SOURCE_REPOSITORY,
            "managed_files": {relative: "0" * 64 for relative in manager.CURRENT_MANAGED_FILES},
        }
        candidate = json.loads(json.dumps(prior))
        candidate["managed_files"].pop("AGENTS.md")
        with self.assertRaisesRegex(manager.ManagerError, "Managed-file removal is not supported"):
            manager._journal_base("synthetic", "research", prior, candidate)

    def test_build_metadata_comparison_rejects_malformed_and_prerelease_versions(self) -> None:
        manager = self.load_manager()
        for version in ("0.4.2+example.local.2", "0.4.2+build-7", "0.4.2+42"):
            with self.subTest(version=version):
                self.assertEqual(manager._release_version(version), (0, 4, 2))
        for version in ("0.4.2+", "0.4.2+a..b", "0.4.2+a_b", "0.4.2-rc.1", "0.4.2+one+two", "0.4.2+two words"):
            with self.subTest(version=version), self.assertRaisesRegex(manager.ManagerError, "version comparison requires"):
                manager._release_version(version)

    def test_adapted_versions_upgrade_and_repair_but_never_bypass_preflight(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "project"
            target.mkdir()
            self.initialize(target)
            manifest_path = target / ".agent-plus/install-manifest.json"
            manifest = json.loads(manifest_path.read_text())
            current = manifest["agent_plus_version"]
            history = target / "accepted-history.txt"
            history.write_text("Preserve accumulated failure history and accepted evidence.\n")
            for version in ("0.0.1+example.local.2", current + "+example.local.3"):
                manifest["agent_plus_version"] = version
                manifest_path.write_text(json.dumps(manifest))
                self.run_command("status", "--target", str(target), expected=3)
                self.run_command("upgrade", "--target", str(target))
                self.assertIn(f"AGENT_PLUS_CURRENT version={current}", self.run_command("status", "--target", str(target)).stdout)
                self.assertEqual(history.read_text(), "Preserve accumulated failure history and accepted evidence.\n")
            for version in ("999.0.0+example.local.2", "0.4.2+", "0.4.2-rc.1"):
                manifest["agent_plus_version"] = version
                manifest_path.write_text(json.dumps(manifest))
                (target / ".agent-plus/upgrade.lock").unlink(missing_ok=True)
                before = {p.relative_to(target): (p.stat().st_mode, p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None) for p in (target, *target.rglob("*"))}
                for action in ("status", "upgrade"):
                    with self.subTest(version=version, action=action):
                        self.run_command(action, "--target", str(target), expected=1)
                        after = {p.relative_to(target): (p.stat().st_mode, p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None) for p in (target, *target.rglob("*"))}
                        self.assertEqual(after, before)

    def test_release_order_and_same_version_repair(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "project"
            target.mkdir()
            source = root / "release"
            shutil.copytree(ROOT / "bootstrap", source / "bootstrap")
            (source / "scripts").mkdir()
            for script in (
                "agent-plus", "agent-plus-init.sh", "agent-plus-doctor.sh",
                "agent_plus_manager.py", "agent_plus_init_commit.py",
            ):
                shutil.copy2(ROOT / "scripts" / script, source / "scripts" / script)
            command = source / "scripts/agent-plus"
            version = source / "VERSION"
            version.write_text("0.4.10\n", encoding="utf-8")
            self.run_command("init", "--target", str(target), "--profile", "research",
                             "--brain-note", "Example Project", command=command)
            args = ("--target", str(target))
            lock = target / ".agent-plus/upgrade.lock"

            def snapshot() -> dict[Path, tuple[int, int, bytes | None]]:
                return {
                    path.relative_to(target): (
                        path.stat().st_mode, path.stat().st_mtime_ns,
                        path.read_bytes() if path.is_file() else None,
                    )
                    for path in (target, *target.rglob("*"))
                }

            version.write_text("0.4.9\n", encoding="utf-8")
            lock.unlink(missing_ok=True)
            for existing_lock in (False, True):
                if existing_lock:
                    lock.write_bytes(b"existing lease\n")
                before = snapshot()
                for action in ("status", "upgrade"):
                    with self.subTest(action=action, existing_lock=existing_lock):
                        result = self.run_command(action, *args, expected=1, command=command)
                        self.assertIn("INSTALLED_NEWER installed=0.4.10 available=0.4.9", result.stderr)
                        self.assertEqual(snapshot(), before)

            version.write_text("0.4.11\n", encoding="utf-8")
            result = self.run_command("status", *args, expected=3, command=command)
            self.assertIn("UPDATE_AVAILABLE installed=0.4.10 available=0.4.11", result.stdout)
            self.run_command("upgrade", *args, command=command)
            result = self.run_command("status", *args, command=command)
            self.assertIn("AGENT_PLUS_CURRENT version=0.4.11", result.stdout)

            # Repair a difference between package builds, without overwriting local drift.
            managed = "AGENTS.md"
            repaired = (source / "bootstrap/base" / managed).read_bytes() + b"\nUpdated guidance.\n"
            (source / "bootstrap/base" / managed).write_bytes(repaired)
            self.assertNotEqual((target / managed).read_bytes(), repaired)
            result = self.run_command("status", *args, expected=3, command=command)
            self.assertIn("UPDATE_AVAILABLE installed=0.4.11 available=0.4.11", result.stdout)
            self.run_command("upgrade", *args, command=command)
            self.assertEqual((target / managed).read_bytes(), repaired)
            result = self.run_command("status", *args, command=command)
            self.assertIn("AGENT_PLUS_CURRENT version=0.4.11", result.stdout)

    def test_upgrade_success_preserves_project_owned_state_and_cleans_transaction(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            state = target / ".planning/STATE.md"
            project_rules = target / ".agent-plus/PROJECT.md"
            state.write_text("project-owned-state\n", encoding="utf-8")
            project_rules.write_text("project-owned-rules\n", encoding="utf-8")
            self.run_command("upgrade", "--target", str(target))
            self.assertEqual(state.read_text(encoding="utf-8"), "project-owned-state\n")
            self.assertEqual(project_rules.read_text(encoding="utf-8"), "project-owned-rules\n")
            for relative in (
                "scripts/ai-context.sh",
                "scripts/agent-plus-doctor.sh",
                "scripts/active_chain_guard.py",
            ):
                self.assertTrue((target / relative).stat().st_mode & 0o111, relative)
            self.assertFalse((target / ".agent-plus/upgrade-transaction.json").exists())
            self.assertFalse(any((target / ".agent-plus/.transactions").iterdir()))

    def test_upgrade_reports_verified_version_after_source_changes(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)
            self.initialize(target)
            version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
            original_cleanup = manager._cleanup_workspace
            original_version = manager._version_from_fs
            cleanup_complete = False

            def cleanup(filesystem: Any, transaction_id: str) -> None:
                nonlocal cleanup_complete
                original_cleanup(filesystem, transaction_id)
                cleanup_complete = True

            def read_version(filesystem: Any) -> str:
                return "999.0.0" if cleanup_complete else original_version(filesystem)

            with (
                mock.patch.object(manager, "_cleanup_workspace", side_effect=cleanup),
                mock.patch.object(manager, "_version_from_fs", side_effect=read_version),
                mock.patch("builtins.print") as output,
            ):
                manager.upgrade(target)

            self.assertTrue(cleanup_complete)
            self.assertFalse(self.journal_path_exists(target))
            output.assert_called_once_with(f"Agent+ upgraded to {version} at {target.resolve()}")

    def test_lifecycle_cli_rejects_unhashable_adoption_and_journal_fields(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)
            self.initialize(target)
            adoption = target / manager.ADOPTION_RELATIVE
            declaration = {
                "schema_version": manager.ADOPTION_SCHEMA,
                "mode": "legacy-adopted",
                "startup_check_path": manager.STARTUP_CHECK_RELATIVE,
            }
            for malformed in ([], {}):
                adoption.write_text(json.dumps({**declaration, "profile": malformed}), encoding="utf-8")
                for action in ("status", "upgrade", "doctor"):
                    with self.subTest(action=action, malformed=malformed):
                        result = self.run_command(action, "--target", str(target), expected=1)
                        self.assertEqual(result.stderr.strip(), "AGENT_PLUS_ERROR Invalid Agent+ legacy adoption profile")
            adoption.unlink()

            self.induce_commit_failure(manager, target, 2)
            journal = target / ".agent-plus/upgrade-transaction.json"
            original = self.journal(target)
            for field in ("profile", "state"):
                for malformed in ([], {}):
                    with self.subTest(field=field, malformed=malformed):
                        journal.write_text(json.dumps({**original, field: malformed}), encoding="utf-8")
                        result = self.run_command("recover", "--target", str(target), expected=1)
                        self.assertEqual(result.stderr.strip(), f"AGENT_PLUS_ERROR Invalid transaction {field}")

    def test_commit_failures_leave_one_recoverable_transaction_and_restore_exact_bytes(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            changed_file, candidate = self.seed_prior_file(target)
            snapshot = self.installation_snapshot(target)
            prior = changed_file.read_bytes()
            managed_count = len(json.loads((target / ".agent-plus/install-manifest.json").read_text())["managed_files"])
            for failure_point, fail_at in (
                ("first", 1),
                ("middle", max(2, managed_count // 2)),
                ("last", managed_count + 1),
            ):
                with self.subTest(failure_point=failure_point):
                    if self.journal_path_exists(target):
                        self.run_command("recover", "--target", str(target))
                    self.induce_commit_failure(manager, target, fail_at)
                    self.assertEqual(changed_file.read_bytes(), prior if failure_point == "first" else candidate)
                    current = self.journal(target)
                    self.assertEqual(current["schema_version"], "agent-plus-upgrade-transaction/v3")
                    self.assertEqual(current["state"], "RECOVERY_REQUIRED")
                    self.assertTrue(current["snapshot_complete"])
                    self.run_command("status", "--target", str(target), expected=1)
                    self.run_command("upgrade", "--target", str(target), expected=1)
                    transaction = target / ".agent-plus/.transactions" / current["transaction_id"]
                    snapshot_root = transaction / "snapshot"
                    stage_root = transaction / "stage"
                    recovery_paths = tuple(current["recovery_files"])
                    self.assertTrue(all((snapshot_root / relative).is_file() for relative in recovery_paths))
                    self.assertTrue(all((stage_root / relative).is_file() for relative in recovery_paths))
                    self.run_command("recover", "--target", str(target))
                    self.assert_installation_snapshot(target, snapshot)
                    self.assertFalse(self.journal_path_exists(target))
                    self.run_command("recover", "--target", str(target))

    def journal_path_exists(self, target: Path) -> bool:
        return (target / ".agent-plus/upgrade-transaction.json").exists()

    def test_recover_safely_aborts_incomplete_snapshot_journal(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            snapshot = self.installation_snapshot(target)
            calls = 0
            real_write = manager.TransactionFilesystem.write_journal

            def fail_after_initial_journal(filesystem: Any, journal: dict[str, Any]) -> None:
                nonlocal calls
                calls += 1
                if calls >= 2:
                    raise manager.ManagerError("injected durable journal write failure")
                real_write(filesystem, journal)

            with (
                mock.patch.object(
                    manager.TransactionFilesystem,
                    "write_journal",
                    new=fail_after_initial_journal,
                ),
                self.assertRaises(manager.ManagerError),
            ):
                manager.upgrade(target)

            retained = self.journal(target)
            self.assertEqual(retained["state"], "SNAPSHOTTING")
            self.assertFalse(retained["snapshot_complete"])
            self.assertEqual(retained["recovery_digests"], {})

            manager.recover(target)

            self.assert_installation_snapshot(target, snapshot)
            self.assertFalse(self.journal_path_exists(target))
            self.assertFalse(any((target / ".agent-plus/.transactions").iterdir()))
            manager.recover(target)

    def test_initial_journal_write_failure_leaves_no_untracked_workspace(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            snapshot = self.installation_snapshot(target)

            def fail_initial_journal(_filesystem: Any, _journal: dict[str, Any]) -> None:
                raise manager.ManagerError("injected initial journal write failure")

            with (
                mock.patch.object(
                    manager.TransactionFilesystem,
                    "write_journal",
                    new=fail_initial_journal,
                ),
                self.assertRaises(manager.ManagerError),
            ):
                manager.upgrade(target)

            self.assertFalse(self.journal_path_exists(target))
            manager.recover(target)
            self.assert_installation_snapshot(target, snapshot)
            transactions = target / ".agent-plus/.transactions"
            self.assertFalse(transactions.exists() and any(transactions.iterdir()))

    def test_failed_initial_journal_pending_file_is_discoverable_and_recoverable(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            snapshot = self.installation_snapshot(target)
            real_unlink = manager.os.unlink
            real_write_all = manager._write_all
            cleanup_names: list[str] = []

            def fail_journal_write(_fd: int, _data: bytes, label: str) -> None:
                if label == "upgrade-transaction.json":
                    raise manager.ManagerError("injected journal write failure")
                real_write_all(_fd, _data, label)

            def fail_pending_cleanup(path: str, *args: Any, **kwargs: Any) -> None:
                name = os.fspath(path)
                cleanup_names.append(name)
                if name == "upgrade-transaction.pending" or (
                    name.startswith(".upgrade-transaction.json.") and name.endswith(".tmp")
                ):
                    raise OSError("injected pending cleanup failure")
                real_unlink(path, *args, **kwargs)

            with (
                mock.patch.object(manager, "_require_platform", return_value=None),
                mock.patch.object(manager, "_write_all", side_effect=fail_journal_write),
                mock.patch.object(manager.os, "unlink", side_effect=fail_pending_cleanup),
                self.assertRaises(manager.ManagerError) as raised,
            ):
                manager.upgrade(target)

            agent = target / ".agent-plus"
            pending = agent / "upgrade-transaction.pending"
            self.assertTrue(
                pending.is_file(),
                (str(raised.exception), cleanup_names, tuple(path.name for path in agent.iterdir())),
            )
            self.assertFalse(self.journal_path_exists(target))

            manager.recover(target)

            self.assert_installation_snapshot(target, snapshot)
            self.assertFalse(pending.exists())
            self.assertFalse(
                tuple(agent.glob(".upgrade-transaction.json.*.tmp")),
            )

    def test_workspace_creation_failure_retains_discoverable_abort_route(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            snapshot = self.installation_snapshot(target)
            real_workspace = manager.TransactionFilesystem.workspace

            def fail_workspace_creation(
                filesystem: Any,
                transaction_id: str,
                *,
                create: bool = False,
            ) -> Any:
                if create:
                    raise manager.ManagerError("injected workspace creation failure")
                return real_workspace(filesystem, transaction_id, create=create)

            with (
                mock.patch.object(
                    manager.TransactionFilesystem,
                    "workspace",
                    new=fail_workspace_creation,
                ),
                self.assertRaises(manager.ManagerError),
            ):
                manager.upgrade(target)

            self.assertTrue(self.journal_path_exists(target))
            self.assertEqual(self.journal(target)["state"], "ABORTED")
            manager.recover(target)
            self.assert_installation_snapshot(target, snapshot)
            self.assertFalse(self.journal_path_exists(target))
            self.assertFalse(any((target / ".agent-plus/.transactions").iterdir()))

    def test_pending_journal_blocks_commands_and_rejects_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "project"
            target.mkdir()
            self.initialize(target)
            pending = target / ".agent-plus/upgrade-transaction.pending"
            pending.write_bytes(b"incomplete journal bytes")

            self.run_command("status", "--target", str(target), expected=1)
            self.run_command("upgrade", "--target", str(target), expected=1)
            self.run_command("recover", "--target", str(target))
            self.assertFalse(pending.exists())
            self.run_command("status", "--target", str(target))

            sentinel = root / "external-sentinel"
            sentinel_bytes = b"external pending target\n"
            sentinel.write_bytes(sentinel_bytes)
            pending.symlink_to(sentinel)

            self.run_command("status", "--target", str(target), expected=1)
            self.run_command("recover", "--target", str(target), expected=1)
            self.assertTrue(pending.is_symlink())
            self.assertEqual(sentinel.read_bytes(), sentinel_bytes)

    def test_partial_restore_failure_is_resumable_without_consuming_snapshot(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            changed_file, candidate = self.seed_prior_file(target, commit_index=1)
            snapshot = self.installation_snapshot(target)
            self.induce_commit_failure(manager, target, 3)
            self.assertEqual(changed_file.read_bytes(), candidate)
            before = self.journal(target)
            transaction = target / ".agent-plus/.transactions" / before["transaction_id"]
            recovery_files = tuple(before["recovery_files"])
            calls = 0
            real_restore = manager._copy_to_atomic_restore

            def fail_restore(
                source_fd: int,
                destination_parent_fd: int,
                destination_name: str,
                expected: str,
                live: Any,
            ) -> str:
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise manager.ManagerError("injected partial restore failure")
                return real_restore(source_fd, destination_parent_fd, destination_name, expected, live)

            with (
                mock.patch.object(manager, "_copy_to_atomic_restore", side_effect=fail_restore),
                self.assertRaisesRegex(manager.ManagerError, "injected partial restore failure.*retry recover"),
            ):
                manager.recover(target)
            self.assertEqual(calls, 2)
            self.assertEqual(changed_file.read_bytes(), candidate)
            failed = self.journal(target)
            self.assertEqual(failed["state"], "RECOVERY_REQUIRED")
            self.assertEqual(
                tuple(sorted(failed["recovery_files"])),
                recovery_files,
            )
            self.assertTrue(all((transaction / "snapshot" / relative).is_file() for relative in recovery_files))
            manager.recover(target)
            self.assert_installation_snapshot(target, snapshot)
            self.assertFalse(self.journal_path_exists(target))

    def test_recovery_rejects_swapped_planning_ancestor_without_external_write(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "project"
            target.mkdir()
            self.initialize(target)
            self.induce_commit_failure(manager, target, 2)

            external = root / "external"
            (external / "templates").mkdir(parents=True)
            sentinel = external / "templates/ESSENTIAL-TASK.md"
            sentinel_bytes = b"external sentinel must remain unchanged\n"
            sentinel.write_bytes(sentinel_bytes)
            local_planning = target / ".planning"
            preserved_planning = target / ".planning.before-swap"
            local_planning.rename(preserved_planning)
            local_planning.symlink_to(external, target_is_directory=True)

            with self.assertRaises(manager.ManagerError):
                manager.recover(target)
            self.assertEqual(sentinel.read_bytes(), sentinel_bytes)
            self.assertTrue(self.journal_path_exists(target))
            self.assertEqual(self.journal(target)["state"], "RECOVERY_REQUIRED")
            self.assertTrue(local_planning.is_symlink())

            local_planning.unlink()
            preserved_planning.rename(local_planning)
            manager.recover(target)
            self.assertFalse(self.journal_path_exists(target))

    def test_commit_rejects_swapped_planning_ancestor_without_external_write(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "project"
            target.mkdir()
            self.initialize(target)
            external = root / "external"
            (external / "templates").mkdir(parents=True)
            sentinel = external / "templates/ESSENTIAL-TASK.md"
            sentinel_bytes = b"external commit sentinel must remain unchanged\n"
            sentinel.write_bytes(sentinel_bytes)
            real_replace = manager._replace_for_upgrade
            swapped = False

            def swap_before_planning_commit(
                source_fd: int,
                destination_parent_fd: int,
                destination_name: str,
                phase: str,
                expected: str,
                live: Any,
                workspace_fd: int,
            ) -> str:
                nonlocal swapped
                if destination_name == "ESSENTIAL-TASK.md" and not swapped:
                    local_planning = target / ".planning"
                    preserved_planning = target / ".planning.before-swap"
                    local_planning.rename(preserved_planning)
                    local_planning.symlink_to(external, target_is_directory=True)
                    swapped = True
                return real_replace(source_fd, destination_parent_fd, destination_name, phase, expected, live, workspace_fd)

            with (
                mock.patch.object(manager, "_replace_for_upgrade", side_effect=swap_before_planning_commit),
                self.assertRaises(manager.ManagerError),
            ):
                manager.upgrade(target)
            self.assertTrue(swapped)
            self.assertEqual(sentinel.read_bytes(), sentinel_bytes)
            self.assertTrue(self.journal_path_exists(target))
            self.assertEqual(self.journal(target)["state"], "RECOVERY_REQUIRED")
            self.assertTrue((target / ".planning").is_symlink())

            local_planning = target / ".planning"
            preserved_planning = target / ".planning.before-swap"
            local_planning.unlink()
            preserved_planning.rename(local_planning)
            manager.recover(target)
            self.assertFalse(self.journal_path_exists(target))

    def test_killed_upgrade_is_detected_and_recovered_after_restart(self) -> None:
        probe = """
import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "agent_plus_child", Path("scripts/agent_plus_manager.py")
)
manager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(manager)
replace = manager._replace_for_upgrade

def pause_after_replace(*args, **kwargs):
    result = replace(*args, **kwargs)
    print("replacement published", flush=True)
    sys.stdin.read(1)
    return result

manager._replace_for_upgrade = pause_after_replace
manager.upgrade(Path(sys.argv[1]))
"""
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            manifest_path = target / ".agent-plus/install-manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            first = min(manifest["managed_files"])
            victim = target / first
            candidate_bytes = victim.read_bytes()
            prior_bytes = b"synthetic prior release bytes\n"
            self.assertNotEqual(prior_bytes, candidate_bytes)
            victim.write_bytes(prior_bytes)
            manifest["managed_files"][first] = hashlib.sha256(prior_bytes).hexdigest()
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            snapshot = self.installation_snapshot(target)
            with subprocess.Popen(
                [sys.executable, "-c", probe, str(target)],
                cwd=ROOT,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            ) as child:
                try:
                    readable, _, _ = select.select([child.stdout], [], [], 10)
                    self.assertTrue(readable, "Timed out waiting for the first replacement")
                    self.assertEqual(child.stdout.readline().strip(), "replacement published")
                    self.assertIsNone(child.poll())
                    journal = self.journal(target)
                    self.assertEqual(journal["state"], "COMMITTING")
                    self.assertEqual(journal["commit_files"][0], first)
                    self.assertEqual(journal["committed_files"], [])
                    self.assertEqual(victim.read_bytes(), candidate_bytes)
                finally:
                    child.kill()
                    _, stderr = child.communicate(timeout=5)
                self.assertEqual(child.returncode, -signal.SIGKILL, stderr)
            self.run_command("status", "--target", str(target), expected=1)
            self.run_command("recover", "--target", str(target))
            self.assert_installation_snapshot(target, snapshot)
            self.assertFalse(self.journal_path_exists(target))

    def test_snapshot_and_journal_integrity_fail_closed_before_restore(self) -> None:
        manager = self.load_manager()
        for attack in ("snapshot", "journal"):
            with self.subTest(attack=attack), tempfile.TemporaryDirectory() as temporary:
                target = Path(temporary) / "project"
                target.mkdir()
                self.initialize(target)
                self.seed_prior_file(target)
                original = self.installation_snapshot(target)
                self.induce_commit_failure(manager, target, 2)
                mixed = self.installation_snapshot(target)
                journal = self.journal(target)
                if attack == "snapshot":
                    transaction = target / ".agent-plus/.transactions" / journal["transaction_id"]
                    victim = transaction / "snapshot" / next(iter(journal["recovery_files"]))
                    victim.chmod(0o644)
                    victim.write_bytes(b"tampered snapshot")
                    diagnostic = "Recovery snapshot integrity mismatch: "
                else:
                    (target / ".agent-plus/upgrade-transaction.json").write_text(
                        '{"schema_version":"agent-plus-upgrade-transaction/v1"}',
                        encoding="utf-8",
                    )
                    diagnostic = "Invalid Agent+ transaction journal"
                result = self.run_command("recover", "--target", str(target), expected=1)
                self.assertTrue(result.stderr.startswith(f"AGENT_PLUS_ERROR {diagnostic}"), result.stderr)
                if attack == "snapshot":
                    self.assertEqual(self.journal(target)["state"], "RECOVERY_REQUIRED")
                self.assertEqual(self.installation_snapshot(target), mixed)
                self.assertNotEqual(original, mixed)

    def test_recovered_journal_cannot_cleanup_unauthenticated_mixed_target(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            original = self.installation_snapshot(target)
            self.induce_commit_failure(manager, target, 2)

            mixed_bytes = b"attempt-07 mixed managed bytes\n"
            (target / "AGENTS.md").write_bytes(mixed_bytes)
            mixed = self.installation_snapshot(target)
            journal = self.journal(target)
            journal["state"] = "RECOVERED"
            journal["restored_files"] = list(journal["recovery_files"])
            journal["last_error"] = ""
            (target / ".agent-plus/upgrade-transaction.json").write_text(
                json.dumps(journal, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )

            with self.assertRaises(manager.ManagerError):
                manager.recover(target)

            self.assertEqual((target / "AGENTS.md").read_bytes(), mixed_bytes)
            self.assertEqual(self.installation_snapshot(target), mixed)
            self.assertTrue(self.journal_path_exists(target))
            self.assertTrue(
                (target / ".agent-plus/.transactions" / journal["transaction_id"]).is_dir()
            )
            self.assertEqual(self.journal(target)["state"], "RECOVERY_REQUIRED")

            with self.assertRaisesRegex(manager.ManagerError, "Managed destination changed"):
                manager.recover(target)
            self.assertEqual((target / "AGENTS.md").read_bytes(), mixed_bytes)
            (target / "AGENTS.md").write_bytes(original["AGENTS.md"])
            manager.recover(target)
            self.assert_installation_snapshot(target, original)
            self.assertFalse(self.journal_path_exists(target))

    def test_incomplete_recovery_set_is_rejected_without_false_success(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            self.induce_commit_failure(manager, target, 2)
            before = self.installation_snapshot(target)
            journal = self.journal(target)
            omitted = journal["recovery_files"].pop()
            journal["recovery_digests"].pop(omitted)
            (target / ".agent-plus/upgrade-transaction.json").write_text(
                json.dumps(journal, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(manager.ManagerError):
                manager.recover(target)
            self.assertEqual(self.installation_snapshot(target), before)
            self.assertTrue((target / ".agent-plus/upgrade-transaction.json").is_file())

    def test_coordinated_journal_subset_cannot_redefine_the_release(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            self.induce_commit_failure(manager, target, 2)
            before = self.installation_snapshot(target)
            journal = self.journal(target)
            omitted = journal["committed_files"][0]
            journal["managed_files"].remove(omitted)
            journal["recovery_files"].remove(omitted)
            journal["recovery_digests"].pop(omitted)
            journal["candidate_managed_files"].pop(omitted)
            journal["commit_files"].remove(omitted)
            journal["committed_files"].remove(omitted)
            (target / ".agent-plus/upgrade-transaction.json").write_text(
                json.dumps(journal, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(manager.ManagerError):
                manager.recover(target)
            self.assertEqual(self.installation_snapshot(target), before)

    def test_complete_output_contract_is_managed_and_drift_checked(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            manifest = json.loads(
                (target / ".agent-plus/install-manifest.json").read_text(encoding="utf-8")
            )
            for relative in (
                "AI_AGENT_OUTPUT_POLICY.md",
                ".cursor/rules/agent-plus-output.mdc",
                "scripts/interface_consumer_guard.py",
                "tests/test_interface_consumer_guard.py",
            ):
                self.assertIn(relative, manifest["managed_files"])
                self.assertTrue((target / relative).is_file(), relative)
            (target / "AI_AGENT_OUTPUT_POLICY.md").write_text(
                "replaced output contract\n", encoding="utf-8"
            )
            self.run_command("status", "--target", str(target), expected=1)

    def test_snapshot_symlink_and_destination_symlink_are_rejected(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            self.induce_commit_failure(manager, target, 2)
            journal = self.journal(target)
            transaction = target / ".agent-plus/.transactions" / journal["transaction_id"]
            victim = transaction / "snapshot" / next(iter(journal["recovery_files"]))
            target_bytes = target / next(iter(journal["recovery_files"]))
            victim.parent.chmod(0o755)
            victim.chmod(0o644)
            victim.unlink()
            victim.symlink_to(target_bytes)
            with self.assertRaises(manager.ManagerError):
                manager.recover(target)

    def test_descriptor_anchored_snapshot_workspace_swap_does_not_escape(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "project"
            target.mkdir()
            self.initialize(target)
            external = root / "external"
            external.mkdir()
            sentinel = external / "AGENTS.md"
            sentinel_bytes = b"snapshot external sentinel\n"
            sentinel.write_bytes(sentinel_bytes)
            real_copy = manager._copy_for_upgrade
            swapped = False

            def swap_snapshot(
                source_fd: int,
                destination_parent_fd: int,
                destination_name: str,
                phase: str,
                expected: str | None = None,
            ) -> str:
                nonlocal swapped
                if phase == "snapshot" and not swapped:
                    transaction_id = self.journal(target)["transaction_id"]
                    local = target / ".agent-plus/.transactions" / transaction_id / "snapshot"
                    preserved = local.with_name("snapshot.before-swap")
                    local.rename(preserved)
                    local.symlink_to(external, target_is_directory=True)
                    swapped = True
                return real_copy(source_fd, destination_parent_fd, destination_name, phase, expected)

            with (
                mock.patch.object(manager, "_copy_for_upgrade", side_effect=swap_snapshot),
                self.assertRaises(manager.ManagerError),
            ):
                manager.upgrade(target)
            self.assertTrue(swapped)
            self.assertEqual(sentinel.read_bytes(), sentinel_bytes)
            transaction_id = self.journal(target)["transaction_id"]
            local = target / ".agent-plus/.transactions" / transaction_id / "snapshot"
            preserved = local.with_name("snapshot.before-swap")
            local.unlink()
            preserved.rename(local)
            manager.recover(target)
            self.assertFalse(self.journal_path_exists(target))

    def test_descriptor_anchored_stage_source_swap_does_not_consume_or_escape(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "project"
            target.mkdir()
            self.initialize(target)
            external = root / "external"
            (external / "templates").mkdir(parents=True)
            sentinel = external / "templates/ESSENTIAL-TASK.md"
            sentinel_bytes = b"stage external sentinel\n"
            sentinel.write_bytes(sentinel_bytes)
            real_replace = manager._replace_for_upgrade
            swapped = False

            def swap_stage(
                source_fd: int,
                destination_parent_fd: int,
                destination_name: str,
                phase: str,
                expected: str,
                live: Any,
                workspace_fd: int,
            ) -> str:
                nonlocal swapped
                if phase == "commit" and destination_name == "ESSENTIAL-TASK.md" and not swapped:
                    transaction_id = self.journal(target)["transaction_id"]
                    local = target / ".agent-plus/.transactions" / transaction_id / "stage/.planning"
                    preserved = local.with_name(".planning.before-swap")
                    local.rename(preserved)
                    local.symlink_to(external, target_is_directory=True)
                    swapped = True
                return real_replace(source_fd, destination_parent_fd, destination_name, phase, expected, live, workspace_fd)

            with (
                mock.patch.object(manager, "_replace_for_upgrade", side_effect=swap_stage),
                self.assertRaises(manager.ManagerError),
            ):
                manager.upgrade(target)
            self.assertTrue(swapped)
            self.assertEqual(sentinel.read_bytes(), sentinel_bytes)
            transaction_id = self.journal(target)["transaction_id"]
            local = target / ".agent-plus/.transactions" / transaction_id / "stage/.planning"
            preserved = local.with_name(".planning.before-swap")
            local.unlink()
            preserved.rename(local)
            manager.recover(target)
            self.assertFalse(self.journal_path_exists(target))

    def test_source_handle_remains_bound_when_source_path_is_swapped(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source_root = root / "source"
            destination_root = root / "destination"
            source_root.mkdir()
            destination_root.mkdir()
            source = source_root / "payload"
            original = b"opened source bytes\n"
            source.write_bytes(original)
            external = root / "external-payload"
            external_bytes = b"external source must not be read\n"
            external.write_bytes(external_bytes)
            source_root_fd = manager._open_root(source_root, "synthetic source")
            destination_fd = manager._open_root(destination_root, "synthetic destination")
            source_fd = manager._open_regular(source_root_fd, "payload")
            try:
                source.rename(source_root / "payload.before-swap")
                source.symlink_to(external)
                manager._copy_for_upgrade(
                    source_fd,
                    destination_fd,
                    "payload.copy",
                    "source-handle",
                    manager._hash_bytes(original),
                )
            finally:
                os.close(source_fd)
                os.close(source_root_fd)
                os.close(destination_fd)
            self.assertEqual((destination_root / "payload.copy").read_bytes(), original)
            self.assertEqual(external.read_bytes(), external_bytes)

    def test_restart_reopen_rejects_swapped_transaction_ancestor(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "project"
            target.mkdir()
            self.initialize(target)
            self.induce_commit_failure(manager, target, 2)
            external = root / "external"
            external.mkdir()
            sentinel = external / "sentinel"
            sentinel_bytes = b"restart external sentinel\n"
            sentinel.write_bytes(sentinel_bytes)
            transactions = target / ".agent-plus/.transactions"
            preserved = target / ".agent-plus/.transactions.before-swap"
            transactions.rename(preserved)
            transactions.symlink_to(external, target_is_directory=True)
            with self.assertRaises(manager.ManagerError):
                manager.recover(target)
            self.assertEqual(sentinel.read_bytes(), sentinel_bytes)
            self.assertTrue(self.journal_path_exists(target))
            transactions.unlink()
            preserved.rename(transactions)
            manager.recover(target)
            self.assertFalse(self.journal_path_exists(target))

    def test_staging_and_snapshot_failures_are_typed_and_recoverable(self) -> None:
        manager = self.load_manager()
        for phase in ("snapshot", "stage"):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as temporary:
                target = Path(temporary) / "project"
                target.mkdir()
                self.initialize(target)
                original = self.installation_snapshot(target)
                real_copy = manager._copy_for_upgrade
                calls = 0

                def fail_copy(
                    source_fd: int,
                    destination_parent_fd: int,
                    destination_name: str,
                    copy_phase: str,
                    expected: str | None = None,
                    injected_phase: str = phase,
                    copy_function: Any = real_copy,
                ) -> str:
                    nonlocal calls
                    if copy_phase == injected_phase:
                        calls += 1
                        if calls == 1:
                            raise manager.ManagerError(f"injected {injected_phase} failure")
                    return copy_function(
                        source_fd,
                        destination_parent_fd,
                        destination_name,
                        copy_phase,
                        expected,
                    )

                with (
                    mock.patch.object(manager, "_copy_for_upgrade", side_effect=fail_copy),
                    self.assertRaisesRegex(manager.ManagerError, f"injected {phase} failure"),
                ):
                    manager.upgrade(target)
                self.assertEqual(calls, 1)
                journal = self.journal(target)
                self.assertEqual(journal["state"], "ABORTED" if phase == "snapshot" else "RECOVERY_REQUIRED")
                self.assertEqual(journal["snapshot_complete"], phase == "stage")
                self.assertFalse(journal["stage_complete"])
                self.assert_installation_snapshot(target, original)
                self.run_command("recover", "--target", str(target))
                self.assertFalse(self.journal_path_exists(target))

    def test_cleanup_failure_retains_terminal_state_for_recover(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            captured: dict[str, str] = {}

            def fail_cleanup(parent_fd: int, name: str) -> None:
                captured["transaction"] = name
                raise manager.ManagerError("injected cleanup failure")

            with (
                mock.patch.object(manager, "_remove_tree_at", side_effect=fail_cleanup),
                self.assertRaises(manager.ManagerError) as raised,
            ):
                manager.upgrade(target)
            self.assertIn("cleanup", str(raised.exception))
            self.assertEqual(self.journal(target)["state"], "COMMITTED")
            transaction = target / ".agent-plus/.transactions" / captured["transaction"]
            self.assertTrue(transaction.is_dir())
            manager.recover(target)
            self.assertFalse(self.journal_path_exists(target))
            self.assertFalse(transaction.exists())
            self.run_command("status", "--target", str(target))

    def test_lock_blocks_upgrade_status_and_recover(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            lock = target / ".agent-plus/upgrade.lock"
            with subprocess.Popen(
                [
                    sys.executable,
                    "-c",
                    (
                        "import fcntl, os, sys; "
                        "fd=os.open(sys.argv[1], os.O_RDWR|os.O_CREAT, 0o600); "
                        "fcntl.flock(fd, fcntl.LOCK_EX); print('LOCKED', flush=True); "
                        "sys.stdin.read()"
                    ),
                    str(lock),
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
            ) as child:
                try:
                    readable, _, _ = select.select([child.stdout], [], [], 5)
                    self.assertTrue(readable, "Timed out waiting for the lock holder")
                    self.assertEqual(child.stdout.readline().strip(), "LOCKED")
                    for action in ("status", "upgrade", "recover"):
                        with self.subTest(action=action):
                            result = self.run_command(action, "--target", str(target), expected=1, timeout=5)
                            self.assertEqual(
                                result.stderr.strip(),
                                "AGENT_PLUS_ERROR Another Agent+ upgrade or recover is in progress",
                            )
                finally:
                    child.kill()
                    child.wait(timeout=5)
            self.run_command("status", "--target", str(target), timeout=5)

    def test_lock_release_preserves_replacement_owner(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            lock = target / ".agent-plus/upgrade.lock"
            displaced = target / ".agent-plus/upgrade.lock.displaced"
            with manager.TransactionFilesystem(target) as filesystem:
                with filesystem.lock(allow_stale=False):
                    lock.rename(displaced)
                    replacement = b"replacement-owner\n"
                    lock.write_bytes(replacement)
                self.assertEqual(lock.read_bytes(), replacement)

    def test_programmer_errors_are_not_swallowed_as_manager_errors(self) -> None:
        manager = self.load_manager()
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            with (
                mock.patch.object(manager, "_managed_sources", side_effect=ValueError("programmer error")),
                self.assertRaises(ValueError),
            ):
                manager.status(target)

    def test_drift_manifest_and_managed_symlinks_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "project"
            target.mkdir()
            self.initialize(target)
            managed = target / "AGENTS.md"
            moved = target / "AGENTS.original"
            managed.rename(moved)
            managed.symlink_to(moved)
            self.run_command("status", "--target", str(target), expected=1)

    def test_discovery_skill_contract_remains_bound_to_router(self) -> None:
        skill_root = ROOT / "skills" / "agent-plus-discovery-grill"
        required = (
            skill_root / "SKILL.md",
            skill_root / "agents" / "openai.yaml",
            skill_root / "assets" / "PROJECT-DISCOVERY.md",
            skill_root / "references" / "attribution.md",
            skill_root / "references" / "MATT-POCOCK-LICENSE.txt",
        )
        for path in required:
            self.assertTrue(path.is_file(), str(path))
        template = (skill_root / "assets" / "PROJECT-DISCOVERY.md").read_text(encoding="utf-8")
        router = (ROOT / "skills" / "agent-plus" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("schema: agent-plus-project-discovery/v1", template)
        for field in (
            "owner_confirmation: AWAITING",
            "handoff_task",
            "handoff_stop_condition",
            "handoff_acceptance_check",
        ):
            self.assertIn(field, template)
        self.assertIn("$agent-plus-discovery-grill", router)


if __name__ == "__main__":
    unittest.main()
