# G2 — Track A Scope Lock for the Accepted M4 Benchmark

**Decision:** lock the present Track A implementation to the operational fill-rate path and the bounded synthetic M4 scope below.
**Reason:** this is the path already implemented and tested in M4; the data required by the alternative Singh-compatible coverage model are not present in the repository. This lock does not claim that the model is empirically calibrated or clinically validated.

## 1. Fairness path selected

**Selected: operational scenario fill-rate proxy.** For strictly positive fixed hospital demand:

\[
FR_{hs}=1-\frac{u_{hs}}{D_h},\qquad
F_s=\min_{h\in H}FR_{hs},\qquad
\bar F=\sum_{s\in S}p_sF_s.
\]

The optional M4 threshold is `bar F >= tau`.

This metric is a demand-fill measure. It is not Singh's fixed-population coverage formulation, does not use Singh's theorem conditions, and does not establish clinical equity. Do not describe it as a Singh-compatible or theorem-backed fairness result.

**Not selected:** fixed-population coverage. The current data contract has no verified hospital population sizes, prior coverage levels, clinically equivalent resource contributions, or evidence that a unit from each eligible source has the same coverage effect. Do not implement this branch until those inputs exist and are validated.

## 2. Locked M4 planning scope

| Dimension | Locked assumption | Evidence status |
|---|---|---|
| Product | One synthetic finished-medicine placeholder | Synthetic; not a named medicine or formulation |
| Horizon | One planning period | Scope assumption |
| Hospital demand | Fixed and positive by hospital; canonical split `(30, 25, 15)` | Synthetic; normalized units |
| Conventional suppliers | Five suppliers in two configured regions | Synthetic benchmark |
| Supplier disruption | Exogenous availability by joint scenario; canonical M0 includes regional common shocks and supplier-local events | Structural synthetic assumption; not empirically estimated |
| External scenario input | Full supplier-ID keyed joint scenarios can be supplied directly under M5 | Contract-supported; supplied distribution must be evidence-labelled |
| Emergency sites | One or more distinct site-indexed capacity reservations | Model structure supported synthetically |
| Site capacity | Deterministic and firm over the modeled single planning period | Synthetic assumption only; not a real-world capacity verification |
| Eligibility | Supplier/site-to-hospital Boolean lanes | Synthetic model input only; not clinical, regulatory, QA, stability, transport, or liability approval |
| Costs | Normalized reservation, call-off, emergency and shortage costs | Synthetic; no currency conversion or empirical calibration |
| Demand uncertainty | Excluded | No calibrated hospital demand process or accepted demand-scenario schema in M4/M5 |
| Emergency-site outage/capacity uncertainty | Excluded | No evidenced outage/operating-capacity scenario process in M4/M5 |

## 3. Scenario governance

1. The canonical source remains the existing M0 scenario generator.
2. Any alternative dependence experiment must provide a complete joint distribution with scenario IDs, probabilities, and one availability value per supplier.
3. Do not infer a joint distribution from marginal reliabilities alone.
4. Use `synthetic` or `assumption` provenance for constructed distributions; use `observed` only when the common time basis, availability definition, observation window, missingness, region mapping and estimation method are recorded.
5. Do not call the canonical regional/local construction an empirically estimated correlation model.

## 4. Parameter sensitivity policy

The canonical costs, demand, capacity and reliability values remain normalized synthetic anchors. No confidence intervals or empirical parameter ranges are claimed.

For an explicitly synthetic one-at-a-time stress sweep, use the predeclared multiplicative grid:

\[
\mathcal M=\{0.50,0.75,1.00,1.25,1.50\}.
\]

Apply one factor to one parameter family at a time (e.g., all hospital demands, all site capacities, a specified cost family, or shortage penalty). For probability parameters, use additive perturbations with a declared grid and reject any transformed value outside `[0,1]`; never clip silently. Every output must label the perturbation as a synthetic stress factor, not an empirical range or forecast.

## 5. Track A acceptance mapping

| Research check | Current state | Qualification |
|---|---|---|
| A-01 one-hospital recovery | Passed in M4 | Matches frozen v1.0 baseline within the test tolerance. |
| A-02 zero emergency capacity | Covered by existing model structure/tests where configured | Do not claim a separate empirical result. |
| A-03 abundant eligible emergency capacity | Algebraically supported; keep as a property test for the sensitivity milestone | Not a site-capacity claim. |
| A-04 deterministic availability | Supported by supplied one-scenario M4 stress fixture | Synthetic debug case. |
| A-05 correlated regional shocks | Canonical M0 joint construction is retained and tested | An independence-vs-common-shock sensitivity comparison is still useful; M0's dependence is not empirically estimated. |
| A-06 monotonicity | Some feasibility/objective checks exist; broaden with parameter-sweep property tests | Not a clinical or operational guarantee. |
| A-07 cost/fill frontier | Passed for the deterministic and stochastic asymmetric synthetic stress fixtures | Does not imply a general trade-off shape. |
| A-08 operational compounding capacity evidence | Not demonstrated | Requires site-specific staffing, facility, equipment, product capability, QA/release and operating-window evidence. |
| A-09 uncertain site capacity | Deferred | Do not add scenario-dependent site capacity without an evidenced uncertainty process and a new model/data-contract version. |
| A-10 fairness classification | Passed by this scope lock | M4 is explicitly a fill-rate heuristic, not Singh's fixed-population model. |

## 6. Reopening conditions

Reopen G2 only if one of the following changes is justified with data and a new specification: demand uncertainty; emergency-site availability/capacity uncertainty; multi-product or multi-period planning; inventory/expiry; clinically weighted/fixed-population coverage; empirically supported lane-specific cost or eligibility; or another nontrivial operational constraint.

Until then, improve reproducibility, sensitivity analysis, scenario comparisons and the Track B literature reproduction without expanding the M4 equations.
