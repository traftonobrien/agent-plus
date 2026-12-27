import hashlib
import json
import mmap
import os
import runpy
import sqlite3
import subprocess
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

COMMAND = Path(__file__).resolve().parents[1] / "scripts/project-work"


def task(**fields):
    return {"goal": "Make a synthetic artifact", "check": "Inspect the artifact", **fields}


def build_plan(features):
    return {**features, "integrate": task(needs=list(features)), "verify": task(needs=["integrate"])}


class ProjectWorkTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        self.home = base / "home"
        self.home.mkdir()
        self.root = base / "project with spaces"
        self.root.mkdir()
        self.env = dict(os.environ, HOME=str(self.home))
        self.env.pop("CODEX_THREAD_ID", None)

    def run_cli(self, *args, root=None, stdin=None):
        return subprocess.run(
            [str(COMMAND), *args], cwd=root or self.root, env=self.env,
            input=stdin, capture_output=True, text=True, timeout=10, check=False,
        )

    def ok(self, *args, **options):
        result = self.run_cli(*args, **options)
        self.assertEqual(result.returncode, 0, result.stderr)
        response = json.loads(result.stdout)
        self.assertIsInstance(response, dict)
        return response

    def assert_error(self, result):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertTrue(result.stderr.strip())
        self.assertNotIn("Traceback", result.stderr)

    def test_repeat_notice_never_replaces_an_input_check(self):
        path = self.root / "excerpt"
        path.write_text("ok")
        self.plan_build("demo", build_plan({"work": task(context=["excerpt"])}))
        self.env["CODEX_THREAD_ID"] = "private-session"
        first = self.run_cli("guide", "demo")
        second = self.run_cli("guide", "demo")
        self.assertEqual(first.stderr, "")
        self.assertIn("Repeated", second.stderr)
        self.assertEqual(first.stdout, second.stdout)
        self.assertNotIn("private-session", second.stderr)
        self.assertNotIn("Repeated", self.run_cli("guide", "demo", "--limit", "2").stderr)
        self.env["CODEX_THREAD_ID"] = "other"
        self.assertNotIn("Repeated", self.run_cli("guide", "demo", "--limit", "2").stderr)
        path.write_bytes(bytes([111, 0]))
        self.assert_error(self.run_cli("guide", "demo", "--limit", "2"))
        self.assert_error(self.run_cli("next", "demo"))
        self.assertEqual(self.ok("metrics", "demo")["claims"], 0)

    def test_repeat_notice_needs_session_and_matching_state(self):
        self.env.pop("CLAUDE_CODE_SESSION_ID", None)
        self.plan_build("demo", build_plan({"work": task(inputs=["source"])}))
        args = ("guide", "demo")
        for _ in range(2):
            self.assertEqual(self.run_cli(*args).stderr, "")
        self.env["CLAUDE_CODE_SESSION_ID"] = "session-b"
        self.assertEqual(self.run_cli(*args).stderr, "")
        self.assertIn("Repeated", self.run_cli(*args).stderr)
        (self.root / "source").touch()
        updated = self.run_cli(*args)
        self.assertEqual(updated.stderr, "")
        self.assertEqual(json.loads(updated.stdout)["selected"], ["work"])
        self.ok("mark", "demo", "correction")
        self.assertEqual(self.run_cli(*args).stderr, "")

    def test_guide_flags_only_shared_reads_in_selected_nonreview_work(self):
        (self.root / "shared").touch()
        self.plan_build("demo", build_plan({
            "a": task(inputs=["shared"]), "b": task(inputs=["shared"], kind="challenge"),
            "c": task(inputs=["shared"]),
        }))
        guide = COMMAND.with_name("project-build")
        def hints(limit):
            result = json.loads(subprocess.check_output(
                [guide, "guide", "demo", "--limit", str(limit)], env=self.env, cwd=self.root, text=True))
            return [s for s in result["improvements"] if "shared input" in s]
        self.assertEqual(hints(1), [])
        self.assertEqual(hints(2), [])
        self.assertEqual(len(hints(3)), 1)

    def test_shared_pointer_reads_are_bounded_and_finish_is_fresh(self):
        with patch.object(Path, "cwd", return_value=self.root):
            work = runpy.run_path(str(COMMAND))
        source = self.root / "shared"
        source.write_bytes(b"a" * 1048576)
        plan = {f"job{i}": task(inputs=["shared"]) for i in range(100)}
        work["normalize"](plan)
        for preview in (True, False):
            records = {}
            with patch("hashlib.sha256", wraps=hashlib.sha256) as hashes:
                work["wave"](plan, records, [], 100, None, preview=preview)
                self.assertEqual(hashes.call_count, 2)
            if preview:
                self.assertFalse(records)
        source.write_bytes(b"b" * 1048576)
        for name in ("job0", "job99"):
            with self.assertRaisesRegex(ValueError, "context changed"):
                work["finish"](plan, records, name, "checked")

    def test_mapped_change_during_batch_rolls_back_all_claims(self):
        source = self.root.resolve() / "shared"
        source.write_bytes(b"aaaa")
        self.plan_build("demo", build_plan({name: task(inputs=["shared"]) for name in ("a", "b", "c")}))
        with patch.object(Path, "cwd", return_value=source.parent), patch.object(Path, "home", return_value=self.home):
            work = runpy.run_path(str(COMMAND))
        original_open = os.open
        for action in ("guide", "next"):
            with source.open("r+b") as stream, mmap.mmap(stream.fileno(), 0) as data:
                opens = 0

                def change_between_readers(path, *args, **kwargs):
                    nonlocal opens
                    if path == source:
                        opens += 1
                        if opens == 2:
                            data[0] ^= 1
                    return original_open(path, *args, **kwargs)

                with (
                    patch("os.open", change_between_readers),
                    patch("os.umask"),
                    self.assertRaisesRegex(ValueError, "shared input changed"),
                ):
                    work["main"]([action, "demo", "--limit", "3"], None, None)
            self.assertEqual(self.ok("metrics", "demo")["claims"], 0)
        jobs = self.ok("next", "demo", "--limit", "3")["jobs"]
        self.assertEqual(len(jobs), 3)
        for job in jobs:
            self.ok("finish", "demo", job["id"], job["ticket"], "checked")

    def test_reservation_order_matches_scan_as_claims_arrive(self):
        work = runpy.run_path(str(COMMAND))
        active = []
        index = work["ReservationIndex"](active, "write")
        queries = [["/a"], ["/a/child"], ["/a/child/file"], ["/ab"], ["/b", "/a"], ["/b", "/c"], []]
        for owner, held in (("first", ["/a/child", "/c"]), ("second", ["/b"]), ("third", ["/a"])):
            active.append((owner, {"write": held}))
            for paths in queries:
                expected = next((name for name, locks in active
                                 if any(work["overlap"](x, y) for x in locks["write"] for y in paths)), None)
                self.assertEqual(index.first_blocker(paths), expected)

    def test_legacy_same_wave_conflicts_stay_reserved(self):
        with patch.object(Path, "cwd", return_value=self.root):
            work = runpy.run_path(str(COMMAND))
        plan = {"first": task(writes=["folder/item"]), "second": task(writes=["folder"])}
        work["normalize"](plan)
        # A saved plan bypasses new-plan validation. Check both preview and dispatch.
        preview = work["wave"](plan, {}, [], 2, None, preview=True)
        self.assertEqual(preview["selected"], ["first"])
        self.assertEqual(preview["tasks"]["second"]["blocked_by"], "first")
        jobs = work["wave"](plan, {}, [], 2, None)["jobs"]
        self.assertEqual([job["id"] for job in jobs], ["first"])

    def test_active_writers_take_priority_over_readers(self):
        (self.root / "shared").write_text("input")
        self.plan("reading", {"reader": task(inputs=["shared"])})
        self.claim("reading", "reader")
        self.plan("writing", {"writer": task(writes=["report"])})
        self.claim("writing", "writer")
        states = self.plan("more", {
            "both": task(writes=["shared", "report/page"]),
            "near": task(writes=["reports"]),
        })
        self.assertIn("writing/writer", states["both"]["blocked_by"])
        reads = self.plan("readers", {"read": task(inputs=["shared"])})
        self.assertEqual(reads["read"]["state"], "ready")
        self.assertEqual(states["near"]["state"], "ready")
        other = self.plan("another", {"replace": task(writes=["shared"])})
        self.assertIn("reading/reader", other["replace"]["blocked_by"])

    def test_plan_limit_is_utf8_bytes(self):
        text = json.dumps({"job": task(goal="café")}, ensure_ascii=False)
        limit = 1_048_576
        exact = text.ljust(limit - len(text.encode("utf-8")) + len(text))
        self.ok("plan", "exact", stdin=exact)
        result = self.run_cli("plan", "oversized", stdin=exact + " ")
        self.assert_error(result)
        self.assertIn("1 MiB", result.stderr)

    def plan(self, name, tasks, root=None):
        return self.ok("plan", name, root=root, stdin=json.dumps(tasks))["tasks"]

    def plan_build(self, name, tasks, root=None):
        return self.ok("plan", name, "--build", root=root, stdin=json.dumps(tasks))["tasks"]

    def claim(self, name, expected_id, root=None):
        jobs = self.ok("next", name, root=root)["jobs"]
        self.assertEqual([job["id"] for job in jobs], [expected_id])
        return jobs[0]

    def test_dependency_graph_narrow_context_and_result_reuse(self):
        (self.root / "source note.txt").write_text("café\n", encoding="utf-8")
        (self.root / "unrelated.txt").write_bytes(b"\xffunrelated")
        plan = {
            "report": task(needs=["summary"], context=["summary.txt"]),
            "summary": task(needs=["source"], context=["sample.txt"], writes=["summary.txt"]),
            "source": task(
                goal="touch unexpected-goal.txt", check="touch unexpected-check.txt",
                context=["source note.txt"], writes=["sample.txt"],
            ),
        }
        states = self.plan("demo", plan)
        self.assertEqual({key: value["state"] for key, value in states.items()}, {
            "report": "waiting", "summary": "waiting", "source": "ready",
        })
        source = self.claim("demo", "source")
        self.assertEqual(source["goal"], plan["source"]["goal"])
        self.assertEqual(source["check"], plan["source"]["check"])
        self.assertEqual(source["writes"], ["sample.txt"])
        self.assertEqual(source["context"], {"source note.txt": "café\n"})
        self.assertEqual(source["results"], {})
        running = self.ok("status", "demo")["tasks"]["source"]
        self.assertEqual(running["state"], "running")
        self.assertNotIn(source["ticket"], json.dumps(running))
        self.assertEqual(self.ok("next", "demo")["jobs"], [])
        (self.root / "sample.txt").write_text("first output", encoding="utf-8")
        self.ok("finish", "demo", "source", source["ticket"], "Checked source")
        self.assertFalse((self.root / "unexpected-goal.txt").exists())
        self.assertFalse((self.root / "unexpected-check.txt").exists())
        summary = self.claim("demo", "summary")
        self.assertEqual(summary["context"], {"sample.txt": "first output"})
        self.assertEqual(summary["results"], {"source": "Checked source"})
        (self.root / "summary.txt").write_text("second output", encoding="utf-8")
        self.ok("finish", "demo", "summary", summary["ticket"], "Checked summary")
        report = self.claim("demo", "report")
        self.assertEqual(report["context"], {"summary.txt": "second output"})
        self.assertEqual(report["results"], {"summary": "Checked summary"})
        self.ok("finish", "demo", "report", report["ticket"], "Checked report")
        resumed = self.plan("demo", dict(reversed(list(plan.items()))))
        self.assertEqual(resumed["report"]["state"], "done")
        self.assertEqual(resumed["report"]["result"], "Checked report")
        self.assertEqual(self.ok("next", "demo")["jobs"], [])
        self.assert_error(self.run_cli("plan", "demo", stdin=json.dumps({"other": task()})))
        self.assertEqual(self.ok("status", "demo")["tasks"]["report"]["result"], "Checked report")

        (self.root / "sample.txt").write_text("edited after acceptance", encoding="utf-8")
        states = self.ok("status", "demo")["tasks"]
        self.assertEqual(states["source"]["state"], "stale")
        self.assertNotEqual(states["summary"]["state"], "done")
        self.assertNotEqual(states["report"]["state"], "done")
        self.assertNotEqual(self.claim("demo", "source")["ticket"], source["ticket"])

    def test_failed_finish_keeps_claim_and_release_replaces_ticket(self):
        source = self.root / "input.txt"
        output = self.root / "output.txt"
        source.write_text("before", encoding="utf-8")
        self.plan("demo", {"build": task(context=[source.name], writes=[output.name])})
        first = self.claim("demo", "build")["ticket"]
        self.assert_error(self.run_cli("finish", "demo", "build", first, "Missing output"))
        output.mkdir()
        self.assert_error(self.run_cli("finish", "demo", "build", first, "Directory output"))
        output.rmdir()
        output.write_text("result", encoding="utf-8")
        self.assert_error(self.run_cli("finish", "demo", "build", first, "  "))
        source.write_text("after", encoding="utf-8")
        self.assert_error(self.run_cli("finish", "demo", "build", first, "Changed input"))
        self.assertEqual(self.ok("status", "demo")["tasks"]["build"]["state"], "running")
        self.assert_error(self.run_cli("release", "demo", "build", "wrong-ticket"))
        self.assertEqual(self.ok("next", "demo")["jobs"], [])
        self.ok("release", "demo", "build", first)
        self.assertEqual(self.ok("status", "demo")["tasks"]["build"]["state"], "ready")
        second = self.claim("demo", "build")
        self.assertNotEqual(second["ticket"], first)
        self.assertEqual(second["context"], {source.name: "after"})
        self.assert_error(self.run_cli("finish", "demo", "build", first, "Old ticket"))
        self.assert_error(self.run_cli("release", "demo", "build", first))
        self.ok("finish", "demo", "build", second["ticket"], "Checked output")
        self.assertEqual(self.ok("status", "demo")["tasks"]["build"]["result"], "Checked output")

    def test_finish_checks_indirect_inputs_and_upstream_artifacts(self):
        for name in ("input", "output"):
            with self.subTest(changed=name):
                source = self.root / f"{name}-source.txt"
                output = self.root / f"{name}-result.txt"
                source.write_text("original", encoding="utf-8")
                self.plan(name, {
                    "build": task(context=[source.name], writes=[output.name]),
                    "use": task(needs=["build"]),
                })
                build = self.claim(name, "build")
                output.write_text("accepted", encoding="utf-8")
                self.ok("finish", name, "build", build["ticket"], "Checked build")
                use = self.claim(name, "use")
                changed = source if name == "input" else output
                changed.write_text("changed", encoding="utf-8")
                self.assert_error(self.run_cli("finish", name, "use", use["ticket"], "Checked use"))
                self.ok("release", name, "use", use["ticket"])
                self.claim(name, "build")

    def test_simultaneous_claims_across_nested_and_disjoint_roots(self):
        nested = self.root / "nested"
        nested.mkdir()
        other = self.home.parent / "other"
        other.mkdir()
        self.plan("demo", {"build": task(writes=["nested/table.txt"])})
        for root in (nested, other):
            self.plan("demo", {"build": task(writes=["table.txt"])}, root=root)

        start = threading.Barrier(2, timeout=10)

        def claim_at(root):
            start.wait()
            return self.ok("next", "demo", root=root)["jobs"]

        roots = (self.root, nested)
        with ThreadPoolExecutor(max_workers=2) as executor:
            claims = list(executor.map(claim_at, roots))
        self.assertEqual(sorted(map(len, claims)), [0, 1])
        winner_index = next(index for index, jobs in enumerate(claims) if jobs)
        winner = roots[winner_index]
        loser = roots[1 - winner_index]
        ticket = claims[winner_index][0]["ticket"]
        self.claim("demo", "build", root=other)
        self.assertEqual(self.ok("status", "demo", root=loser)["tasks"]["build"]["state"], "busy")

        (nested / "table.txt").write_text("synthetic table", encoding="utf-8")
        self.plan("read", {"inspect": task(context=["table.txt"])}, root=nested)
        self.plan("read", {"inspect": task(context=["nested/table.txt"])})
        self.assertEqual(self.ok("next", "read", root=nested)["jobs"], [])
        self.plan("more", {
            "a-busy": task(writes=["table.txt"]),
            "other": task(writes=["another.txt"]),
        }, root=nested)
        self.claim("more", "other", root=nested)
        self.ok("release", "demo", "build", ticket, root=winner)
        nested_reader = self.claim("read", "inspect", root=nested)
        outer_reader = self.claim("read", "inspect")
        self.assertEqual(self.ok("next", "demo", root=loser)["jobs"], [])
        self.ok("release", "read", "inspect", nested_reader["ticket"], root=nested)
        self.assertEqual(self.ok("next", "demo", root=loser)["jobs"], [])
        self.ok("release", "read", "inspect", outer_reader["ticket"])
        self.claim("demo", "build", root=loser)

    def test_claim_limit_and_unrelated_ready_tasks(self):
        self.plan("demo", {key: task() for key in ("a", "b", "c")})
        for limit in ("0", "101", "bad"):
            with self.subTest(limit=limit):
                self.assert_error(self.run_cli("next", "demo", "--limit", limit))
        batch = self.ok("next", "demo", "--limit", "2")["jobs"]
        self.assertEqual(len(batch), 2)
        final = self.ok("next", "demo", "--limit", "100")["jobs"]
        self.assertEqual(len(final), 1)
        self.assertEqual({job["id"] for job in batch + final}, {"a", "b", "c"})
        self.assertEqual(len({job["ticket"] for job in batch + final}), 3)

    def test_overview_uses_only_recorded_state_in_the_exact_root(self):
        nested = self.root / "nested"
        nested.mkdir()
        self.assertEqual(self.ok("overview"), {"open": [], "recorded_complete": 0})
        self.plan_build("active", build_plan({
            "z-running": task(goal="private goal", check="private check"),
            "a-running": task(context=["private.txt"]),
            "finished": task(),
            "waiting": task(needs=["z-running"]),
        }))
        (self.root / "private.txt").write_text("private excerpt")
        jobs = self.ok("next", "active", "--limit", "3")["jobs"]
        self.ok("finish", "active", "finished", jobs[2]["ticket"], "private result")
        self.plan_build("closed-private-name", build_plan({"write": task(writes=["output.txt"])}))
        closed = self.claim("closed-private-name", "write")
        output = self.root / "output.txt"
        output.write_text("original")
        self.ok("finish", "closed-private-name", "write", closed["ticket"], "private result")
        for stage in ("integrate", "verify"):
            job = self.claim("closed-private-name", stage)
            self.ok("finish", "closed-private-name", stage, job["ticket"], "private result")
        output.unlink()
        output.mkdir()
        self.plan_build("idle", build_plan({"todo": task()}))
        self.plan_build("active", build_plan({"other": task()}), root=nested)
        self.claim("active", "other", root=nested)
        self.plan("ordinary-open", {"work": task()})
        self.plan("ordinary-done", {"work": task()})
        ordinary = self.claim("ordinary-done", "work")
        self.ok("finish", "ordinary-done", "work", ordinary["ticket"], "private result")

        self.assertEqual(self.ok("overview"), {
            "open": [
                {"name": "active", "running": ["a-running", "z-running"], "remaining": 5},
                {"name": "idle", "running": [], "remaining": 3},
            ],
            "recorded_complete": 1,
        })
        self.assertEqual(self.ok("overview", root=nested), {
            "open": [{"name": "active", "running": ["other"], "remaining": 3}],
            "recorded_complete": 0,
        })
        self.assertEqual(self.ok("list"), {
            "plans": ["active", "closed-private-name", "idle", "ordinary-done", "ordinary-open"],
        })
        self.assertEqual(self.ok("status", "closed-private-name")["tasks"]["write"]["state"], "blocked")

    def test_optional_kind_appears_only_on_explicit_claims(self):
        kinds = ("build", "batch", "research", "debug", "architecture", "visual", "challenge", "controller")
        plan = {kind: task(kind=kind) for kind in kinds}
        plan["legacy"] = task()
        self.assertNotIn("kind", self.plan("kinds", plan)["build"])
        jobs = {job["id"]: job for job in self.ok("next", "kinds", "--limit", "100")["jobs"]}
        self.assertEqual({kind: jobs[kind]["kind"] for kind in kinds}, {kind: kind for kind in kinds})
        self.assertEqual(set(jobs["legacy"]), {"id", "ticket", "goal", "check", "writes", "inputs", "context", "results"})
        for kind in (None, 1, [], {}, "Build", "unknown"):
            with self.subTest(kind=kind):
                self.assert_error(self.run_cli("plan", "invalid", stdin=json.dumps({"job": task(kind=kind)})))
        result = self.run_cli("plan", "invalid", stdin=json.dumps({"review": task(kind="challenge", writes=["out"])}))
        self.assert_error(result)
        self.assertIn("challenge tasks cannot declare writes", result.stderr)

    def test_build_claims_obey_locks_and_dependency_waves(self):
        self.plan("lock", {"holder": task(writes=["shared.txt"])})
        held = self.claim("lock", "holder")
        self.plan_build("build", {
            "integrate": task(kind="controller", needs=["alpha", "beta"]),
            "verify": task(kind="controller", needs=["integrate"]),
            "alpha": task(kind="build", writes=["shared.txt"]),
            "beta": task(),
        })

        beta, = self.ok("next", "build", "--build", "--limit", "10")["jobs"]
        self.assertEqual(beta["id"], "beta")
        self.assertNotIn("kind", beta)
        self.assertEqual(self.ok("status", "build", "--build"), self.ok("status", "build"))
        self.assertEqual(self.ok("next", "build", "--build", "--task", "integrate"), {"jobs": []})
        self.ok("release", "lock", "holder", held["ticket"])
        alpha, = self.ok("next", "build", "--build", "--limit", "10")["jobs"]
        self.assertEqual((alpha["id"], alpha["kind"]), ("alpha", "build"))
        (self.root / "shared.txt").write_text("synthetic output")
        self.ok("finish", "build", "alpha", alpha["ticket"], "alpha checked")
        self.assertEqual(self.ok("next", "build", "--build"), {"jobs": []})
        self.ok("finish", "build", "beta", beta["ticket"], "beta checked")
        integrate, = self.ok("next", "build", "--build", "--limit", "10")["jobs"]
        self.assertEqual((integrate["id"], integrate["kind"]), ("integrate", "controller"))
        self.assertEqual(integrate["results"], {"alpha": "alpha checked", "beta": "beta checked"})
        self.ok("finish", "build", "integrate", integrate["ticket"], "integration checked")
        verify, = self.ok("next", "build", "--build", "--limit", "10")["jobs"]
        self.assertEqual((verify["id"], verify["results"]), ("verify", {"integrate": "integration checked"}))

    def test_build_claim_requires_explicit_selection_for_stale_task(self):
        source = self.root / "source.txt"
        source.write_text("first version")
        self.plan_build("build", build_plan({"a": task(context=[source.name]), "b": task()}))
        first = self.claim("build", "a")
        self.ok("finish", "build", "a", first["ticket"], "checked first version")
        source.write_text("second version")
        other, = self.ok("next", "build", "--build", "--limit", "10")["jobs"]
        self.assertEqual(other["id"], "b")
        self.assertEqual(self.ok("next", "build", "--build"), {"jobs": []})
        self.assertEqual(self.ok("status", "build", "--build")["tasks"]["a"]["state"], "stale")
        second, = self.ok("next", "build", "--build", "--task", "a")["jobs"]
        self.assertEqual(second["context"], {source.name: "second version"})
        self.ok("finish", "build", "a", second["ticket"], "checked second version")
        source.write_text("third version")
        self.assertEqual(self.ok("next", "build"), {"jobs": []})
        third, = self.ok("next", "build", "--task", "a")["jobs"]
        self.assertEqual(third["id"], "a")
        self.assertEqual(third["context"], {source.name: "third version"})

    def test_ordinary_release_drops_previous_result_even_if_bytes_restored(self):
        self.plan("plain", {"a": task(writes=["file"]), "b": task(needs=["a"])})
        output = self.root / "file"
        for name in ("a", "b"):
            job = self.claim("plain", name)
            output.write_text("first")
            self.ok("finish", "plain", name, job["ticket"], "done")
        output.write_text("changed")
        job = self.claim("plain", "a")
        output.write_text("first")
        self.ok("release", "plain", "a", job["ticket"])
        status = self.ok("status", "plain")["tasks"]
        self.assertEqual((status["a"]["state"], status["b"]["state"]), ("ready", "waiting"))
        self.claim("plain", "a")

    def test_build_guard_rejects_saved_ordinary_and_malformed_plans_before_claiming(self):
        self.plan("ordinary", {"a": task(writes=["shared.txt"]), "b": task()})
        existing = self.claim("ordinary", "a")
        self.plan("waiting", {"write": task(writes=["shared.txt"])})
        before = self.ok("status", "ordinary")
        result = self.run_cli("next", "ordinary", "--build", "--task", "b")
        self.assert_error(result)
        self.assertIn("use a build plan", result.stderr)
        self.assert_error(self.run_cli("status", "ordinary", "--build"))
        self.assertEqual(self.ok("status", "ordinary"), before)
        self.assertEqual(self.ok("next", "waiting"), {"jobs": []})
        self.ok("release", "ordinary", "a", existing["ticket"])
        self.assertEqual(len(self.ok("next", "ordinary", "--limit", "2")["jobs"]), 2)

        plans = {
            "no-features": {"integrate": task(), "verify": task(needs=["integrate"])},
            "missing-feature": {"a": task(), "b": task(), "integrate": task(needs=["a"]),
                                "verify": task(needs=["integrate"])},
            "extra-verify-parent": {"a": task(), "integrate": task(needs=["a"]),
                                    "verify": task(needs=["integrate", "a"])},
            "stage-before-feature": {"integrate": task(), "verify": task(needs=["integrate"]),
                                     "a": task(needs=["verify"])},
        }
        for name, plan in plans.items():
            with self.subTest(name=name):
                features = {key: task() for key in plan if key not in {"integrate", "verify"}}
                self.plan_build(name, build_plan(features or {"a": task()}))
                database = self.home / ".local/state/agent-plus/work.sqlite"
                with closing(sqlite3.connect(database)) as db, db:
                    spec, = db.execute("SELECT spec FROM plans WHERE name=?", (name,)).fetchone()
                    registered = json.loads(spec)
                    self.assertIs(registered["integrate"]["_build"], True)
                    malformed = {
                        key: dict(registered[key], needs=request.get("needs", []))
                        for key, request in plan.items()
                    }
                    db.execute("UPDATE plans SET spec=? WHERE name=?", (json.dumps(malformed), name))
                initial = self.ok("status", name)["tasks"]
                result = self.run_cli("next", name, "--build", "--limit", "10")
                self.assert_error(result)
                self.assertIn("use a build plan", result.stderr)
                self.assertEqual(self.ok("status", name)["tasks"], initial)

    def test_identical_graph_obeys_registered_mode(self):
        graph = build_plan({"write": task(writes=["item"])})
        self.plan("plain", graph)
        self.plan_build("controller", graph)
        self.assertEqual([p["name"] for p in self.ok("overview")["open"]], ["controller"])
        for name, mode in (("plain", ["--build"]), ("controller", [])):
            self.assert_error(self.run_cli("plan", name, *mode, stdin=json.dumps(graph)))
        self.assert_error(self.run_cli("next", "plain", "--build"))
        job = self.claim("plain", "write")
        self.ok("release", "plain", "write", job["ticket"])
        self.claim("plain", "write")
        current = self.ok("status", "plain")["tasks"]["write"]["claim"]
        self.ok("recover", "plain", "write", current, "--confirmed-stopped")
        job = self.claim("plain", "write")
        output = self.root / "item"
        output.write_text("first")
        self.ok("finish", "plain", "write", job["ticket"], "checked")
        output.write_text("changed")
        job = self.claim("plain", "write")
        self.ok("release", "plain", "write", job["ticket"])
        job = self.claim("controller", "write")
        self.ok("release", "controller", "write", job["ticket"])
        self.assertEqual(self.ok("next", "controller")["jobs"], [])

    def test_invalid_plans_do_not_reserve_name(self):
        invalid = {
            "cycle": {"a": task(needs=["b"]), "b": task(needs=["a"])},
            "unknown dependency": {"a": task(needs=["missing"])},
            "absolute path": {"a": task(context=[str(self.root / "input")])},
            "parent traversal": {"a": task(writes=["../output"])},
            "overlapping writes": {"a": task(writes=["out"]), "b": task(writes=["out"])},
            "undeclared dependency": {"a": task(writes=["out"]), "b": task(context=["out"])},
            "invalid field type": {"a": task(context="notes.txt")},
        }
        payloads = {name: json.dumps(plan) for name, plan in invalid.items()}
        payloads["duplicate task"] = '{"a": {}, "a": {"goal": "x", "check": "y"}}'
        payloads["duplicate field"] = '{"a": {"goal": "x", "check": "y", "goal": "z"}}'
        payloads["non-object"] = "[]"
        for name, payload in payloads.items():
            with self.subTest(name=name):
                self.assert_error(self.run_cli("plan", "demo", stdin=payload))
        self.assertEqual(self.plan("demo", {"a": task()})["a"]["state"], "ready")

    def test_unsafe_context_cannot_be_claimed(self):
        external = self.home / "outside.txt"
        external.write_text("outside", encoding="utf-8")
        for name in ("link", "invalid", "missing"):
            with self.subTest(name=name):
                source = self.root / f"{name}.txt"
                source.write_text("safe before planning", encoding="utf-8")
                self.plan(name, {"read": task(context=[source.name])})
                source.unlink()
                if name == "link":
                    source.symlink_to(external)
                if name == "invalid":
                    source.write_bytes(b"\xff")
                self.assert_error(self.run_cli("next", name))
                source.unlink(missing_ok=True)
                source.write_text("safe again", encoding="utf-8")
                self.assertEqual(self.claim(name, "read")["context"], {source.name: "safe again"})


    def test_changed_file_type_isolates_one_branch_and_recovers(self):
        for kind in ("directory", "link", "hardlink", "parent-file"):
            with self.subTest(kind=kind):
                folder = self.root / kind
                folder.mkdir()
                file = folder / "output"
                plan = {"build": task(writes=[kind + "/output"]),
                        "consumer": task(needs=["build"]), "independent": task()}
                self.plan(kind, plan)
                job = self.claim(kind, "build")
                file.write_text("verified")
                self.ok("finish", kind, "build", job["ticket"], "verified")
                file.unlink()
                if kind == "directory":
                    file.mkdir()
                elif kind == "parent-file":
                    folder.rmdir()
                    folder.write_text("changed")
                else:
                    other = self.home / kind
                    other.write_text("verified")
                    if kind == "link":
                        file.symlink_to(other)
                    else:
                        os.link(other, file)
                state = self.ok("status", kind)["tasks"]
                self.assertEqual(state, self.plan(kind, plan))
                self.assertEqual(state["build"]["state"], "blocked")
                self.assertNotIn("result", state["build"])
                self.assertEqual(state["consumer"]["state"], "waiting")
                self.assert_error(self.run_cli("next", kind, "--task", "build"))
                independent = self.claim(kind, "independent")
                self.ok("release", kind, "independent", independent["ticket"])
                chosen = self.ok("next", kind, "--task", "independent")["jobs"]
                self.assertEqual([j["id"] for j in chosen], ["independent"])
                if kind == "directory":
                    file.rmdir()
                elif kind == "parent-file":
                    folder.unlink()
                    folder.mkdir()
                else:
                    file.unlink()
                file.write_text("verified")
                self.assertEqual(self.plan(kind, plan)["build"]["state"], "done")
                self.claim(kind, "consumer")

    def test_pointer_inputs_are_private_and_recovery_cannot_steal_next_attempt(self):
        source = self.root / "source.txt"
        source.write_text("large" * 5000)
        self.plan("build", {"main": task(inputs=[source.name]), "more": task(needs=["main"])})
        job = self.claim("build", "main")
        self.assertEqual(job["inputs"], [source.name])
        self.assertNotIn("large", json.dumps(job))
        claim = self.ok("status", "build")["tasks"]["main"]["claim"]
        self.assert_error(self.run_cli("recover", "build", "main", claim))
        self.ok("recover", "build", "main", claim, "--confirmed-stopped")
        new = self.claim("build", "main")
        self.assert_error(self.run_cli("recover", "build", "main", claim, "--confirmed-stopped"))
        self.assert_error(self.run_cli("finish", "build", "main", job["ticket"], "late"))
        self.ok("finish", "build", "main", new["ticket"], "checked")
        source.write_text("changed")
        self.assertEqual(self.ok("status", "build")["tasks"]["main"]["state"], "stale")

    def test_failed_wave_is_atomic_and_controller_can_pick_an_independent_task(self):
        (self.root / "large").write_text("x" * 17000)
        self.plan("batch", {"a": task(), "b": task(context=["large"]), "c": task()})
        self.assert_error(self.run_cli("next", "batch", "--limit", "3"))
        self.assertEqual(self.ok("status", "batch")["tasks"]["a"]["state"], "ready")
        jobs = self.ok("next", "batch", "--task", "c")["jobs"]
        self.assertEqual([job["id"] for job in jobs], ["c"])
        self.assertEqual(self.ok("list")["plans"], ["batch"])

    def test_reuse_is_hidden_while_a_different_chat_writes_the_artifact(self):
        (self.root / "chart").write_text("initial")
        for plan in ["first", "second"]:
            self.plan(plan, {"plot": task(writes=["chart"])})
        job = self.claim("first", "plot")
        self.ok("finish", "first", "plot", job["ticket"], "checked")
        self.claim("second", "plot")
        state = self.ok("status", "first")["tasks"]["plot"]
        self.assertEqual(state["state"], "busy")
        self.assertNotIn("result", state)

    def test_build_guide_reports_only_declarations_and_safe_reasons(self):
        source = self.root / "approved"
        source.write_text("private excerpt")
        self.plan_build("build", build_plan({
            "make": task(context=["approved"], inputs=["pointer"], writes=["output"], kind="research",
                         goal="private goal", check="private check"),
            "use": task(needs=["make"]),
        }))
        guides = self.ok("guide", "build")["tasks"]
        self.assertIn("pointer", guides["make"]["reason"])
        self.assertIn("make", guides["use"]["reason"])
        (self.root / "pointer").write_text("private input")
        job = self.claim("build", "make")
        running = self.ok("guide", "build")
        self.assertEqual(running["tasks"]["make"], {
            "state": "running", "writes": ["output"], "needs": [],
            "inputs": ["pointer", "approved"], "kind": "research",
        })
        self.assertEqual(running["tasks"]["use"]["kind"], "build")
        self.assertEqual(running["tasks"]["integrate"]["kind"], "controller")
        self.assertEqual(running["tasks"]["verify"]["kind"], "controller")
        claim = self.ok("status", "build")["tasks"]["make"]["claim"]
        for private in (job["ticket"], claim, "private", str(self.root)):
            self.assertNotIn(private, json.dumps(running))

        output = self.root / "output"
        output.write_text("made")
        self.ok("finish", "build", "make", job["ticket"], "private result")
        job = self.claim("build", "use")
        self.ok("finish", "build", "use", job["ticket"], "private result")
        done = self.ok("guide", "build")["tasks"]["make"]
        self.assertEqual(done["state"], "done")
        self.assertNotIn("result", done)
        self.plan("private-competitor", {"private-job": task(writes=["output"])})
        rival = self.claim("private-competitor", "private-job")
        busy = self.ok("guide", "build")["tasks"]["make"]
        self.assertEqual(busy["state"], "busy")
        self.assertIn("reservation", busy["reason"])
        self.assertNotIn("private", json.dumps(busy))
        self.ok("release", "private-competitor", "private-job", rival["ticket"])
        self.assert_error(self.run_cli("guide", "private-competitor"))

        source.write_text("revised excerpt")
        stale = self.ok("guide", "build")["tasks"]["make"]
        self.assertEqual(stale["state"], "stale")
        self.assertIn("approved", stale["reason"])
        job, = self.ok("next", "build", "--task", "make")["jobs"]
        self.ok("release", "build", "make", job["ticket"])
        self.assertIn("Interrupted", self.ok("guide", "build")["tasks"]["make"]["reason"])
        job, = self.ok("next", "build", "--task", "make")["jobs"]
        self.ok("finish", "build", "make", job["ticket"], "private result")
        stale = self.ok("guide", "build")["tasks"]["use"]
        self.assertEqual(stale["state"], "stale")
        self.assertIn("Dependency changed: make", stale["reason"])

        source.unlink()
        private_path = self.home / "private-target"
        private_path.write_text("private data")
        source.symlink_to(private_path)
        blocked = self.ok("guide", "build")["tasks"]["make"]
        self.assertEqual(blocked["state"], "blocked")
        self.assertIn("approved", blocked["reason"])
        self.assertNotIn(str(private_path), json.dumps(blocked))

    def test_guide_input_read_error_does_not_blame_the_last_declared_file(self):
        root = self.root.resolve()
        denied = root / "a-input"
        denied.touch()
        (root / "z-input").touch()
        self.plan_build("build", build_plan({
            "make": task(inputs=["a-input", "z-input"]),
            "independent": task(),
        }))
        with patch.object(Path, "cwd", return_value=root), patch.object(Path, "home", return_value=self.home):
            work = runpy.run_path(str(COMMAND))
        original_open = os.open

        def deny_first_input(path, *args, **kwargs):
            if path == denied:
                raise PermissionError(13, "Permission denied", str(denied))
            return original_open(path, *args, **kwargs)

        args = ["guide", "build", "--limit", "2"]
        with patch("os.umask"), patch("os.open", deny_first_input):
            result = work["main"](args, None, None)
        blocked = result["tasks"]["make"]
        self.assertEqual(blocked["state"], "blocked")
        self.assertEqual(blocked["reason"], "Cannot read a declared input.")
        self.assertEqual(result["selected"], ["independent"])
        self.assertEqual(self.ok("metrics", "build")["claims"], 0)
        self.assertEqual(self.ok(*args)["selected"], ["make", "independent"])

    def test_build_guide_limits_lessons_to_related_current_verified_builds(self):
        shared = self.root / "shared"
        shared.write_text("source material")
        (self.root / "other").write_text("different source")
        self.plan_build("new", build_plan({"a": task(context=["shared"])}))

        def save(name, source, result, *, ordinary=False, root=None):
            graph = build_plan({"a": task(inputs=[source])})
            register = self.plan if ordinary else self.plan_build
            register(name, graph, root=root)
            for stage in ("a", "integrate", "verify"):
                job = self.claim(name, stage, root=root)
                self.ok("finish", name, stage, job["ticket"], result, root=root)

        for name in ("first", "second", "third", "fourth"):
            save(name, "shared", f"Reuse: touch {name}")
        save("no-prefix", "shared", "Private uncurated result")
        save("unrelated", "other", "Reuse: unrelated")
        save("ordinary", "shared", "Reuse: ordinary", ordinary=True)
        nested = self.root / "nested"
        nested.mkdir()
        (nested / "shared").write_text("source material")
        save("nested", "shared", "Reuse: another root", root=nested)
        self.assertEqual(self.ok("guide", "new")["lessons"], [
            {"source": name, "candidate": f"touch {name}"} for name in ("fourth", "third", "second")
        ])
        self.assertFalse((self.root / "fourth").exists())
        self.assertNotIn("fourth", [r["source"] for r in self.ok("guide", "fourth")["lessons"]])
        self.plan("competing", {"write": task(writes=["shared"])})
        job = self.claim("competing", "write")
        self.assertEqual(self.ok("guide", "new")["lessons"], [])
        self.ok("release", "competing", "write", job["ticket"])
        shared.write_text("changed")
        self.assertEqual(self.ok("guide", "new")["lessons"], [])

    def test_guide_rechecks_legacy_lesson_after_incomplete_or_stale_history(self):
        shared = self.root / "shared"
        shared.write_text("original")
        self.plan_build("new", build_plan({"read": task(inputs=["shared"])}))
        prefix = "Action\nScope\n"
        graph = build_plan({"make": task(goal=prefix + "Make", inputs=["shared"])})
        graph["integrate"]["goal"] = prefix + "Combine the work and resolve interfaces"
        graph["verify"]["goal"] = prefix + "Check the result. Record evidence, limits and any reusable lesson"
        self.plan_build("old", graph)
        for stage in graph:
            job = self.claim("old", stage)
            self.ok("finish", "old", stage, job["ticket"], "Reuse: inspect shared")

        # Reproduce the stored shape before explicit build tags.
        db = sqlite3.connect(self.home / ".local/state/agent-plus/work.sqlite")
        self.addCleanup(db.close)
        spec, raw = db.execute("SELECT spec,records FROM plans WHERE name='old'").fetchone()
        plan, records = json.loads(spec), json.loads(raw)
        del plan["integrate"]["_build"]

        def lessons(saved):
            with db:
                db.execute("UPDATE plans SET spec=?,records=? WHERE name='old'",
                           (json.dumps(plan), json.dumps(saved)))
            return self.ok("guide", "new")["lessons"]

        expected = [{"source": "old", "candidate": "inspect shared"}]
        self.assertEqual(lessons(records), expected)
        self.assertEqual(lessons({**records, "make": {"parents": None}}), [])
        self.assertEqual(lessons({k: v for k, v in records.items() if k != "integrate"}), [])
        self.assertEqual(lessons({**records, "verify": {**records["verify"], "parents": {}}}), [])
        shared.unlink()
        shared.symlink_to("missing")
        self.assertEqual(lessons(records), [])
        shared.unlink()
        shared.write_text("original")
        self.assertEqual(lessons(records), expected)
        plan["integrate"]["needs"] = []
        self.assertEqual(lessons(records), [])

    def test_build_metrics_track_only_committed_queue_actions_and_reported_marks(self):
        self.plan("ordinary", {"one": task()})
        self.claim("ordinary", "one")
        empty = self.ok("metrics")
        self.assertTrue(all(value in (0, None) for value in empty.values()))
        self.assert_error(self.run_cli("metrics", "ordinary"))
        self.assert_error(self.run_cli("mark", "ordinary", "review-pass"))
        self.assert_error(self.run_cli("mark", "build", "review-pass"))
        self.plan_build("build", build_plan({"a": task(), "b": task()}))
        self.assert_error(self.run_cli("mark", "build", "claims"))
        self.assertEqual(self.ok("mark", "build", "review-block")["first_block"], 1)
        for event in ("review-pass", "correction", "owner-question", "lesson-used", "unnecessary-worker"):
            self.ok("mark", "build", event)
        self.ok("mark", "build", "review-pass")
        a, b = self.ok("next", "build", "--limit", "2")["jobs"]
        self.assert_error(self.run_cli("release", "build", "a", b["ticket"]))
        self.ok("release", "build", "a", a["ticket"])
        claim = self.ok("status", "build")["tasks"]["b"]["claim"]
        self.ok("recover", "build", "b", claim, "--confirmed-stopped")
        self.assertEqual(self.ok("next", "build"), {"jobs": []})
        self.assertIsNone(self.ok("metrics", "build")["elapsed_seconds"])
        for name in ("a", "b", "integrate", "verify"):
            job, = self.ok("next", "build", "--task", name)["jobs"]
            self.ok("finish", "build", name, job["ticket"], "checked")
        actual = self.ok("metrics", "build")
        self.assertGreaterEqual(actual.pop("elapsed_seconds"), 0)
        self.assertEqual(actual, {
            "claims": 6, "retries": 2, "releases": 2, "finishes": 4, "first_pass": 0,
            "first_block": 1, "owner_question": 1, "correction": 1, "review_pass": 2,
            "review_block": 1, "lesson_used": 1, "unnecessary_worker": 1,
        })
        self.assertEqual(self.ok("guide", "build")["metrics"], self.ok("metrics", "build"))
        nested = self.root / "nested"
        nested.mkdir()
        self.plan_build("build", build_plan({"a": task()}), root=nested)
        self.ok("mark", "build", "review-pass", root=nested)
        self.plan_build("second", build_plan({"a": task()}))
        self.ok("mark", "second", "review-pass")
        self.ok("mark", "second", "review-block")
        root = self.ok("metrics")
        self.assertEqual((root["first_pass"], root["first_block"], root["review_pass"]), (1, 1, 3))
        nested_metrics = self.ok("metrics", root=nested)
        self.assertEqual((nested_metrics["claims"], nested_metrics["review_pass"]), (0, 1))


if __name__ == "__main__":
    unittest.main()
