from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StartupContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Keep a private executable, never a link to the working tree. Check a
        # healthy first launch before timing individual startup failure paths.
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        root = Path(scratch.name)
        cls.context = Path(shutil.copy2(ROOT / 'scripts/ai-context.sh', root))
        project = cls.make_project(root)
        result = subprocess.run([str(project / 'scripts/ai-context.sh')], cwd=root,
                                capture_output=True, text=True, timeout=10, check=True)
        if 'AGENTS.md CONTENT' not in result.stdout:
            raise AssertionError('missing startup context')

    @classmethod
    def make_project(cls, base: Path) -> Path:
        project = base / 'project with spaces'
        (project / 'scripts').mkdir(parents=True)
        (project / '.planning').mkdir()
        (project / '.agent-plus').mkdir()
        os.link(cls.context, project / 'scripts/ai-context.sh')
        for name in ['AGENTS.md', 'AI_WORKFLOW.md', 'ESSENTIAL_WORK_PROTOCOL.md', 'AI_AGENT_OUTPUT_POLICY.md', '.claude-memory.md', '.planning/STATE.md']:
            (project / name).write_text(f'{name} CONTENT\n', encoding='utf-8')
        return project

    def run_context(self, project: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([str(project / 'scripts/ai-context.sh'), *arguments], cwd=project.parent,
                              capture_output=True, text=True, timeout=3)

    def test_empty_controls_never_emit_a_startup_packet(self) -> None:
        for name in ('AGENTS.md', 'AI_AGENT_OUTPUT_POLICY.md', 'AI_WORKFLOW.md',
                     'ESSENTIAL_WORK_PROTOCOL.md'):
            for after_hook in (False, True):
                for args in [(), ('--instructions-loaded',)]:
                    with self.subTest(name=name, hook=after_hook, args=args), tempfile.TemporaryDirectory() as tmp:
                        project = self.make_project(Path(tmp))
                        if after_hook:
                            hook = project / '.agent-plus/project-startup-check.sh'
                            hook.write_text(f'#!/bin/sh\n: > {name}\n')
                            hook.chmod(0o755)
                        else:
                            (project / name).write_text('  \n')
                        result = self.run_context(project, *args)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertEqual(result.stdout, '')
                        self.assertIn(name, result.stderr)

    def test_failed_git_status_cannot_report_a_clean_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = self.make_project(Path(tmp))
            (project / '.git').write_text('gitdir: missing\n')
            for args in [(), ('--instructions-loaded',)]:
                result = self.run_context(project, *args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, '')
                self.assertIn('git status', result.stderr)

    def test_complete_current_files_and_explicit_procedure_references(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.make_project(Path(temporary))
            for name in ['AGENTS.md', '.claude-memory.md', '.planning/STATE.md']:
                (project / name).write_text(('history\n' * 350) + f'{name} END-OF-FILE\n')
            result = self.run_context(project)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ['AGENTS.md', '.claude-memory.md', '.planning/STATE.md']:
                self.assertIn(f'{name} END-OF-FILE', result.stdout)
            self.assertIn('AI_AGENT_OUTPUT_POLICY.md CONTENT', result.stdout)
            self.assertIn('Both remain binding', result.stdout)
            self.assertIn('AI_WORKFLOW.md before model assignment', result.stdout)

    def test_instructions_loaded_omits_only_the_instructions_section(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.make_project(Path(temporary))
            hook = project / '.agent-plus/project-startup-check.sh'
            hook.write_text('#!/bin/sh\necho ran\necho fresh > .claude-memory.md\n')
            hook.chmod(0o755)
            full = self.run_context(project)
            lean = self.run_context(project, '--instructions-loaded')
            self.assertEqual(full.returncode, 0, full.stderr)
            self.assertEqual(lean.returncode, 0, lean.stderr)
            self.assertEqual(full.stderr, lean.stderr)
            instructions = '## AGENTS.md\nAGENTS.md CONTENT\n\n'
            self.assertTrue(full.stdout.startswith('ran\n' + instructions))
            self.assertIn('## .claude-memory.md\nfresh\n', lean.stdout)
            self.assertEqual(lean.stdout, full.stdout.replace(instructions, '', 1))

    def test_both_modes_check_installation_before_running_hook(self) -> None:
        for args in [(), ('--instructions-loaded',)]:
            with self.subTest(args=args), tempfile.TemporaryDirectory() as directory:
                project = Path(directory)
                subprocess.run([str(ROOT / 'scripts/agent-plus'), 'init', '--target', directory,
                                '--profile', 'product', '--brain-note', 'Synthetic Example'],
                               cwd=ROOT, capture_output=True, check=True)
                agent = project / '.agent-plus'
                hook = agent / 'project-startup-check.sh'
                runs = project / 'runs'
                hook.write_text('#!/bin/sh\necho ran >> runs\necho ran\n')
                hook.chmod(0o755)
                self.assertIn('ran', self.run_context(project, *args).stdout)
                self.assertEqual(runs.read_text(), 'ran\n')
                runs.unlink()
                for name in ('upgrade-transaction.pending', 'upgrade-transaction.json'):
                    marker = agent / name
                    marker.touch()
                    result = self.run_context(project, *args)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, '')
                    self.assertFalse(runs.exists())
                    marker.unlink()
                (project / 'AGENTS.md').write_text('Unexpected change')
                result = self.run_context(project, *args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, '')
                self.assertFalse(runs.exists())

    def test_invalid_startup_arguments_fail_before_the_hook(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.make_project(Path(temporary))
            hook = project / '.agent-plus/project-startup-check.sh'
            hook.write_text('#!/bin/sh\necho ran >> runs\necho ran\n')
            hook.chmod(0o755)
            for arguments in [('--instructions',), ('--instructions-loaded', 'extra'),
                              ('--instructions-loaded', '--instructions-loaded')]:
                with self.subTest(arguments=arguments):
                    result = self.run_context(project, *arguments)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, '')
                    self.assertIn('Usage: ai-context.sh [--instructions-loaded]', result.stderr)
                    self.assertFalse((project / 'runs').exists())

    def test_instructions_loaded_emits_instructions_when_hook_updates_them(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.make_project(Path(temporary))
            hook = project / '.agent-plus/project-startup-check.sh'
            hook.write_text('#!/bin/sh\necho current instructions > AGENTS.md\n')
            hook.chmod(0o755)
            result = self.run_context(project, '--instructions-loaded')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(result.stdout.startswith('## AGENTS.md\ncurrent instructions\n\n'))

    def test_instructions_loaded_validates_instructions_and_other_context(self) -> None:
        for kind in ['missing', 'symlink', 'fifo', 'invalid-utf8', 'empty-after-hook', 'invalid-policy']:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temporary:
                project = self.make_project(Path(temporary))
                instructions = project / 'AGENTS.md'
                if kind == 'missing':
                    instructions.unlink()
                elif kind == 'symlink':
                    instructions.unlink()
                    instructions.symlink_to(project / 'AI_AGENT_OUTPUT_POLICY.md')
                elif kind == 'fifo':
                    instructions.unlink()
                    os.mkfifo(instructions)
                elif kind == 'invalid-utf8':
                    instructions.write_bytes(b'\xff')
                elif kind == 'empty-after-hook':
                    hook = project / '.agent-plus/project-startup-check.sh'
                    hook.write_text("#!/bin/sh\nprintf '   \\n' > AGENTS.md\n")
                    hook.chmod(0o755)
                else:
                    (project / 'AI_AGENT_OUTPUT_POLICY.md').write_bytes(b'\xff')

                result = self.run_context(project, '--instructions-loaded')
                expected_file = 'AI_AGENT_OUTPUT_POLICY.md' if kind == 'invalid-policy' else 'AGENTS.md'
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, '')
                self.assertIn(expected_file, result.stderr)

    def test_explicit_history_is_referenced_without_hiding_current_limits(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.make_project(Path(temporary))
            for name in ['.claude-memory.md', '.planning/STATE.md']:
                (project / name).write_text(
                    'Current: BLOCK-SOURCE. Next: inspect authorized inputs.\n'
                    'Restart: scripts/ai-context.sh\n\n## Historical records\n'
                    'OBSOLETE-NEXT-ACTION\n', encoding='utf-8')
            # The same heading never suppresses binding instructions.
            (project / 'AGENTS.md').write_text(
                'Instructions\n\n## Historical records\nBINDING-CONTROL\n')
            result = self.run_context(project)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('BLOCK-SOURCE', result.stdout)
            self.assertIn('Restart: scripts/ai-context.sh', result.stdout)
            self.assertIn('BINDING-CONTROL', result.stdout)
            self.assertNotIn('OBSOLETE-NEXT-ACTION', result.stdout)
            for name in ['.claude-memory.md', '.planning/STATE.md']:
                self.assertIn(f'Retained history: {name}', result.stdout)
                self.assertIn('OBSOLETE-NEXT-ACTION', (project / name).read_text())

    def test_history_heading_at_start_is_not_current_context(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.make_project(Path(temporary))
            history = '## Historical records\nSTART-OF-FILE-ARCHIVE\n'
            for name in ['.claude-memory.md', '.planning/STATE.md']:
                (project / name).write_text(history, encoding='utf-8')
            result = self.run_context(project)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('START-OF-FILE-ARCHIVE', result.stdout)
            self.assertIn('AGENTS.md CONTENT', result.stdout)
            for name in ['.claude-memory.md', '.planning/STATE.md']:
                self.assertIn(f'Retained history: {name}', result.stdout)
                self.assertEqual((project / name).read_text(), history)

    def test_failing_hook_prevents_context(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.make_project(Path(temporary))
            hook = project / '.agent-plus/project-startup-check.sh'
            hook.write_text('#!/bin/sh\nexit 19\n'); hook.chmod(0o755)
            for arguments in [(), ('--instructions-loaded',)]:
                with self.subTest(arguments=arguments):
                    result = self.run_context(project, *arguments)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, '')
                    self.assertIn('exit status 19', result.stderr)

    def test_procedures_checked_before_hook_and_state_read_after_hook(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.make_project(Path(temporary))
            hook = project / '.agent-plus/project-startup-check.sh'
            hook.write_text('#!/bin/sh\necho ran >> runs\necho fresh > .claude-memory.md\n')
            hook.chmod(0o755)
            protocol = project / 'ESSENTIAL_WORK_PROTOCOL.md'
            protocol.write_bytes(b'\xff')
            result = self.run_context(project)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, '')
            self.assertFalse((project / 'runs').exists())

            protocol.write_text('Required procedure\n')
            result = self.run_context(project)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('## .claude-memory.md\nfresh\n', result.stdout)
            self.assertEqual((project / 'runs').read_text(), 'ran\n')

    def test_invalid_utf8_late_in_history_prevents_partial_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.make_project(Path(temporary))
            (project / '.planning/STATE.md').write_bytes(
                b'Current\n## Historical records\n' + b'x' * 150_000 + b'\xff')
            result = self.run_context(project)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, '')

    def test_unsafe_or_unreadable_output_policy_never_emits_partial_packet(self) -> None:
        for kind in ['missing', 'symlink', 'fifo', 'directory', 'invalid-utf8']:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temporary:
                project = self.make_project(Path(temporary))
                policy = project / 'AI_AGENT_OUTPUT_POLICY.md'; policy.unlink()
                if kind == 'symlink': policy.symlink_to(project / 'AGENTS.md')
                elif kind == 'fifo': os.mkfifo(policy)
                elif kind == 'directory': policy.mkdir()
                elif kind == 'invalid-utf8': policy.write_bytes(b'\xff')
                result = self.run_context(project)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('## AGENTS.md', result.stdout)

    def test_state_symlink_parent_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.make_project(Path(temporary))
            (project / '.planning').rename(project / 'saved-planning')
            (project / '.planning').symlink_to(project / 'saved-planning', target_is_directory=True)
            result = self.run_context(project)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('## AGENTS.md', result.stdout)

    def test_missing_workflow_still_blocks_before_context(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.make_project(Path(temporary))
            (project / 'AI_WORKFLOW.md').unlink()
            result = self.run_context(project)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('## AGENTS.md', result.stdout)


class SkillDiscoveryTests(unittest.TestCase):
    def test_every_public_skill_has_unique_metadata_and_exact_discovery_target(self) -> None:
        names: set[str] = set()
        skills = list((ROOT / 'skills').glob('*/SKILL.md'))
        for path in skills:
            text = path.read_text()
            self.assertTrue(text.startswith('---\n'), str(path))
            frontmatter = text.split('---', 2)[1]
            name = re.search(r'^name: ([a-z][a-z0-9-]+)$', frontmatter, re.M)
            description = re.search(r'^description: (.+)$', frontmatter, re.M)
            self.assertIsNotNone(name, str(path)); self.assertIsNotNone(description, str(path))
            assert name and description
            self.assertNotIn(name[1], names)
            names.add(name[1])
            self.assertLessEqual(len(description[1]), 400)
            mirror = ROOT / '.agents/skills' / name[1]
            self.assertTrue(mirror.is_dir(), str(mirror))
            self.assertFalse(mirror.is_symlink(), str(mirror))
            def inventory(directory: Path) -> dict[str, tuple[bytes, int]]:
                result: dict[str, tuple[bytes, int]] = {}
                for entry in directory.rglob('*'):
                    self.assertFalse(entry.is_symlink(), str(entry))
                    if '__pycache__' in entry.parts or entry.suffix == '.pyc':
                        continue
                    if entry.is_file():
                        result[entry.relative_to(directory).as_posix()] = (
                            entry.read_bytes(), entry.stat().st_mode & 0o777
                        )
                    else:
                        self.assertTrue(entry.is_dir(), str(entry))
                return result
            self.assertEqual(inventory(mirror), inventory(path.parent), name[1])
        self.assertEqual({p.name for p in (ROOT / '.agents/skills').iterdir()}, names)

    def test_shared_startup_and_workflow_are_exactly_portable(self) -> None:
        for name in ['AI_WORKFLOW.md', 'ESSENTIAL_WORK_PROTOCOL.md', 'AI_AGENT_OUTPUT_POLICY.md', 'scripts/ai-context.sh']:
            self.assertEqual((ROOT / name).read_bytes(), (ROOT / 'bootstrap/base' / name).read_bytes(), name)

    def test_same_applicability_contract_reaches_both_instruction_entrypoints(self) -> None:
        def contract(path: Path) -> str:
            return path.read_text().split('## Task applicability\n', 1)[1].split('## Context layers\n', 1)[0]
        self.assertEqual(contract(ROOT / 'AGENTS.md'), contract(ROOT / 'bootstrap/base/AGENTS.md'))


if __name__ == '__main__':
    unittest.main()
