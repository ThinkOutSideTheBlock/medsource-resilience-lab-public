# M3 — Verification and Stress Testing

**Status:** ACCEPTED — WSL validation completed on 17 December 2026.  
**Scope:** Validate the frozen v1.0 model without changing its mathematical specification.

## Acceptance coverage and outcomes

1. **Canonical invariants:** passed; M0/M1/M2 reference values preserved.
2. **Edge cases:** passed.
   - No disruptions: deterministic-degeneracy behavior and zero VSS/VoE.
   - Zero emergency capacity: B5 equals B4 and VoE is zero.
   - Zero demand: undefined ratio metrics represented without NaN/Inf.
   - Zero first-stage reservations and emergency capacity: no call-offs, no emergency use, shortage equals demand.
3. **Monotonicity/property checks:** passed.
   - Increasing supplier capacities cannot increase the full stochastic optimum.
   - Increasing call-off costs cannot decrease the optimum.
   - Increasing demand cannot decrease the optimum.
   - Worsening supplier availability cannot decrease the optimum under the tested monotone coupling.
   - VSS and value of emergency remain nonnegative in the stressed case.
4. **Cross-solver:** passed for all five policy suites using HiGHS and CBC. First-stage vectors are not required to match exactly where alternative optima or solver output precision may differ.
   - Cost/value absolute tolerance: `5e-7`.
   - Service-metric absolute tolerance: `1e-7`.
   - Relative tolerance: `0`.
   - Maximum observed compared-metric difference: `1.6508198541487218e-7`.
5. **Reproducibility:** passed; `verification/cross_solver_check.py` produces a JSON comparison under `outputs/m3/`. The accepted canonical run should be copied to `verification/cross_solver_canonical_results.json` as a tracked evidence snapshot.

## Why the cross-solver tolerances differ

In the target WSL environment, CBC 2.10.11 through Pyomo's CBC shell path returned the B2 reservation as `20.772099`, while HiGHS returned `20.77209914454924`. The resulting B2 expected-cost and VSS differences were both `1.65081985415e-7`. Tightening CBC primal/dual tolerances and requesting higher precision output did not change the returned value. The `5e-7` cost/value tolerance is a narrow allowance for this observed solver-interface difference. Service metrics retain `1e-7`. Model primal feasibility, demand balance, bounds, and objective reconstruction are checked separately and are not relaxed.

## Reproduction commands

```bash
sudo apt-get update
sudo apt-get install --yes coinor-cbc
cbc -stop

pytest -m 'not cross_solver' -v
MEDSOURCE_CROSS_SOLVER=cbc MEDSOURCE_CROSS_SOLVER_REQUIRED=1 pytest -m cross_solver -v
python verification/cross_solver_check.py --solver cbc
pytest -v
```

## Final evidence

- Non-cross-solver tests: 37 passed, 1 deselected.
- Cross-solver test: 1 passed, 37 deselected.
- Complete suite: **38 passed, no skips, no failures**.
- Cross-solver report: `validation: PASS`; preserve the canonical JSON evidence snapshot under `verification/`.

M3 is accepted. No v1.0 scope expansion or mathematical specification change was made.
