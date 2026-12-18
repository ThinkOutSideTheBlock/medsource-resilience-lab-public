# MedSource Resilience Lab — Roadmap Status

**Updated:** 18 December 2026
**Public baseline:** M5, commit `02a117061ad2c15f727ca9512a23f8386fcd7201`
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
| M6 | Formal G1/G2 scope lock and Li & Tang base-model supplier response (Proposition 1) | This patch; local acceptance pending |

M4/M5 acceptance is a computational/software result. It is not empirical calibration, clinical validation, regulatory clearance, or operational qualification of any supplier or compounding site.

## Research gates still open

| Gate | Current status | Next action / exit condition |
|---|---|---|
| G0 — Literature closure | Open | Full-text mathematical extraction of Pathy & Rahimian (2023), Hou et al. (2017), Joshi & Luong (2024), Joshi & Luong (2025), and Chaturvedi & Martínez-de-Albéniz (2011). Until then, do not import their unverified constraints or propositions. |
| G0.5 — Li & Tang supplement | Partially closed | Retrieve the publisher supplement `deci70013-sup-0001-OnlineAppendix.pdf`; transcribe AR/AC region boundaries and figures A.1/A.2; complete region-specific numerical reproduction. |
| G0.6 — Westerink-Duijzer theorem extraction | Closed for current program | Reopen only if the cooperative extension is reconsidered. |
| G1 — Baseline freeze/crosswalk | Closed by this patch | Maintain `G1_BASELINE_CROSSWALK.md`; do not alter M0–M5 equations as part of Track B. |
| G2 — Track A scope lock | Closed for the bounded M4 benchmark by this patch | Keep the scope and evidence boundary in `G2_TRACK_A_SCOPE_LOCK.md`. A broader stochastic-demand/empirical model is a separate future specification. |
| G3 — Track A prototype | Accepted for bounded synthetic scope; broader research specification remains partial | M4 provides the multi-hospital sourcing/allocation LP and synthetic frontiers. Do not claim empirical readiness. Site-outage/random-demand extensions remain deferred until evidence and a separate model specification exist. |
| G4 — Track B exact reproduction | In progress: Proposition 1 implemented in M6 | Next reproduce Model S from the main article; then AR/AC and Section 7 only after the Appendix region definitions are available and reconciled. Exit requires paper-to-code numerical agreement, not merely equation transcription. |
| G5 — Capacity-reservation/call-off extension | Research concept only | Derive timing, information, supplier reservation/effort/production best response, buyer problem, transfers, IC/IR, existence, boundedness and non-degeneracy before coding. Do not revive the degenerate `R > q` formulation. |
| G6 — Cooperative extension | Closed / not satisfied | No evidence currently establishes independent transferable hospital rights, feasible pooling, meaningful coalition exit, and a defensible TU/NTU value function. |
| G7 — Track integration | Not reached | Integrate only if a Track B contract variable maps explicitly and estimably to a Track A price, capacity, availability, or constraint. |

## Next implementation sequence

1. **M6 (this patch):** G1/G2 documentation plus Proposition 1 supplier response from Li & Tang's base all-or-nothing model.
2. **M7:** Model S complete-information benchmark. Implement the paper's alternatives and region table only after the figure/table is transcribed into machine-checkable conditions.
3. **M8:** AR and AC menus, information rents, and channel-loss metrics. This is gated on the online Appendix and verified AR/AC partitions.
4. **M9:** Section 7 Bayes-consistent information-value comparison, including the probability-feasible `max` lower bound for `lambda`; document that the published article prints `min` at that endpoint.
5. **M10:** only after G4, derive and decide whether a non-degenerate reservation/call-off contract is worth pursuing. If no defensible option value exists, close G5 rather than invent one.

Track A can continue separately with a sensitivity/robustness runner using synthetic stress multipliers and alternative joint distributions. Such runs must remain labelled as synthetic stress tests, not empirically estimated intervals.

## Non-goals unless separately approved and evidenced

- No multi-period inventory/expiry, product substitution, batch/yield/production scheduling, or API network.
- No random hospital demand or stochastic emergency-site capacity in the current M4 model.
- No clinical-priority weights or Singh-theorem claims for the M4 fill-rate proxy.
- No contract, auction, mechanism-design, or cooperative-game layer inside the M4 LP.
- No empirical claims from synthetic JSON fixtures.
