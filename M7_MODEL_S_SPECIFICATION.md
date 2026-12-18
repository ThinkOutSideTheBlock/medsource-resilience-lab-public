# M7 — Model S Complete-Information Benchmark

**Document status:** mathematical specification for the implemented M7 Model S module; WSL tests passed.
**Target baseline:** public `main` at M6 commit `df76cbf149c0b1b055bdf8261e2c90a8b6d74881`
**Scope:** Li & Tang, *Incentive Contract Design for Supplier Reliability*, Section 4, Equations (2)–(3), Proposition 2 and Figure 2, checked against the Online Appendix proof of Proposition 2.

**Primary sources:** [published Wiley article](https://doi.org/10.1111/deci.70013) · [publisher PDF](https://onlinelibrary.wiley.com/doi/pdf/10.1111/deci.70013) · [publisher Online Appendix PDF](https://onlinelibrary.wiley.com/action/downloadSupplement?doi=10.1111%2Fdeci.70013&file=deci70013-sup-0001-OnlineAppendix.pdf).

## 1. Objective and implementation boundary

M7 implements only the complete-information benchmark (Model S). The buyer knows the supplier's initial reliability `theta` and effort cost `c` when choosing a contract. The supplier's effort remains unobservable and non-contractible. M7 must calculate the optimal order decision, induced effort, buyer profit, and the full family of optimal penalty/fixed-payment combinations.

M7 must not implement Model AR, Model AC, partial disruptions, continuous effort, Section 7, any reservation/call-off contract, or a Track A connection. It must not change M0–M6 equations or existing M6 behavior.

The implementation is closed-form and standard-library only. No LP/MIP solver is needed.

## 2. Source model and notation

Demand is deterministic, known to both parties, and normalized to `D = 1`. The buyer's unit product value is `v`. The supplier's unit production cost is `s`, paid for every unit produced even if disruption prevents delivery. A disruption is all-or-nothing: output rate `rho` is 1 with probability `theta` and 0 with probability `1 - theta`. Binary effort `e in {0,1}` changes success probability from `theta` to `theta * (1 + delta)` and costs the supplier `c` when `e = 1`.

The contract is `omega = (X, q, p)`: upfront payment `X`, order quantity `q`, and penalty `p` per undelivered unit. After accepting the contract, the supplier chooses effort `e` and production quantity `z`. The supplier's reservation profit is zero.

Use these symbols consistently:

| Symbol | Meaning |
|---|---|
| `theta` | known initial supplier reliability |
| `delta` | proportional reliability improvement from effort |
| `c` | known supplier effort cost |
| `s` | known unit production cost |
| `v` | buyer's unit product value |
| `X` | upfront payment |
| `q` | order quantity |
| `p` | per-unit nondelivery penalty |
| `z` | supplier's actual production quantity |
| `e` | binary supplier effort |

Do not confuse `q` (the buyer's order) with `z` (the supplier's production decision).

## 3. Parameter domain

For the M7 paper-reproduction function, validate finite real inputs and use the paper's non-degenerate parameter domain:

- `s > 0`;
- `0 < theta < 1`;
- `delta > 0`;
- `0 < c < s` (the article assumes the higher improvement-cost type is below `s`, so either complete-information cost type is below `s`);
- `theta * (1 + delta) < 1`;
- `v >= 0` (the paper's economic interpretation is positive value; `v = 0` may be retained as the closed no-trade boundary for numerical testing).

Reject booleans, NaN, and infinities as numeric inputs. The closed-form boundary `l1` divides by `delta`, so `delta = 0` is outside this implementation's domain; do not silently add a zero-improvement extension.

## 4. Supplier response inherited from M6

M7 must reuse, or be independently cross-checked against, `medsource.li_tang.supplier_best_response`. Do not duplicate or alter the M6 Proposition 1 implementation.

For the all-or-nothing base model, if production occurs, the supplier produces exactly `z* = q`; production inflation above `q` is not useful. The best-response regimes are those already accepted in M6:

1. `p >= s / theta`: produce `q`; choose effort when `c <= theta * delta * p * q`.
2. `s / (theta * (1 + delta)) < p < s / theta`: produce `q` with effort only when `c <= theta * (1 + delta) * p * q - s * q`; otherwise do not produce.
3. `p <= s / (theta * (1 + delta))`: do not produce.

At indifference boundaries the implementation must document its tie convention. M6 selects effort under the paper's weak `<=` inequalities. M7's representative contracts must avoid the no-effort upper endpoint tie in S2 by choosing an interior penalty.

## 5. Buyer objective and supplier participation

The buyer's expected profit from the paper's Equation (3) is

`pi_B(X,q,p | theta,c) = v * E[min{rho(e*) * z*, 1}] - X + p * E[(q - rho(e*) * z*)^+]`.

The supplier's optimal profit under the two production outcomes is Equation (2):

- if `(z*,e*) = (q,1)`: `pi_S* = X - s*q - p*q*(1 - theta*(1+delta)) - c`;
- if `(z*,e*) = (q,0)`: `pi_S* = X - s*q - p*q*(1 - theta)`.

Under symmetric information, the supplier's participation constraint binds in every trade region. Thus the fixed payment is set to make `pi_S* = 0`:

- effort: `X = s*q + p*q*(1 - theta*(1+delta)) + c`;
- no effort: `X = s*q + p*q*(1 - theta)`.

Since demand is one and the buyer's objective is decreasing in `q` for `q > 1`, every positive optimal order satisfies `q* = 1`. The only no-trade optimum is `q* = 0`.

After substituting binding participation and `q = 1`, the buyer's profits for the three candidate outcomes are:

- effort and order: `Pi_E = theta*(1+delta)*v - s - c`;
- no effort and order: `Pi_N = theta*v - s`;
- no order: `Pi_0 = 0`.

The chosen outcome maximizes these feasible candidate profits subject to the supplier incentive constraints defining P11, P12, and P2. The implementation must retain the three-subproblem derivation as an independent verification oracle in tests; it must not merely hard-code region labels without a comparison check.

## 6. Proposition 2 boundaries

The two paper-defined boundary lines in `(v, delta)` space are:

`l1(theta,c) = c / (delta * theta)`

`l2(theta,c) = (s + c) / ((1 + delta) * theta)`

The no-effort profitability threshold is `s / theta` (a threshold used in Proposition 2 and Figure 2, but not named `l3` by the paper).

Their ordering is:

### High improvement cost relative to improvement efficacy

If `delta < c / s` (equivalently `c > delta*s`):

`l1 > l2 > s/theta`.

### Low improvement cost relative to improvement efficacy

If `delta > c / s` (equivalently `c < delta*s`):

`l2 > l1` and `l2 < s/theta`, so `l1 < l2 < s/theta`.

### Vertical crossover

If `delta = c / s`, then `l1 = l2 = s/theta`.

These ordering relations are invariants and must be tested.

## 7. Optimal regions and full contract families

The paper's strict-interior regions are:

### S1 — order one and induce effort

Region:

- `delta < c/s` and `v > l1`; or
- `delta > c/s` and `v > l2`.

Optimal outcome:

- `q* = 1`, `e* = 1`;
- the supplier produces `z* = 1`;
- buyer profit `Pi_E = theta*(1+delta)*v - s - c`;
- supplier profit is zero.

The complete optimal penalty family shown in Figure 2 is:

`p >= max(l1, l2)`.

For any such `p`, the binding-IR fixed payment is:

`X = s + c + p * (1 - theta*(1+delta))`.

The paper does not select a unique penalty. The implementation must return the exact interval `[max(l1,l2), +infinity)`. It should use the lower endpoint as representative whenever the M6 supplier-response calculation selects effort there. If floating-point rounding alone makes the M6 weak-inequality check select no effort at the exact mathematical indifference boundary, it may move the representative by a negligible documented numerical guard into the same optimal half-line. The reported family lower bound must remain exact.

### S2 — order one without effort

Region:

- `delta < c/s`; and
- `s/theta < v < l1`.

Optimal outcome:

- `q* = 1`, `e* = 0`;
- the supplier produces `z* = 1`;
- buyer profit `Pi_N = theta*v - s`;
- supplier profit is zero.

The complete optimal penalty interval reported in Figure 2 is:

`s/theta <= p <= l1`.

For any such `p`, the binding-IR fixed payment is:

`X = s + p * (1 - theta)`.

At the upper endpoint `p = l1`, the supplier is indifferent between effort and no effort. Since M6's tie convention selects effort, the canonical M7 representative must be chosen strictly inside the interval, for example its midpoint. The returned interval may retain the paper's closed endpoint but must carry an explicit note that the no-effort implementation at the upper endpoint requires the no-effort tie selection.

### S3 — no order

Region:

- `delta < c/s` and `v < s/theta`; or
- `delta > c/s` and `v < l2`.

Optimal outcome:

- `q* = 0`, `X* = 0`;
- no penalty is offered (`p` is not applicable);
- `e* = 0`, `z* = 0`;
- buyer and supplier profits are both zero.

## 8. Boundary and set-valued cases

The article states strict region inequalities. Do not force a unique decision on the equality lines where the buyer is indifferent.

- If `delta < c/s` and `v = l1`: S1 and S2 are both optimal, with equal buyer profit `c/(delta) - s > 0`.
- If `delta < c/s` and `v = s/theta`: S2 and S3 are both optimal, with buyer profit zero.
- If `delta > c/s` and `v = l2`: S1 and S3 are both optimal, with buyer profit zero.
- If `delta = c/s` and `v = s/theta`: S1 and S3 are both optimal, with buyer profit zero.
- If `delta = c/s` and `v > s/theta`: S1 is optimal.
- If `delta = c/s` and `v < s/theta`: S3 is optimal.

Return all optimal region labels and associated contract families on equality cases. A result must not suppress a tied contract family merely to produce one label.

Use a documented floating-point boundary tolerance (recommended: `rel_tol=1e-10`, `abs_tol=1e-12`) consistently for classification. Keep the tolerance centralized and test both just-below and just-above cases so the tolerance does not swallow a meaningful open region.

## 9. Proposed module/API contract

Add a new module `src/medsource/model_s.py`. Do not edit `src/medsource/li_tang.py`.

Proposed public function:

`solve_model_s(*, reliability, improvement_effect, production_cost, improvement_cost, product_value) -> ModelSResult`

Proposed immutable result types:

- `ContractFamily`: region label, `q`, effort choice, penalty lower bound, optional upper bound (`None` means unbounded), fixed-payment intercept and penalty slope (so `X = intercept + slope*p`), and a deterministic representative `(X,q,p)` where a trade occurs.
- `ModelSResult`: `optimal_regions`, boundary labels, `l1`, `l2`, `s/theta`, optimal buyer profit, supplier profit, and a tuple of all optimal contract families.

For S1, return `p_min=max(l1,l2)`, `p_max=None`, `X = (s+c) + p*(1-theta*(1+delta))`, and use `p_min` as representative unless the documented floating-point safeguard is needed to ensure the M6 best response selects effort.

For S2, return `p_min=s/theta`, `p_max=l1`, `X = s + p*(1-theta)`, and use the interval midpoint as representative to avoid the upper-end effort-indifference tie.

For S3, represent no trade explicitly; use `X=q=0`, and `p=None`.

Exact class and field names may be adjusted during implementation, but the semantics above must be preserved.

## 10. Non-goals and protected files

- No modification to `src/medsource/li_tang.py` or `tests/test_li_tang.py`.
- No modification to M0–M5 or Track A solver equations.
- No new runtime dependency.
- No Model AR/AC or Appendix Figure A.1/A.2 implementation in M7.
- No empirical parameter calibration or claims of clinical/operational validation.
