# MedSource Resilience Lab
## Model Specification — Version 1.0

**Status:** Implemented model scope; mathematical specification frozen\
**Model class:** Risk-neutral two-stage stochastic linear program (LP)\
**Decision setting:** One buyer, one finished-medicine product, one planning period\
**Instance size:** Five synthetic suppliers, two disruption regions, 32 availability scenarios\
**Data status:** Synthetic, normalized, and not empirically calibrated\
**Companion document:** `REVIEW_BRIEF_v1.0_FINAL.md`

---

## 1. Purpose and interpretation

MedSource is a reproducible computational benchmark for a capacity-reservation sourcing decision under supplier-local failures and geographically shared regional outages.

Before disruptions are observed, a buyer reserves capacity from conventional suppliers and may reserve a separate emergency-compounding capacity option. After the availability state is observed, the buyer chooses conventional call-offs, emergency activation, and any unmet demand.

The decision question is:

> Given fixed demand, known conditional supplier reliability, and regional outage risk, how should a buyer reserve conventional and emergency capacity to minimize expected total cost while measuring the resulting shortage and portfolio-concentration exposure?

The model is deliberately limited to the sourcing-portfolio decision. Emergency compounding is represented as a contracted capacity option, not as a physical production system. The model is not a full pharmaceutical supply-chain digital twin and is not an empirical procurement study.

The implementation is a self-directed applied-OR software artifact. It is not a claim of algorithmic novelty, an optimal contract-design model, or a theoretical contribution to contract theory, mechanism design, auctions, or cooperative game theory.

## 2. Scope

### 2.1 Included

- One finished-medicine product and one planning period.
- Five synthetic conventional suppliers in two disruption regions.
- Fixed, known demand.
- Binary supplier-local availability failures.
- Common regional outage events shared by suppliers in the same region.
- Continuous first-stage supplier capacity reservations.
- A continuous first-stage emergency-compounding capacity reservation.
- Scenario-specific supplier call-offs, emergency activation, and unmet demand.
- Exact enumeration and aggregation of the finite availability distribution.
- Five deterministic/stochastic first-stage policy definitions.
- Expected-cost optimization and cost, service, value, and concentration metrics.
- Independent formulation checks, cross-solver comparison, edge-case tests, and reproducibility checks.

### 2.2 Excluded

- Multiple products, hospitals, or planning periods.
- Random demand, inventory carry-over, shelf life, API inventory, stock rotation, yields, lead times, transportation, quality inspection, or production scheduling.
- Supplier effort, hidden actions, private reliability information, strategic reporting, adverse selection, moral hazard, or incentive compatibility.
- Contract bargaining, optimal contract design, procurement auctions, or fixed supplier activation decisions.
- Cooperative-game allocation or fairness across hospitals.
- Empirical calibration of prices, reliability, disruption probabilities, or European sourcing premiums.
- Emergency-pathway outages or shared dependencies with conventional suppliers.
- CVaR, worst-case optimization, service-level constraints, or multi-objective optimization.
- Dashboards, APIs, blockchain, LLM components, and forecasting modules.

These exclusions are part of the v1.0 boundary. They must not be implied by the project description or inferred from the presence of the emergency-capacity variable.

## 3. Sets, indices, and parameters

### 3.1 Sets

- `I = {1, 2, 3, 4, 5}`: conventional suppliers.
- `G = {A, B}`: disruption regions.
- `g(i)`: region containing supplier `i`.
- `I_g`: suppliers assigned to region `g`.
- `Omega = {0,1}^7`: primitive event space with two regional and five local binary events.
- `S`: set of distinct five-supplier availability vectors after exact aggregation.

The canonical allocation is:

- Region A: suppliers S1 and S2.
- Region B: suppliers S3, S4, and S5.

### 3.2 Parameters

