# M4 — Two-Site Structural Validation

**Purpose:** final structural check of site-indexed emergency compounding capacity before the M4 acceptance report is finalized.

**Status:** PASS — executed in the target WSL environment on 18 December 2026. The complete suite passed 50 tests; the dedicated two-site test passed independently.

## Test design

The test uses three synthetic hospitals with demand `(10, 10, 10)` and two independent emergency sites:

| Site | Capacity | Eligible hospitals | Reservation fee | Call-off cost |
|---|---:|---|---:|---:|
| E1 | 7 | H1 only | 0.20 | 1.00 |
| E2 | 5 | H2, H3 only | 0.30 | 1.20 |

All conventional supplier-to-hospital lanes are disabled to isolate the emergency-site layer. The test retains the 32 M0 supplier-availability scenarios. Since conventional flows are ineligible and the emergency sites are firm under the current M4 specification, the same emergency allocation capacity is available in every scenario.

## Analytical reference

Both sites should reserve their full individual limits because the marginal reservation-plus-call-off cost is below the shortage penalty of 8.00. Expected first-stage site reservations are `(7, 5)`. Site E1 serves 7 units to H1 only. Site E2 serves 5 units across H2 and H3 only. Total unmet demand is 18 units per scenario. The expected objective is:

`7 * (0.20 + 1.00) + 5 * (0.30 + 1.20) + 18 * 8.00 = 159.9`.

The test deliberately does not prescribe how E2 splits its five units between H2 and H3 because those two eligible lanes have identical unit economics. It checks only the combined site capacity, eligibility, and hospital demand balances.

## Acceptance conditions

1. Site reservations equal `(7, 5)` within `1e-7`.
2. Each site uses exactly its own reservation in every scenario and never exceeds it.
3. E1 allocates only to H1; E2 allocates only to H2/H3.
4. Supplier reservations and conventional flows are zero because all conventional lanes are ineligible.
5. Every hospital's deliveries plus shortage equal its demand in every scenario.
6. The expected objective equals `159.9` within `1e-7`.

## WSL execution evidence

The supplied WSL run reported:

```text
python -m compileall -q src tests verification  # PASS
python -m pytest -q                            # 50 passed in 2.72s
python -m pytest -q tests/test_multihospital.py -k two_emergency_sites
# 1 passed, 11 deselected in 0.31s
```

The complete suite contains 38 v1.0 tests and 12 M4 tests. The dedicated command independently selected and passed the two-site test.

## Interpretation boundary

Passing this test validates the implementation of multiple independent emergency-site capacity constraints and eligibility matrices. It does not validate pharmaceutical facility compatibility, regulatory release, batch identity, sterile-compounding throughput, or empirical costs. Those remain external operational assumptions.
