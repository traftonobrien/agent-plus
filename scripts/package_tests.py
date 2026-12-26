"""Run the discovered unittest suites in separate processes, keeping module fixtures together."""
import io
import sys
import time
import unittest
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool
from multiprocessing import get_context


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


class Result(unittest.TextTestResult):
    """Use unittest's outcome lists, supplementing only successes and stops."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.active = None
        self.finished = []
        self.successes = []

    def startTest(self, test):
        if self.active is not None:
            raise RuntimeError("Previous test did not stop")
        self.active = test
        super().startTest(test)

    def addSuccess(self, test):
        if test is not self.active:
            raise RuntimeError("Unexpected outcome")
        self.successes.append(test)
        super().addSuccess(test)

    def stopTest(self, test):
        if test is not self.active:
            raise RuntimeError("Unexpected test stop")
        self.finished.append(test)
        self.active = None
        super().stopTest(test)

    def check_outcomes(self):
        # Use object identity. Two legitimate subtests can have identical labels.
        outcomes = Counter(map(id, self.successes))
        outcomes.update(id(test) for test, _ in self.expectedFailures)
        parents = set()
        children = set()
        for case, _ in self.skipped:
            if isinstance(case, unittest.case._SubTest):
                if id(case) in children:
                    raise RuntimeError("Unexpected duplicate skipped subtest")
                children.add(id(case))
                parents.add(id(case.test_case))
            else:
                outcomes[id(case)] += 1
        # A subtest skip can suppress the parent's final success callback.
        for parent in parents:
            outcomes.setdefault(parent, 1)
        if outcomes != Counter(map(id, self.finished)):
            raise RuntimeError("Missing or duplicate outcome")


def run_module(suite):
    start = time.monotonic()
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, resultclass=Result).run(suite)
    if result.active is not None:
        raise RuntimeError("Missing stop for active test")
    if result.wasSuccessful():
        result.check_outcomes()
    skipped = [test.id() for test, _ in result.skipped]
    ids = [test.id() for test in result.finished]
    return ids, result.wasSuccessful(), skipped, log.getvalue(), time.monotonic() - start


def collect(job):
    try:
        return job.result()
    except (SystemExit, BrokenProcessPool) as exc:
        raise RuntimeError("Test worker exited before completing its suite") from exc


def results(suites):
    # The startup suites measure 2–3 second deadlines on newly copied executables.
    # Keep other launches out of those timings, including on busy CI hosts.
    with ProcessPoolExecutor(max_workers=3, mp_context=get_context("spawn")) as pool:
        parallel = []
        for suite in suites:
            first = next(cases(suite), None)
            if first is None:
                continue
            if type(first).__module__ in {"test_astra_workspace", "test_agent_plus_legacy_adoption"}:
                yield collect(pool.submit(run_module, suite))
            else:
                parallel.append(suite)
        pending = [pool.submit(run_module, suite) for suite in
                   sorted(parallel, key=lambda s: s.countTestCases(), reverse=True)]
        for job in as_completed(pending):
            yield collect(job)


def run_all(done):
    start = time.monotonic()
    try:
        suites = list(unittest.defaultTestLoader.discover("tests", pattern="test_*.py"))
    except SystemExit as exc:
        raise RuntimeError("Invalid test discovery: early exit") from exc
    expected = Counter(test.id() for test in cases(suites))
    if unittest.defaultTestLoader.errors or not expected or max(expected.values()) != 1:
        raise SystemExit("Invalid test discovery: " + "\n".join(unittest.defaultTestLoader.errors))
    completed = Counter()
    skipped = []
    timings = []
    passed = True
    for ids, ok, skips, log, seconds in results(suites):
        if ids:
            timings.append((seconds, ids[0].split(".")[0]))
        completed.update(ids)
        skipped.extend(skips)
        if not ok:
            passed = False
            print(log, file=sys.stderr)
    if completed != expected:
        raise SystemExit(f"Missing {expected - completed}, unexpected {completed - expected}")
    for seconds, name in sorted(timings, reverse=True)[:3]:
        print(f"{name}: {seconds:.2f}s", file=sys.stderr)
    for name in sorted(skipped):
        print(f"Skipped {name}", file=sys.stderr)
    print(f"Ran {len(expected)} tests in {time.monotonic() - start:.3f}s (skipped={len(skipped)})", file=sys.stderr)
    if passed:
        done.value = 1


def main():
    # Discovery and test methods can terminate their interpreter with status 0.
    # The supervisor never imports tests and owns a fresh signal for this run.
    ctx = get_context("spawn")
    done = ctx.RawValue("b", 0)
    process = ctx.Process(target=run_all, args=(done,))
    process.start()
    process.join()
    if process.exitcode != 0 or not done.value:
        raise SystemExit("Package tests failed or incomplete")


if __name__ == "__main__":
    main()
