from __future__ import annotations

import json
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/editorial-pass/SKILL.md"
ATTRIBUTION = ROOT / "skills/editorial-pass/references/attribution.md"
CHECKER = ROOT / "scripts/editorial_preservation_check.py"


class EditorialPassTests(unittest.TestCase):
    def test_reordered_overlapping_and_nested_evidence(self) -> None:
        check = runpy.run_path(str(CHECKER))["build_receipt"]
        source = "cd abcde [item](https://example.org/a) 12 13"
        revised = "abcde 13 [item](https://example.org/a) 12"
        result = check(source, revised, ["cd", "abcde"])
        self.assertEqual(result["missing_tokens"], [])
        result = check(source, revised.replace("abcde", "cd").replace("13", ""), ["cd", "abcde"])
        self.assertEqual(result["missing_tokens"], ["abcde", "13"])
        with self.assertRaises(ValueError):
            check(source, source, ["absent"])

    def test_skill_preserves_judgment_and_rejects_authorship_scoring(self) -> None:
        text = SKILL.read_text(encoding="utf-8")
        for phrase in (
            "Make the smallest useful editorial change",
            "Do not guess who wrote the text",
            "Keep passive voice",
            "Keep an em dash",
            "Do not ban all adverbs",
            "Do not optimize prose to evade a detector",
        ):
            self.assertIn(phrase, text)

    def test_attribution_pins_sources_and_preserves_licenses(self) -> None:
        text = ATTRIBUTION.read_text(encoding="utf-8")
        for commit in (
            "d30eddb9e04562234f2070b5ee63ca4649d9a05e",
            "b33718bb9283c11b09567dc714f92d90ffb7bd16",
            "36b4a7e8d41b55ff5dff568a22f62bb0214967df",
        ):
            self.assertIn(commit, text)
        for path, notice in (
            ("PETER-YANG-LICENSE.txt", "Copyright (c) 2026 Peter Yang"),
            ("EHMO-LICENSE.txt", "Copyright (c) 2026 ehmo"),
            ("MATT-SILVERLOCK-LICENSE.txt", "Copyright (c) 2014 Matt Silverlock"),
        ):
            license_text = (ATTRIBUTION.parent / path).read_text(encoding="utf-8")
            self.assertIn(notice, license_text)
            self.assertIn("permission notice shall be included", license_text)

    def run_checker(self, source: str, revised: str, *extra: str) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source_path = root / "source.txt"
            revised_path = root / "revised.txt"
            source_path.write_text(source, encoding="utf-8")
            revised_path.write_text(revised, encoding="utf-8")
            return subprocess.run(
                [
                    "python3",
                    str(CHECKER),
                    str(source_path),
                    str(revised_path),
                    "--format",
                    "json",
                    *extra,
                ],
                check=False,
                capture_output=True,
                text=True,
            )

    def test_checker_accepts_preserved_evidence(self) -> None:
        result = self.run_checker(
            'Agent Plus measured 42 cases on 2026-08-22. See https://example.test and `GateV2`.',
            'On 2026-08-22, Agent Plus measured 42 cases with `GateV2`. Source: https://example.test.',
            "--protect",
            "Agent Plus",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["verdict"], "PASS")

    def test_checker_blocks_changed_evidence_and_names_complete_set(self) -> None:
        result = self.run_checker(
            'Agent Plus measured 42 cases. See https://example.test and `GateV2`.',
            'Agent Plus measured 40 cases with GateV3.',
            "--protect",
            "Agent Plus",
        )
        self.assertEqual(result.returncode, 1)
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt["verdict"], "BLOCK")
        self.assertEqual(
            set(receipt["missing_tokens"]),
            {"42", "https://example.test", "`GateV2`"},
        )

    def test_checker_detects_changed_whole_numeric_evidence(self) -> None:
        for source, revised, missing in (
            ("Sample size 12", "Sample size 123", "12"),
            ("The sample was 12.", "The sample was 13.", "12"),
            ("The sample was 12.5.", "The sample was 12.6.", "12.5"),
            ("The rate was 5%.", "The rate was 5.", "5%"),
            ("Total cost was $1,250.50USD.", "Total cost was $1,250.50.", "$1,250.50USD"),
            ("Day 2026-08-12.", "Day 2026-12-08.", "2026-08-12"),
        ):
            with self.subTest(source=source, revised=revised):
                result = self.run_checker(source, revised)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(json.loads(result.stdout)["missing_tokens"], [missing])

    def test_checker_preserves_scientific_notation_and_timestamps_as_whole_tokens(self) -> None:
        for token, changed in (
            ("1.2e-3", "1.2e+3"),
            ("-1.2E+03mg", "-1.2E+03kg"),
            ("−.5e−2%", "+.5e−2%"),
            ("1e3µg", "1e3mg"),
            ("2026-08-12T09:45Z", "2026-08-13T09:45Z"),
            ("2026-08-12T09:45:30.001+05:30", "2026-08-12T09:45:30.001-05:30"),
            ("2026-08-12T09:45:30,001-0400", "2026-08-12T09:45:30,002-0400"),
            ("20260812T0945Z", "20260813T0945Z"),
            ("2026-W33-3T09:45Z", "2026-W34-3T09:45Z"),
            ("2026W333T094530+0230", "2026W334T094530+0230"),
            ("09:12 AM", "09:12 PM"),
            ("9:12 a.m.", "9:12 p.m."),
            ("2026-08-12 09:12 AM", "2026-08-12 09:12 PM"),
            ("1.e-3", "1.e+3"),
            ("−1.E-3mol%", "−1.E+3mol%"),
            ("20mol%", "40mol%"),
            ("1.2e-3mol%", "1.2e+3mol%"),
            ("09:12", "12:09"),
            ("9:12:01.123+04:00", "9:12:01.123-04:00"),
            ("$-12.50", "€-12.50"),
            ("−£12.50", "+£12.50"),
            ("2026-08", "2026-09"),
            ("2026-W33", "2026-W34"),
            ("2026-224T09:45Z", "2026-225T09:45Z"),
            ("20260812 09:45:00.125Z", "20260812 09:45:00.124Z"),
            ("2026-08-12T09:45:00+00:00:01", "2026-08-12T09:45:00+00:00:02"),
            ("2026-08-12T0945Z", "2026-08-12T0946Z"),
            ("2026-08-12 09:45Z", "2026-08-13 09:45Z"),
        ):
            with self.subTest(token=token, changed=changed):
                result = self.run_checker(f"Observed {token}.", f"Observed {changed}.")
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertEqual(json.loads(result.stdout)["missing_tokens"], [token])
                retained = self.run_checker(f"Observed {token}.", f"{token}, as observed.")
                self.assertEqual(retained.returncode, 0, retained.stdout)
                self.assertEqual(json.loads(retained.stdout)["checked_tokens"], 1)

    def test_checker_preserves_reordered_numeric_evidence_and_literal_excerpts(self) -> None:
        result = self.run_checker(
            "Refs id987. Day 2026-08-12. Rate 5%. Sample 12.5.",
            "On 2026-08-12, the sample was 12.5 and the rate was 5%. Refs id987more.",
            "--protect",
            "987",
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(json.loads(result.stdout)["checked_tokens"], 4)

    def test_checker_blocks_unknown_protected_term(self) -> None:
        result = self.run_checker(
            "Agent Plus preserves exact terms.",
            "Agent Plus preserves exact terms.",
            "--protect",
            "SECOND LOOK",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Protected term is absent from source", json.loads(result.stdout)["error"])

    def test_subtraction_protocol_is_bound_and_attributed(self) -> None:
        canonical = (ROOT / "ESSENTIAL_WORK_PROTOCOL.md").read_text(encoding="utf-8")
        bootstrap = (ROOT / "bootstrap/base/ESSENTIAL_WORK_PROTOCOL.md").read_text(encoding="utf-8")
        self.assertEqual(canonical, bootstrap)
        for phrase in (
            "## Implementation subtraction ladder",
            "Does this need to exist?",
            "DietrichGebert/ponytail",
            "2ed6c52c9d7e5e56942508591085fd45dea277d3",
        ):
            self.assertIn(phrase, canonical)


if __name__ == "__main__":
    unittest.main()
