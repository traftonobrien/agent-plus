from __future__ import annotations

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WorkflowDefaultTests(unittest.TestCase):
    def test_delegation_has_one_project_route(self) -> None:
        guides = (
            "AGENTS.md", "bootstrap/base/AGENTS.md", "CLAUDE.md", "bootstrap/base/CLAUDE.md",
            "docs/astra-workspace-tuning.md", "docs/routing-work-by-authority.md",
            "skills/tiered-model-router/SKILL.md",
            ".agents/skills/agent-plus-tiered-model-router/SKILL.md",
        )
        for relative in guides:
            guide = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("AI_WORKFLOW.md#direct-model-delegation", guide, relative)
            for stale in ("one writer", "three workers"):
                self.assertNotIn(stale, " ".join(guide.lower().split()), relative)

        guide_paths = {ROOT / relative for relative in guides}
        for path in sorted(guide_paths | set((ROOT / "docs").glob("*.md"))):
            guide = " ".join(path.read_text(encoding="utf-8").lower().split())
            for stale in (
                r"\bexclusive maker\b",
                r"\b(?:one|single)[ -](?:writer|maker) per (?:repository|repo|workspace|project)\b",
                r"\bzero delegated workers\b",
                r"\bhard maximum(?: of)? (?:three|3) workers\b",
                r"\bexploration is the only parallel stage\b",
                r"\bwrites and dependent stages remain sequential\b",
                r"\bluna[ /]xhigh (?:maker|explorers?|reviewer)\b",
            ):
                self.assertNotRegex(guide, stale, str(path.relative_to(ROOT)))
        workflow = (ROOT / "AI_WORKFLOW.md").read_text(encoding="utf-8")
        self.assertIn("## Direct model delegation", workflow)
        self.assertIn("Workers never delegate", workflow)
        self.assertIn("zero parallel workers during live execution", workflow)

    def test_delegation_table_matches_work_to_worker_and_effort(self) -> None:
        workflow = (ROOT / "AI_WORKFLOW.md").read_text(encoding="utf-8")
        heading = "## Direct model delegation\n"
        self.assertEqual(workflow.count(heading), 1)
        section = workflow.split(heading)[1].split("\n## ", 1)[0]
        rows = [line for line in section.splitlines() if line.startswith("|")]
        self.assertEqual(rows[:2], ["| Work | Worker | Effort |", "| --- | --- | --- |"])
        assignments = [
            tuple(cell.strip() for cell in row.strip("|").split("|"))
            for row in rows[2:]
        ]
        self.assertCountEqual(assignments, [
            ("Repeated decisions under clear rules, such as matching approved box scores to games",
             "gpt-6-luna", "high"),
            ("Typical components, tests, fixes and focused research", "gpt-6.2-sol", "medium"),
            ("Substantial implementation, difficult debugging within a known design, synthesis across sources",
             "gpt-6.2-sol", "high"),
            ("Major planning, workflow design, model assumptions and architecture spanning systems",
             "gpt-6.3-astra", "high"),
            ("Primarily visual browser inspection", "gpt-6.1-terra", "medium"),
        ])

    def test_engineering_repair_is_owner_scoped_and_preserves_independent_review(self) -> None:
        for root in (ROOT, ROOT / "bootstrap/base"):
            workflow = (root / "AI_WORKFLOW.md").read_text()
            rule = workflow.split("### Automatic engineering correction", 1)[1].split("\n### ", 1)[0]
            for phrase in ("explicit standing owner instruction", "in force before review",
                           "first recorded reviewer BLOCK", "mixed or ambiguous",
                           "separately admitted repair", "share one allowance",
                           "fresh independent PASS", "Never change the rules judging the repair",
                           "Repair never clears a delivery gate"):
                self.assertIn(phrase, " ".join(rule.split()))
        protocol = (ROOT / "bootstrap/base/.agent-plus/SECURITY.md").read_text()
        self.assertIn("../AI_WORKFLOW.md#engineering-closure-and-review", protocol)

    def test_documentation_correction_requires_separate_owner_authority(self) -> None:
        workflow = (ROOT / "AI_WORKFLOW.md").read_text()
        section = workflow.split("### Mechanical documentation correction", 1)[1].split("\n### ", 1)[0]
        for rule in ("explicit standing owner instruction", "first recorded engineering BLOCK",
                     "fresh independent PASS", "Never repeat this route"):
            self.assertIn(rule, section)
        for root in (ROOT, ROOT / "bootstrap/base"):
            for name in ("AGENTS.md", "CLAUDE.md"):
                profile = (root / name).read_text()
                self.assertIn("AI_WORKFLOW.md#engineering-closure-and-review", profile)
                self.assertNotIn("owner authorizes one mechanical", profile)

    def test_canonical_and_bootstrap_controls_match(self) -> None:
        # The shared startup portability test covers the workflow, protocol and output policy.
        for relative in (".cursor/rules/agent-plus-output.mdc", ".planning/templates/ESSENTIAL-TASK.md"):
            self.assertEqual(
                (ROOT / relative).read_bytes(),
                (ROOT / "bootstrap/base" / relative).read_bytes(),
                relative,
            )

    def test_control_defaults_are_documented(self) -> None:
        for root in (ROOT, ROOT / "bootstrap/base"):
            instructions = (root / "AGENTS.md").read_text()
            for phrase in ("one authorized launch", "zero AI polling", "one result check"):
                self.assertIn(phrase, instructions, str(root.relative_to(ROOT)))

        workflow = (ROOT / "AI_WORKFLOW.md").read_text()
        section = workflow.split("### Choose by judgment\n", 1)[1].split("\n### ", 1)[0]
        for phrase in (
            "worker preferences, not requirements",
            "without another owner prompt",
            "explicitly required by the owner or a frozen task remains binding",
            "does not grant a retry",
        ):
            self.assertIn(phrase, " ".join(section.split()))

        protocol = (ROOT / "ESSENTIAL_WORK_PROTOCOL.md").read_text()
        for route in ("unattended-execution", "capacity-and-context-limits"):
            self.assertIn(f"AI_WORKFLOW.md#{route}", protocol)
        template = (ROOT / ".planning/templates/ESSENTIAL-TASK.md").read_text()
        for field in ("active_chain_capsule:", "authority_refs:"):
            self.assertIn(field, template)

    def test_request_meaning_contract_reaches_new_installations(self) -> None:
        # Exercise the actual delivery path, not just the source copies.
        for profile in ("research", "product", "scouting"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as directory:
                target = Path(directory)
                result = subprocess.run(
                    [str(ROOT / "scripts/agent-plus"), "init", "--target", str(target),
                     "--profile", profile, "--brain-note", "Synthetic Example"],
                    cwd=ROOT, capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn('Ordinary work starts directly', result.stdout)
                self.assertNotIn('otherwise draft the first contract', result.stdout)
                for state_file in ('.claude-memory.md', '.planning/STATE.md'):
                    state = (target / state_file).read_text()
                    self.assertNotIn('BLOCK-DISCOVERY-OR-CONTRACT-REQUIRED', state)
                    self.assertIn('Ordinary work', state)
                for relative in (".planning/templates/ESSENTIAL-TASK.md", "ESSENTIAL_WORK_PROTOCOL.md"):
                    self.assertEqual((target / relative).read_bytes(), (ROOT / relative).read_bytes())
                instructions = (target / "AGENTS.md").read_text()
                for requirement in ("Replace the existing handoff", "historical boundary",
                                    "Reconcile current tracker summaries", "A stated future step"):
                    self.assertIn(requirement, instructions)
                self.assertIn("Use applicable standing source grants", instructions)
                self.assertIn("do not invent a metadata-only restriction", instructions)
                if profile == "research":
                    installed = (target / ".agent-plus/PROFILE.md").read_bytes()
                    self.assertEqual(installed, (ROOT / "bootstrap/profiles/research/PROFILE.md").read_bytes())
                    for rule in ("R Markdown is optional", "Descriptive work needs no fitted model",
                                 "Ordinary exploration does not acquire a hash gate",
                                 "Preserve existing required identity checks"):
                        self.assertIn(rule, installed.decode())

    def test_request_meaning_contract_defines_required_fields(self) -> None:
        template = (ROOT / ".planning/templates/ESSENTIAL-TASK.md").read_text()
        section = template.split("## Request and meaning\n", 1)[1].split("\n## ", 1)[0]
        for field in (
            "Owner request", "Output mode and excluded work", "Unresolved consequential scope",
            "Semantic contract", "Known-answer cases", "Current and reconstruction ownership",
        ):
            self.assertIn(f"- **{field}:**", section)
        protocol = " ".join((ROOT / "ESSENTIAL_WORK_PROTOCOL.md").read_text().split())
        for requirement in (
            "do not create another assignment or expand authority",
            "units, sign convention, row grain, metric type",
            "scalar, vector, grouped, and missing-value behavior",
            "Retain the regression that exposed a defect",
            "historical reconstruction separate from the normal entry point",
            "source-shaped fixture",
        ):
            self.assertIn(requirement, protocol)

    def test_prior_evidence_disposition_separates_reuse_from_authority(self) -> None:
        protocol = (ROOT / "ESSENTIAL_WORK_PROTOCOL.md").read_text()
        section = protocol.split("## Prior evidence disposition\n", 1)[1].split("\n### ", 1)[0]
        template = (ROOT / ".planning/templates/ESSENTIAL-TASK.md").read_text()
        fields = dict(re.findall(r"^- \*\*([^*]+):\*\* (.+)$", template, re.MULTILINE))
        for disposition in (
            "REUSE_IDENTICAL",
            "REUSE_WITH_TASK_DELTA",
            "CONFLICT_REVIEW",
            "NOT_APPLICABLE",
        ):
            self.assertIn(f"- `{disposition}`:", section)
            self.assertIn(disposition, fields["Prior evidence disposition"])
        for search_key in ("source identity", "semantic component", "implementation surface"):
            self.assertIn(search_key, section)
            self.assertIn(search_key, fields["Prior evidence search"])
        self.assertIn("changed population, denominator, output", " ".join(section.split()))
        self.assertIn(
            "Reuse of a component never transfers another task's permissions, acceptance receipts, "
            "task status, publication decision, or release authority.",
            " ".join(section.split()),
        )
        for authority in ("permissions", "population", "results", "receipts", "status", "publication", "release"):
            self.assertIn(authority, fields["Authority separation"])

    def test_existing_task_route_precedes_new_discovery(self) -> None:
        router = (ROOT / "skills/agent-plus/SKILL.md").read_text()
        self.assertLess(router.index("Resolve the existing task"), router.index("For a new research"))
        for condition in ("A routine lookup, correction or restart", "task classification requires it",
                          "owner_confirmation: CONFIRMED", "owner_confirmation: AWAITING"):
            self.assertIn(condition, router)
        self.assertIn("does not grant data, live, scientific, or promotion authority", router)

    def test_restart_and_source_admission_records_have_one_owner(self) -> None:
        handoff = (ROOT / "skills/session-context-handoff/SKILL.md").read_text()
        source = (ROOT / "skills/source-log-workflow/SKILL.md").read_text()
        template = (ROOT / "templates/session-handoff-template.md").read_text()
        for condition in ("Update the existing task handoff", "Project memory points to it",
                          "do not create another lessons register"):
            self.assertIn(condition, handoff)
        self.assertIn("latest verified state and next action first", template)
        self.assertIn("## Historical records", template)
        self.assertIn("Replace its short current opening", handoff)
        self.assertEqual(handoff, (ROOT / ".agents/skills/agent-plus-session-context-handoff/SKILL.md").read_text())
        for text in (handoff, template, (ROOT / "AGENTS.md").read_text(),
                     (ROOT / "bootstrap/base/AGENTS.md").read_text()):
            normalized = " ".join(text.split())
            self.assertIn("complete and awaiting a new request", normalized)
            self.assertIn("repeat unchanged passing checks solely to fill a handoff", normalized)
        for heading in ("## Verified state", "## Limits and BLOCKs", "## Next action", "## Restart"):
            self.assertIn(heading, template)
        for condition in ("Reuse the existing source log", "current authority",
                          "actual conditions and unresolved holds", "without authorization"):
            self.assertIn(condition, source)

    def test_plain_language_output_contract_is_portable(self) -> None:
        policy = (ROOT / "AI_AGENT_OUTPUT_POLICY.md").read_text(encoding="utf-8")
        agents = (ROOT / "bootstrap/base/AGENTS.md").read_text(encoding="utf-8")
        claude = (ROOT / "bootstrap/base/CLAUDE.md").read_text(encoding="utf-8")
        cursor = (ROOT / "bootstrap/base/.cursor/rules/agent-plus-output.mdc").read_text(
            encoding="utf-8"
        )
        for phrase in (
            "basic everyday English",
            "What is blocking us",
            "Technical details",
            "The user does not need to request it",
        ):
            self.assertIn(phrase, policy)
        self.assertIn("Apply the output policy automatically", agents)
        self.assertIn("Apply `AI_AGENT_OUTPUT_POLICY.md` automatically", claude)
        self.assertIn("alwaysApply: true", cursor)

    def test_unattended_contract_is_complete(self) -> None:
        workflow = (ROOT / "AI_WORKFLOW.md").read_text(encoding="utf-8")
        workflow = " ".join(workflow.split("## Unattended execution\n", 1)[1].split("\n## ", 1)[0].split())
        template = (ROOT / ".planning/templates/ESSENTIAL-TASK.md").read_text(
            encoding="utf-8"
        )
        for phrase in (
            "one authorized launch",
            "must not poll",
            "one result check",
            "process writes its own progress and terminal state",
            "check against the named terminal evidence and acceptance rule",
            "missing terminal evidence, or failed return check consumes the authorization and returns `BLOCK`",
            "Do not fall back, relaunch, or retry",
            "new explicit authorization",
        ):
            self.assertIn(phrase, workflow)
        self.assertRegex(workflow, re.compile(r"consumes\s+the\s+authorization"))
        for field in (
            "unattended_execution:",
            "unattended_command:",
            "durable_evidence:",
            "return_check:",
            "polling_policy:",
        ):
            self.assertIn(field, template)

    def test_closed_recovery_stays_closed(self) -> None:
        protocol = (ROOT / "AI_WORKFLOW.md").read_text(encoding="utf-8")
        self.assertIn("preserve that interface as the default", protocol)
        self.assertIn("Reopening removed choices requires a new necessity card", protocol)

    def test_pre_attempt_mechanical_correction_boundary_is_explicit(self) -> None:
        workflow = (ROOT / "AI_WORKFLOW.md").read_text(encoding="utf-8")
        protocol = (ROOT / "ESSENTIAL_WORK_PROTOCOL.md").read_text(encoding="utf-8")
        template = (ROOT / ".planning/templates/ESSENTIAL-TASK.md").read_text(encoding="utf-8")

        for phrase in (
            "first authorized irreversible, live, or scientific action",
            "first source or secret access",
            "attempt-journal creation or consumption",
            "one obvious syntax, quoting, path-handling, command-spelling, or test-harness",
            "Fix it once",
            "source, data, and secret reads remain at zero",
            "reviewer issued `BLOCK`",
            "a second correction is needed",
            "does not increment the governed attempt count and is not a retry",
            "After attempt start, the scientific or live first-error rule remains fully binding",
        ):
            self.assertIn(phrase, workflow)
        self.assertRegex(workflow, re.compile(r"task card\s+must name the exact attempt-start evidence"))
        for phrase in ("Missing or ambiguous evidence", "first-error rule remains fully binding"):
            self.assertIn(phrase, workflow)
        self.assertIn("AI_WORKFLOW.md#attempt-boundary-and-pre-attempt-correction", protocol)
        self.assertIn("**Attempt-start evidence:**", template)
        self.assertIn("**Pre-attempt correction allowance:**", template)

    def test_lean_r_migration_defaults_are_portable(self) -> None:
        protocol = (ROOT / "ESSENTIAL_WORK_PROTOCOL.md").read_text(encoding="utf-8")
        for phrase in (
            "Port complete accepted behavior",
            "representative volume",
            "Cache expensive stable stages separately",
            "Preserve failed attempts alongside the eventual result",
            "do not create a second metrics ledger",
        ):
            self.assertIn(phrase, protocol)

        profile = (ROOT / "bootstrap/profiles/research/PROFILE.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("trace complete source behavior", profile)
        self.assertIn("Retain failed attempts as evidence", profile)

    def test_complexity_is_a_diagnostic_not_a_score_gate(self) -> None:
        protocol = (ROOT / "ESSENTIAL_WORK_PROTOCOL.md").read_text(encoding="utf-8")
        for phrase in (
            "Complexity is a diagnostic",
            "Do not impose one universal numeric threshold",
            "same branching across meaningless helpers",
            "not proof of correctness or quality",
        ):
                self.assertIn(phrase, protocol)

    def test_active_chain_and_exact_target_defaults_are_portable(self) -> None:
        workflow = (ROOT / "AI_WORKFLOW.md").read_text(encoding="utf-8")
        for heading, phrase in (
            ("Bounded session modes", ".agent-plus/active-chain.json"),
            ("Bounded session modes", "routing state only"),
            ("Capacity and context limits", "live authority"),
            ("Repeated failures", "OWNER_DECISION_REQUIRED"),
            ("Continuous repair default", "LOOP_DETECTED"),
        ):
            section = workflow.split(heading + "\n", 1)[1]
            self.assertIn(phrase, re.split(r"\n#{2,3} ", section, maxsplit=1)[0])

        protocol = (ROOT / "ESSENTIAL_WORK_PROTOCOL.md").read_text(encoding="utf-8")
        for route in (
            "AI_WORKFLOW.md#engineering-closure-and-review",
            "AI_WORKFLOW.md#continuous-repair-default",
            "AI_WORKFLOW.md#bounded-session-modes",
        ):
            self.assertIn(route, protocol)

        protocol = protocol.split("## Implementation subtraction ladder\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("inspect the exact dependency graph", protocol)
        self.assertRegex(protocol, re.compile(r"Reuse\s+current expensive ancestors"))
        profile = (ROOT / "bootstrap/profiles/research/PROFILE.md").read_text(encoding="utf-8")
        self.assertIn("smallest target that reaches the decision endpoint", profile)


if __name__ == "__main__":
    unittest.main()