| Symbol | Definition |
|---|---|
| `D` | Fixed demand during the planning period. |
| `K_i` | Maximum capacity that can be reserved from supplier `i`. |
| `K_E` | Maximum emergency-compounding capacity that can be reserved. |
| `p_i` | Supplier-local survival probability conditional on its region not being disrupted. |
| `gamma_g` | Probability of a common outage in region `g`. |
| `f_i` | Non-refundable reservation fee per unit of conventional capacity. |
| `c_i` | Variable call-off cost per unit actually delivered by supplier `i`. |
| `h` | Emergency-capacity reservation fee per unit. |
| `c_E` | Variable emergency activation/production cost per unit used. |
| `rho` | Penalty per unit of unmet demand. |
| `E_i` | Synthetic indicator equal to 1 for an EU-designated supplier and 0 otherwise. |
| `beta` | Synthetic proportional sourcing-cost premium applied to EU-designated suppliers. |
| `a_i^s` | Binary availability of supplier `i` in availability scenario `s`. |
| `pi_s` | Probability of availability scenario `s`. |

`E_i` is a synthetic scenario label. It is not evidence that the supplier is real, that it is located in a particular country, or that its cost premium is empirically observed.

### 3.3 Decision variables

**First stage — chosen before disruptions:**

- `r_i >= 0`: conventional supplier capacity reserved from supplier `i`.
- `y >= 0`: emergency-compounding capacity reserved.

**Second stage — chosen after scenario `s` is observed:**

- `q_i^s >= 0`: units called off from supplier `i` and delivered in scenario `s`.
- `e_s >= 0`: emergency-compounding units activated in scenario `s`.
- `u_s >= 0`: unmet demand in scenario `s`.

There are no binary decision variables. With no fixed supplier activation cost, minimum order quantity, cardinality restriction, or all-or-nothing selection rule, continuous capacity reservations are sufficient. The resulting model is an LP, not a MILP.

## 4. Contract and cost interpretation

### 4.1 Conventional supplier reservation

For each supplier `i`:

- `r_i` is capacity reserved before the disruption state is known.
- `f_i` is a reservation fee per unit of reserved capacity per planning period.
- The reservation payment `f_i r_i` is non-refundable. It is paid whether the capacity is used, unused, or disrupted.
- `q_i^s` is the amount actually called off and delivered after availability is observed.
- `c_i q_i^s` is paid only for units actually delivered.
- The buyer is not obliged to purchase the full reserved amount.

This is a **paid capacity option / call-off reservation**, not a take-or-pay agreement. The model includes no outage rebate, supplier-paid service penalty, or refund of reservation fees.

A supplier is either fully available up to its reserved amount or unavailable in a scenario. Partial supplier outages are not represented.

### 4.2 Emergency-compounding reservation

- `y` is the emergency capacity reserved before disruptions.
- `h y` is a non-refundable reservation fee.
- `e_s` is the emergency amount activated in scenario `s`.
- `c_E e_s` is paid only for emergency output actually used.

Emergency capacity is assumed firm and available in every scenario. API availability, regulatory readiness, and logistics are assumed secured externally. This simplifying assumption may overstate the emergency option's resilience value when those dependencies are shared with conventional supply. The model does not test or relax the assumption.

All quantities are expressed in the same normalized finished-medicine units. All costs are normalized cost units, not euros or observed market prices.

## 5. Disruption model and exact scenario construction

### 5.1 Primitive events

For each region `g`, define a regional outage indicator `Z_g`:

- `P(Z_g = 1) = gamma_g`;
- `P(Z_g = 0) = 1 - gamma_g`.

For each supplier `i`, define a local failure indicator `L_i`:

- `P(L_i = 1) = 1 - p_i`;
- `P(L_i = 0) = p_i`.

All seven primitive events are mutually independent. The regional event is shared by every supplier in the same region. Supplier availability is:

\[
a_i = (1-Z_{g(i)})(1-L_i).
\]

Therefore:

\[
\mathbb{E}[a_i]=(1-\gamma_{g(i)})p_i.
\]

For two distinct suppliers `i` and `j` in the same region `g`:

\[
P(a_i=1,a_j=1)=(1-\gamma_g)p_ip_j,
\]

and:

\[
\operatorname{Cov}(a_i,a_j)
=\gamma_g(1-\gamma_g)p_ip_j \geq 0.
\]

The shared regional event creates positive within-region availability dependence. Under the assumed independence of regional primitive events, suppliers in different regions are independent. Cross-region common shocks are not included.

### 5.2 Exact enumeration and aggregation

The primitive event space contains:

