# MedSource M4 — Multi-Hospital Sourcing and Emergency Allocation

**Status:** Initial implementation specification; separate from frozen v1.0\
**Model class:** Risk-neutral two-stage stochastic linear program\
**Scope:** One finished-medicine product, one planning period, multiple hospitals\
**Evidence status:** Synthetic computational benchmark; not empirically calibrated\
**Implementation boundary:** New module `src/medsource/multihospital.py`; v1.0 M0–M3 code and evidence remain unchanged.

## 1. Purpose

M4 extends the v1.0 sourcing decision to allocate conventional supplier call-offs and emergency-compounding output across multiple hospitals. It reuses the v1.0 supplier portfolio, synthetic cost parameters, and exact 32-scenario availability distribution. It does not change the primitive disruption model.

The initial hospital fixture is illustrative:

| Hospital | Fixed demand | Share of total |
|---|---:|---:|
| H1 | 30 | 42.857% |
| H2 | 25 | 35.714% |
| H3 | 15 | 21.429% |
| **Total** | **70** | **100%** |

These are synthetic allocations chosen to preserve the v1.0 total demand of 70. They are not observed hospital demand data.

## 2. Scope and deliberate restrictions

Included:

- one product and one planning period;
- multiple hospitals with positive fixed demand;
- the existing five conventional suppliers and their two regions;
- the existing finite availability scenarios and probabilities;
- first-stage reservations of conventional supplier capacity;
- first-stage reservations at emergency-compounding sites;
- scenario-specific supplier-to-hospital deliveries;
- scenario-specific site-to-hospital emergency allocations;
- hospital-specific shortage variables;
- separate supplier–hospital and site–hospital eligibility matrices;
- an optional expected worst-hospital fill-rate constraint for frontier construction.

Excluded:

- random hospital demand;
- multi-product or multi-period inventory;
- production scheduling, batch identity, expiry, yields, lead times, or transport routing;
- empirical hospital/site eligibility or cost calibration;
- emergency-site outages or uncertain site capacity;
- clinical severity weights or claims about clinical equity;
- supplier strategic behavior, hidden effort, private types, contracts, or auctions;
- cooperative game theory.

The initial fixture has one emergency site, E1, with the same maximum capacity, reservation fee, and call-off cost as the v1.0 emergency option. The data structure supports multiple sites, but the one-site case is the required first regression benchmark.

## 3. Sets and parameters

- `I`: conventional suppliers inherited from v1.0.
- `H`: hospitals.
- `J`: emergency-compounding sites.
- `S`: the existing 32 positive-probability supplier-availability scenarios.
- `D_h`: fixed demand of hospital h.
- `a_is`: binary availability of supplier i in scenario s, inherited unchanged from v1.0.
- `K_i`: maximum conventional reservation from v1.0.
- `K_j^E`: maximum reservable capacity at site j.
- `f_i`, `c_i`: conventional reservation and call-off costs inherited from v1.0.
- `f_j^E`, `c_j^E`: site-specific emergency reservation and call-off costs.
- `rho`: common per-unit shortage penalty inherited from v1.0.
- `g_ih`: supplier–hospital eligibility indicator.
- `e_jh`: emergency-site–hospital eligibility indicator.
- `p_s`: probability of scenario s, inherited unchanged from v1.0.

Eligibility matrices are synthetic by default (all pairs eligible). They are explicit inputs so that incompatible lanes can be turned off in tests or future data-backed instances. They are not evidence that every real supplier or compounding site can serve every hospital.

## 4. Decision variables

First stage:

- `r_i >= 0`: conventional supplier capacity reserved.
- `y_j >= 0`: emergency-compounding capacity reserved at site j.

Second stage, for each scenario s:

- `q_ihs >= 0`: conventional supplier i delivery to hospital h.
- `x_jhs >= 0`: emergency output from site j allocated to hospital h.
- `u_hs >= 0`: unmet demand at hospital h.

## 5. Efficiency model

\[
\min \sum_i f_i r_i + \sum_j f_j^E y_j
+\sum_s p_s\left[
\sum_{i,h}c_i q_{ihs}
+\sum_{j,h}c_j^E x_{jhs}
+\sum_h\rho u_{hs}
\right]
\]

Subject to:

\[
\sum_h q_{ihs}\le a_{is}r_i \quad \forall i,s
\]

\[
\sum_h x_{jhs}\le y_j \quad \forall j,s
\]

\[
\sum_i q_{ihs}+\sum_jx_{jhs}+u_{hs}=D_h \quad \forall h,s
\]

\[
0\le r_i\le K_i,\qquad 0\le y_j\le K_j^E
\]

\[
q_{ihs}=0\text{ if }g_{ih}=0,\qquad
x_{jhs}=0\text{ if }e_{jh}=0
\]

All variables are nonnegative. Shortage provides relatively complete recourse, as in v1.0.

