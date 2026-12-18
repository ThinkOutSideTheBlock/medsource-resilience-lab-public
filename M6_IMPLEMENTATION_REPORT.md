# M6 Implementation Report

**Branch:** `feat/m6-track-b-p1`
**Baseline:** public M5 mainline `02a117061ad2c15f727ca9512a23f8386fcd7201`
**Scope:** G1/G2 formalization and Li & Tang (2026) base-model Proposition 1.

**Primary source:** Y. Li and S. Y. Tang, “Incentive contract design for supplier reliability: The role of asymmetric information on reliability level and improvement costs,” *Decision Sciences*, first published 30 September 2025, DOI [10.1111/deci.70013](https://doi.org/10.1111/deci.70013). The implementation is limited to the article’s base all-or-nothing model, Section 3.1, Equation (1), and Proposition 1.

## Delivered

- `ROADMAP_STATUS.md`: remaining roadmap gates and implementation sequence.
- `G1_BASELINE_CROSSWALK.md`: source-to-equation/code traceability for M0–M5.
- `G2_TRACK_A_SCOPE_LOCK.md`: formal selection of the M4 operational fill-rate path and its evidence/scope boundary.
- `src/medsource/li_tang.py`: standard-library implementation of the supplier's optimal production/effort response under the base all-or-nothing disruption model in Proposition 1, plus expected supplier profit from Equation (1).
- `tests/test_li_tang.py`: branch, boundary, validation, and direct profit-maximization checks.
- `verification/li_tang_prop1_check.py`: executable smoke/acceptance check.

## Exact implementation boundary

The supplier response follows Proposition 1's three penalty regions:

1. `p >= s/theta`: produce `q`; choose effort when `c <= theta*delta*p*q`.
2. `s/(theta*(1+delta)) < p < s/theta`: produce `q` with effort only when `c <= theta*(1+delta)*p*q - s*q`; otherwise do not produce.
3. `p <= s/(theta*(1+delta))`: do not produce.

The implementation uses explicit tie-breaking at overlapping boundaries: no production at the lower penalty boundary; Proposition 1(i) at the upper boundary; and effort at weak effort-indifference conditions. These choices do not change the supplier's maximum expected profit.

## Exclusions

This is not a complete reproduction of Li & Tang. It does not yet implement Model S, Models AR/AC, information-rent/channel-loss tables, Section 7, or partial-disruption/continuous-effort extensions. AR/AC region classification and complete numerical reproduction remain blocked on the online Appendix figures A.1/A.2 and their exact boundary definitions.

The article's printed lower bound for `lambda` uses `min`, while non-negativity of the displayed conditional probabilities requires `max`. That source discrepancy is documented in the roadmap and must be retained in any future Section 7 implementation; it is not silently corrected here because this M6 module does not use `lambda`.

## Acceptance to run in WSL

```bash
pytest -q
PYTHONPATH=src python verification/li_tang_prop1_check.py
python -m compileall -q src tests verification
```

No M0–M5 production equations are changed. No solver dependency is added.