\[
2^{2+5}=128
\]

binary event combinations. Different primitive combinations can produce the same five-supplier availability vector, particularly when a regional outage makes the local failure states in that region observationally irrelevant.

The canonical case has four possible availability patterns for Region A's two suppliers and eight patterns for Region B's three suppliers. Their Cartesian product gives:

\[
4\times 8=32
\]

distinct five-supplier availability vectors.

Aggregation is exact because recourse feasibility and cost depend on the primitive event state only through the resulting availability vector. No Monte Carlo sampling, probability truncation, or approximate scenario reduction is used.

For region `g`, let `a_g` denote its supplier-availability pattern and `I_g` its supplier set. Its probability mass is:

\[
P_g(a_g)=
\begin{cases}
(1-\gamma_g)\displaystyle\prod_{i\in I_g}
p_i^{a_i}(1-p_i)^{1-a_i},
& \text{if at least one supplier in }g\text{ is available},\\[1.2em]
\gamma_g+(1-\gamma_g)\displaystyle\prod_{i\in I_g}(1-p_i),
& \text{if all suppliers in }g\text{ are unavailable}.
\end{cases}
\]

Because the two regional factors are independent, the probability of aggregate scenario `s` is:

\[
\pi_s=\prod_{g\in G}P_g(a_g^s).
\]

The canonical parameters lie strictly between zero and one, so all 32 aggregate availability vectors have positive probability. The implementation and verification protocol check that:

- all 128 primitive states are enumerated;
- the primitive-to-aggregate mapping is complete;
- exactly 32 distinct availability vectors are produced;
- aggregate probability mass sums to one;
- marginal availability matches `(1-gamma_g(i))*p_i`;
- within-region covariance matches the analytical expression;
- cross-region covariance is zero within numerical tolerance.

## 6. Two-stage stochastic LP

### 6.1 Objective

The model minimizes expected total cost:

\[
\min_{r,y,q,e,u}
\left[
\sum_{i\in I} f_i r_i + h y
+\sum_{s\in S}\pi_s
\left(
\sum_{i\in I}c_i q_i^s+c_E e_s+\rho u_s
\right)
\right].
\]

The first-stage reservation cost is paid once. It is included in expected total cost and in every scenario's total-cost calculation.

This is a risk-neutral expected-cost objective. Worst-case total cost is reported as a descriptive metric; it is not optimized.

### 6.2 Constraints

First-stage reservation bounds:

\[
0\leq r_i\leq K_i \qquad \forall i\in I,
\]

\[
0\leq y\leq K_E.
\]

Scenario-specific conventional supply availability:

\[
0\leq q_i^s\leq a_i^s r_i
\qquad \forall i\in I,\;s\in S.
\]

Emergency activation:

\[
0\leq e_s\leq y
\qquad \forall s\in S.
\]

Demand balance:

\[
\sum_{i\in I}q_i^s+e_s+u_s=D
\qquad \forall s\in S.
\]

All decision variables are nonnegative.

### 6.3 Feasibility and boundedness

For any `D >= 0`, setting all reservations and deliveries to zero and `u_s=D` in every scenario is feasible. The shortage variable therefore provides relatively complete recourse: a disruption cannot make the model infeasible solely because supply is unavailable.

First-stage variables are bounded by `K_i` and `K_E`. Scenario deliveries and emergency use are bounded by reserved capacities. Demand balance and nonnegativity imply `0 <= u_s <= D`. With finite nonnegative cost parameters, the feasible region is nonempty and bounded and the LP has a finite optimum.

In the canonical instance, `rho` exceeds all conventional and emergency variable unit costs, so available supply is preferred to shortage whenever it can be used. This is an economic property of the chosen fixture, not a requirement for mathematical validity.

## 7. Canonical synthetic data

### 7.1 Supplier parameters

| Supplier | Region | `E_i` | `K_i` | `p_i` | `f_i^0` | `c_i^0` |
|---|---|---:|---:|---:|---:|---:|
| S1 | A | 0 | 30 | 0.97 | 0.22 | 1.00 |
| S2 | A | 1 | 25 | 0.94 | 0.25 | 1.12 |
| S3 | B | 0 | 30 | 0.95 | 0.18 | 0.88 |
| S4 | B | 1 | 25 | 0.98 | 0.27 | 1.20 |
| S5 | B | 0 | 30 | 0.90 | 0.20 | 0.92 |

