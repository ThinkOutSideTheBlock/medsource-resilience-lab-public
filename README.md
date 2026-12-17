# MedSource Resilience Lab

**Status:** v1.0 specification frozen; M0–M3 accepted in WSL (CPython 3.13.5; 38 tests passed with no skips).

MedSource is a small, reproducible applied-OR decision model for supplier capacity reservations and a pre-contracted emergency compounding-capacity option under supplier-local failures and geographically shared regional outages.

It is a computational portfolio artifact, not a Q1-paper project or a novelty claim. Its scope is one bounded two-stage stochastic LP problem. Inputs are synthetic and normalized; the model is not empirically calibrated to pharmaceutical procurement.

## Current milestone

- **Specification:** `SPECIFICATION_v1.0_FINAL.md`
- **M0:** primitive event enumeration and exact aggregation from 128 primitive combinations to 32 canonical availability vectors.
- **M0 tests:** probability mass, primitive-to-aggregate mapping, closed-form aggregate probabilities, marginal availability, within-region covariance, cross-region independence, degenerate no-disruption case, and input validation.
- **M1 passed:** Pyomo/HiGHS full-stochastic and no-emergency objectives match the separately formulated SciPy reference within `1e-7`; all 21 tests pass in the target WSL environment.
- **M2 passed:** B1–B5 policy runners, a separable common-recourse LP evaluated over the same 32 true scenarios, full cost/service/concentration metrics, and JSON/CSV exports. All five policy decisions and defined metrics match the independent SciPy reference within `1e-7`; all 27 tests passed in WSL with no skips.
- **M3 passed:** deterministic edge-case tests, monotonicity checks, stressed-parameter invariants, and required HiGHS/CBC cross-solver comparison. WSL acceptance: 38 tests passed with no skips; cross-solver report records `validation: PASS` and maximum absolute compared-metric difference `1.65081985415e-7` (cost/value tolerance `5e-7`; service tolerance `1e-7`).

## Local setup

Python `>=3.11,<3.14` is the declared support range. M0 and M1 were executed in the target WSL environment on CPython 3.13.5 with Pyomo/HiGHS; M1's full-stochastic and no-emergency integration checks passed.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[test]'
```

M0 itself uses only the Python standard library. Install all extras to run the full Pyomo/HiGHS and independent SciPy verification suite:

```bash
python -m pip install -e '.[solver,test,validation]'
```

The M0 package itself has no runtime dependency beyond the Python standard library. The solver and SciPy packages are optional extras.

The M1 acceptance run collected **21 tests and passed all 21**, including both Pyomo/HiGHS integration tests. M2 added six tests, including policy/reference comparisons, metric accounting identities, geographic-rule constraints, and output-file checks. The target WSL M2 acceptance run collected **27 tests and passed all 27 with no skips**. See `M1_IMPLEMENTATION_REPORT.md` and `M2_IMPLEMENTATION_REPORT.md` for milestone evidence.

Run the current tests:

```bash
pytest -v
```

Run the five-policy comparison after installing the solver and validation extras:

```bash
python -m medsource.cli --output outputs/m2
```

The M2 runner solves each policy's first-stage decision, then evaluates all five fixed plans using the same true-scenario recourse LP. It writes one JSON result, a policy-metrics CSV, a first-stage decisions CSV, and a scenario-level evaluation CSV.

## Design boundary

The base model assumes known conditional local supplier reliability, independent primitive regional/local events, a firm emergency compounding option, and deterministic demand. It does not design contracts, model private supplier information or effort, allocate capacity among hospitals, or simulate API inventories/compounding operations.


## Verification boundary and current managerial insight

The SciPy reference LP uses a separately implemented closed-form availability distribution and does not import the production M0 scenario generator. It intentionally shares `CANONICAL_CONFIG` as the single source of synthetic parameter values. It is independent at the scenario-derivation and optimization-formulation layers, but not an independently transcribed input dataset. The Pyomo M1 and M2 results have been checked against this reference in WSL within `1e-7`. M3 additionally compares the five-policy outputs from Pyomo/HiGHS and Pyomo/CBC. The observed CBC/Pyomo shell-path precision difference for B2 cost-derived metrics is handled by a narrowly scoped `5e-7` absolute tolerance; service metrics retain `1e-7`. Independent primal-feasibility and objective-reconstruction checks remain separate and unchanged.

The canonical fixture also illustrates a risk trade-off: B4 (stochastic sourcing without emergency capacity) has a lower expected cost than deterministic baselines but a worse worst-case cost (`587.845`) than B1 (`573.600`). B5 reduces the worst-case cost to `502.875` in this synthetic instance. This is a result of the chosen fixture, not a general dominance claim.


## GitHub development workflow

This repository contains the accepted v1.0 source snapshot. Development-only branches and internal working artifacts are not included. Package version metadata is maintained in `pyproject.toml`.

## M3 validation (accepted)

M3 adds edge-case and monotonicity tests plus a dedicated GitHub Actions job that installs CBC and compares the five-policy outputs against HiGHS. In the target WSL environment, CBC 2.10.11 ran successfully. The cross-solver check reported `validation: PASS`, with maximum absolute compared-metric difference `1.65081985415e-7`. Cost/value metrics use `5e-7` absolute tolerance and service metrics use `1e-7`; independent primal-feasibility and objective-reconstruction checks are not relaxed. The complete acceptance run was `38 passed` with no skips. To reproduce the cross-solver check:

```bash
sudo apt-get update
sudo apt-get install --yes coinor-cbc
MEDSOURCE_CROSS_SOLVER=cbc MEDSOURCE_CROSS_SOLVER_REQUIRED=1 pytest -m cross_solver -v
python verification/cross_solver_check.py --solver cbc
```

See `M3_VALIDATION_PLAN.md` and `M3_IMPLEMENTATION_REPORT.md` for the acceptance protocol and WSL evidence. The detailed local comparison JSON is written to the ignored `outputs/m3/cross_solver_results.json`; rerun the command above to regenerate it.
