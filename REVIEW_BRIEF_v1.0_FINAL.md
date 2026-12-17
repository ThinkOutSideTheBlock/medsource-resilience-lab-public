# MedSource Resilience Lab
## Reviewer Brief — Version 1.0

**Document purpose.** This brief explains the decision problem, model structure, canonical results, and evidential limits of MedSource. The mathematical formulation and parameter definitions are set out in `SPECIFICATION_v1.0_FINAL.md`.

**Project type:** Independent, reproducible applied-OR software benchmark\
**Model:** Risk-neutral, two-stage stochastic linear program (LP)\
**Case data:** Synthetic and normalized; no empirical procurement calibration\
**Version boundary:** One product, one planning period, five suppliers, two disruption regions

---

## 1. What decision does the model represent?

A buyer needs to meet a fixed quantity of one finished-medicine product over a single planning period. Before supply disruptions are known, the buyer reserves capacity from a portfolio of conventional suppliers. The buyer may also reserve capacity from a separate emergency-compounding provider.

After the supply state is observed, the buyer decides how much available conventional capacity to call off, how much reserved emergency capacity to activate, and how much demand remains unmet.

The decision is therefore split across two stages:

1. **Before disruption:** choose conventional supplier reservations and the emergency-capacity reservation.
2. **After disruption:** allocate available supplier capacity and emergency output to demand, with unmet demand represented explicitly.

The model asks:

> Given fixed demand, known supplier reliability parameters, and geographically shared disruption risk, how should a buyer reserve conventional and emergency capacity to minimize expected total cost while controlling shortage exposure?

It is a deliberately bounded sourcing decision problem. It is not a full pharmaceutical supply-chain model.

## 2. What is represented — and what is deliberately simplified?

The canonical case contains five synthetic suppliers in two regions. Each supplier can experience a local failure. All suppliers in a region are also exposed to one common regional outage event. This creates positive availability dependence among suppliers in the same region.

Supplier capacity is reserved in advance. The reservation fee is non-refundable, whether or not the capacity is ultimately used. A separate variable call-off cost is paid only for units actually delivered. The buyer is not required to purchase all reserved capacity; the arrangement is a paid capacity option, not a take-or-pay purchase commitment.

Emergency compounding is represented as a firm, pre-contracted capacity option. Its reservation fee is paid in advance and its variable cost is incurred only when output is activated. The model assumes that API availability, regulatory readiness, and logistics for this emergency route are secured outside the model. This assumption is important: it can overstate the option's resilience value when those dependencies are not actually independent of conventional supply.

All supplier identities, capacities, reliability values, outage probabilities, premiums, and cost coefficients are synthetic. Cost units are normalized; they are not euros, observed market prices, or estimates for any particular medicine or supplier.

## 3. How is disruption uncertainty handled?

The scenario engine enumerates seven independent primitive events: two regional outages and five supplier-local failures. This produces 128 primitive event combinations.

The optimization does not need to distinguish primitive event combinations that produce the same supplier-availability pattern. The 128 combinations are therefore aggregated exactly into 32 distinct five-supplier availability vectors. This is not Monte Carlo sampling or scenario reduction by approximation. Probability mass is summed exactly for each repeated availability vector.

The model assumes:

- local supplier reliability is known and conditional on the supplier's region not being disrupted;
- regional outage events are independent across the two regions;
- local failure events are independent of one another and of regional outages;
- the emergency option is available in every scenario.

The model does not include cross-region common shocks, supplier strategic behaviour, hidden reliability information, or endogenous reliability improvement.

## 4. What is compared?

Five first-stage policies are compared. Every resulting plan is evaluated using the same 32 true availability scenarios, probabilities, demand, cost parameters, and scenario-specific optimal recourse.

| Policy | First-stage planning rule |
|---|---|
| **B1 — Nominal cost-led** | Deterministic, disruption-blind plan; no emergency option. Reservation and call-off costs are both included. |
| **B2 — Mean-availability EV** | Deterministic plan using each supplier's expected availability as a fractional capacity coefficient; emergency option retained. |
| **B3 — Geographic rule** | Nominal plan with at least 20% of demand reserved in each region; no emergency option. |
| **B4 — Stochastic, no emergency** | Optimizes reservations against the full scenario distribution, with emergency capacity disabled. |
| **B5 — Full stochastic** | Optimizes conventional reservations and emergency capacity against the full scenario distribution. |

The B2 plan is a mean-value approximation, not an exact representation of binary realized availability. Its first-stage decisions are evaluated against the true scenario distribution when computing expected-value-of-using-the-EV-solution and VSS.

