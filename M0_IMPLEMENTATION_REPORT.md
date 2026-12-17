# M0 Implementation Report

**Milestone:** M0 — exact scenario engine and configuration validation  
**Status:** PASS  
**Runtime:** CPython 3.13.5  
**M0-specific verification:** 14 scenario/configuration tests passed. The full-suite status was superseded by the M1 WSL verification recorded in `M1_IMPLEMENTATION_REPORT.md`.

## Implemented files

- `src/medsource/config.py` — immutable canonical configuration, dimension/range validation, finite-number checks, and European premium-adjusted costs.
- `src/medsource/scenarios.py` — primitive event enumeration, 128-state mapping, exact aggregation, closed-form probability, marginal availability, and covariance.
- `tests/test_scenarios.py` — 14 scenario/configuration tests, including independently derived distribution reconciliation and invalid/non-finite input checks.
- `verification/independent_scenarios.py` — closed-form availability distribution, implemented independently of `medsource.scenarios`.
- `verification/reference_lp_reproduction.py` — SciPy deterministic-equivalent LP reference using the independent distribution; it shares only the canonical parameter object with the production scenario package.

## M0 acceptance evidence

The M0-specific test file contains 14 tests. It checks:

- 128 primitive event combinations and 32 positive-probability availability vectors for the canonical case;
- primitive and aggregate probability mass summing to one;
- exact primitive-to-aggregate reconciliation;
- closed-form probability and independent-distribution reconciliation;
- analytical marginal availability;
- within-region covariance and zero cross-region covariance under independence;
- no-disruption and regional-outage-only boundary cases;
- invalid dimensions, unknown regions, non-finite numeric inputs, and invalid European flags.

At the M0-only verification stage, the then-current full suite had 19 passed and 2 Pyomo/HiGHS tests skipped because Pyomo was unavailable in that runtime. This historical snapshot is superseded: after Pyomo/HiGHS were installed in the target WSL environment, M1 was verified with all 21 tests passing and no skips; see `M1_IMPLEMENTATION_REPORT.md`.

### Exact verbose test log

Command:

```bash
PYTHONPATH=src pytest -v
```

Result:

```text
collected 21 items

19 passed, 2 skipped
```

Exact per-file test-log summary:

```text
tests/test_model.py:      3 passed, 2 skipped
tests/test_reference.py:  2 passed
tests/test_scenarios.py: 14 passed
======================== 19 passed, 2 skipped ========================
```

The 14 tests in `tests/test_scenarios.py` passed. The two skipped solver tests in this historical M0-only run were later executed successfully in WSL as part of the 21-test M1 acceptance run.

## Independent reference reproduction

Command:

```bash
PYTHONPATH=src python verification/reference_lp_reproduction.py
```

The reference script now:

- does **not** import `medsource.scenarios`;
- derives the availability distribution through a separate closed-form implementation in `verification/independent_scenarios.py`;
- shares `CANONICAL_CONFIG` only as the single source of synthetic parameter values;
- builds the LP directly with `scipy.optimize.linprog(method="highs")`;
- creates the output directory before writing the JSON artifact;
- rejects evaluation of a nonzero emergency option when `allow_emergency=False`.

Reproduced reference values:

| Metric | Value |
|---|---:|
| RP | 103.4033197261 |
| RP without emergency | 107.4331372891 |
| EEV | 134.9181582118 |
| VSS | 31.5148384857 |
| VoE | 4.0298175629 |
| B1 worst-case cost | 573.600000 |
| B4 worst-case cost | 587.845000 |
| B5 worst-case cost | 502.875000 |

## Boundary

M0 is complete. M1 subsequently added and solver-validated the Pyomo deterministic-equivalent core. Policy runners, the complete metrics/reporting pipeline, and sensitivity runner remain outstanding under M2–M4 and must not be described as completed until their own tests pass.
