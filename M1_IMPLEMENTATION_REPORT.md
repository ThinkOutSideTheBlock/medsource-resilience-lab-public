# M1 Implementation Report

**Milestone:** M1 — Pyomo deterministic-equivalent LP  
**Status:** **PASS**  
**Target runtime:** CPython 3.13.5, Linux/WSL  
**Test runner:** pytest 9.2.0  
**Model class:** Continuous two-stage stochastic LP  
**Solver interface:** Pyomo with HiGHS  
**Reference:** Separately formulated SciPy `linprog(method="highs")` LP with independently derived closed-form availability probabilities

## Implementation

- `src/medsource/model.py` builds the deterministic equivalent with shared first-stage supplier and emergency reservations and scenario-indexed recourse variables.
- The model validates solver termination, variable bounds, supplier capacity, emergency capacity, demand balance, finite solution values, and independently reconstructs the objective before returning a solution.
- `allow_emergency=False` fixes both reserved and used emergency capacity to zero.
- The expected-availability comparator uses fractional mean-availability call-off caps. This deterministic approximation has a different recourse feasible set from the true binary-availability scenarios; see the frozen specification.
- `verification/independent_scenarios.py` derives availability probabilities from closed-form regional probabilities and does not import the production M0 scenario generator. The canonical parameter object is shared intentionally.

## Target-environment test evidence

Executed in the WSL project environment:

```text
platform linux -- Python 3.13.5, pytest-9.2.0
collected 21 items

5 tests in tests/test_model.py       PASSED
2 tests in tests/test_reference.py   PASSED
14 tests in tests/test_scenarios.py  PASSED

========================= 21 passed in 0.94s =========================
```

Both Pyomo/HiGHS integration tests ran and passed. No tests were skipped.

## Numerical acceptance results

The Pyomo objectives agree with the separately formulated SciPy reference within the specified `1e-7` tolerance.

| Quantity | Reference value |
|---|---:|
| `RP` — full stochastic | 103.40331972614399 |
| `RP_noEmergency` | 107.43313728908159 |
| `EEV` | 134.91815821180083 |
| `VSS = EEV - RP` | 31.51483848565684 |
| `VoE = RP_noEmergency - RP` | 4.029817562937595 |
| Primitive event states | 128 |
| Positive-probability availability states | 32 |
| Probability mass | 0.9999999999999999 |

## Verification boundary

The Pyomo model and SciPy reference use different optimization formulations/interfaces and independently implemented scenario-probability derivations. Both use the HiGHS solver family, so this is not a cross-solver-family validation. A CBC or GLPK comparison remains planned for M3 if installable in the target environment.

## Gate decision

**M1: PASS.** Proceed to M2 — policy runners and metrics. M1 passing does not imply that M2–M4 or the final portfolio release are complete.