### 7.2 Regional and common parameters

| Parameter | Value |
|---|---:|
| `gamma_A` | 0.06 |
| `gamma_B` | 0.08 |
| Demand `D` | 70 |
| Emergency capacity limit `K_E` | 20 |
| Emergency reservation fee `h` | 0.40 |
| Emergency variable cost `c_E` | 2.20 |
| Shortage penalty `rho` | 8.00 |
| Synthetic European premium `beta` | 0.10 |

The premium is applied to both reservation and call-off costs for suppliers with `E_i=1`:

\[
f_i=f_i^0(1+\beta E_i),\qquad
c_i=c_i^0(1+\beta E_i).
\]

The premium is a stylized proportional cost adjustment. It is not a calibrated landed-cost model, a measured European price differential, or an empirical result.

## 8. Policy definitions and common evaluation

All policies are evaluated on the same true 32-scenario availability distribution, probabilities, demand, and cost parameters. For each fixed first-stage plan, scenario-specific recourse is optimized using the same recourse formulation. First-stage reservation cost is included for every policy.

### B1 — Nominal cost-led

Solve a deterministic, disruption-blind model with all suppliers treated as available (`a_i=1`). Emergency capacity is disabled (`y=0`, `e_s=0`). The deterministic objective includes reservation fees, call-off costs, and shortage penalties. Evaluate the resulting supplier reservations under the true 32 scenarios, without emergency recourse.

This is a nominal cost-led benchmark, not a simple ranking by variable unit price.

### B2 — Mean-availability expected-value (EV)

Replace binary availability with its mean:

\[
\bar a_i=(1-\gamma_{g(i)})p_i.
\]

Use the fractional deterministic planning cap `q_i <= bar(a_i) r_i` and retain the emergency option. This is a mean-value approximation: it removes the discrete scenario distribution and regional dependence from the planning model. The resulting first-stage plan is then evaluated under the true 32 scenarios, with scenario-specific optimal recourse. This true-distribution evaluation is the EEV calculation used for VSS.

### B3 — Geographic-diversification rule

Solve the nominal deterministic model with emergency capacity disabled and impose a fixed minimum reservation in each region:

\[
\sum_{i:g(i)=g}r_i\geq \alpha D
\qquad \forall g\in G,
\]

where `alpha = 0.20`. With `D=70`, each region must have at least 14 reserved units. The rule is fixed independently of the observed results. Evaluate the resulting plan under the true 32 scenarios without emergency recourse.

### B4 — Stochastic without emergency

Solve the full stochastic model under the true scenario distribution, fixing `y=0` and `e_s=0` for all scenarios. Supplier reservations remain optimized.

### B5 — Full stochastic

Solve the full stochastic LP, allowing both conventional supplier reservations and emergency capacity reservation.

## 9. Metrics

For a fixed first-stage plan, define its total first-stage reservation cost as:

\[
F=\sum_i f_i r_i+h y.
\]

For scenario `s`, total cost is:

\[
C_s=F+\sum_i c_iq_i^s+c_Ee_s+\rho u_s.
\]

### 9.1 Cost metrics

- **Expected total cost:** \(\mathbb{E}[C]=\sum_s\pi_s C_s\).
- **Worst-case total cost:** \(\max_{s:\pi_s>0}C_s\), including first-stage reservation cost.
- **Expected conventional call-off cost:** \(\sum_s\pi_s\sum_i c_iq_i^s\).
- **Expected emergency variable cost:** \(\sum_s\pi_s c_Ee_s\).
- **Expected shortage penalty:** \(\sum_s\pi_s\rho u_s\).
- **First-stage reservation cost:** `F`.

### 9.2 Service metrics

- **Expected shortage:** \(\mathbb{E}[u]=\sum_s\pi_su_s\).
- **Expected volume fill rate:** \(1-\mathbb{E}[u]/D\), when `D>0`.
- **Shortage-scenario probability:** \(\sum_s\pi_s\mathbf{1}[u_s>10^{-7}]\).
- **Worst-case shortage:** \(\max_s u_s\).
- **Expected emergency usage:** \(\sum_s\pi_s e_s\).

