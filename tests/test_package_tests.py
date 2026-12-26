"""Prove the package runner still rejects failures and incomplete runs."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RUNNER = Path(__file__).resolve().parents[1] / "scripts/package_tests.py"


class PackageRunnerTests(unittest.TestCase):
    def run_fixture(self, source, expected, message, module="test_probe"):
        with tempfile.TemporaryDirectory() as root:
            tests = Path(root) / "tests"
            tests.mkdir()
            (tests / f"{module}.py").write_text(source, encoding="utf-8")
            result = subprocess.run([sys.executable, RUNNER], cwd=root, check=False,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, expected, result.stderr)
            self.assertIn(message, result.stderr)

    def test_missing_duplicate_or_broken_discovery(self):
        self.run_fixture("", 1, "Invalid test discovery")
        self.run_fixture("def load_tests(*args): raise SystemExit(0)", 1, "Invalid test discovery")
        self.run_fixture("raise ValueError('bad fixture')", 1, "bad fixture")
        self.run_fixture("""import unittest
class T(unittest.TestCase):
    def test_one(self): pass
Alias = T
""", 1, "Invalid test discovery")

    def test_failure_propagates(self):
        self.run_fixture("""import unittest
class T(unittest.TestCase):
    def test_bad(self): self.fail('expected failure')
""", 1, "expected failure")

    def test_incomplete_run_cannot_pass(self):
        self.run_fixture("""import unittest
class T(unittest.TestCase):
    def test_one(self): pass
    def run(self, result): return result
""", 1, "Missing")

    def test_lifecycle_without_a_unique_outcome_fails(self):
        for event in ("pass", "result.addSuccess(self); result.addSuccess(self)"):
            with self.subTest(event=event):
                self.run_fixture(f"""import unittest
class T(unittest.TestCase):
    def test_one(self): self.fail('never reached')
    def run(self, result):
        result.startTest(self)
        {event}
        result.stopTest(self)
""", 1, "outcome")

    def test_zero_exit_is_not_completion(self):
        for module in ("test_probe", "test_astra_workspace"):
            for exit_call in ("raise SystemExit(0)", "raise SystemExit()", "os._exit(0)"):
                with self.subTest(module=module, exit_call=exit_call):
                    self.run_fixture(f"""import os, unittest
class T(unittest.TestCase):
    def test_one(self): pass
    def run(self, result): {exit_call}
""", 1, "worker", module)

    def test_supported_outcomes(self):
        self.run_fixture("""import unittest
class T(unittest.TestCase):
    def test_ok(self):
        with self.subTest(row=1): pass
    @unittest.expectedFailure
    def test_expected(self): self.fail()
    @unittest.skip('unavailable')
    def test_skip(self): pass
    def test_partial(self):
        with self.subTest(row=1): self.skipTest('unavailable')
        with self.subTest(row=2): pass
""", 0, "Ran 4 tests")

    def test_nonpassing_outcomes(self):
        for body in ("raise ValueError('boom')", "with self.subTest(x=1): self.fail()"):
            self.run_fixture(f"""import unittest
class T(unittest.TestCase):
    def test_one(self):
        {body}
""", 1, "FAILED")
        self.run_fixture("""import unittest
class T(unittest.TestCase):
    @unittest.expectedFailure
    def test_unexpected(self): pass
""", 1, "UNEXPECTED SUCCESS")

    def test_exit_before_scheduling_never_passes(self):
        for method in ("id", "countTestCases", "discovery"):
            for action in ("raise SystemExit(0)", "raise SystemExit()", "os._exit(0)"):
                with self.subTest(method=method, action=action):
                    if method == "discovery":
                        source = f"""import os
def load_tests(*args): {action}
"""
                    else:
                        source = f"""import os, unittest
class TestEarlyExit(unittest.TestCase):
    def test_fails(self): self.fail()
    def {method}(self): {action}
"""
                    self.run_fixture(source, 1, "incomplete")

    def test_duplicate_skip_for_same_child_is_invalid(self):
        self.run_fixture("""import unittest
class T(unittest.TestCase):
    def test_one(self):
        with self.subTest(row=1):
            result = self._outcome.result
            result.addSkip(self._subtest, 'first')
            result.addSkip(self._subtest, 'duplicate')
""", 1, "duplicate")

    def test_distinct_skips_can_have_equal_labels(self):
        self.run_fixture("""import unittest
class T(unittest.TestCase):
    def test_one(self):
        for _ in range(2):
            with self.subTest(row=1):
                self.skipTest('unavailable')
""", 0, "Ran 1 tests")
