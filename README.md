# Motion Pair Preflight

A standalone accessibility-oriented fixture check inspired by [21st Labs Copy Bench](https://21st.dev/benchmarks/copy), which asks models to recreate moving components. This is a different question: when decoration is reduced, does the same interaction still reach its goal with the essential control available? It is not an extension of Copy Bench or evidence of a bug in it.

The fictional postcard examples are authored traces, not runtime measurements. No original components, videos, or traces from 21st Labs are included. No browser, external dependencies, inference, or network is used.

## Run

From this directory with Python 3.9 or later:

```sh
python motion_preflight.py demo.json
python motion_preflight.py demo.json --json
PYTHONDONTWRITEBYTECODE=1 python -m unittest -v
```

Exit code **0** means every case passed, **1** means at least one valid case is held, and **2** means the fixture or invocation was invalid. The demo intentionally exits 1: **one pass, two holds**. Opening a postcard preserves the end state and close control while removing the decorative flip. The caption case loses both the expected state and its hide control. The save case preserves state and undo, but two decorative effects total 80 ms against this sample fixture's 50 ms cap.

## Fixture contract

- Each named case describes the **same interaction** in both modes and declares the intended end state and a single essential affordance.
- Both traces must reach the intended state and retain the named affordance. Agreement at the wrong state is a failure. Affordance identifiers are assertions from the fixture, not evidence of keyboard/screen-reader access.
- Each effect must be explicitly reported as essential or decorative by the fixture author. Add durations of decorative effects during the reduced-motion interaction; the cap is inclusive. This is an aggregate budget even if effects overlap, **not** equivalent to elapsed time. The cap is the example's own rule, not a web standard. A motion duration tagged essential is excluded from this budget; this check makes no claim that the motion is accessible.
- Unknown fields and duplicate IDs or object keys are rejected. All identifiers use lowercase ASCII with hyphens. Durations and the cap are integer milliseconds from 0 to 60000. Reports preserve fixture order.

The check reads declared terminal state, available affordances, and effects from JSON. It does not capture traces, run code from a benchmark, check focus order, infer comfort, or establish accessibility compliance.
