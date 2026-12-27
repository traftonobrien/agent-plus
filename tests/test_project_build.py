import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class BuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # One installed tool pair, with a separate project and home per test.
        tools = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tools.cleanup)
        sandbox = Path(tools.name)
        cls.queue = sandbox / "bin" / "project-work"
        cls.queue.parent.mkdir()
        cls.build = cls.queue.with_name("project-build")
        for script in (cls.queue, cls.build):
            shutil.copy2(SCRIPTS / script.name, script)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        sandbox = Path(temp.name)
        self.home = sandbox / "home"
        self.root = sandbox / "project"
        self.root.mkdir()
        self.brief = {
            "action": "Coach compares two pitchers",
            "scope": "Synthetic only",
            "tasks": {
                "chart": {
                    "goal": "Chart pitch movement",
                    "check": "Check units",
                    "inputs": ["contract"],
                    "context": ["excerpt"],
                    "writes": ["chart"],
                },
                "labels": {"goal": "Write labels", "check": "Check language", "writes": ["labels"]},
            },
            "integrate": {"check": "Render", "writes": ["page"]},
            "verify": {"check": "Switch teams", "inputs": ["fixture"]},
        }
        for name in ("fixture", "contract"):
            (self.root / name).write_text("v1", encoding="utf-8")
        (self.root / "excerpt").write_text("Approved fixture excerpt", encoding="utf-8")

    def cmd(self, tool, *args, data=None, ok=True, cwd=None):
        result = subprocess.run(
            [tool, *args], env=dict(os.environ, HOME=str(self.home)), cwd=cwd or self.root,
            input=data, text=True, capture_output=True, timeout=10, check=False,
        )
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        if ok:
            return json.loads(result.stdout)
        return result

    def plan(self, name="example", *, ok=True, cwd=None):
        return self.cmd(self.build, "plan", name, data=json.dumps(self.brief), ok=ok, cwd=cwd)

    def next_jobs(self, *args, name="example"):
        return self.cmd(self.build, "next", name, *args)["jobs"]

    def finish(self, job, result=None, *, name="example", cwd=None):
        for path in job["brief"]["writes"]:
            ((cwd or self.root) / path).write_text("tested", encoding="utf-8")
        self.cmd(self.queue, "finish", name, job["id"], job["ticket"],
                 result or "Checked " + job["id"], cwd=cwd)

    def test_pack_keeps_claims_private_and_finishes_separate(self):
        self.brief["tasks"] = {f"id{i}": {"kind": "batch", "goal": f"Compare row {i}", "check": "Match",
                                        "context": ["excerpt"]} for i in range(4)}
        self.plan()
        result = self.cmd(self.build, "next", "example", "--pack", "--limit", "4")
        first, last = result["assignments"]
        self.assertEqual([x["id"] for x in first["claims"]], ["id0", "id1", "id2"])
        self.assertEqual(len(last["claims"]), 1)
        self.assertEqual(first["brief"]["context"], {"excerpt": "Approved fixture excerpt"})
        self.assertEqual(first["brief"]["goals"], [
            f"Coach compares two pitchers\nSynthetic only\nCompare row {i}" for i in range(3)])
        self.assertTrue(last["brief"]["goal"].endswith("Compare row 3"))
        for group in result["assignments"]:
            for claim in group["claims"]:
                for value in claim.values():
                    self.assertNotIn(value, json.dumps(group["brief"]))
        a, b, c = first["claims"]
        self.cmd(self.queue, "finish", "example", a["id"], a["ticket"], "checked")
        self.cmd(self.queue, "release", "example", b["id"], b["ticket"])
        (self.root / "excerpt").write_text("edited")
        self.cmd(self.queue, "finish", "example", c["id"], c["ticket"], "invalid", ok=False)
        self.assertEqual(self.cmd(self.build, "metrics", "example")["finishes"], 1)
        retry, = self.next_jobs("--task", b["id"])
        self.assertNotEqual(retry["ticket"], b["ticket"])
        self.assertEqual(retry["brief"]["context"], {"excerpt": "edited"})

    def test_pack_respects_boundaries(self):
        basic = {"kind": "batch", "goal": "Compare", "check": "Match"}
        different_check = dict(basic, check="Other")
        with_context = dict(different_check, context=["excerpt"])
        with_input = dict(with_context, inputs=["fixture"])
        self.brief["tasks"] = {
            "base": basic, "diff": different_check, "context": with_context,
            "input": with_input, "write": dict(with_input, writes=["file"]),
            "a": dict(basic, kind="challenge"), "b": dict(basic, kind="challenge"),
            "c": dict(basic, kind="build"), "d": dict(basic, kind="build"),
            "e": dict(basic, needs=["base"]), "f": dict(basic, needs=["base"]),
        }
        self.plan()
        def take():
            return self.cmd(self.build, "next", "example", "--pack", "--limit", "12")["assignments"]
        groups = take()
        self.assertEqual(
            [[claim["id"] for claim in group["claims"]] for group in groups],
            [[name] for name in ("base", "diff", "context", "input", "write", "a", "b", "c", "d")],
        )
        base = groups[0]["claims"][0]
        self.cmd(self.queue, "finish", "example", "base", base["ticket"], "checked")
        self.assertEqual(len(take()), 2)

    def test_paired_controller_skips_subprocess_launch(self):
        # The audit hook catches subprocess.Popen, which the legacy fallback uses.
        probe = """
import runpy, sys
def guard(event, args):
    if event == "subprocess.Popen":
        raise RuntimeError("unexpected child")
sys.addaudithook(guard)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        for action in ("plan", "guide", "next"):
            result = subprocess.run(
                [sys.executable, "-c", probe, self.build, action, "example"],
                cwd=self.root, env=dict(os.environ, HOME=str(self.home)),
                input=json.dumps(self.brief), capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(json.loads(result.stdout))

    def test_compiled_plan_still_obeys_queue_limit(self):
        self.brief["action"] = "a" * 1950
        self.brief["tasks"] = {f"k{i}": {"goal": "x", "check": "y" * 300} for i in range(498)}
        result = self.plan("oversized", ok=False)
        self.assertIn("split plans larger than 1 MiB", result.stderr)
        result = self.cmd(self.build, "resume", "oversized", ok=False)
        self.assertIn("unknown plan in this directory", result.stderr)

    def test_competing_controllers_reserve_each_task_once(self):
        self.plan()
        with ThreadPoolExecutor(max_workers=3) as pool:
            batches = list(pool.map(lambda _: self.next_jobs(), range(3)))
        self.assertCountEqual([job["id"] for batch in batches for job in batch], ["chart", "labels"])
        self.assertEqual(self.cmd(self.build, "metrics", "example")["claims"], 2)

    def test_legacy_queue_runs_once_as_a_command(self):
        tool = self.root / "project-build"
        shutil.copy2(self.build, tool)
        queue = tool.with_name("project-work")
        queue.write_text("""#!/usr/bin/env python3
