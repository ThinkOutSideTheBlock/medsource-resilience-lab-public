# MedSource M4 — Acceptance Report

**Status:** PASS — synthetic computational prototype, structural checks completed 18 December 2026.\
**Branch:** `feat/m4-multihospital`\
**Repository target:** `ThinkOutSideTheBlock/medsource-resilience-lab-public` (`origin`)\
**Private remote:** retained separately as `private`; no private-repository writes performed.\
**Release state:** not committed or pushed at the time of this report.

## 1. Scope accepted

M4 adds a separate multi-hospital two-stage stochastic LP while preserving the frozen v1.0 implementation. It reuses the v1.0 conventional supplier configuration and the existing 32 positive-probability supplier-availability scenarios. It adds:

- multiple hospitals with positive, fixed, one-period demand;
- supplier-to-hospital delivery variables;
- hospital-specific shortage variables;
- site-indexed emergency reservations and site-to-hospital recourse allocations;
- explicit supplier–hospital and emergency-site–hospital eligibility matrices;
- an optional expected scenario-wise worst-hospital fill-rate threshold.

The fairness measure is an operational fill-rate proxy, not Singh's fixed-population coverage model. No clinical fairness theorem or clinical-priority claim is made.

## 2. Validation evidence supplied by the target WSL run

| Check | Result |
|---|---:|
| Python compilation (`compileall`) | PASS |
| Complete test suite | **50 passed, 0 failed, 0 skipped** |
| Dedicated two-site test | **1 passed, 11 deselected** |
| M0 availability scenarios used by stochastic M4 tests | 32 |
| Public branch check | PASS — `feat/m4-multihospital` |
| Public remote check | PASS — `origin` points to `medsource-resilience-lab-public.git` |
| Worktree before staging | M4 files untracked; no tracked v1.0 files modified |

The complete suite contains the 38 accepted v1.0 tests plus 12 M4 tests.

## 3. M4 test coverage

### 3.1 Baseline recovery

The one-hospital configuration uses total demand 70, one emergency site with the v1.0 emergency parameters, all lanes eligible, and the original 32 scenarios. The test compares objective, conventional reservations, emergency reservation, scenario call-offs, emergency usage, and shortages to the v1.0 solution within `1e-7`.

### 3.2 Multi-hospital feasibility and eligibility

Tests check per-hospital demand balance, supplier reservations, supplier availability constraints, site reservation limits, zero flow on ineligible supplier/site lanes, and input validation for dimensions, Boolean eligibility, positive demand, and fairness thresholds.

### 3.3 Cost–fill-rate stress frontiers

Two deliberately synthetic restricted-access fixtures are included:

- deterministic asymmetric eligibility, with analytical cost increase `56.25 * tau`;
- stochastic asymmetric eligibility using the unchanged 32-scenario M0 distribution, with joint availability `P(S2,S3,S4)=0.756821072` and expected-cost values checked against the analytical expression.

The WSL output supplied for the stochastic case reports:

| Target expected worst-hospital fill | Expected total cost |
|---:|---:|
| 0.000000 | 290.800400 |
| 0.189205268 | 301.8231634 |
| 0.378410536 | 312.8459268 |
| 0.567615804 | 323.8686902 |
| 0.756821072 | 334.8914536 |

The maximum attainable expected scenario-wise minimum fill rate is below one in this fixture because all three dedicated suppliers must be simultaneously available for the scenario-wise minimum to be positive.

### 3.4 Two independent emergency sites

The two-site test uses three hospitals with demand `(10, 10, 10)` and two firm emergency sites:

| Site | Capacity | Eligible hospitals | Reservation fee | Call-off cost |
|---|---:|---|---:|---:|
| E1 | 7 | H1 only | 0.20 | 1.00 |
| E2 | 5 | H2 and H3 | 0.30 | 1.20 |

All conventional lanes are disabled in this fixture to isolate the emergency-site layer. The accepted WSL test verifies reservations `(7, 5)`, independent site capacity limits, eligibility, and hospital demand balances in every one of the 32 retained scenarios. The expected objective is:

`7 * (0.20 + 1.00) + 5 * (0.30 + 1.20) + 18 * 8.00 = 159.9`.

The test intentionally does not force a particular split of E2's five units between H2 and H3 because those lanes have identical unit economics.

## 4. Code review summary

The new model is isolated in `src/medsource/multihospital.py`; the v1.0 model, scenario engine, policies, and prior validation suite are not replaced. The M4 solver routine reconstructs expected cost from the returned primal solution and checks supplier/site capacities, eligibility, and demand balance before returning the solution.

The two-site test establishes algebraic support for multiple site-indexed capacity limits. It does not establish physical substitutability or operational transferability between real sterile-compounding facilities.

## 5. Limitations — do not overclaim

This acceptance is limited to a synthetic computational prototype. It does not establish:

- empirical calibration of supplier costs, hospital demand, eligibility, or compounding capacity;
- clinical fairness or priority weighting;
- pharmaceutical compatibility, batch identity, stability, release, quality assurance, chain-of-custody, liability, transportation, or turnaround feasibility;
- emergency-site outage risk or uncertain site capacity;
- random demand, multiple products, multiple periods, inventory, expiry, or production scheduling;
- supplier strategic behavior, private information, contracts, or cooperative-game allocation.

All M4 stress cases must remain labelled synthetic. The fill-rate frontier must not be described as a Singh-theorem result.

## 6. Repository and release state

At the final pre-commit review:

- current branch was `feat/m4-multihospital`;
- `origin` pointed to `medsource-resilience-lab-public.git`;
- `private` remained a separate remote pointing to the private repository;
- the nine intended M4 files were staged as additions;
- `git diff --cached --check` completed without errors after correcting Markdown trailing whitespace;
- no commit or push had been made;
- the staged file list contained only M4 documentation, the new M4 model module, its tests, and its verification scripts; no tracked v1.0 / M0–M3 source or evidence files were modified.

The staged diff must still receive a final line-by-line review before commit. Do not push to the private remote. Keep public `main` unchanged and use a pull request from `feat/m4-multihospital` after review.

## 7. Acceptance decision

**M4 prototype: PASS for the stated synthetic scope and tested configurations.**

The result is sufficient to stop adding more similar stress tests and move to final staged-diff review and documentation. It is not an empirical validation, a clinical allocation recommendation, a novelty claim, or a claim that the system is ready for real pharmaceutical deployment.
