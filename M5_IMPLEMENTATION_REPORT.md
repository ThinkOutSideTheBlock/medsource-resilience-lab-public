# M5 Implementation Report

**Baseline:** M4 public-main commit `6f76a7b34e0d7916702bbc0b4701e95b8667e759`\
**Implementation branch:** `feat/m5-data-contract`\
**Schema:** 1.0

## Delivered

- `src/medsource/data_contract.py`: standard-library-only JSON validation, `ModelConfig` / `MultiHospitalConfig` adapter, canonical M0 scenario adapter, direct external joint-scenario ingestion, separate SHA-256 hashes for the instance and an attached external scenario file, and JSON result-manifest writer.
- `data/instances/canonical_m4.json`: explicit ID-keyed JSON representation of the accepted synthetic M4 fixture, including stable product and planning-period identifiers.
- `data/scenarios/example_joint_scenarios.json`: separate example of a provided joint distribution, including fractional supplier availability. It is intentionally synthetic and is not an empirical estimate.
- `tests/test_data_contract.py`: round-trip, 32-scenario parity, ID alignment, direct joint-scenario ingestion, validation failures, provenance checks, and manifest checks. The solver objective-parity test runs when Pyomo and HiGHS are available; otherwise it is skipped with an explicit reason.
- `verification/m5_data_contract_check.py`: end-to-end local acceptance runner, including objective parity and manifest creation.
- `M5_DATA_CONTRACT.md`: concrete schema and data-governance contract.

## Important modeling choices

1. The M5 adapter creates the existing M0 and M4 dataclasses. It does not edit `config.py`, `scenarios.py`, `model.py`, or `multihospital.py`.
2. `canonical_m0` delegates to `build_scenario_bundle`; there is one source of truth for the canonical scenario generator.
3. `provided_joint_scenarios` accepts a complete supplier-ID keyed availability vector per scenario. The vectors and probabilities are used directly; no independence or factorization assumption is added by the adapter.
4. Input IDs are joined by ID, not by implicit row position. The adapter then converts them into the ordered tuples expected by the current model.
5. Provenance status is evidence metadata, not a quality certificate. The included canonical fixture is explicitly marked synthetic or assumption-based.
6. The result manifest records input identity and execution metadata. It does not itself run a solver or certify empirical validity.

## Run

From the repository root, with the project environment active:

```bash
pytest -q
python verification/m5_data_contract_check.py
```

The second command requires the existing solver extra and an available HiGHS installation. It writes `outputs/m5/canonical_m4_manifest.json`.

## Acceptance expectations

- The canonical fixture should produce 32 scenarios with probability mass 1.0 and match the current M0 scenario tuple exactly.
- The JSON-based and direct-configuration M4 runs should have objective difference no greater than `1e-7`.
- The separate provided-scenario file should load exactly three supplied records, including the fractional availability row, without generating a distribution from marginals.
- The new tests must pass and the existing M0–M4 regression suite must remain unchanged.

## Limitations and M5.5 decision

The supplied data are synthetic. No real supplier observations, hospital demand, procurement prices, emergency compounding capacity, or lane-eligibility evidence are included. Therefore this milestone establishes an auditable **input contract**, not empirical readiness. A future empirical-readiness decision remains **not demonstrated** until appropriately sourced and reviewed operational evidence is available.
