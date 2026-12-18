# M7 — Model S Acceptance Test Plan

**Status:** implemented and exercised in WSL; 123 full-suite tests passed on 18 December 2026.
**Target:** `src/medsource/model_s.py`, added on top of public M6 baseline `df76cbf149c0b1b055bdf8261e2c90a8b6d74881`.

## A. Acceptance gates

M7 is accepted only if all gates below pass. A correct region label alone is insufficient.

### A1. Input validation

- Reject boolean, non-numeric, NaN, and infinite inputs.
- Reject `s <= 0`, `theta <= 0`, `theta >= 1`, `delta <= 0`, `c <= 0`, and `c >= s`.
- Reject `theta*(1+delta) >= 1`.
- Reject `v < 0`.
- Error messages identify the invalid parameter.

### A2. Closed-form boundaries

For each valid input:

- `l1 == c/(delta*theta)` within floating-point tolerance.
- `l2 == (s+c)/((1+delta)*theta)` within tolerance.
- If `delta < c/s`, assert `l1 > l2 > s/theta`.
- If `delta > c/s`, assert `s/theta > l2 > l1`.
- If `delta == c/s`, assert `l1 == l2 == s/theta`.

### A3. Correct strict-interior region classification

- High-cost branch (`delta < c/s`): S1 iff `v > l1`; S2 iff `s/theta < v < l1`; S3 iff `v < s/theta`.
- Low-cost branch (`delta > c/s`): S1 iff `v > l2`; S3 iff `v < l2`; no S2.
- Crossover (`delta == c/s`): S1 iff `v > s/theta`; S3 iff `v < s/theta`.

### A4. Contract families and participation

For every returned trade family:

- S1: `q=1`, `e=1`, `p_min=max(l1,l2)`, no finite upper penalty bound, `X=s+c+p*(1-theta*(1+delta))`. Test the exact family lower bound and allow a numerically guarded representative only if the M6 weak effort-indifference comparison rounds against effort.
- S2: `q=1`, `e=0`, `p_min=s/theta`, `p_max=l1`, `X=s+p*(1-theta)`.
- S3: no trade, `X=q=0`, `p=None`, `e=z=0`.
- Supplier expected profit is zero for every representative trade contract (individual rationality binds).
- Every representative contract must induce the stated supplier response under `supplier_best_response` from M6. The S2 representative must be strictly inside its penalty interval. The S1 representative equals its exact lower bound except when floating-point rounding at the mathematical effort-indifference endpoint prevents M6's weak `<=` condition from selecting effort; in that event it may be shifted by a negligible numerical guard while remaining in the same optimal family.
- The full penalty interval must be reported; tests must not accept an implementation that silently picks one arbitrary penalty and hides other optimal penalties.

### A5. Buyer objective and profit

Recompute buyer profit from Equation (3) using the M6 supplier response and the stated all-or-nothing output distribution. It must equal the analytic result:

- S1: `theta*(1+delta)*v - s - c`.
- S2: `theta*v - s`.
- S3: `0`.

No trade is an available alternative and must dominate any negative trading candidate.

### A6. Independent subproblem oracle

Tests must independently calculate the optimal profit from `P11`, `P12`, `P2`, and no trade, using the closed-form maximizers stated in the Online Appendix proof of Proposition 2. For a deterministic grid of valid parameter combinations, compare the maximum of those candidate profits with `solve_model_s().buyer_profit`.

Use the following test-only calculations, independently coded from the returned region labels:

- `P11`: `max(-c, theta*(1+delta)*v - s - c)`.
- `P12`: if `theta*v >= s`, use `q12=min(1, c/(s*delta))` and profit `(theta*v-s)*q12`; otherwise profit `0`.
- `P2`: let `qmin=c/(s*delta)` and `m=theta*(1+delta)*v-s`. If `qmin>1`, profit `theta*(1+delta)*v - s*qmin - c`. If `qmin<=1` and `m>=0`, profit `m-c`. If `qmin<=1` and `m<0`, profit `m*qmin-c`.
- Oracle profit is `max(0, P11, P12, P2)`.

The independent oracle should be used only in tests; do not have the production region classifier call this test helper.

### A7. Boundary indifference and set-valued answers

Test every economically relevant equality case:

