import json
import os
import subprocess
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

COMMAND = Path(__file__).resolve().parents[1] / "scripts/project-work"


def task(**fields):
    return {"goal": "Make a synthetic artifact", "check": "Inspect the artifact", **fields}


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


if __name__ == "__main__":
    unittest.main()
