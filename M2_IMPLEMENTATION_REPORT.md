# M2 Implementation Report

**Milestone:** M2 — five policy runners and common metrics engine
**Status:** **PASS** — target WSL execution and independent-reference agreement completed
**Specification:** `SPECIFICATION_v1.0_FINAL.md` (frozen)
**Implementation branch:** `feat/m2-policy-metrics`

## 1. Execution evidence

Target environment reported by the project owner:

- CPython `3.13.5` on Linux/WSL
- pytest `9.2.0`
- Pyomo with the HiGHS solver interface
- Full test command: `pytest -v`
- Result: **27 passed in 1.65 seconds; zero failures; zero skips**

The full suite included the M0 scenario/configuration tests, M1 model/reference tests, and six M2 policy/output tests. The M2 policy integration test compared all five first-stage reservation plans and all defined metrics against `verification/canonical_reference_results.json` with absolute tolerance `1e-7`.

## 2. Implemented components

- `src/medsource/policies.py`: exact definitions of B1–B5, first-stage policy optimization, one batched separable common-recourse LP, metric calculation, and JSON/CSV exports.
- `src/medsource/model.py`: optional minimum regional reservation constraints used by B3; existing M1 model API remains backward-compatible.
- `src/medsource/cli.py`: command-line runner (`python -m medsource.cli`).
- `tests/test_policies.py`: policy protocol, geographic-rule validation, independent-reference comparisons, metrics identities, and output-file checks.
- `verification/reference_lp_reproduction.py`: independently implemented closed-form scenario probabilities and SciPy deterministic-equivalent LP, with extended cost, service, and portfolio metrics.
- `verification/canonical_reference_results.json`: refreshed independent reference metrics.

## 3. Policy protocol

| Policy | First-stage information/rule | Emergency option |
|---|---|---|
| B1 — Nominal cost-led | All suppliers nominally available | Disabled |
| B2 — Mean-availability EV | Fractional mean availability coefficients | Enabled |
| B3 — Geographic rule | Nominal availability; at least 20% of demand-equivalent reservation in each region | Disabled |
| B4 — Stochastic without emergency | Full 32-state true distribution | Disabled |
| B5 — Full stochastic | Full 32-state true distribution | Enabled |

Each policy's first-stage decision is fixed before evaluation. All five plans are evaluated against the same positive-probability true availability scenarios, with identical recourse constraints and cost accounting. The common-recourse problem is a separable LP containing every policy/scenario block. Because no decisions or constraints link different blocks, minimizing its sum of probability-weighted block costs is mathematically equivalent to optimizing each policy-scenario recourse problem separately.

## 4. WSL policy results

The owner ran:

```bash
python -m medsource.cli --output outputs/m2
```

The CLI reported 32 true availability scenarios and the following results (synthetic normalized cost units):

| Policy | Expected total cost | Fill rate | Worst-case total cost |
|---|---:|---:|---:|
| B1 — Nominal cost-led | 147.220400 | 85.9686% | 573.600000 |
| B2 — Mean-availability EV | 134.918158 | 88.9629% | 575.969862 |
| B3 — Geographic rule | 145.218960 | 86.4474% | 573.680000 |
| B4 — Stochastic without emergency | 107.433137 | 97.1960% | 587.845000 |
| B5 — Full stochastic | **103.403320** | **99.0187%** | **502.875000** |

Value metrics:

- `RP = 103.40331972614399`
- `RP_no_emergency = 107.43313728908159`
- `EEV = 134.91815821180083`
- `VSS = 31.51483848565684`
- `VoE = 4.029817562937595`

The independent reference script was also rerun by the owner. It reported 128 primitive event combinations, 32 positive-probability availability vectors, and total probability mass `0.9999999999999999`.

### First-stage decisions

| Policy | Supplier reservations `(S1,S2,S3,S4,S5)` | Emergency capacity `y` |
|---|---|---:|
| B1 | `(10, 0, 30, 0, 30)` | 0 |
| B2 | `(20.772099, 0, 30, 0, 30)` | 0 |
| B3 | `(14, 0, 30, 0, 26)` | 0 |
| B4 | `(30, 25, 30, 10, 30)` | 0 |
| B5 | `(30, 25, 30, 0, 25)` | 15 |

## 5. Metrics and output artifacts

The engine calculates first-stage reservation cost, expected supplier call-off cost, expected emergency variable cost, expected shortage penalty, expected total cost, worst-case total cost, expected shortage units, volume fill rate, shortage-scenario probability, worst-case shortage, expected emergency usage, expected supplier call-off units, supplier reservation HHI, regional reservation HHI, European reserved-capacity share, expected European supplier call-off share, VSS, and value of emergency. Undefined shares/HHI are emitted as JSON `null` when their denominator is zero. For zero demand, fill rate is `null`.

The CLI generated the following files under the ignored local output directory `outputs/m2/`:

- `policy_suite.json`
- `policy_metrics.csv`
- `policy_decisions.csv`
- `policy_scenario_results.csv`

These outputs are reproducible and intentionally not committed as machine-local run artifacts; the canonical synthetic reference is tracked under `verification/`.

## 6. Interpretation and limitations

In this canonical synthetic fixture, B4 has a lower expected cost than deterministic baselines but a worse worst-case cost (`587.845`) than B1 (`573.600`). B5 reduces the worst-case cost to `502.875`. This illustrates a trade-off in this parameterization; it is not a general dominance result.

All inputs remain synthetic and normalized. The model does not estimate real pharmaceutical costs or reliability, does not model information asymmetry or supplier effort, and does not design contracts or simulate API/compounding operations.

The SciPy reference uses a separately implemented scenario-probability calculation and deterministic-equivalent LP, but shares `CANONICAL_CONFIG` to keep one authoritative synthetic input set. Both SciPy `linprog` and the Pyomo production model currently use the HiGHS solver family. A cross-solver-family comparison using CBC or GLPK remains an M3 task.

## 7. Acceptance gate

All M2 acceptance conditions passed in the owner-reported target WSL run:

1. All 27 tests executed and passed with no skips.
2. All five first-stage reservation decisions and all defined metrics matched the independent reference within `1e-7`.
3. VSS and value of emergency were positive and matched reference values.
4. B3 met the 14-unit minimum reservation in each region.
5. Every policy was evaluated over the same 32 true scenarios with common recourse constraints and accounting.
6. JSON and all three CSV exports were created and validated by tests.

**M2 is accepted.** No GitHub commit or push is implied by this report; the owner controls staging, commit, push, and pull-request actions.
