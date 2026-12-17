# M3 Implementation Report

**Status:** PASS — accepted in the target WSL environment on 17 December 2026.  
**Scope:** Edge cases, monotonicity checks, stressed-parameter invariants, and HiGHS/CBC cross-solver comparison.  
**Specification:** `SPECIFICATION_v1.0_FINAL.md` (frozen; no mathematical-scope change).

## Added validation

- `tests/test_validation.py`: no-disruption degeneracy, zero emergency capacity, zero demand and undefined ratios, zero first-stage reservations, shortage behavior, capacity/cost/demand/availability monotonicity, and nonnegative value metrics under a stressed instance.
- `tests/test_cross_solver.py`: compares all five policy suites under HiGHS and CBC without requiring identical first-stage vectors where LP degeneracy may admit alternate optima.
- `verification/cross_solver_check.py`: produces an auditable JSON comparison under `outputs/m3/`.
- `.github/workflows/tests.yml`: adds a dedicated Ubuntu job that installs CBC and runs the required cross-solver acceptance test.

## WSL execution evidence

Target environment: CPython 3.13.5, pytest 9.2.0, CBC 2.10.11, Pyomo with HiGHS.

| Command | Result |
|---|---:|
| `pytest -m 'not cross_solver' -v` | 37 passed, 1 deselected |
| `MEDSOURCE_CROSS_SOLVER=cbc MEDSOURCE_CROSS_SOLVER_REQUIRED=1 pytest -m cross_solver -v` | 1 passed, 37 deselected |
| `pytest -v` | **38 passed, 0 skipped, 0 failed** (2.20 s) |
| `python verification/cross_solver_check.py --solver cbc` | `validation: PASS` |

CBC was installed from the Ubuntu 24.04 repositories and reported version 2.10.11.

## Cross-solver comparison

- Reference solver: HiGHS.
- Cross-solver: CBC.
- Scenario count: 32.
- Maximum absolute difference across the metrics checked: `1.6508198541487218e-7`.
- Expected/worst-case cost and VSS/VoE absolute tolerance: `5e-7`, relative tolerance `0`.
- Service-metric absolute tolerance: `1e-7`, relative tolerance `0`.

The only observed nonzero difference was for policy B2 (mean-availability EV): CBC returned the first-stage reservation `20.772099`, while HiGHS returned `20.77209914454924`. This produced an expected-total-cost difference of `1.65081985415e-7` and the same difference in VSS. B1, B3, B4, B5 and VoE matched exactly in the recorded run. Tightening CBC primal/dual tolerances to `1e-9` and requesting `precisionOutput=%.15g` did not alter the returned B2 value through the current Pyomo CBC shell path.

The solver-specific comparison allowance is narrowly scoped to cost/value metrics and is based on the observed output difference. It does **not** change the model's feasibility tolerances, solver optimality requirements, primal residual checks, demand-balance checks, or independent objective reconstruction.

## Canonical cross-solver results

The detailed run artifact is generated locally at `outputs/m3/cross_solver_results.json`. Copy the successful run to `verification/cross_solver_canonical_results.json` before committing the M3 evidence snapshot. Regenerate the local result with:

```bash
python verification/cross_solver_check.py --solver cbc
```

Summary of the canonical comparison:

| Metric | HiGHS | CBC |
|---|---:|---:|
| B2 expected total cost | 134.91815821180086 | 134.91815837688284 |
| VSS | 31.514838485656853 | 31.514838650738838 |
| Value of Emergency | 4.029817562937595 | 4.029817562937595 |
| Maximum absolute compared-metric difference | — | 1.6508198541487218e-7 |

## Acceptance decision

All M3 acceptance conditions passed in WSL:

1. Edge-case and monotonicity tests passed.
2. CBC was executed and the required cross-solver test passed without a skip.
3. Cross-solver metric comparison reported `validation: PASS` within the documented metric-specific tolerances.
4. The complete suite passed: 38 tests, no skips, no failures.

**M3 is accepted.** No change was made to the frozen v1.0 mathematical specification, contract economics, scenario distribution, or policy definitions. No claim is made that solver objective comparisons prove empirical validity; the canonical data remain synthetic.
