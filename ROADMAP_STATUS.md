# MedSource Resilience Lab — Roadmap Status

**Updated:** 18 December 2026
**Public baseline:** M6, commit `df76cbf149c0b1b055bdf8261e2c90a8b6d74881`
**Current work branch:** `feat/m7-model-s`
**Scope rule:** Track A and Track B remain separate. The conditional cooperative extension stays closed.

## Delivered software milestones

| Milestone | Deliverable | Status |
|---|---|---|
| M0 | Primitive disruption enumeration and exact aggregation to 32 positive-probability joint supplier states | Accepted |
| M1 | Two-stage stochastic LP and independent SciPy comparison | Accepted |
| M2 | B1–B5 policy suite and common-scenario evaluation/metrics | Accepted |
| M3 | Edge cases, invariants, and HiGHS/CBC cross-solver validation | Accepted |
| M4 | One-period, one-product multi-hospital LP with site-indexed emergency capacity and an operational worst-hospital fill-rate constraint | Accepted for the stated synthetic scope |
| M5 | Versioned JSON input contract, direct joint-scenario ingestion, provenance, hashes, and result manifests | Accepted; 69 WSL tests passed and JSON/direct M4 objective difference was zero |
| M6 | Formal G1/G2 scope lock and Li & Tang base-model supplier response (Proposition 1) | Accepted; 88 WSL tests passed, Proposition 1 verification passed, compilation passed; merged to public `main` at `df76cbf` |
| M7 | Li & Tang complete-information Model S (Proposition 2) | Implementation and WSL tests passed: 123 total tests; final diff review/commit pending |

M4/M5 acceptance is a computational/software result. It is not empirical calibration, clinical validation, regulatory clearance, or operational qualification of any supplier or compounding site. M6–M7 are a mathematical/software reproduction of bounded parts of Li & Tang's base all-or-nothing model, not empirical validation of supplier behavior.

## Research gates

| Gate | Current status | Next action / exit condition |
|---|---|---|
| G0 — Literature closure | Open | Full-text mathematical extraction of Pathy & Rahimian (2023), Hou et al. (2017), Joshi & Luong (2024), Joshi & Luong (2025), and Chaturvedi & Martínez-de-Albéniz (2011). Until then, do not import their unverified constraints or propositions. |
| G0.5 — Li & Tang supplement | Source text retrieved; visual verification partially open | The uploaded extraction contains the Online Appendix proofs and textual AR/AC region definitions. Still inspect the original PDF images A.1/A.2, reconcile the apparent `AR4`/`AC4` label inconsistency, and check all boundary symbols before M8. |
| G0.6 — Westerink-Duijzer theorem extraction | Closed for current program | Reopen only if the cooperative extension is reconsidered. |
| G1 — Baseline freeze/crosswalk | Closed | Maintain `G1_BASELINE_CROSSWALK.md`; do not alter M0–M5 equations as part of Track B. |
| G2 — Track A scope lock | Closed for the bounded M4 benchmark | Keep the scope and evidence boundary in `G2_TRACK_A_SCOPE_LOCK.md`. A broader stochastic-demand/empirical model is a separate future specification. |
| G3 — Track A prototype | Accepted for bounded synthetic scope; broader research specification remains partial | M4 provides the multi-hospital sourcing/allocation LP and synthetic frontiers. Do not claim empirical readiness. Site-outage/random-demand extensions remain deferred until evidence and a separate model specification exist. |
| G4 — Track B exact reproduction | In progress: Proposition 1 implemented in M6; Model S implementation passed WSL execution checks in M7 | Complete final M7 code/diff review and commit. Then reconcile Appendix regions before implementing AR/AC; Section 7 follows only after source and numerical checks. Exit requires paper-to-code numerical agreement, not merely equation transcription. |
| G5 — Capacity-reservation/call-off extension | Research concept only | Derive timing, information, supplier reservation/effort/production best response, buyer problem, transfers, IC/IR, existence, boundedness and non-degeneracy before coding. Do not revive the degenerate `R > q` formulation. |
| G6 — Cooperative extension | Closed / not satisfied | No evidence currently establishes independent transferable hospital rights, feasible pooling, meaningful coalition exit, and a defensible TU/NTU value function. |
| G7 — Track integration | Not reached | Integrate only if a Track B contract variable maps explicitly and estimably to a Track A price, capacity, availability, or constraint. |

## Remaining M milestones

1. **M7 — Model S:** implementation and WSL execution checks passed (123 total repository tests, M6 regression, M7 smoke check, and compilation). Final source/diff review and commit are pending.
2. **M8 — Models AR and AC:** implement menu contracts, information rents, and channel-loss metrics only after the original Appendix figures A.1/A.2 and every AR/AC region boundary have been visually verified and reconciled.
3. **M9 — Section 7:** reproduce the Bayes-consistent information-value comparison. Retain the documented source discrepancy: the paper's printed lower bound for `lambda` uses `min`, while probability feasibility of the displayed conditional probabilities requires `max`. Do not silently change the published expression; document and test the adjudication.
4. **M10 — Reservation / call-off:** only after G4, derive and decide whether a non-degenerate reservation/call-off contract is worth pursuing. If no defensible option value exists, close G5 rather than invent one.

G0 literature extraction can proceed in parallel, but its unverified equations must not be inserted into M7–M10.

Track A can continue separately with a sensitivity/robustness runner using synthetic stress multipliers and alternative joint distributions. Such runs must remain labelled as synthetic stress tests, not empirically estimated intervals.

## Non-goals unless separately approved and evidenced

- No multi-period inventory/expiry, product substitution, batch/yield/production scheduling, or API network.
- No random hospital demand or stochastic emergency-site capacity in the current M4 model.
- No clinical-priority weights or Singh-theorem claims for the M4 fill-rate proxy.
- No contract, auction, mechanism-design, or cooperative-game layer inside the M4 LP.
- No empirical claims from synthetic JSON fixtures.