The fill rate is a one-period volume measure. It is not an on-time-in-full, lead-time, or time-based service measure.

### 9.3 Concentration and sourcing metrics

Let `R = sum_i r_i`. If `R=0`, reservation-share and HHI metrics are undefined and are reported as `NA`.

- **Supplier reservation HHI:** \(\sum_i(r_i/R)^2\). This is the fractional HHI on a 0–1 scale; with five suppliers and positive reservations its theoretical range is `[0.2, 1]`.
- **Regional reservation HHI:** \(\sum_g(R_g/R)^2\), where \(R_g=\sum_{i:g(i)=g}r_i\). With two regions and positive reservations its theoretical range is `[0.5, 1]`.
- **European reserved-capacity share:** \(\sum_i E_i r_i/R\). This measures the share of reserved capacity, not realized purchases.
- **Expected European supplier call-off share:**

\[
\frac{\sum_s\pi_s\sum_iE_iq_i^s}
{\sum_s\pi_s\sum_iq_i^s},
\]

reported as `NA` if expected conventional supplier call-offs are zero. Emergency output is excluded from this supplier share.

The HHI metrics measure concentration of reserved capacity. They do not measure market concentration, supplier ownership, or realized spend.

### 9.4 Value of the stochastic solution

Let `RP` be the optimal expected cost of the full stochastic model. Let `x_EV=(r_EV,y_EV)` be the first-stage decision from B2. Evaluate that fixed first-stage decision against the true scenario distribution, with optimal scenario-specific recourse, to obtain `EEV`.

\[
VSS=EEV-RP\geq 0
\]

up to numerical tolerance. The non-negativity follows because `RP` is optimized over the true first-stage feasible set, which includes `x_EV`. VSS can be zero in other parameter settings.

### 9.5 Net value of emergency capacity

Let `RP_noEmergency` denote the optimal expected cost of B4 and `RP_withEmergency` the optimal expected cost of B5.

\[
VoE=RP_{\text{noEmergency}}-RP_{\text{withEmergency}}\geq 0.
\]

B5 can always choose `y=0`, so the full model contains the no-emergency feasible set. `VoE` is the net expected-cost reduction after emergency reservation and activation costs; it is not merely the avoided shortage penalty. It may be zero.

## 10. Canonical regression results

The following values are the canonical regression snapshot generated by the implemented policy suite. They are synthetic model outputs, not empirical estimates.

| Policy | Expected total cost | Fill rate | Expected shortage | Shortage-scenario probability | Worst-case total cost |
|---|---:|---:|---:|---:|---:|
| B1 — Nominal cost-led | 147.220400 | 85.9686% | 9.822000 | 28.2778% | 573.600000 |
| B2 — Mean-availability EV | 134.918158 | 88.9629% | 7.725985 | 28.2778% | 575.969862 |
| B3 — Geographic rule | 145.218960 | 86.4474% | 9.486800 | 28.2778% | 573.680000 |
| B4 — Stochastic, no emergency | 107.433137 | 97.1960% | 1.962793 | 9.7072% | 587.845000 |
| B5 — Full stochastic | **103.403320** | **99.0187%** | **0.686943** | **2.1133%** | **502.875000** |

Additional reference values:

- `RP = 103.4033197261` (full stochastic).
- `RP_noEmergency = 107.4331372891`.
- `EEV = 134.9181582118`.
- `VSS = 31.5148384857`.
- `VoE = 4.0298175629`.

In this canonical instance, B5 improves expected cost, fill rate, shortage probability, and worst-case total cost relative to B4. It does so with higher first-stage reservation spend and a more concentrated supplier-reservation portfolio. These are fixture-specific trade-offs; no policy dominance is claimed for arbitrary parameter settings.

The model minimizes expected cost. It does not choose a plan by minimizing the worst-case metric.

## 11. Verification and reproducibility record

### 11.1 Independent formulation