## 5. Canonical results

The table reports the canonical synthetic instance. Costs are normalized units. Results are model outputs, not empirical estimates.

| Policy | Expected total cost | Fill rate | Expected shortage | Shortage-scenario probability | Worst-case total cost |
|---|---:|---:|---:|---:|---:|
| B1 — Nominal cost-led | 147.220400 | 85.9686% | 9.822000 | 28.2778% | 573.600000 |
| B2 — Mean-availability EV | 134.918158 | 88.9629% | 7.725985 | 28.2778% | 575.969862 |
| B3 — Geographic rule | 145.218960 | 86.4474% | 9.486800 | 28.2778% | 573.680000 |
| B4 — Stochastic, no emergency | 107.433137 | 97.1960% | 1.962793 | 9.7072% | 587.845000 |
| B5 — Full stochastic | **103.403320** | **99.0187%** | **0.686943** | **2.1133%** | **502.875000** |

For the canonical instance:

- **Value of the stochastic solution:** `VSS = 31.514838`.
- **Net expected-cost value of emergency capacity:** `VoE = 4.029818`.

B5 has the lowest expected cost and shortage exposure in this instance. Relative to B4, it also has a lower worst-case total cost. These results do not establish that the full stochastic policy will dominate in other parameter settings. B5 uses more first-stage reservation spend and produces a more concentrated supplier-reservation portfolio in the canonical fixture. Cost, service, and concentration should therefore be read together.

The worst-case figure is reported for comparison; the objective minimizes expected cost. The model does not optimize worst-case cost or CVaR.

## 6. What is independently checked?

The implementation separates scenario generation, the Pyomo LP, policy construction, recourse evaluation, and metric calculation. The independent reference evaluator uses a separately derived availability distribution and a separate deterministic-equivalent LP formulation. It shares the canonical parameter configuration with the production model, so it is an independent formulation check, not an independently collected dataset.

The accepted verification record includes:

- 128 primitive disruption states and 32 aggregated availability vectors;
- probability-mass, marginal-availability, covariance, and cross-region-independence checks;
- feasibility, objective-reconstruction, policy-accounting, and edge-case tests;
- comparison of Pyomo/HiGHS and Pyomo/CBC policy results;
- **38 automated tests passed with no skips** in the target WSL environment;
- repeated CLI runs with byte-identical JSON and CSV outputs;
- a clean virtual environment with all 38 tests passing and no skips;
- a built wheel installed into a separate environment and executed from outside the source repository, reproducing the canonical output files byte-for-byte.

The cross-solver comparison's maximum absolute difference across the compared metrics was `1.65081985415e-7`. The acceptance comparison uses an absolute tolerance of `5e-7` for cost/value metrics and `1e-7` for service metrics. Independent primal-feasibility and objective-reconstruction tolerances were not relaxed.

The clean-environment and wheel checks were performed on CPython 3.13.5 under WSL/Linux. They do not establish compatibility with every operating system or every Python version in the declared range.

## 7. What the model does not establish

MedSource does **not**:

- estimate real medicine prices, supplier reliability, regional failure probabilities, or European sourcing premiums;
- model multiple medicines, hospitals, planning periods, inventories, expiry, API stockpiles, lead times, yields, transportation, or production scheduling;
- model supplier effort, private supplier information, strategic reporting, incentive compatibility, contract bargaining, or auctions;
- allocate scarce compounding capacity fairly across hospitals;
- model emergency-compounding failure or shared API, regulatory, or logistics dependencies;
- optimize worst-case cost, CVaR, or a service-level constraint;
- provide an empirical validation of a real procurement policy;
- claim a novel stochastic-programming algorithm or a theoretical contribution to contract theory, mechanism design, or cooperative game theory.

The European flag and its cost premium are stylized scenario parameters. They do not represent a measured European price differential. No parameter-sensitivity sweep is claimed as part of the validated v1.0 executable; such analyses require a separately documented extension.

## 8. Appropriate interpretation

MedSource is evidence of a complete, testable implementation of a specific stochastic sourcing model: it defines the decision timing and cost structure, constructs an exact finite disruption distribution, solves a two-stage LP, compares deterministic and stochastic policies on common scenarios, and checks its numerical outputs.

It should be presented as an **independent computational benchmark**, not as empirical pharmaceutical procurement research, a full supply-chain digital twin, a model of optimal contract design, or a substitute for the broader methods in an academic research programme.

For the exact formulation, input table, equations, metric definitions, validation tolerances, and selected references, see `SPECIFICATION_v1.0_FINAL.md`.
