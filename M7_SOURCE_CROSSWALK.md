# M7 — Model S Source-to-Code Crosswalk

**Purpose:** make every implemented Model S result traceable to the published article or its Online Appendix.
**Implementation target:** `src/medsource/model_s.py` (new module; no M6 edits).

## Primary sources

- Li, Y. and Tang, S. Y., “Incentive Contract Design for Supplier Reliability: The Role of Asymmetric Information on Reliability Level and Improvement Costs,” *Decision Sciences* 57(2), 133–152 (2026), DOI: [10.1111/deci.70013](https://doi.org/10.1111/deci.70013).
- [Official Wiley article page](https://onlinelibrary.wiley.com/doi/10.1111/deci.70013).
- [Official publisher PDF](https://onlinelibrary.wiley.com/doi/pdf/10.1111/deci.70013).
- [Official Online Appendix PDF](https://onlinelibrary.wiley.com/action/downloadSupplement?doi=10.1111%2Fdeci.70013&file=deci70013-sup-0001-OnlineAppendix.pdf).

## Traceability table

| M7 item | Source location | Required implementation / test evidence |
|---|---|---|
| Demand normalized to one; unit value `v`; production cost `s`; all-or-nothing output | Main article, Section 3, pp. 137–138 (publisher PDF pp. 4–5) | Input contract and model assumptions in specification; no partial-disruption states in M7 |
| Output reliability `theta*(1+e*delta)` and binary effort | Main article, Section 3, pp. 137–138 | `theta`, `delta`, binary effort semantics; domain test `theta*(1+delta)<1` |
| Contract `(X,q,p)` and supplier objective Equation (1) | Main article, Section 3.1, p. 138 | Keep order `q` distinct from actual production `z`; reuse M6 response |
| Supplier best-response regimes | Main article, Proposition 1, pp. 138–139; Appendix, Proof of Proposition 1, Appendix p. 1 | Cross-check against `medsource.li_tang.supplier_best_response`; M6 file remains unchanged |
| Supplier optimal profit Equation (2) | Main article, p. 139 | Binding participation payment formulas for effort/no-effort contract families |
| Buyer expected profit Equation (3) | Main article, Section 4, p. 139 | Independently recompute each returned contract's expected buyer profit |
| P11 / P12 / P2 feasible subproblems | Main article, Section 4, p. 139 | Test-only independent oracle evaluates all three and no-trade alternative |
| Boundaries `l1=c/(delta*theta)` and `l2=(s+c)/((1+delta)*theta)` | Main article, Proposition 2, p. 140; Figure 2, p. 139 | Boundary equations and ordering invariants |
| S1/S2/S3 region definitions and closed-form maximizers | Online Appendix, Proof of Proposition 2, Appendix pp. 1–2 | Strict-interior region tests, ties and endpoint tests |
| Complete penalty ranges and fixed-payment formulas | Main article, Figure 2, p. 139 (visually inspected from publisher PDF) | Return full contract families, not a single unsubstantiated penalty value |
| Supplier IR binding under symmetric information | Main article, Section 4 discussion after Proposition 2, p. 140 | Returned trade contracts must yield supplier expected profit zero |

## Interpretation rules

1. The paper's named boundaries are `l1` and `l2`. The expression `s/theta` is the no-effort profitability threshold used in the region partition; do not rename it `l3`.
2. `S1` combines two supplier best-response subproblems. The Figure 2 penalty family is `p >= max(l1,l2)`, not one unique penalty and not only `p >= s/theta`.
3. `S2` exists only when `delta < c/s`, with `s/theta <= p <= l1` in Figure 2. The upper endpoint is an effort-indifference point; the canonical no-effort representative must be interior when M6's weak tie rule is used.
4. The paper's region definitions are strict. Equality cases must be represented as set-valued optima instead of being silently assigned to one region.
5. No AR/AC equations or region maps belong in the M7 module. Those are separate M8 scope and require their own source-to-code crosswalk.
