# M4 Asymmetric-Eligibility Stress Test — Analytical Reference

**Status:** Implemented as a synthetic deterministic stress fixture; WSL solver execution pending.

## Why this fixture exists

The default all-eligible fixture is homogeneous: source costs do not depend on hospital, so the same source totals can be split among hospitals without changing cost. A flat cost–fairness frontier is expected there. This stress fixture introduces explicit destination eligibility and a high-cost source dedicated to H2 to demonstrate a case in which a max-min fill-rate constraint can have a real economic cost.

## Fixture

| Hospital | Demand | Eligible conventional supplier | Supplier capacity | Call-off cost | Reservation fee |
|---|---:|---|---:|---:|---:|
| H1 | 30 | S3 | 30 | 0.88 | 0.18 |
| H2 | 25 | S2 | 25 | 10.00 | 0.25 |
| H3 | 15 | S4 | 15 | 1.20 | 0.27 |

S1 and S5 have zero capacity and no eligible lanes. Emergency capacity is zero. The only scenario has all suppliers available with probability one. European premium is zero. Shortage penalty is 8 per unit. All values are normalized synthetic units.

## Analytical frontier

The cost-only model fully serves H1 and H3 but does not reserve S2: its cost per H2 unit is `0.25 + 10.00 = 10.25`, greater than the avoided shortage penalty of 8. Thus H2's fill rate and the worst-hospital fill rate are zero.

For threshold `tau`, H2 must receive `25*tau` units from S2. The incremental cost per such unit is `10.25 - 8 = 2.25`. Consequently:

`C(tau) = C(0) + 56.25*tau`, for `tau in [0, 1]`.

H1 and H3 remain at 100% fill; H2 and the worst-hospital fill rate equal `tau`.

## Reproduction

Run:

```bash
python verification/m4_asymmetric_eligibility_stress.py
```

The runner prints the frontier and writes `outputs/m4/asymmetric_eligibility_frontier.csv`. The test suite checks the analytical cost increments, fill rates, and S2 reservation values.

**Interpretation boundary:** this fixture demonstrates a structural property of the specified LP. Its eligibility pattern and high S2 cost are intentionally constructed for a stress test and must not be presented as observed hospital restrictions, supplier prices, or empirical findings.
