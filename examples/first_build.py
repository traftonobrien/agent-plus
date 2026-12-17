"""Run a synthetic pitch-mix build with the local project-work queue."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

QUEUE = Path(__file__).resolve().parents[1] / "scripts" / "project-work"
PLAN = {
    "outing-a": {
        "goal": "Summarize outing A",
        "context": ["a.json"],
        "writes": ["a.txt"],
        "check": "Verify the pitch count and shares",
    },
    "outing-b": {
        "goal": "Summarize outing B",
        "context": ["b.json"],
        "writes": ["b.txt"],
        "check": "Verify the empty sample label",
    },
    "combined": {
        "goal": "Combine the verified summaries in outing order",
        "needs": ["outing-a", "outing-b"],
        "context": ["a.txt", "b.txt"],
        "writes": ["combined.txt"],
        "check": "Verify both rows and their order",
    },
}
INITIAL_A = "Outing A (10 pitches)   Fastballs 6/10 (60%), sliders 4/10 (40%)\n"
CORRECTED_A = "Outing A (10 pitches)   Fastballs 5/10 (50%), sliders 5/10 (50%)\n"
EMPTY_B = "Outing B (0 pitches)    No sample\n"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def run_demo(folder):
    home = folder / "home"
    home.mkdir()
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home)}

    def queue(action, *args, data=None):
        result = subprocess.run(
            [sys.executable, "-I", str(QUEUE), action, "first-build", *args],
            cwd=folder,
            env=env,
            input=data,
            capture_output=True,
            check=False,
            text=True,
        )
        # Keep claim tickets out of the demo output, including on failures.
        require(result.returncode == 0, f"project-work {action} failed")
        return json.loads(result.stdout)

    def claim(*expected_ids):
        jobs = queue("next", "--limit", "2")["jobs"]
        require(
            {job["id"] for job in jobs} == set(expected_ids),
            f"Expected only these jobs to be available: {', '.join(expected_ids)}",
        )
        return {job["id"]: job for job in jobs}

    def finish(job, expected):
        output = folder / job["writes"][0]
        require(output.read_text(encoding="utf-8") == expected, f"Unexpected {output.name}")
        queue("finish", job["id"], job["ticket"], job["check"] + " passed")

    def build_outing(job, expected):
        source, raw_counts = next(iter(job["context"].items()))
        counts = json.loads(raw_counts)
        total = sum(counts.values())
        label = f"Outing {Path(source).stem.upper()} ({total} pitches)"
        summary = "No sample"
        if total:
            summary = ", ".join(
                f"{pitch} {count}/{total} ({count / total:.0%})"
                for pitch, count in (("Fastballs", counts["fastballs"]), ("sliders", counts["sliders"]))
            )
        output = folder / job["writes"][0]
        output.write_text(f"{label:<24}{summary}\n", encoding="utf-8")
        finish(job, expected)

    def combine(expected, message):
        job = claim("combined")["combined"]
        report = job["context"]["a.txt"] + job["context"]["b.txt"]
        output = folder / job["writes"][0]
        output.write_text(report, encoding="utf-8")
        finish(job, expected)
        print(message)
        print(report, end="")

    source_a = folder / "a.json"
    source_a.write_text(json.dumps({"fastballs": 6, "sliders": 4}), encoding="utf-8")
    (folder / "b.json").write_text(json.dumps({"fastballs": 0, "sliders": 0}), encoding="utf-8")
    print("Synthetic pitch mix with simulated workers and no model calls.")
    print("Controller plans, claims and verifies. Simulated workers write one outing summary each.")
    queue("plan", data=json.dumps(PLAN))
    jobs = claim("outing-a", "outing-b")
    build_outing(jobs["outing-a"], INITIAL_A)
    build_outing(jobs["outing-b"], EMPTY_B)
    combine(INITIAL_A + EMPTY_B, "Controller verified the initial report.")

    source_a.write_text(json.dumps({"fastballs": 5, "sliders": 5}), encoding="utf-8")
    tasks = queue("status")["tasks"]
    states = {name: task["state"] for name, task in tasks.items()}
    require(
        states == {"outing-a": "stale", "outing-b": "done", "combined": "waiting"},
        "Expected only outing A to become stale and the combined check to wait",
    )
    print("Corrected A to five fastballs and five sliders.")
    print("Outing A is stale, outing B is done and the combined check is waiting.")
    build_outing(claim("outing-a")["outing-a"], CORRECTED_A)
    combine(CORRECTED_A + EMPTY_B, "Controller verified the corrected report using the retained outing B summary.")

    tasks = queue("status")["tasks"]
    require(
        set(tasks) == set(PLAN) and all(task["state"] == "done" for task in tasks.values()),
        "Expected all three jobs to be done",
    )
    print("PASS. Rebuilt outing A and the combined report. Retained outing B.")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="agent-plus-first-build-") as scratch:
        run_demo(Path(scratch))
