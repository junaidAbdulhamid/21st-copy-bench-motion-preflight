"""Offline, synthetic reduced-motion trace preflight."""
import argparse
import json
import re
import sys
from pathlib import Path

MAX_BYTES = 1_000_000
ID = re.compile(r"[a-z][a-z0-9-]{0,63}")

class FixtureError(ValueError):
    """Malformed fixture, not a failed assertion about motion."""

def exact_object(value, fields, where):
    if type(value) is not dict or set(value) != set(fields):
        raise FixtureError(f"{where}: expected exactly {', '.join(fields)}")
    return value

def name(value, where):
    if type(value) is not str or ID.fullmatch(value) is None:
        raise FixtureError(f"{where}: expected a lowercase ASCII identifier")
    return value

def bounded_int(value, where):
    if type(value) is not int or not 0 <= value <= 60_000:
        raise FixtureError(f"{where}: expected an integer in 0..60000")
    return value

def sequence(value, where, *, required=False):
    if type(value) is not list or len(value) > 256 or (required and not value):
        raise FixtureError(f"{where}: expected {'a nonempty' if required else 'an'} array with at most 256 items")
    return value

def read_trace(trace, where):
    exact_object(trace, ("end_state", "affordances", "effects"), where)
    state = name(trace["end_state"], f"{where}.end_state")
    affordances = set()
    for affordance in sequence(trace["affordances"], f"{where}.affordances"):
        key = name(affordance, f"{where}.affordances")
        if key in affordances:
            raise FixtureError(f"{where}.affordances: duplicate {key}")
        affordances.add(key)
    total = 0
    effect_ids = set()
    for index, effect in enumerate(sequence(trace["effects"], f"{where}.effects")):
        loc = f"{where}.effects[{index}]"
        exact_object(effect, ("id", "kind", "duration_ms"), loc)
        key = name(effect["id"], f"{loc}.id")
        if key in effect_ids:
            raise FixtureError(f"{loc}.id: duplicate {key}")
        effect_ids.add(key)
        if effect["kind"] not in ("essential", "decorative"):
            raise FixtureError(f"{loc}.kind: expected essential or decorative")
        duration = bounded_int(effect["duration_ms"], f"{loc}.duration_ms")
        if effect["kind"] == "decorative":
            total += duration
    return state, affordances, total

def assess(data):
    exact_object(data, ("max_reduced_decorative_total_ms", "cases"), "fixture")
    budget = bounded_int(data["max_reduced_decorative_total_ms"], "fixture budget")
    cases = sequence(data["cases"], "cases", required=True)
    results = []
    seen = set()
    for index, case in enumerate(cases):
        where = f"cases[{index}]"
        exact_object(case, ("id", "expected_end_state", "essential_affordance", "normal", "reduced"), where)
        case_id = name(case["id"], f"{where}.id")
        if case_id in seen:
            raise FixtureError(f"{where}.id: duplicate {case_id}")
        seen.add(case_id)
        expected = name(case["expected_end_state"], f"{where}.expected_end_state")
        affordance = name(case["essential_affordance"], f"{where}.essential_affordance")
        normal_state, normal_affordances, normal_ms = read_trace(case["normal"], f"{where}.normal")
        reduced_state, reduced_affordances, reduced_ms = read_trace(case["reduced"], f"{where}.reduced")
        findings = []
        if normal_state != expected:
            findings.append("normal-end-state-wrong")
        if reduced_state != expected:
            findings.append("reduced-end-state-wrong")
        if normal_state != reduced_state:
            findings.append("end-states-differ")
        if affordance not in normal_affordances:
            findings.append("normal-essential-affordance-missing")
        if affordance not in reduced_affordances:
            findings.append("reduced-essential-affordance-missing")
        if reduced_ms > budget:
            findings.append("reduced-decorative-budget-exceeded")
        results.append({
            "id": case_id, "status": "HOLD" if findings else "PASS",
            "expected_end_state": expected, "normal_end_state": normal_state,
            "reduced_end_state": reduced_state, "essential_affordance": affordance,
            "normal_decorative_total_ms": normal_ms,
            "reduced_decorative_total_ms": reduced_ms, "findings": findings,
        })
    held = sum(result["status"] == "HOLD" for result in results)
    return {"status": "HOLD" if held else "PASS", "passed": len(results) - held,
            "held": held, "max_reduced_decorative_total_ms": budget, "cases": results}

def unique_keys(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise FixtureError("duplicate JSON object key")
        output[key] = value
    return output

def reject_constant(_):
    raise FixtureError("non-JSON numeric constant")

def load_fixture(path):
    with Path(path).open("rb") as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise FixtureError("fixture exceeds 1 MB")
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys, parse_constant=reject_constant)

def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("fixture", type=Path)
    cli.add_argument("--json", action="store_true", help="print machine-readable results")
    args = cli.parse_args(argv)
    try:
        report = assess(load_fixture(args.fixture))
    except (OSError, ValueError, RecursionError) as error:
        print(f"INVALID FIXTURE: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"{report['status']} | {report['passed']} passed / {report['held']} held | "
              f"reduced decorative budget: {report['max_reduced_decorative_total_ms']} ms")
        for case in report["cases"]:
            print(f"{case['status']:4} {case['id']}: "
                  f"{case['normal_decorative_total_ms']} ms normal / "
                  f"{case['reduced_decorative_total_ms']} ms reduced")
            for finding in case["findings"]:
                print(f"     - {finding}")
    return 1 if report["held"] else 0

if __name__ == "__main__":
    raise SystemExit(main())