The reference evaluator constructs the availability distribution through a separately implemented closed-form derivation and formulates a separate deterministic-equivalent LP using `scipy.optimize.linprog(method="highs")`. It checks the Pyomo formulation and numeric outputs. The reference evaluator shares the canonical parameter configuration with the production model; it is independent in scenario derivation and optimization formulation, not in the provenance of the synthetic input values.

### 11.2 Automated tests and cross-solver comparison

The M3 acceptance suite contains 38 tests covering scenario construction, model feasibility, reference comparisons, policy definitions, metric accounting, edge cases, monotonicity checks, stressed-parameter invariants, and a HiGHS/CBC cross-solver comparison.

The target WSL acceptance run passed all 38 tests with no skips. The cross-solver report recorded:

- validation: `PASS`;
- maximum absolute compared-metric difference: `1.65081985415e-7`;
- absolute tolerance for cost/value metrics: `5e-7`;
- absolute tolerance for service metrics: `1e-7`;
- relative tolerance: `0`.

The metric-specific tolerance applies only to cross-solver comparison. Model feasibility, demand-balance, variable-bound, and objective-reconstruction checks retain their separate tolerances.

### 11.3 M4 reproducibility checks completed

The following checks were completed on CPython 3.13.5 in WSL/Linux:

1. Two consecutive CLI runs using the same source, configuration, and HiGHS solver produced byte-identical JSON and CSV outputs.
2. A fresh virtual environment installed `.[solver,test,validation]`; `pip check` reported no broken requirements; HiGHS and CBC were available; all 38 tests passed with no skips.
3. The CLI run from that clean environment reproduced all four canonical output files byte-for-byte.
4. A wheel was built and installed with `--force-reinstall` into a separate virtual environment. The package import path was verified to be in that environment's `site-packages`, not in the source checkout.
5. The installed console command was run from `/tmp`, outside the repository. Its four output files matched the canonical baseline byte-for-byte.

The tested distribution artifact was `medsource_resilience_lab-0.1.0-py3-none-any.whl`. It was force-installed into a separate virtual environment, imported from that environment's `site-packages`, and executed from outside the source checkout. Its four output files matched the canonical baseline byte-for-byte.

The tested environment included Python 3.13.5, Pyomo 6.11.0, HiGHS Python bindings 1.16.1, SciPy 1.18.1, NumPy 2.5.5, pytest 9.2.0, and CBC 2.10.11. These are observed versions for the acceptance environment, not minimum or universal supported versions.

The tests above establish repeatability in the tested environment. They do not establish cross-platform reproducibility, compatibility with every Python version in the declared range, or empirical validity.

## 12. Installation and execution

Python support is declared as `>=3.11,<3.14`.