1. `delta < c/s`, `v=l1`: both S1 and S2 are returned; both buyer profits equal `c/delta-s`.
2. `delta < c/s`, `v=s/theta`: both S2 and S3 are returned; maximum buyer profit is zero.
3. `delta > c/s`, `v=l2`: both S1 and S3 are returned; buyer profit is zero.
4. `delta=c/s`, `v=s/theta`: both S1 and S3 are returned; buyer profit is zero.
5. `delta=c/s`, `v>s/theta`: S1 only.
6. `delta=c/s`, `v<s/theta`: S3 only.

For S2's upper penalty endpoint `p=l1`, test the supplier's effort indifference explicitly. The production implementation's chosen representative must not use that endpoint for a no-effort contract while retaining M6's effort-on-weak-tie convention.

### A8. No overproduction and normalization

- Every trade solution has buyer order `q=1` and supplier production `z=1`.
- No result has `q>1` or `z>q`.
- The no-trade solution has `q=z=0`.

### A9. Regression and scope protection

- Full existing test suite plus M7 tests passes.
- Existing M6 verification script still passes unchanged.
- `python -m compileall -q src tests verification` succeeds.
- No M0–M6 source or test file is modified by the M7 patch.
- No dependency is added.

## B. Golden numerical fixtures

Use these fixtures as fixed acceptance tests. All satisfy the model domain and `theta*(1+delta)<1`.

### B1. S1, high improvement cost

Inputs: `theta=0.6`, `delta=0.2`, `s=10`, `c=4`, `v=40`.

- `l1 = 100/3 ~= 33.3333333333`.
- `l2 = 175/9 ~= 19.4444444444`.
- `s/theta = 50/3 ~= 16.6666666667`.
- S1; buyer profit `14.8`.
- Penalty family `p >= 100/3`.
- At representative `p=100/3`, `X=70/3 ~= 23.3333333333`, `q=1`, `e=1`.

### B2. S2, high improvement cost

Inputs: `theta=0.6`, `delta=0.2`, `s=10`, `c=4`, `v=25`.

- S2; buyer profit `5`.
- Penalty interval `[50/3, 100/3]`.
- Canonical midpoint penalty `p=25`.
- At `p=25`, `X=20`, `q=1`, `e=0`.

### B3. S3, high improvement cost

Inputs: `theta=0.6`, `delta=0.2`, `s=10`, `c=4`, `v=15`.

- S3; buyer and supplier profits zero.
- `X=q=0`, no penalty, no effort.

### B4. S1, low improvement cost

Inputs: `theta=0.6`, `delta=0.5`, `s=10`, `c=2`, `v=20`.

- `l1=20/3 ~= 6.6666666667`.
- `l2=40/3 ~= 13.3333333333`.
- S1; buyer profit `6`.
- Penalty family `p >= 40/3`.
- At representative `p=40/3`, `X=40/3`, `q=1`, `e=1`.

### B5. S3, low improvement cost

Inputs: `theta=0.6`, `delta=0.5`, `s=10`, `c=2`, `v=10`.

- S3; buyer and supplier profits zero.
- `X=q=0`, no penalty, no effort.

### B6. Crossover line

Inputs: `theta=0.6`, `delta=0.2`, `s=10`, `c=2`, `v=50/3`.

- `delta=c/s` and `l1=l2=s/theta=50/3`.
- Both S1 and S3 are optimal; buyer profit zero.

## C. Deterministic oracle grid

Use a fixed Cartesian grid, not stochastic fuzzing, so failures are reproducible. Suggested values:

- `s in {2, 5, 10}`;
- `c/s in {0.2, 0.5, 0.8}`;
- `delta in {0.1, 0.3, 0.6}`;
- `theta in {0.2, 0.4, 0.6}`, retaining only cases where `theta*(1+delta)<1`;
- `v` selected from `{0.5*s/theta, s/theta, (s/theta+l1)/2, l1, (l1+l2)/2, l2, 1.5*max(l1,l2)}` with duplicates removed.

For each valid combination compare the independent `max(P11,P12,P2,0)` oracle to the Model S result. Include explicit boundary tests separately rather than relying only on grid coverage.

## D. Expected execution commands

After the M7 implementation patch is prepared and manually extracted at the repository root:

```bash
pytest -q
test -f verification/li_tang_prop1_check.py
PYTHONPATH=src python verification/li_tang_prop1_check.py
python -m compileall -q src tests verification
```

The acceptance record must report the exact total test count and the M6 verification output. Do not stage, commit, push, or merge until the user has reviewed the patch and the checks pass.