## 6. Fairness benchmark — fill-rate proxy, not Singh's model

For positive fixed hospital demand:

\[
y_{hs}^{FR}=1-\frac{u_{hs}}{D_h}.
\]

The scenario-wise worst-hospital fill rate is:

\[
F_s=\min_{h\in H}y_{hs}^{FR},
\]

and its expectation is:

\[
\bar F=\sum_s p_s F_s.
\]

The optional threshold formulation introduces `z_s`:

\[
z_s\le 1-\frac{u_{hs}}{D_h}\quad\forall h,s,
\qquad \sum_s p_s z_s\ge\tau,
\qquad 0\le z_s\le1.
\]

The model minimizes expected cost subject to `bar F >= tau`. Varying `tau` gives an expected-cost / expected worst-hospital fill-rate frontier. The reported metric is an operational max-min fill-rate proxy. It is **not** Singh's fixed-population coverage model; no Singh theorem or clinical fairness guarantee is claimed.

The initial model uses a common shortage penalty and equal status among hospitals in the max-min metric. No clinical priority weights are invented. If clinical severity or population-weighted coverage becomes necessary, it requires independently documented data and a new specification decision.

### 6.1 Interpretation under the homogeneous default fixture

In the default fixture, every supplier/site-to-hospital lane is eligible and unit costs do not depend on the destination hospital. Consequently, the objective depends on each supplier's and site's total deliveries, not on how those deliveries are split among hospitals. For any scenario, the same source totals can be divided in proportion to hospital demand, making all hospital fill rates equal to that scenario's aggregate fill rate without changing the objective. A flat cost–fairness frontier is therefore expected under these homogeneous assumptions; it is not evidence that fairness is generally cost-free.

A non-flat frontier requires a source of destination heterogeneity, such as documented hospital-lane costs, asymmetric eligibility, or site-specific access restrictions. Until empirical data exist, such cases must be labelled synthetic stress tests and must not be presented as observed pharmaceutical logistics costs or real hospital restrictions.

### 6.2 Deterministic asymmetric-eligibility stress case

A separate reproducible stress case is included in `verification/m4_asymmetric_eligibility_stress.py`. It is deliberately synthetic and is not an empirical claim about real suppliers or hospitals.

- Demands remain `(30, 25, 15)` for `(H1, H2, H3)`.
- The single scenario has all five suppliers available with probability one; this isolates eligibility and cost effects from disruption uncertainty.
- S3 (capacity 30) can serve H1 only; S2 (capacity 25) can serve H2 only; S4 (capacity 15) can serve H3 only. S1 and S5 have zero capacity and no eligible lanes.
- Emergency capacity is zero in this stress case.
- Call-off costs are 0.88 for S3, 10.00 for S2, and 1.20 for S4. Reservation fees remain 0.18, 0.25, and 0.27 respectively. The European premium is set to zero to keep the arithmetic transparent. The common shortage penalty remains 8.00.

The cost-only optimum serves H1 and H3 fully and leaves H2 unserved because S2's per-unit reservation plus call-off cost (`0.25 + 10.00`) exceeds the avoided shortage penalty (`8.00`). Thus the worst-hospital fill rate is zero.

For a fairness threshold `tau` in `[0, 1]`, H2 must receive at least `25 tau` units. H1 and H3 remain fully served. Each unit forced through S2 increases total cost by `0.25 + 10.00 - 8.00 = 2.25`; therefore the exact stress-case frontier is:

\[
C(\tau)=C(0)+25(2.25)\tau=C(0)+56.25\tau,\qquad F(\tau)=\tau.
\]

This intentionally creates a non-flat frontier through asymmetric access and a high-cost dedicated supplier. The formula is an analytical expectation for this one-scenario fixture and must be checked by the solver test. It is not a calibrated logistics-cost estimate. The runner writes `outputs/m4/asymmetric_eligibility_frontier.csv`.

### 6.3 Stochastic asymmetric-eligibility stress case
A second stress case combines destination-specific eligibility with the original 32-scenario M0 availability distribution. It is still synthetic, but unlike the deterministic stress case in Section 6.2, it retains the model's regional/local availability dependence.

The modified capacities are `K=(0,25,30,15,0)` for `(S1,...,S5)`. Only S2 can serve H2, S3 can serve H1, and S4 can serve H3. Emergency capacity is zero. The relevant unit costs are `c_2=10`, `c_3=0.88`, and `c_4=1.20`; reservation fees are `f_2=0.25`, `f_3=0.18`, and `f_4=0.27`. The shortage penalty is 8 and the synthetic European premium is zero.

The probability that all three dedicated suppliers (S2, S3, S4) are available is not the product of their marginal availabilities, because S3 and S4 share the Region B shock. Under the existing M0 primitive-event construction:

\[
P_{\mathrm{joint}}=(1-\gamma_A)p_2\,(1-\gamma_B)p_3p_4
=0.8836\times0.92\times0.95\times0.98
=0.756821072.
\]

