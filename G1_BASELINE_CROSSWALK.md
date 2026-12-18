# G1 — Baseline-to-Code Mathematical Crosswalk

**Baseline:** public MedSource M5 mainline, commit `02a117061ad2c15f727ca9512a23f8386fcd7201`
**Purpose:** identify where each mathematical object is implemented; this is a traceability document, not a claim of independent empirical validation.

## 1. Frozen v1.0 supplier model and M0 scenarios

| Mathematical object | Code / interface | Interpretation |
|---|---|---|
| Supplier set `I`, region set `G` | `src/medsource/config.py::ModelConfig` | Stable supplier and region ordering is defined by the config tuples. |
| Capacity `K_i` | `ModelConfig.capacity[i]` | Maximum reservable conventional-supplier capacity. |
| Conditional local survival `p_i` | `ModelConfig.p_local_survival[i]` | Conditional on the supplier's region not being in outage. |
| Regional outage probability `gamma_g` | `ModelConfig.regional_outage_probability[g]` | Shared shock probability by configured region. |
| Conventional reservation fee `f_i` | `ModelConfig.effective_reservation_fee[i]` | Base fee with the fixture's European premium adjustment. |
| Conventional call-off cost `c_i` | `ModelConfig.effective_calloff_cost[i]` | Base call-off cost with the fixture's European premium adjustment. |
| Shortage penalty `rho` | `ModelConfig.shortage_penalty` | Common normalized penalty in the frozen benchmark. |
| Primitive regional/local event state | `src/medsource/scenarios.py::PrimitiveScenario` | Region outage bits and supplier-local failure bits. |
| Supplier availability vector `a_s` | `AvailabilityScenario.availability` | Aggregated binary supplier state; equal vectors are combined exactly. |
| Scenario probability `p_s` | `AvailabilityScenario.probability` | Sum of the probabilities of primitive states yielding the same availability vector. |
| Scenario bundle | `build_scenario_bundle(config)` | The canonical M0 source of truth; 128 primitive states become 32 positive-probability joint vectors for the canonical fixture. |

The canonical M0 construction has regional common shocks and supplier-local events. The independence assumptions are the specified synthetic event model; they are not empirically estimated correlations.

## 2. v1.0 stochastic sourcing LP (M1)

| Mathematical object | Code | Interpretation |
|---|---|---|
| Solver-facing scenario | `src/medsource/model.py::ScenarioInput` | Named supplier availability vector and probability. |
| First-stage reservation `r_i` | `build_deterministic_equivalent`, variable `model.r[i]` | Conventional capacity reserved before the scenario is known. |
| Emergency reservation `y` | Variable `model.y` | Single emergency-option reservation in v1.0. |
| Scenario call-off `q_is` | Variable `model.q[i,s]` | Supplier call-off after availability is observed. |
| Emergency use `e_s` | Variable `model.e[s]` | Emergency-option call-off in scenario `s`. |
| Shortage `u_s` | Variable `model.u[s]` | Unmet fixed demand in scenario `s`. |
| Objective | `model.total_cost` | Reservation payments plus probability-weighted call-off and shortage costs. |
| Feasibility and independent objective reconstruction | `solve_deterministic_equivalent` | Checks bounds, capacities, demand balance and recomputed objective. |

## 3. M4 multi-hospital extension

Source: `src/medsource/multihospital.py`.

| Mathematical object | Code | Interpretation |
|---|---|---|
| Hospital set `H` | `MultiHospitalConfig.hospital_ids` | Stable hospital order. |
| Fixed demand `D_h` | `MultiHospitalConfig.hospital_demand[h]` | Positive, deterministic one-period demand. |
| Emergency site set `J` | `MultiHospitalConfig.emergency_site_ids` | Distinct emergency compounding sites. |
| Site capacity `K_j^E` | `emergency_site_capacity[j]` | Site-specific reservation upper bound; not pooled. |
| Supplier-hospital eligibility `g_ih` | `supplier_hospital_eligibility[i][h]` | Synthetic Boolean access matrix in the canonical fixture. |
| Site-hospital eligibility `e_jh` | `emergency_site_hospital_eligibility[j][h]` | Synthetic Boolean access matrix in the canonical fixture. |
| First-stage conventional reservation `r_i` | `model.r[i]` | Shared across all hospitals and scenarios. |
| First-stage site reservation `y_j` | `model.y[j]` | Separate reservation for each emergency site. |
| Supplier-to-hospital delivery `q_ihs` | `model.q[i,h,s]` | Zero when supplier `i` is ineligible for hospital `h`. |
| Site-to-hospital delivery `x_jhs` | `model.x[j,h,s]` | Zero when site `j` is ineligible for hospital `h`. |
| Hospital shortage `u_hs` | `model.u[h,s]` | Shortage by hospital and scenario. |
| Demand balance | `model.demand_balance` | Supplier deliveries + emergency output + shortage equal hospital demand. |
| Supplier capacity | `model.supplier_capacity` | Total conventional deliveries cannot exceed scenario availability times reservation. |
| Site capacity | `model.site_capacity` | Each site's total output cannot exceed that site's reservation. |
| Fairness threshold | `minimum_expected_worst_hospital_fill_rate` and `model.worst_hospital_fill_rate` | Expected scenario-wise minimum demand fill rate; an operational proxy, not Singh's fixed-population theorem-backed coverage model. |

## 4. M5 input and evidence boundary

Source: `src/medsource/data_contract.py`.

- `load_instance` validates the versioned JSON instance, data types, IDs, units, provenance and model-scope constraints.
- `build_model_inputs` adapts validated ID-keyed values into the existing `ModelConfig` and `MultiHospitalConfig` types.
- `canonical_m0` delegates to `build_scenario_bundle`; it does not reimplement the scenario process.
- `provided_joint_scenarios` consumes supplied joint vectors directly and does not reconstruct dependence from marginal probabilities.
- `load_joint_scenario_file` aligns values by supplier ID before converting to the solver's canonical order.
- `write_result_manifest` records file hashes, scenario metadata, model scope and provenance.

## 5. Frozen-model boundaries

The current accepted implementation is one finished-medicine placeholder product, one planning period, fixed positive demand per hospital, deterministic site reservation limits, and exogenous supplier-availability scenarios. Cost, capacity, demand and eligibility values in the canonical fixture are synthetic/assumption-based. No patient data, clinical compatibility evidence, observed supplier failure history, or validated compounding-site capacity is included.

The crosswalk is complete for the implemented v1.0/M0–M5 code. It does not assert that excluded features (inventory, expiry, random demand, site outages, clinical coverage, contracts, or coalition allocation) have been implemented.