For the complete optimization, test, and independent-reference environment:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[solver,test,validation]"
```

Run the test suite:

```bash
python -m pytest -v
```

Run the five-policy comparison:

```bash
python -m medsource.cli --output outputs/run
```

The installed console entry point is:

```bash
medsource-m2 --output outputs/run
```

CBC is a system executable, not installed by the Python extra. On Ubuntu/WSL, install it separately for cross-solver validation:

```bash
sudo apt-get update
sudo apt-get install --yes coinor-cbc
MEDSOURCE_CROSS_SOLVER=cbc MEDSOURCE_CROSS_SOLVER_REQUIRED=1 python -m pytest -m cross_solver -v
python verification/cross_solver_check.py --solver cbc
```

The CLI writes:

- `policy_suite.json`;
- `policy_metrics.csv`;
- `policy_decisions.csv`;
- `policy_scenario_results.csv`.

Generated run outputs under `outputs/` are excluded from Git. The canonical regression JSON and verification scripts are version-controlled separately.

## 13. Limitations and deferred work

The current implementation uses one deterministic demand value, one product, one period, known conditional supplier reliability, synthetic disruption probabilities and costs, and an emergency option assumed to be perfectly available.

The European premium is a stylized multiplicative adjustment to reservation and call-off prices. It is not a landed-cost model and is not calibrated to geography, regulation, transport, or observed supplier data.

Worst-case cost is reported but not optimized. Expected-cost minimization can therefore select a plan whose tail exposure differs from what a CVaR or robust formulation would choose.

No one-at-a-time sensitivity sweep is included in the validated v1.0 executable. A sensitivity runner, noisy reliability signals, demand uncertainty, multiple periods, CVaR, shared emergency-pathway failures, inventory and API constraints, endogenous contract design, mechanism/auction design, and fair capacity allocation are deferred extensions. They must be separately specified and validated; they are not current v1.0 functionality.

## 14. Selected references and prior-art boundary

The following works provide context for established methods and adjacent applications. This list is selective, not a systematic literature review, and cannot establish that no closer work exists.

- Sawik (2014), supplier disruption risk with local and regional effects, *Omega*. [https://doi.org/10.1016/j.omega.2013.06.007](https://doi.org/10.1016/j.omega.2013.06.007)
- Pariazar, Root & Sir (2017), correlated supplier failures and two-stage supply-chain design in pharmaceutical and food supply chains, *Computers & Industrial Engineering*. [https://doi.org/10.1016/j.cie.2017.07.009](https://doi.org/10.1016/j.cie.2017.07.009)
- Hou, Zeng & Sun (2017), capacity-reservation backup sourcing under disruption, *Computers & Industrial Engineering*. [https://doi.org/10.1016/j.cie.2016.11.011](https://doi.org/10.1016/j.cie.2016.11.011)
- Lücker & Seifert (2017), pharmaceutical supply-chain resilience and agility capacity, *Omega*. [https://doi.org/10.1016/j.omega.2017.01.001](https://doi.org/10.1016/j.omega.2017.01.001)
- Hoxha (2023), *External Network Manufacturing Capacity Design and Procurement in the Pharmaceutical Industry*, MIT master's thesis. [https://hdl.handle.net/1721.1/151688](https://hdl.handle.net/1721.1/151688)
- Joshi & Luong (published online 2024), capacity-reservation contracts under supply disruption risk, *International Journal of Logistics Research and Applications*. [https://doi.org/10.1080/21681015.2024.2387216](https://doi.org/10.1080/21681015.2024.2387216)
- Li & Tang (first published 2025), incentive contracts under private reliability information and hidden effort, *Decision Sciences*. [https://doi.org/10.1111/deci.70013](https://doi.org/10.1111/deci.70013)
- Sahu & Mittal (2026), stochastic supplier-portfolio and order-allocation research with a pharmaceutical numerical case, *Annals of Operations Research*. [https://doi.org/10.1007/s10479-026-07105-0](https://doi.org/10.1007/s10479-026-07105-0)
- Dai, Zou & Zhang (2026), robust sourcing and order allocation with backup modes, *International Journal of Production Economics*. [https://doi.org/10.1016/j.ijpe.2026.110060](https://doi.org/10.1016/j.ijpe.2026.110060)
- Sun, Zaric & Pun (published online 2026), pharmaceutical sourcing under supply uncertainty. [https://doi.org/10.1080/00207543.2026.2770099](https://doi.org/10.1080/00207543.2026.2770099)
- OECD (2026), *Strengthening the EU’s Medical Supply Chains*. [https://doi.org/10.1787/cc235a9c-en](https://doi.org/10.1787/cc235a9c-en)
- Birge (1982), “The Value of the Stochastic Solution in Stochastic Linear Programs with Fixed Recourse.” [https://doi.org/10.1007/BF01585113](https://doi.org/10.1007/BF01585113)

The defensible description of the implemented artifact is:

> A reproducible two-stage stochastic LP benchmark for capacity-reservation sourcing under geographically correlated supplier availability, with a pre-contracted emergency-compounding option, exact scenario aggregation, deterministic policy baselines, and cost, service, and concentration analysis.

This describes the implementation. It is not a claim of a novel algorithm, an empirical pharmaceutical procurement result, or a theoretical contribution to contract or mechanism design.

## 15. Version control and change policy

The v1.0 mathematical model is frozen. Changes to the core formulation are justified only by:

1. a mathematical inconsistency or incorrect metric;
2. a failed acceptance test;
3. a mismatch between the stated contract economics and the implemented constraints; or
4. a material prior-art correction that changes the stated positioning.

Features outside the current scope belong in a separately specified future version. The model should not be expanded simply to increase apparent complexity.

The versioned repository and release metadata must describe only functionality present in the corresponding source commit. A public release or version tag is a separate repository-owner decision.