When the model has no fairness threshold, S3 and S4 are reserved fully because their expected avoided shortage cost exceeds reservation plus call-off cost. S2 is not reserved because its call-off cost (10) exceeds the shortage penalty (8). As the fairness threshold is raised, the minimum expected worst-hospital fill rate can only be positive in scenarios where all three dedicated suppliers are available. To achieve a target \(\tau\in[0,P_{\mathrm{joint}}]\), the model reserves \(r_2=25\tau/P_{\mathrm{joint}}\) from S2 and calls it off in the joint-availability scenarios where this improves the scenario-wise minimum. In scenarios where H1 or H3 cannot be served, an S2 call-off cannot improve the worst-hospital metric and is not cost-effective.

The incremental expected cost per reserved S2 unit is:

\[
f_2+P_{\mathrm{joint}}(c_2-\rho)
=0.25+0.756821072(10-8).
\]

Thus the expected cost frontier is:

\[
C(\tau)=C(0)+25\left(\frac{0.25}{P_{\mathrm{joint}}}+2\right)\tau,
\quad 0\leq\tau\leq P_{\mathrm{joint}}.
\]

The canonical stress-run reference values are:

- 32 availability scenarios, with total probability one;
- `P_joint = 0.756821072`;
- cost-only expected objective `C(0) = 290.800400`;
- maximum achievable expected worst-hospital fill rate `0.756821072`;
- expected cost at the maximum target `334.891454`.

The maximum is below one because the three hospital-dedicated sources must all be available simultaneously for the scenario-wise minimum fill rate to be positive. These values are analytical/synthetic verification targets, not empirical estimates.


### 6.4 Two-site independent-capacity and eligibility validation

A dedicated structural test uses two emergency sites with different capacity limits, reservation fees, activation costs, and hospital-eligibility sets. The fixture is synthetic and is evaluated over the existing 32 positive-probability M0 scenarios. Conventional suppliers are made ineligible for all three hospitals in this test so the site-indexed emergency layer is isolated.

- `E1`: capacity 7; eligible for H1 only; reservation fee 0.20; call-off cost 1.00.
- `E2`: capacity 5; eligible for H2 and H3 only; reservation fee 0.30; call-off cost 1.20.
- Hospital demands: `(10, 10, 10)`.
- Shortage penalty: 8.00 per unit.
- Conventional supplier-to-hospital eligibility: false for every pair.

Both sites should be reserved to their own limits because each site's reservation fee plus call-off cost is below the avoided shortage penalty. The expected site reservations are therefore `(7, 5)`. In every scenario, E1 must allocate 7 units to H1 and zero to H2/H3; E2 must allocate 5 units only across H2/H3 and zero to H1. Total shortage is 18 units in each scenario. The analytically reconstructed expected objective is:

\[
C=7(0.20+1.00)+5(0.30+1.20)+18(8.00)=159.9.
\]

This test checks that capacities are enforced separately per site, that no site serves an ineligible hospital, and that demand balances remain valid for every M0 scenario. It does not establish that two real compounding facilities can share or transfer production; it only validates the model's site-indexed algebra.

## 7. Required validation

1. **One-hospital recovery:** with one hospital of demand 70, one emergency site E1, all eligibility enabled, and the original v1.0 scenarios, M4 must recover v1.0 objective, supplier reservations, emergency reservation, scenario call-offs, emergency usage, and shortages within `1e-7`.
2. **Hospital demand balance:** every hospital's deliveries plus shortage equal its fixed demand in every scenario.
3. **Supplier capacity:** total deliveries from supplier i across hospitals do not exceed `a_is * r_i`.
4. **Site capacity:** total site output across hospitals does not exceed site reservation `y_j`.
5. **Eligibility:** ineligible supplier/site-to-hospital flows are zero.
6. **Fairness threshold:** solutions satisfy the expected worst-hospital fill-rate threshold; the unconstrained expected cost cannot exceed the constrained cost beyond tolerance.
7. **Edge cases:** zero emergency-site capacity, restricted eligibility, no-disruption scenario, and high shortage penalty.
8. **Asymmetric-eligibility stress frontier:** the deterministic synthetic fixture reproduces the analytical cost increase `56.25 * tau` and the requested worst-hospital fill rate.
9. **Two-site structure:** two distinct emergency sites enforce their own reservation limits and site–hospital eligibility for all 32 M0 scenarios; the synthetic reference objective is 159.9.
10. **Baseline isolation:** existing M0–M3 files and canonical evidence remain unchanged.

## 8. Interpretation boundary

M4 is a synthetic computational extension. It can demonstrate how a sourcing/allocation LP behaves under stated assumptions. It cannot establish real-world pharmaceutical feasibility, clinical equity, supplier willingness, compounding throughput, or empirical savings. Those require operational and clinical evidence.