import json, sys
from pathlib import Path
Path('called').touch(exist_ok=False)
print(json.dumps({"args": sys.argv[1:]}))
""")
        queue.chmod(0o700)
        self.assertEqual(self.cmd(tool, "metrics"), {"args": ["metrics"]})
        shutil.copy2(self.queue, queue)
        queue.chmod(0o600)
        self.cmd(tool, "metrics", ok=False)

    def test_repeat_notice_distinguishes_build_views(self):
        self.plan()
        for session in ("CODEX_THREAD_ID", "CLAUDE_CODE_SESSION_ID"):
            env = dict(os.environ, HOME=str(self.home))
            env.pop("CODEX_THREAD_ID", None)
            env[session] = "test-" + session
            previous = None
            for view in ("resume", "status", "status", "resume", "resume"):
                result = subprocess.run([self.build, view, "example"], env=env, cwd=self.root,
                                        capture_output=True, text=True, check=True, timeout=10)
                self.assertEqual("Repeated" in result.stderr, view == previous)
                self.assertEqual("tasks" in json.loads(result.stdout), view == "status")
                previous = view

    def test_recall_tracks_only_successful_reads(self):
        def read(view, *, ok=True, repeated=False):
            result = subprocess.run([self.build, view, name], cwd=self.root, text=True,
                                    env=dict(os.environ, HOME=str(self.home), CODEX_THREAD_ID="fixture"),
                                    capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0 if ok else 1, result.stderr)
            self.assertEqual("Repeated" in result.stderr, repeated, result.stderr)
            if not ok:
                self.assertEqual(result.stdout, "")
                self.assertIn("no current verified result" if name in ("new", "stale") else "no curated lesson",
                              result.stderr)

        for name, note in (("new", None), ("missing", "Checked"), ("empty", "Reuse: "), ("stale", "Reuse: test")):
            with self.subTest(name=name):
                self.plan(name)
                if note:
                    for job in self.next_jobs("--limit", "2", name=name):
                        self.finish(job, name=name)
                    self.finish(self.next_jobs(name=name)[0], name=name)
                    self.finish(self.next_jobs(name=name)[0], note, name=name)
                if name == "stale":
                    read("recall")
                    read("recall", repeated=True)
                    (self.root / "fixture").write_text("v2")
                read("status")
                read("recall", ok=False)
                read("recall", ok=False)
                read("status", repeated=True)

        self.cmd(self.build, "retire", name)
        for view in ("resume", "status", "guide"):
            read(view)
            read(view)

    def test_piped_guide_is_compact_json(self):
        self.plan()
        raw = subprocess.check_output([self.build, "guide", "example"], cwd=self.root,
                                      env=dict(os.environ, HOME=str(self.home)), text=True, timeout=10)
        self.assertEqual(raw, json.dumps(json.loads(raw), separators=(",", ":")) + "\n")

    def test_decision_retry_and_revision_checks(self):
        self.plan()
        command = (self.build, "decision", "example", "publish", "release")
        pending = {"action": "publish", "target": "release", "state": "pending", "revision": 1}
        self.assertEqual(self.cmd(*command, "pending"), {"recorded": True, "decision": pending})
        self.cmd(*command, "held", ok=False)
        held = dict(pending, state="held", revision=2)
        self.assertEqual(self.cmd(*command, "held", "--after", "1"), {"recorded": True, "decision": held})
        self.cmd(*command, "approved", "--after", "1", ok=False)
        for state in ("held", "pending"):
            self.assertEqual(self.cmd(*command, state), {"recorded": False, "decision": held})
        for revision, state in enumerate(("denied", "cancelled"), start=3):
            result = self.cmd(*command, state, "--after", str(revision - 1))
            self.assertEqual(result, {"recorded": True, "decision": dict(held, state=state, revision=revision)})

    def test_decisions_stay_with_the_controller_and_build(self):
        self.plan()
        self.plan("second")
        other = self.root.with_name("other-project")
        other.mkdir()
        self.plan(cwd=other)
        expected = []
        for action, target, state in (("publish", "release", "held"), ("install", "release", "approved"),
                                      ("install", "preview", "pending")):
            self.cmd(self.build, "decision", "example", action, target, state)
            expected.append(dict(action=action, target=target, state=state, revision=1))
        self.plan()
        for view in ("guide", "resume"):
            summary = self.cmd(self.build, view, "example")
            self.assertCountEqual(summary["decisions"], expected)
            self.assertNotIn("decisions", self.cmd(self.build, view, "second"))
            self.assertNotIn("decisions", self.cmd(self.build, view, "example", cwd=other))
        jobs = self.next_jobs("--limit", "2")
        self.assertCountEqual([job["id"] for job in jobs], ["chart", "labels"])
        for token in ("decisions", "release", "preview"):
            self.assertNotIn(token, json.dumps(jobs))

    def test_decision_concurrent_pending_records_once(self):
        self.plan()
        command = (self.build, "decision", "example", "install", "preview", "pending")
        with ThreadPoolExecutor(max_workers=2) as pool:
            requests = [pool.submit(self.cmd, *command) for _ in range(2)]
            replies = [request.result() for request in requests]
        self.assertCountEqual([reply["recorded"] for reply in replies], [True, False])
        expected = dict(action="install", target="preview", state="pending", revision=1)
        for reply in replies:
            self.assertEqual(reply["decision"], expected)
        self.assertEqual(self.cmd(self.build, "resume", "example")["decisions"], [expected])

    def test_decision_rejects_invalid_input_without_changes(self):
        self.plan()
        for args in (("", "release", "held"), ("publish", "", "held"), ("publish", "release", "maybe"),
                     ("publish", "release", "approved", "--after", "-1")):
            self.cmd(self.build, "decision", "example", *args, ok=False)
        self.assertNotIn("decisions", self.cmd(self.build, "resume", "example"))
        result = self.cmd(self.build, "decision", "example", "publish", "release", "pending")
        self.assertEqual(result["decision"]["revision"], 1)

    def test_roles_and_recall_through_verify(self):
        self.brief["tasks"]["labels"]["kind"] = "visual"
        self.brief["tasks"]["approval"] = {
            "goal": "Approve wording", "check": "Read labels", "kind": "controller", "needs": ["labels"],
        }
        self.assertCountEqual(self.plan()["ready"], ["chart", "labels"])
        jobs = self.next_jobs("--limit", "5")
        self.assertEqual({job["id"]: (job["owner"], job["brief"]["kind"]) for job in jobs},
                         {"chart": ("worker", "build"), "labels": ("worker", "visual")})
        for job in jobs:
            self.assertIn("Synthetic only", job["brief"]["goal"])
            self.assertNotIn("ticket", job["brief"])
            self.assertNotIn(job["ticket"], json.dumps(job["brief"]))
            self.finish(job)
        chart = next(job["brief"] for job in jobs if job["id"] == "chart")
        self.assertEqual(chart["context"], {"excerpt": "Approved fixture excerpt"})
        self.assertEqual(chart["inputs"], ["contract"])
        self.assertEqual(chart["check"], "Check units")
        self.assertEqual(chart["writes"], ["chart"])

        for task, stage in (("approval", "implemented"), ("integrate", "integrated"), ("verify", "verified")):
            with self.subTest(task=task):
                job, = self.next_jobs("--limit", "5")
                self.assertEqual((job["id"], job["owner"]), (task, "controller"))
                if task == "approval":
                    self.assertEqual(job["brief"]["results"], {"labels": "Checked labels"})
                self.finish(job, "Reuse: scoped fixture" if task == "verify" else None)
                self.assertEqual(self.plan()["recorded_stage"], stage)

        verify = self.cmd(self.build, "status", "example")["tasks"]["verify"]
        self.assertEqual(verify["result"], "Reuse: scoped fixture")
        self.assertEqual(self.cmd(self.build, "recall", "example")["candidate"], "scoped fixture")
        self.assertEqual(self.cmd(self.build, "resume"), {"open": [], "recorded_complete": 1})

        (self.root / "fixture").write_text("v2", encoding="utf-8")
        self.assertEqual(self.plan()["recorded_stage"], "integrated")
        self.cmd(self.build, "recall", "example", ok=False)
        (self.root / "contract").write_text("v2", encoding="utf-8")
        summary = self.cmd(self.build, "resume", "example")
        self.assertEqual(summary["inspect"], ["chart"])
        self.assertEqual(summary["counts"]["stale"], 1)
        board = self.plan()
        self.assertEqual(board["tasks"]["labels"]["state"], "done")
        self.assertEqual(board["tasks"]["verify"]["state"], "waiting")

    def test_resume_is_scoped_and_keeps_details_out(self):
        self.plan()
        other = self.root.with_name("other-project")
        other.mkdir()
        self.plan("other-build", cwd=other)
        self.cmd(self.queue, "plan", "raw-plan", data=json.dumps({
            "raw": {"goal": "Queue work", "check": "Review"},
        }))
        self.cmd(self.build, "resume", "raw-plan", ok=False)
        self.cmd(self.build, "next", "raw-plan", ok=False)
        raw = self.cmd(self.queue, "status", "raw-plan")["tasks"]["raw"]
        self.assertEqual(raw["state"], "ready")

        job, = self.next_jobs()
        pending = "labels" if job["id"] == "chart" else "chart"
        summary = self.cmd(self.build, "resume", "example")
        self.assertEqual(summary["recorded_stage"], "building")
        self.assertEqual(summary["running"], [job["id"]])
        self.assertEqual(summary["ready"], [pending])
        self.assertEqual(summary["inspect"], [])
        self.assertEqual(summary["counts"]["running"], 1)
        self.assertNotIn("tasks", summary)
        roster = self.cmd(self.build, "resume")
        self.assertEqual(roster, {
            "open": [{"name": "example", "running": [job["id"]], "remaining": 4}],
            "recorded_complete": 0,
        })

        self.finish(job)
        for view in (summary, roster, self.cmd(self.build, "resume", "example"), self.cmd(self.build, "resume")):
            rendered = json.dumps(view)
            for private in ("Synthetic only", "Approved fixture excerpt", "Checked " + job["id"], job["ticket"]):
                self.assertNotIn(private, rendered)

    def test_claim_conflict_release_and_finish(self):
        self.plan()
        self.cmd(self.queue, "plan", "overlap", data=json.dumps({
            "holder": {"goal": "Draft chart", "check": "Check draft", "writes": ["chart"]},
        }))
        holder, = self.cmd(self.queue, "next", "overlap")["jobs"]
        self.assertEqual(self.cmd(self.build, "resume", "example")["inspect"], ["chart"])
        labels, = self.next_jobs("--limit", "2")
        self.assertEqual(labels["id"], "labels")
        self.finish(labels)
        self.assertEqual(self.next_jobs(), [])
        self.cmd(self.queue, "release", "overlap", holder["id"], holder["ticket"])

        first, = self.next_jobs()
        self.assertEqual(first["id"], "chart")
        self.assertEqual(self.cmd(self.build, "resume", "example")["running"], ["chart"])
        self.cmd(self.queue, "release", "example", first["id"], first["ticket"])
        self.assertEqual(self.next_jobs(), [])
        self.assertEqual(self.plan()["inspect"], ["chart"])
        retry, = self.next_jobs("--task", "chart")
        self.assertEqual(retry["id"], first["id"])
        self.assertNotEqual(retry["ticket"], first["ticket"])
        self.cmd(self.queue, "finish", "example", first["id"], first["ticket"], "Old claim", ok=False)
        self.finish(retry)
        self.assertEqual(self.cmd(self.build, "resume", "example")["ready"], ["integrate"])

    def test_invalid_brief_does_not_create_plan(self):
        duplicate = json.dumps(self.brief).replace(
            '"action":', '"action": "Coach compares two catchers", "action":', 1,
        )
        result = self.cmd(self.build, "plan", "bad", data=duplicate, ok=False)
        self.assertIn("duplicate brief key", result.stderr)
        for name in ("integrate", "verify", "../bad"):
            self.brief["tasks"][name] = {"goal": "Invalid name", "check": "Check name"}
            self.plan(ok=False)
            del self.brief["tasks"][name]
        self.brief["verify"]["writes"] = ["chart"]
        self.plan(ok=False)
        del self.brief["verify"]["writes"]
        chart = self.brief["tasks"]["chart"]
        for kind in ("unknown", ["visual"]):
            chart["kind"] = kind
            self.plan(ok=False)
        del chart["kind"]
        chart["needs"] = ["labels"]
        self.brief["tasks"]["labels"]["needs"] = ["chart"]
        self.plan(ok=False)
        self.assertEqual(self.cmd(self.queue, "list")["plans"], [])

    def test_repair_preserves_stale_status_and_unrelated_results(self):
        self.plan()
        for job in self.next_jobs("--limit", "2"):
            self.finish(job)
        (self.root / "contract").write_text("v2", encoding="utf-8")
        self.assertEqual(self.next_jobs(), [])
        job, = self.next_jobs("--task", "chart")
        self.cmd(self.queue, "release", "example", job["id"], job["ticket"])
        self.assertEqual(self.next_jobs(), [])
        self.assertEqual(self.plan()["inspect"], ["chart"])
        job, = self.next_jobs("--task", "chart")
        self.finish(job)
        self.assertEqual(self.plan()["ready"], ["integrate"])

    def test_challenge_and_model_preferences(self):
        tasks = self.brief["tasks"]
        preferences = {
            "batch": ("gpt-6-luna", "high"), "research": ("gpt-6.2-sol", "medium"),
            "build": ("gpt-6.2-sol", "medium"), "architecture": ("gpt-6.3-astra", "high"),
            "debug": ("gpt-6.2-sol", "high"), "visual": ("gpt-6.1-terra", "medium"),
            "challenge": ("gpt-6.2-sol", "high"),
        }
        for kind in preferences:
            tasks[kind] = {"goal": "Inspect", "check": "Confirm", "kind": kind}
        tasks["challenge"].update(needs=["chart"], inputs=["chart"], writes=["notes"])
        self.plan(ok=False)
        del tasks["challenge"]["writes"]
        self.plan()
        for limit in ("0", "101"):
            self.cmd(self.build, "next", "example", "--limit", limit, ok=False)
        chart, = self.next_jobs("--task", "chart")
        self.finish(chart, "Builder opinion")
        jobs = self.next_jobs("--limit", "10")
        self.assertCountEqual([job["id"] for job in jobs], [*preferences, "labels"])
        for job in jobs:
            brief = job["brief"]
            self.assertEqual((brief["suggested_model"], brief["effort"]), preferences[brief["kind"]])
            self.assertNotIn("Builder opinion", json.dumps(brief))

    def test_direct_and_wrapped_claims_share_policy(self):
        self.brief["tasks"]["review"] = {
            "goal": "Check the chart", "check": "Try a missing value", "kind": "challenge",
            "needs": ["chart"], "inputs": ["chart"],
        }
        self.plan()
        for job in self.next_jobs("--limit", "2"):
            self.finish(job, "Builder opinion")
        for cmd in (self.queue, self.build):
            job, = self.cmd(cmd, "next", "example", "--task", "review")["jobs"]
            self.assertEqual(job["id"], "review")
            brief = job.get("brief", job)
            self.assertEqual(brief["results"], {})
            self.assertEqual(brief["inputs"], ["chart"])
            self.assertNotIn("Builder opinion", json.dumps(job))
            self.cmd(self.queue, "release", "example", "review", job["ticket"])

        (self.root / "chart").write_text("changed", encoding="utf-8")
        for cmd in (self.queue, self.build):
            self.assertEqual(self.cmd(cmd, "next", "example", "--limit", "5")["jobs"], [])
            chosen, = self.cmd(cmd, "next", "example", "--task", "chart")["jobs"]
            self.assertEqual(chosen["id"], "chart")
            self.cmd(self.queue, "release", "example", "chart", chosen["ticket"])
        self.assertEqual(self.plan()["inspect"], ["chart"])

    def test_recover_interrupted_worker_with_partial_output(self):
        self.plan()
        self.next_jobs("--task", "chart")
        claim = self.plan()["tasks"]["chart"]["claim"]
        (self.root / "chart").write_text("partial", encoding="utf-8")
        self.cmd(self.queue, "recover", "example", "chart", claim, "--confirmed-stopped")
        self.assertEqual(self.plan()["inspect"], ["chart"])
        other, = self.next_jobs("--limit", "3")
        self.assertEqual(other["id"], "labels")
        self.assertEqual(self.cmd(self.queue, "next", "example")["jobs"], [])
        self.assertEqual((self.root / "chart").read_text(encoding="utf-8"), "partial")
        job, = self.next_jobs("--task", "chart")
        self.finish(job)
        self.finish(other)
        self.assertEqual(self.plan()["ready"], ["integrate"])

    def test_raw_format_clone_stays_ordinary(self):
        # Even a verbatim copy of the old goals gets an explicit ordinary label.
        raw = {
            "chart": {"goal": "A\nB\nDraw", "check": "units"},
            "integrate": {"goal": "A\nB\nCombine the work and resolve interfaces",
                          "check": "combine", "needs": ["chart"]},
            "verify": {"goal": "A\nB\nCheck the result. Record evidence, limits and any reusable lesson",
                       "check": "check", "needs": ["integrate"]},
        }
        for _ in range(2):
            self.cmd(self.queue, "plan", "raw", data=json.dumps(raw))
        self.assertEqual(self.cmd(self.build, "resume")["open"], [])
        self.cmd(self.build, "next", "raw", ok=False)
        raw["integrate"]["_build"] = True
        self.cmd(self.queue, "plan", "spoof", data=json.dumps(raw), ok=False)

    def test_checks_are_returned_as_text(self):
        check = "touch should-not-exist"
        self.brief["tasks"]["chart"]["check"] = check
        self.plan()
        chart = next(job for job in self.next_jobs("--limit", "2") if job["id"] == "chart")
        self.assertEqual(chart["brief"]["check"], check)
        self.cmd(self.build, "status", "example")
        self.cmd(self.build, "resume", "example")
        self.assertFalse((self.root / "should-not-exist").exists())
        self.brief["scope"] = "Different scope"
        self.plan(ok=False)

    def test_guide_validates_the_same_batch_as_next_before_recommending_it(self):
        excerpt = self.root / "excerpt"
        extra = self.root / "extra"
        self.brief["tasks"]["chart"]["context"].append("extra")
        # Put the bad assignment second so a failed wave must roll back its first job.
        self.brief["tasks"] = dict(reversed(self.brief["tasks"].items()))
        self.plan()
        for data, tail in [(b"private\0", b""), (b"\xff", b""), (b"x" * 16385, b""),
                           (b"x" * 16384, b"y")]:
            with self.subTest(size=len(data), tail=len(tail)):
                excerpt.write_bytes(data)
                extra.write_bytes(tail)
                small = self.cmd(self.build, "guide", "example", "--limit", "1")
                self.assertEqual([job["id"] for job in small["team"]], ["labels"])
                for command in ("guide", "next"):
                    self.cmd(self.build, command, "example", "--limit", "2", ok=False)
                self.assertEqual(self.cmd(self.build, "metrics", "example")["claims"], 0)
                self.assertFalse(self.cmd(self.build, "resume", "example")["running"])
        excerpt.write_bytes(b"x" * 16383)
        extra.write_bytes(b"y")
        preview = self.cmd(self.build, "guide", "example", "--limit", "2")
        self.assertNotIn("xxxx", json.dumps(preview))
        self.assertEqual(preview["metrics"]["claims"], 0)
        jobs = self.next_jobs("--limit", "2")
        self.assertEqual([j["id"] for j in preview["team"]], [j["id"] for j in jobs])
        self.assertEqual(len(jobs), 2)

    def test_invalid_first_context_is_private_and_blocks_only_the_selected_wave(self):
        self.plan()
        (self.root / "excerpt").write_bytes(b"private\0")
        for command in ("guide", "next"):
            result = subprocess.run([self.build, command, "example"], cwd=self.root, check=False,
                                    env=dict(os.environ, HOME=str(self.home)), text=True,
                                    capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(result.stdout)
            self.assertIn("chart", result.stderr)
            self.assertNotIn("private", result.stderr)
        other, = self.next_jobs("--task", "labels")
        self.assertEqual(other["id"], "labels")

    def test_guide_suggests_a_bounded_team_without_claiming_or_exposing_briefs(self):
        (self.root / "api").mkdir()
        (self.root / "schema.sql").write_text("Synthetic schema bytes", encoding="utf-8")
        chart, labels = self.brief["tasks"].values()
        chart.update(kind="visual", writes=["Chart.tsx"])
        labels.update(inputs=["schema.sql"], writes=["api/labels.py"])
        self.brief["integrate"]["check"] = "touch should-not-exist"
        self.plan()

        resume = self.cmd(self.build, "resume", "example")
        ready = self.cmd(self.build, "guide", "example", "--limit", "1")
        for key in ("recorded_stage", "ready", "inspect", "running", "counts"):
            self.assertEqual(ready[key], resume[key])
        suggestion, = ready["team"]
        self.assertIn(suggestion["id"], ["chart", "labels"])
        self.assertEqual(suggestion["owner"], "worker")
        self.assertEqual(suggestion["kind"], {"chart": "visual", "labels": "build"}[suggestion["id"]])
        self.assertTrue({"ui", "api", "data"} <= set(ready["areas"]))
        for field in ("checks", "improvements"):
            self.assertIsInstance(ready[field], list)
            self.assertTrue(ready[field])
            for item in ready[field]:
                self.assertIsInstance(item, str)
                self.assertTrue(item.strip())
        self.assertEqual(self.cmd(self.build, "resume", "example"), resume)

        jobs = {job["id"]: job for job in self.next_jobs("--limit", "2")}
        chart_job, labels_job = jobs["chart"], jobs["labels"]
        self.finish(chart_job, "Private fixture result")
        guide = self.cmd(self.build, "guide", "example", "--limit", "2")
        self.assertEqual(guide["running"], ["labels"])
        self.assertEqual(guide["team"], [])
        for view in (ready, guide):
            rendered = json.dumps(view)
            for private in (self.brief["action"], self.brief["scope"], chart["goal"], labels["goal"],
                            "Approved fixture excerpt", "Synthetic schema bytes", "Private fixture result",
                            chart_job["ticket"], labels_job["ticket"]):
                self.assertNotIn(private, rendered)
        self.finish(labels_job)

        for stage in ("integrate", "verify"):
            guide = self.cmd(self.build, "guide", "example")
            suggestion, = guide["team"]
            self.assertEqual((suggestion["id"], suggestion["owner"], suggestion["kind"]),
                             (stage, "controller", "controller"))
            job, = self.next_jobs()
            self.assertEqual(job["id"], stage)
            self.finish(job)
        self.assertGreaterEqual(self.cmd(self.build, "metrics", "example")["elapsed_seconds"], 0)
        self.assertFalse((self.root / "should-not-exist").exists())

    def test_guide_flags_stale_and_released_work_and_metrics_count_real_events(self):
        self.plan()
        chart, = self.next_jobs("--task", "chart")
        self.finish(chart)
        labels, = self.cmd(self.queue, "next", "example", "--task", "labels")["jobs"]
        self.cmd(self.queue, "release", "example", "labels", labels["ticket"])
        (self.root / "contract").write_text("v2", encoding="utf-8")

        guide = self.cmd(self.build, "guide", "example", "--limit", "5")
        self.assertCountEqual(guide["inspect"], ["chart", "labels"])
        self.assertEqual(guide["ready"], [])
        self.assertEqual(guide["team"], [])
        self.assertRegex(guide["attention"]["chart"].lower(), r"stale|chang")
        self.assertRegex(guide["attention"]["labels"].lower(), r"releas|interrupt")
        self.assertEqual(self.next_jobs(), [])
        retry, = self.next_jobs("--task", "labels")
        self.cmd(self.queue, "finish", "example", "labels", labels["ticket"], "Rejected", ok=False)
        self.finish(retry)

        events = ("owner-question", "correction", "review-block", "review-pass", "lesson-used",
                  "unnecessary-worker")
        for event in events:
            self.cmd(self.build, "mark", "example", event)
        self.cmd(self.build, "mark", "example", "invented-event", ok=False)
        expected = {event.replace("-", "_"): 1 for event in events}
        expected.update(claims=3, retries=1, releases=1, finishes=2, first_block=1, first_pass=0)
        metrics = self.cmd(self.build, "metrics", "example")
        self.assertEqual({key: metrics[key] for key in expected}, expected)
        self.assertEqual(self.cmd(self.build, "guide", "example")["metrics"], metrics)

        self.plan("another")
        self.cmd(self.build, "mark", "another", "review-pass")
        self.cmd(self.build, "mark", "another", "review-block")
        aggregate = self.cmd(self.build, "metrics")
        expected.update(review_pass=2, review_block=2, first_block=1, first_pass=1)
        self.assertEqual({key: aggregate[key] for key in expected}, expected)

    def test_guide_only_suggests_current_explicit_lessons_from_related_plans(self):
        other_root = self.root.with_name("another-root")
        other_root.mkdir()
        for path in (other_root / "contract", self.root / "unshared", self.root / "source-only"):
            path.write_text("v1", encoding="utf-8")
        self.brief["tasks"] = {"prep": {"goal": "Prepare", "check": "Check", "inputs": ["contract"]}}
        self.brief["integrate"] = {"check": "Combine"}
        self.brief["verify"] = {"check": "Confirm"}

        def finish_plan(name, result, *, cwd=None, steps=3):
            self.plan(name, cwd=cwd)
            for _ in range(steps):
                job, = self.cmd(self.build, "next", name, cwd=cwd)["jobs"]
                self.finish(job, result, name=name, cwd=cwd)

        finish_plan("foreign", "Reuse: from another root", cwd=other_root)
        finish_plan("example", "Reuse: its own lesson")
        finish_plan("implicit", "Notes contain Reuse: a lesson")
        finish_plan("unfinished", "Reuse: an unfinished lesson", steps=2)
        self.brief["tasks"]["prep"]["inputs"] = ["unshared"]
        finish_plan("unrelated", "Reuse: an unrelated lesson")
        self.brief["tasks"]["prep"]["inputs"] = ["contract"]
        self.brief["verify"]["inputs"] = ["source-only"]
        finish_plan("prior", "Reuse: keep the scoped fixture")

        guide = self.cmd(self.build, "guide", "example")
        self.assertEqual(guide["lessons"], [{"source": "prior", "candidate": "keep the scoped fixture"}])
        (self.root / "source-only").write_text("v2", encoding="utf-8")
        guide = self.cmd(self.build, "guide", "example")
        self.assertEqual(guide["recorded_stage"], "verified")
        self.assertEqual(guide["lessons"], [])

    def test_retired_build_cannot_dispatch_or_reuse_its_name(self):
        self.plan()
        self.cmd(self.build, "retire", "missing", ok=False)
        ordinary = json.dumps({
            "draft": {"goal": "Write a draft", "check": "Read the draft"},
        })
        self.cmd(self.queue, "plan", "ordinary", data=ordinary)
        self.cmd(self.build, "retire", "ordinary", ok=False)
        draft, = self.cmd(self.queue, "next", "ordinary")["jobs"]
        self.assertEqual(draft["id"], "draft")

        chart, = self.next_jobs("--task", "chart")
        self.cmd(self.build, "retire", "example", ok=False)
        self.assertEqual(self.cmd(self.build, "resume", "example")["running"], ["chart"])
        self.cmd(self.queue, "release", "example", "chart", chart["ticket"])
        self.assertEqual([p["name"] for p in self.cmd(self.build, "resume")["open"]], ["example"])
        self.cmd(self.build, "retire", "example")

        self.assertEqual(self.cmd(self.build, "resume"), {"open": [], "recorded_complete": 0})
        retired = self.cmd(self.build, "resume", "example")
        self.assertEqual(retired["recorded_stage"], "retired")
        self.assertEqual(retired["ready"], [])
        guide = self.cmd(self.build, "guide", "example")
        self.assertEqual(guide["recorded_stage"], "retired")
        for field in ("ready", "team", "lessons"):
            self.assertEqual(guide[field], [])
        for tool in (self.build, self.queue):
            with self.subTest(tool=tool.name):
                self.cmd(tool, "next", "example", ok=False)
                self.cmd(tool, "next", "example", "--task", "chart", ok=False)
        self.plan(ok=False)
        self.cmd(self.queue, "plan", "example", data=ordinary, ok=False)

        other_root = self.root.with_name("other-project")
        other_root.mkdir()
        for name in ("contract", "excerpt", "fixture"):
            shutil.copy2(self.root / name, other_root / name)
        self.assertCountEqual(self.plan(cwd=other_root)["ready"], ["chart", "labels"])

    def test_retired_verified_build_is_hidden_from_counts_and_lessons(self):
        lesson = {"source": "example", "candidate": "retain the synthetic fixture"}
        control = {"source": "candidate", "candidate": "check the synthetic labels"}
        for item in (lesson, control):
            name = item["source"]
            self.plan(name)
            for job in self.next_jobs("--limit", "2", name=name):
                self.finish(job, name=name)
            integrate, = self.next_jobs(name=name)
            self.finish(integrate, name=name)
            verify, = self.next_jobs(name=name)
            self.finish(verify, "Reuse: " + item["candidate"], name=name)
        self.assertEqual(self.cmd(self.build, "recall", "example"), lesson)
        self.assertEqual(self.cmd(self.build, "guide", "candidate")["lessons"], [lesson])
        self.assertEqual(self.cmd(self.build, "guide", "example")["lessons"], [control])
        self.assertEqual(self.cmd(self.build, "resume"), {"open": [], "recorded_complete": 2})
        metrics = self.cmd(self.build, "metrics", "example")
        self.assertEqual(metrics["finishes"], 4)

        self.cmd(self.build, "retire", "example")
        self.assertEqual(self.cmd(self.build, "resume"), {"open": [], "recorded_complete": 1})
        self.assertEqual(self.cmd(self.build, "guide", "candidate")["lessons"], [])
        guide = self.cmd(self.build, "guide", "example")
        self.assertEqual(guide["lessons"], [])
        self.assertEqual(self.cmd(self.build, "metrics", "example"), metrics)
        self.cmd(self.build, "recall", "example", ok=False)

    def test_guide_reports_changed_running_files_and_keeps_the_claim(self):
        self.brief["tasks"]["review"] = {
            "goal": "Review chart", "check": "Confirm units", "needs": ["chart"],
        }
        self.plan()
        chart, = self.next_jobs("--task", "chart")
        self.cmd(self.queue, "plan", "overlap", data=json.dumps({
            "writer": {"goal": "Write a chart", "check": "Read the chart", "writes": ["chart"]},
        }))
        before = self.cmd(self.build, "guide", "example", "--limit", "2")
        self.assertNotIn("chart", before["attention"])
        (self.root / "chart").write_text("Partial chart", encoding="utf-8")
        for name in ("contract", "excerpt"):
            with self.subTest(file=name):
                path = self.root / name
                original = path.read_text(encoding="utf-8")
                path.write_text("Private changed file", encoding="utf-8")
                guide = self.cmd(self.build, "guide", "example", "--limit", "2")
                self.assertEqual(guide["running"], ["chart"])
                self.assertIn("chart", guide["attention"])
                self.assertEqual(set(guide["affected"]), {"chart"})
                self.assertCountEqual(guide["affected"]["chart"], ["review", "integrate", "verify"])
                self.assertEqual([job["id"] for job in guide["team"]], ["labels"])
                for private in ("Private changed file", "Approved fixture excerpt", "Partial chart",
                                self.brief["tasks"]["chart"]["goal"], chart["ticket"], str(self.root)):
                    self.assertNotIn(private, json.dumps(guide))
                self.cmd(self.queue, "finish", "example", "chart", chart["ticket"], "Rejected", ok=False)
                self.assertEqual(self.cmd(self.queue, "next", "overlap")["jobs"], [])
                path.write_text(original, encoding="utf-8")
        labels, = self.next_jobs()
        self.assertEqual(labels["id"], "labels")
        self.finish(labels)
        self.cmd(self.queue, "release", "example", "chart", chart["ticket"])

    def test_guide_reports_a_running_tasks_changed_transitive_dependency(self):
        self.brief["tasks"].update(
            analysis={"goal": "Review chart", "check": "Confirm units", "needs": ["chart"]},
            report={"goal": "Write report", "check": "Read report", "needs": ["analysis"]},
        )
        self.plan()
        for job in self.next_jobs("--limit", "2"):
            self.finish(job, "Private recorded result")
        analysis, = self.next_jobs()
        self.finish(analysis)
        report, = self.next_jobs()
        self.assertEqual(report["id"], "report")
        before = self.cmd(self.build, "guide", "example")
        self.assertNotIn("report", before["attention"])

        (self.root / "contract").write_text("Private upstream change", encoding="utf-8")
        guide = self.cmd(self.build, "guide", "example")
        self.assertEqual(guide["running"], ["report"])
        self.assertIn("report", guide["attention"])
        self.assertCountEqual(guide["affected"]["chart"], ["analysis", "report", "integrate", "verify"])
        self.assertCountEqual(guide["affected"]["report"], ["integrate", "verify"])
        for private in ("Private upstream change", "Private recorded result", report["ticket"]):
            self.assertNotIn(private, json.dumps(guide))
        self.cmd(self.queue, "finish", "example", "report", report["ticket"], "Rejected", ok=False)
        self.assertEqual(self.cmd(self.build, "status", "example")["tasks"]["labels"]["state"], "done")
        self.cmd(self.queue, "release", "example", "report", report["ticket"])


if __name__ == "__main__":
    unittest.main()
