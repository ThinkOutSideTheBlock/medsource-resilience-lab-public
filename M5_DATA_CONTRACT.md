# M5 — Operational Data & Scenario Governance

**Version:** 1.0\
**Baseline:** public `main` at M4 commit `6f76a7b34e0d7916702bbc0b4701e95b8667e759`\
**Status:** frozen input contract for the M5 implementation

## Purpose and boundary

M5 adds a versioned, auditable input boundary around the existing one-product, one-period M4 model. It does not change the M4 optimization equations, objective, recourse structure, or fairness metric. It does not add a solver dependency: JSON parsing, schema checks, hashing, and result-manifest generation use the Python standard library.

The implemented schema version is `1.0`. Unknown keys are rejected rather than silently ignored. Numeric fields must be JSON numbers; booleans and numeric strings are not accepted as numbers.

## Top-level instance structure

A complete instance contains exactly these top-level keys:

```json
{
  "schema_version": "1.0",
  "instance_id": "canonical_m4",
  "metadata": {
    "title": "...",
    "description": "...",
    "classification": "synthetic_benchmark"
  },
  "units": {
    "quantity_unit": "normalized_demand_unit",
    "cost_unit": "normalized_cost_unit",
    "currency_code": null
  },
  "product": {
    "product_id": "PRODUCT_1",
    "description": "Synthetic finished-medicine product placeholder"
  },
  "planning_period": {
    "period_id": "PERIOD_1",
    "start_date": null,
    "end_date": null
  },
  "base_model": {},
  "multi_hospital": {},
  "scenario_source": {},
  "provenance": []
}
```


### `product` and `planning_period`

`product` requires a stable `product_id` and a description. The current fixture uses a synthetic finished-medicine placeholder; it does not identify a real drug, molecule, brand, formulation, API, or clinical product. `planning_period` requires a stable `period_id` plus `start_date` and `end_date`. The date fields must both be null for an undated synthetic benchmark or both be valid ISO-8601 calendar dates (`YYYY-MM-DD`) with the start no later than the end. These fields are retained for input traceability; the optimizer remains one-product and one-period.

### `base_model`

`regions` is an ordered array of `{region_id, outage_probability}` records. `suppliers` is an ordered array of records with `supplier_id`, `region_id`, `european_flag`, `capacity`, `p_local_survival`, `reservation_fee_base`, and `calloff_cost_base`.

The remaining required scalar fields are `demand`, `emergency_capacity`, `emergency_reservation_fee`, `emergency_calloff_cost`, `shortage_penalty`, and `european_premium`. Supplier/region IDs must be unique, every supplier must reference a configured region, and every configured region must contain a supplier. The base demand must reconcile to the sum of hospital demands.

The supplier array order is the canonical model order. Other input files may use a different order only where values are keyed by supplier ID and the adapter explicitly reorders them.

### `multi_hospital`

`hospitals` contains `{hospital_id, demand}` records. Every hospital demand must be positive, hospital IDs must be unique, and their sum must equal `base_model.demand`.

`supplier_hospital_eligibility` contains one row per supplier:

```json
{"supplier_id": "S1", "eligible_hospital_ids": ["H1", "H2"]}
```

The rows must account for every supplier exactly once. An empty eligible-hospital list is valid and means that supplier cannot serve any hospital in the modeled instance. Eligibility is a model input, not a verified clinical, regulatory, quality, stability, transportation, or liability determination.

`emergency_sites` contains one or more records with `site_id`, `capacity`, `reservation_fee`, `calloff_cost`, and `eligible_hospital_ids`. Site IDs must be unique. Capacities and costs must be finite and non-negative. Emergency-site capacity is site-specific; it is not pooled across sites.

### `scenario_source`

Exactly two sources are supported.

**`canonical_m0`** requires only `type` and `description`. The adapter calls the existing M0 generator using the validated `base_model` parameters and converts the resulting positive-probability joint states to the solver-facing `ScenarioInput` objects. It does not duplicate or reimplement M0.

**`provided_joint_scenarios`** requires `type`, `description`, and a non-empty `scenarios` array. Each record contains:

