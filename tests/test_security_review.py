"""Black-box review checks. Only disposable repositories are used."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class SecurityGate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "workspace"
        shutil.copytree(Path(__file__).resolve().parents[1] / "bootstrap/base", self.root)
        self.repo = self.root / "services/app"
        self.repo.mkdir(parents=True)
        self.script = self.root / "scripts/security_review.py"
        self.policy = self.root / "rules"
        self.policy.mkdir()
        for name in ("catalog.md", "lessons.md"):
            (self.policy / name).write_text("Reviewed synthetic rules")
        self.archive = self.root / "private"
        self.adapter = self.root / ".agent-plus/security.json"
        self.cfg = {
            "repository": "services/app",
            "base": "refs/remotes/upstream/trunk",
            "protected": ["trunk"],
            "archive": str(self.archive),
            "guides": ["rules/catalog.md", "rules/lessons.md"],
            "required": ["ALL"],
            "catalog": {
                "ALL": "All commits",
                "PAY": "Replay",
                "RETRY": "Retry",
                "DENY": "Denial",
                "DB": "Schema",
            },
            "rules": [["CRITICAL", "payment", ["PAY", "RETRY"]], ["HIGH", "sql$", ["DB"]]],
        }
        self.adapter.write_text(json.dumps(self.cfg))
        self.reviewer = "other"
        self.operation = "push"
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.root.parent),
            "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ALLOW_PROTOCOL": "",
            "GIT_TERMINAL_PROMPT": "0",
        }
        self.git("init", "-q", "-b", "trunk")
        self.git("config", "user.name", "Synthetic Builder")
        self.git("config", "user.email", "builder@example.invalid")
        self.git("commit", "--allow-empty", "-qm", "Base")
        self.git("update-ref", "refs/remotes/upstream/trunk", "HEAD")
        self.git("switch", "-qc", "feature/docs")
        self.commit("README.md", "Synthetic guide")

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.repo, env=self.env, check=True, capture_output=True, text=True
        ).stdout.strip()

    def commit(self, name, content):
        (self.repo / name).write_text(content)
        self.git("add", name)
        self.git("commit", "-qm", "Fixture edit")

    def gate(self, action, data=None, *, ok=True):
        extra = {"check": [self.operation], "record": [self.reviewer]}.get(action, [])
        if action == "prepare" and data is None:
            data = self.brief()
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(self.script), action, *extra],
            cwd=self.root,
            env=self.env,
            input=data if isinstance(data, str) else json.dumps(data),
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback", output)
        self.assertEqual(result.returncode == 0, ok, f"{action}: {output}")
        return result.stdout

    def brief(self, base="upstream/trunk"):
        return {
            "makers": ["builder", "repair"],
            "planner": "planner",
            "scope": "Copy edit",
            "access": "Public",
            "net": "Reviewed patch",
            "callers": "Static page",
            "ordinary": "Rendered",
            "denied": "No private output",
            "recovery": "Revert edit",
            "skipped": "none",
            "changes": {
                oid: "Inspected commit" for oid in self.git("rev-list", f"{base}..HEAD").splitlines()
            },
        }

    def current(self):
        (archive,) = self.archive.iterdir()
        return archive / json.loads((archive / "CURRENT").read_text())["review_id"]

    def proposal(self, brief=None, **fields):
        report = json.loads(self.gate("prepare", brief))
        report.update(
            maker="builder",
            reviewer=self.reviewer,
            risk="LOW",
            verdict="PASS",
            summary="Checked the allowed documentation change",
            evidence=[
                {
                    "case": "ALL",
                    "result": "PASS",
                    "detail": "Reviewed complete diff against the approved copy",
                }
            ],
            findings=[],
            follow_up=[],
        )
        report.update(fields)
        return report

    def approve(self):
        self.gate("record", self.proposal())
        self.gate("check")

    def static_edit(self, path="README.md"):
        if path != "README.md":
            self.commit(path, ".item { margin: 1px }")
        self.git("update-ref", "refs/remotes/upstream/trunk", "HEAD")
        self.commit(path, "Synthetic Guide" if path == "README.md" else ".item { margin: 2px }")
        self.cfg["final_only_paths"] = [path]
        self.adapter.write_text(json.dumps(self.cfg))
        return dict(self.brief(), planner=None)

    def test_final_only_requires_independent_current_approval(self):
        brief = self.static_edit()
        report = self.proposal(brief)
        self.assertTrue(report["final_only_candidate"])
        self.gate("check", ok=False)
        for self.reviewer in ("builder", "REPAIR"):
            self.gate("record", dict(report, reviewer=self.reviewer), ok=False)
        self.reviewer = "other"
        self.gate("record", dict(report, evidence=[]), ok=False)
        self.gate("record", report)
        self.gate("check")
        self.operation = "incoming"
        self.gate("check", ok=False)
        self.operation = "push"
        self.cfg["final_only_paths"] = []
        self.adapter.write_text(json.dumps(self.cfg))
        self.gate("check", ok=False)
        self.gate("prepare", brief, ok=False)
        self.gate("prepare", self.brief())

    def test_isolated_style_pass_then_scope_growth(self):
        brief = self.static_edit("card.module.css")
        self.gate("record", self.proposal(brief))
        self.gate("check")
        self.commit("logic.py", "value = 1")
        self.gate("check", ok=False)
        self.gate("prepare", dict(self.brief(), planner=None), ok=False)
        self.gate("prepare", self.brief())

    def test_isolated_style_with_raised_risk_needs_planner(self):
        brief = self.static_edit("card.module.css")
        report = self.proposal(brief, risk="MODERATE")
        report["evidence"].append({"case": "DENY", "result": "PASS", "detail": "Checked"})
        self.gate("record", report, ok=False)
        report.update(verdict="HOLD", findings=["Shared impact needs planning"])
        self.gate("record", report, ok=False)
        self.assertTrue((self.current() / "report.json").exists())
        self.gate("check", ok=False)
        self.gate("prepare", self.brief())

    def test_final_only_refuses_transient_changes_and_higher_floor(self):
        brief = self.static_edit()
        self.cfg["rules"].append(["HIGH", "README", ["DENY"]])
        self.adapter.write_text(json.dumps(self.cfg))
        self.gate("prepare", brief, ok=False)
        self.cfg["rules"].pop()
        self.adapter.write_text(json.dumps(self.cfg))
        self.commit("README.md", "two\nlines")
        self.commit("README.md", "New heading")
        self.gate("prepare", dict(self.brief(), planner=None), ok=False)
        self.commit("other.md", "Another change")
        self.gate("prepare", dict(self.brief(), planner=None), ok=False)

    def test_planning_remains_default_and_cannot_skip_governance(self):
        self.gate("prepare", dict(self.brief(), planner=None), ok=False)
        self.cfg["final_only_paths"] = ["README.md"]
        self.adapter.write_text(json.dumps(self.cfg))
        self.gate("prepare", dict(self.brief(), planner=None), ok=False)  # creation
        self.gate("prepare", self.static_edit("AGENTS.md"), ok=False)

    def test_empty_commit_cannot_offset_merge_parents(self):
        self.static_edit()
        self.git("commit", "--allow-empty", "-qm", "Empty")
        self.assertFalse(json.loads(self.gate("inspect"))["final_only_candidate"])
        self.git("switch", "-qc", "side", "upstream/trunk")
        self.commit("README.md", "Side")
        self.git("switch", "-q", "feature/docs")
        self.git("merge", "--no-commit", "-s", "ours", "side")
        self.commit("README.md", "Resolved")
        self.assertEqual(len(self.brief()["changes"]), 4)
        self.gate("prepare", dict(self.brief(), planner=None), ok=False)
        self.gate("prepare", self.brief())

    def test_linear_replacements_keep_final_review(self):
        self.static_edit()
        self.commit("README.md", "Another heading")
        report = self.proposal(dict(self.brief(), planner=None))
        self.gate("record", report)
        self.gate("check")

    def test_final_only_rejects_mode_change(self):
        self.static_edit()
        self.git("update-index", "--chmod=+x", "README.md")
        (self.repo / "README.md").chmod(0o755)
        self.git("commit", "-qm", "Mode")
        self.gate("prepare", dict(self.brief(), planner=None), ok=False)

    def test_missing_and_superseded_review(self):
        self.gate("check", ok=False)
        report = self.proposal()
        self.gate("check", ok=False)
        self.gate("record", report)
        self.gate("check")
        self.proposal()
        self.gate("check", ok=False)
        self.gate("record", report, ok=False)
        self.gate("check", ok=False)

    def test_compact_review(self):
        full = self.proposal()
        fields = (
            "review_id",
            "head",
            "maker",
            "reviewer",
            "risk",
            "verdict",
            "summary",
            "evidence",
            "findings",
            "follow_up",
        )
        compact = {key: full[key] for key in fields}
        self.gate("record", dict(compact, review_id="0" * 32), ok=False)
        self.gate("check", ok=False)
        self.gate("record", dict(compact, head=self.git("rev-parse", "trunk")), ok=False)
        self.gate("check", ok=False)
        self.gate("record", compact)
        self.gate("check")

    def test_changed_policy(self):
        self.approve()
        (self.policy / "catalog.md").write_text("New evidence required")
        self.gate("check", ok=False)

    def test_missing_policy(self):
        self.approve()
        (self.policy / "lessons.md").unlink()
        self.gate("check", ok=False)
        self.gate("prepare", ok=False)

    def test_notes_need_follow_up(self):
        self.gate("record", self.proposal(verdict="PASS WITH NOTES"), ok=False)
        self.gate("check", ok=False)
        self.gate(
            "record",
            self.proposal(verdict="PASS WITH NOTES", follow_up=["Builder to improve copy in next edit"]),
        )
        self.gate("check")

    def test_bad_reports(self):
        for fields in [
            {"reviewer": "builder"},
            {"reviewer": " "},
            {"evidence": []},
            {"evidence": [{"case": "ALL", "result": "SKIP", "detail": "No run"}]},
            {"verdict": "APPROVED"},
            {"verdict": "PASS WITH NOTES", "follow_up": [" "]},
        ]:
            with self.subTest(fields=fields):
                self.gate("record", self.proposal(**fields), ok=False)
                self.gate("check", ok=False)

    def test_invalid_json(self):
        for text in ("{", "null", "[]"):
            with self.subTest(text=text):
                self.proposal()
                self.gate("record", text, ok=False)
                self.gate("check", ok=False)

    def test_block_and_hold_are_preserved(self):
        for verdict in ("BLOCK", "HOLD"):
            with self.subTest(verdict=verdict):
                self.reviewer = verdict.lower() + "-session"
                report = self.proposal(verdict=verdict, findings=["Missing review evidence"])
                result = self.gate("record", report, ok=False)
                self.assertTrue(result.startswith(verdict))
                self.assertTrue(self.gate("check", ok=False).startswith(verdict))
                self.gate("record", dict(report, verdict="PASS", findings=[]), ok=False)
                self.assertTrue(self.gate("check", ok=False).startswith(verdict))

    def test_modified_report_file(self):
        self.approve()
        receipt = self.current() / "report.json"
        changed = json.loads(receipt.read_text())
        changed["summary"] = "Revised summary"
        receipt.write_text(json.dumps(changed))
        self.gate("check", ok=False)

    def test_changed_snapshot_field(self):
        request = self.proposal()
        request["head"] = self.git("rev-parse", "trunk")
        self.gate("record", request, ok=False)
        self.gate("check", ok=False)

    def test_changed_branch_same_head(self):
        self.approve()
        self.git("switch", "-qc", "feature/new-branch")
        self.gate("check", ok=False)

    def test_changed_commit_same_tree(self):
        self.approve()
        self.git("commit", "--allow-empty", "-qm", "Different commit")
        self.gate("check", ok=False)

    def test_changed_base(self):
        self.approve()
        # Advance main independently. The PR diff itself has not changed.
        new_base = self.git("commit-tree", "trunk^{tree}", "-p", "trunk", "-m", "New base")
        self.git("update-ref", "refs/remotes/upstream/trunk", new_base)
        self.gate("check", ok=False)

    def test_commit_between_prepare_and_record(self):
        report = self.proposal()
        self.commit("README.md", "Updated guide")
        self.gate("record", report, ok=False)
        self.gate("check", ok=False)

    def test_uncommitted_work(self):
        self.approve()
        (self.repo / "extra.md").write_text("Untracked")
        self.gate("check", ok=False)
        self.git("add", "extra.md")
        self.gate("check", ok=False)
        self.git("restore", "--staged", "extra.md")
        (self.repo / "extra.md").unlink()
        (self.repo / "README.md").write_text("Unstaged")
        self.gate("check", ok=False)

    def test_payment_migration_needs_both_case_groups(self):
        self.commit("payments.sql", "-- example only")
        report = self.proposal(risk="CRITICAL")
        self.assertEqual(report["minimum_risk"], "CRITICAL")
        evidence = report["evidence"]
        evidence.extend(
            [
                {"case": "PAY", "result": "PASS", "detail": "One synthetic seat reserved"},
                {"case": "RETRY", "result": "PASS", "detail": "Retry recovered checkout"},
                {"case": "DENY", "result": "PASS", "detail": "Unverified event refused"},
            ]
        )
        self.gate("record", report, ok=False)
        self.gate("check", ok=False)
        evidence[-1] = {"case": "DB", "result": "PASS", "detail": "Mock migration reviewed"}
        self.gate("record", report)
        self.gate("check")

    def test_intermediate_payment_change_remains_in_scope(self):
        self.commit("payments.ts", "// temporary payment change")
        self.git("rm", "payments.ts")
        self.git("commit", "-qm", "Remove temporary module")
        self.assertEqual(self.git("diff", "--name-only", "upstream/trunk...HEAD"), "README.md")
        report = self.proposal()
        self.assertIn("payments.ts", report["files"])
        self.assertEqual(report["minimum_risk"], "CRITICAL")
        self.assertEqual(len(report["commits"]), 3)
        self.gate("record", report, ok=False)
        self.gate("check", ok=False)

    def test_payment_change_cannot_use_low_risk(self):
        self.commit("payments.ts", "// fictional payment module")
        self.gate("record", self.proposal(risk="LOW"), ok=False)
        self.gate("check", ok=False)

    def test_recovery_requires_new_session_and_preserves_original(self):
        blocked = self.proposal(verdict="BLOCK", findings=["Missing denial"])
        self.gate("record", blocked, ok=False)
        first = self.current()
        updated = self.proposal()
        self.gate("record", updated, ok=False)
        self.reviewer = "fresh"
        self.gate("record", dict(updated, reviewer=self.reviewer))
        self.gate("check")
        self.assertEqual(json.loads((first / "report.json").read_text()), blocked)

    def test_exclusion_and_dispatch_binding(self):
        report = self.proposal()
        self.gate("record", dict(report, reviewer="someone-else"), ok=False)
        for self.reviewer in ("planner", "REPAIR", "builder"):
            self.gate("record", dict(report, reviewer=self.reviewer), ok=False)
        self.gate("check", ok=False)

    def test_incomplete_brief_and_skips(self):
        self.gate("prepare", dict(self.brief(), changes={}), ok=False)
        self.gate("prepare", dict(self.brief(), planner="builder"), ok=False)
        self.gate("prepare", dict(self.brief(), access=""), ok=False)
        old = self.proposal()
        req = json.loads(self.gate("prepare", dict(self.brief(), skipped="denial")))
        self.gate("record", dict(old, **{k: req[k] for k in ("review_id", "prepared_at", "brief")}), ok=False)

    def test_linked_guide_and_changed_validator(self):
        self.approve()
        original = self.script.read_bytes()
        self.script.write_bytes(original + b"\n")
        self.gate("check", ok=False)
        self.script.write_bytes(original)
        guide = self.policy / "lessons.md"
        guide.rename(self.root / "copy")
        guide.symlink_to(self.root / "copy")
        self.gate("check", ok=False)

    def test_operation_policy_and_index_flags(self):
        self.cfg["operations"] = ["push"]
        self.adapter.write_text(json.dumps(self.cfg))
        self.approve()
        self.operation = "open"
        self.gate("check", ok=False)
        self.operation = "push"
        self.git("update-index", "--assume-unchanged", "README.md")
        self.gate("check", ok=False)

    def test_replaced_pointer_cannot_restore_clearance(self):
        self.approve()
        pointer = self.current().parent / "CURRENT"
        old = pointer.read_bytes()
        self.proposal()
        pointer.write_bytes(old)
        self.gate("check", ok=False)

    def test_distinct_nested_worktrees(self):
        self.approve()
        first = self.current()
        self.git("worktree", "add", "-qb", "second", "../second")
        self.cfg.update(repository="services/second")
        self.adapter.write_text(json.dumps(self.cfg))
        self.gate("check", ok=False)
        self.reviewer = "new"
        self.approve()
        self.assertEqual(len(list(self.archive.iterdir())), 2)
        self.assertTrue((first / "receipt.json").is_file())

    def test_no_net_diff_still_covers_transient_commits(self):
        self.commit("payment.md", "Transient change")
        self.git("rm", "payment.md", "README.md")
        self.git("commit", "-qm", "Remove both files")
        self.assertFalse(self.git("diff", "upstream/trunk...HEAD"))
        review = self.proposal()
        self.assertEqual(review["minimum_risk"], "CRITICAL")
        self.assertEqual(review["files"], ["README.md", "payment.md"])
        self.gate("record", review, ok=False)

    def test_bad_policy_fails_before_history_writes(self):
        for override in (
            {"rules": []},
            {"required": ["UNKNOWN"]},
            {"operations": ["merge"]},
            {"archive": str(self.repo / ".git")},
            {"protected": ["feature/docs"]},
        ):
            with self.subTest(override=override):
                self.adapter.write_text(json.dumps({**self.cfg, **override}))
                self.gate("prepare", ok=False)
                self.assertFalse(list(self.archive.glob("*/CURRENT")))

    def test_corrupt_request_and_repeated_keys(self):
        response = self.proposal()
        raw = json.dumps(response)
        self.gate("record", '{"verdict":"BLOCK",' + raw[1:], ok=False)
        self.gate("check", ok=False)
        request = self.current() / "request.json"
        request.write_bytes(request.read_bytes() + b" ")
        self.gate("record", response, ok=False)

    def test_minimum_counts_follow_raised_risk(self):
        report = self.proposal(risk="HIGH")
        self.gate("record", report, ok=False)
        report["evidence"].extend(
            [{"case": case, "result": "PASS", "detail": "Fictional check"} for case in ("DENY", "RETRY")]
        )
        self.gate("record", report)
        for self.operation in ("prepare-pr", "push", "open", "update", "incoming"):
            self.gate("check")

    def test_default_policy_and_real_root(self):
        self.adapter.unlink()
        self.repo = self.root
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        (self.root / ".gitignore").write_text("services/\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Controls")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("switch", "-qc", "docs")
        self.commit("notes.md", "Copy change")
        data = json.loads(self.gate("prepare", self.brief("origin/main")))
        self.assertEqual(data["base_ref"], "refs/remotes/origin/main")
        self.assertEqual(data["required_groups"], [["CHANGE"]])
        self.assertEqual(data["minimum_risk"], "LOW")
        self.commit("payments.sql", "Example")
        state = json.loads(self.gate("inspect"))
        self.assertEqual(state["minimum_risk"], "CRITICAL")
        self.assertIn(["REPLAY"], state["required_groups"])
        self.assertIn(["DATA"], state["required_groups"])


if __name__ == "__main__":
    unittest.main()
