import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from motion_preflight import FixtureError, assess, load_fixture

ROOT = Path(__file__).resolve().parent

class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.data = load_fixture(ROOT / "demo.json")

    def test_demo_flags_state_affordance_and_total_budget(self):
        report = assess(self.data)
        self.assertEqual((report["status"], report["passed"], report["held"]), ("HOLD", 1, 2))
        self.assertEqual(report["cases"][0]["findings"], [])
        self.assertEqual(report["cases"][1]["findings"], [
            "reduced-end-state-wrong", "end-states-differ", "reduced-essential-affordance-missing"
        ])
        self.assertEqual(report["cases"][2]["reduced_decorative_total_ms"], 80)
        self.assertEqual(report["cases"][2]["findings"], ["reduced-decorative-budget-exceeded"])

    def test_equal_but_wrong_state_is_not_a_pass(self):
        case = self.data["cases"][0]
        case["normal"]["end_state"] = case["reduced"]["end_state"] = "wrong"
        self.assertEqual(assess(self.data)["cases"][0]["findings"],
                         ["normal-end-state-wrong", "reduced-end-state-wrong"])

    def test_missing_normal_affordance_fails_even_if_reduced_has_it(self):
        self.data["cases"][0]["normal"]["affordances"] = []
        self.assertEqual(assess(self.data)["cases"][0]["findings"],
                         ["normal-essential-affordance-missing"])

    def test_exact_budget_and_essential_effect_excluded(self):
        self.data["cases"] = [self.data["cases"][2]]
        self.data["cases"][0]["reduced"]["effects"][1]["duration_ms"] = 10
        self.data["cases"][0]["reduced"]["effects"].append(
            {"id": "essential-cue", "kind": "essential", "duration_ms": 600}
        )
        self.assertEqual(assess(self.data)["status"], "PASS")

    def test_zero_budget_accepts_no_decorative_motion(self):
        self.data["max_reduced_decorative_total_ms"] = 0
        self.data["cases"] = [self.data["cases"][0]]
        self.assertEqual(assess(self.data)["status"], "PASS")

    def test_invalid_duration_values(self):
        for value in (-1, 60001, True, 1.0, "10", None):
            with self.subTest(value=value):
                self.data["cases"][0]["normal"]["effects"][0]["duration_ms"] = value
                with self.assertRaises(FixtureError):
                    assess(self.data)

    def test_duplicate_case(self):
        self.data["cases"].append(copy.deepcopy(self.data["cases"][0]))
        with self.assertRaisesRegex(FixtureError, "duplicate open-postcard"):
            assess(self.data)

    def test_duplicate_effect_and_affordance(self):
        for field in ("effects", "affordances"):
            with self.subTest(field=field):
                data = copy.deepcopy(self.data)
                target = data["cases"][0]["normal"][field]
                target.append(copy.deepcopy(target[0]))
                with self.assertRaisesRegex(FixtureError, "duplicate"):
                    assess(data)

    def test_validate_unknown_field_enum_and_non_ascii_id(self):
        for field, value in (("extra", 2), ("end_state", "Postcard"), ("end_state", "pöstcard")):
            with self.subTest(field=field, value=value):
                data = copy.deepcopy(self.data)
                data["cases"][0]["normal"][field] = value
                with self.assertRaises(FixtureError):
                    assess(data)
        self.data["cases"][0]["normal"]["effects"][0]["kind"] = "unclassified"
        with self.assertRaises(FixtureError):
            assess(self.data)

    def test_cli_holds_are_json_on_stdout(self):
        run = self.run_cli(ROOT / "demo.json", "--json")
        self.assertEqual(run.returncode, 1)
        self.assertEqual(json.loads(run.stdout), assess(self.data))
        self.assertEqual(run.stderr, "")

    def test_cli_pass_is_exit_zero(self):
        self.data["cases"] = [self.data["cases"][0]]
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "pass.json"
            fixture.write_text(json.dumps(self.data), encoding="utf-8")
            run = self.run_cli(fixture)
        self.assertEqual(run.returncode, 0)
        self.assertIn("1 passed / 0 held", run.stdout)

    def test_cli_rejects_duplicate_keys_invalid_utf8_non_json_and_large_file(self):
        fixture_contents = (
            b'{"cases": [], "cases": []}', b"\xff", b'{"cases": NaN}',
            b"x" * 1_000_001, b"[" * 1600,
        )
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "bad.json"
            for content in fixture_contents:
                with self.subTest(content=content[:24]):
                    fixture.write_bytes(content)
                    run = self.run_cli(fixture, "--json")
                    self.assertEqual(run.returncode, 2)
                    self.assertEqual(run.stdout, "")
                    self.assertIn("INVALID FIXTURE:", run.stderr)
                    self.assertNotIn("Traceback", run.stderr)

    @staticmethod
    def run_cli(fixture, *options):
        return subprocess.run([sys.executable, str(ROOT / "motion_preflight.py"), str(fixture), *options],
                              capture_output=True, text=True, check=False)

if __name__ == "__main__":
    unittest.main()