```json
{
  "scenario_id": "J01",
  "probability": 0.4,
  "availability_by_supplier": {
    "S1": 1.0,
    "S2": 0.0,
    "S3": 0.75,
    "S4": 1.0,
    "S5": 0.0
  }
}
```

Scenario IDs must be unique. Probabilities must be finite, strictly positive, and sum to one within `1e-10`. Each scenario must contain exactly the configured supplier IDs. Availability must be finite and lie in `[0, 1]`; fractional availability is supported by the existing model interface. These supplied joint scenarios are consumed as supplied. The adapter does **not** factorize them, reconstruct them from marginal reliabilities, or infer dependence from incomplete data.

A standalone external scenario file uses `{schema_version, supplier_ids, scenario_source}`. Its `scenario_source.type` must be `provided_joint_scenarios`. Its supplier-ID set must exactly match the instance; mapping values are then ordered to the instance supplier order. `load_joint_scenario_file` validates and returns these records. `with_joint_scenario_file(instance, path)` attaches them to a validated instance and records the external file's SHA-256 separately from the instance-file hash.

### `provenance`

Every provenance record contains:

- `field_path`: unique dotted path identifying the covered input group;
- `status`: one of `synthetic`, `observed`, `published`, `estimated`, or `assumption`;
- `source` and optional `reference`;
- `observation_start` and `observation_end` as valid `YYYY-MM-DD` dates (both required and ordered for `observed` status);
- `unit`, `aggregation`, and `method`;
- optional `value_range` as `[minimum, maximum]`;
- `review_status`: `not_reviewed`, `reviewed`, or `verified`;
- free-text `notes`.

At minimum, provenance must cover `base_model`, `multi_hospital`, and `scenario_source`. Published evidence requires a reference. A provenance label does not itself verify the evidence; the record must state what the evidence is and how the value was derived.

## Unit and data rules

All quantities and costs must use the declared units consistently. `currency_code` is `null` for normalized non-currency costs; do not imply a currency conversion where none exists. If currency values are introduced in a future instance, their currency and valuation date must be explicit.

Do not include patient-level or otherwise identifiable health information. No patient records, patient forecasts, or clinical attributes are needed by the current model.

Marginal supplier availability/reliability alone does not identify a joint-scenario distribution. Empirical joint scenarios require a common time basis, a defined availability measure (including partial-delivery treatment), aligned supplier observations, consistent region assignments, explicit missing-data treatment, and a defensible probability-estimation procedure. Uncertainty around rare events must not be hidden by a single point estimate.

A Boolean eligibility value requires operational evidence covering at least product compatibility, regulatory permission, quality assurance and batch release, stability/beyond-use dating, transportation and turnaround, and liability. A site's firm capacity requires evidence that staffing, equipment, inputs, and the planning horizon support the committed amount.

## Explicit exclusions

This version does not model random demand, multiple products, multiple planning periods, inventory or shelf life, batches, yields, active pharmaceutical ingredient supply, transport costs or routes, site outages, uncertain site capacity, production scheduling, or contract design. Those are model extensions, not fields to be smuggled into the existing data adapter.

## Acceptance criteria

1. `canonical_m4.json` loads into the existing `ModelConfig` and `MultiHospitalConfig` without changing their values.
2. The canonical source returns the same 32 positive-probability scenarios, IDs, vectors, and probabilities as the current M0 generator.
3. The canonical JSON and direct M4 configuration produce the same objective within `1e-7` under the same solver.
4. A provided joint-scenario file is consumed record-for-record; IDs, supplier alignment, availability bounds, unique names, and probability mass are checked.
5. Malformed schemas, duplicate IDs, missing supplier rows, invalid numeric values, incomplete provenance, and non-unit probability mass are rejected.
6. A result manifest records the exact input-file SHA-256, scenario source/count/probability mass, model scope, units, provenance records, execution metadata, and supplied metrics.
7. Existing M0–M4 tests and validation artifacts remain unchanged and continue to pass.

## Implementation sequence

- M5.0: freeze this schema and its boundaries.
- M5.1: add the canonical versioned JSON instance.
- M5.2: add the standard-library validator and adapter.
- M5.3: add the external joint-scenario file format and direct ingestion checks.
- M5.4: add the provenance-aware result manifest.
- M5.5: make an empirical-readiness decision; do not describe synthetic fixtures as observed data.
