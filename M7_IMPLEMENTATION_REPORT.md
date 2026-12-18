# M7 Implementation Report — Model S

**Status:** WSL integration checks passed; final diff review and commit are pending.
**Target baseline:** public `main` at `df76cbf149c0b1b055bdf8261e2c90a8b6d74881`.
**Branch:** `feat/m7-model-s`.
**Scope:** Li & Tang, Section 4, Equations (2)–(3), Proposition 2 and Figure 2; Online Appendix proof of Proposition 2.

## Delivered

- `src/medsource/model_s.py`: standard-library closed-form Model S classifier, boundary handling, set-valued contract families, binding supplier participation, buyer-profit recomputation, and reuse of the accepted M6 supplier best response.
- `tests/test_model_s.py`: golden cases, boundary ties, just-below/above classification, contract-family checks, input validation, direct M6 response verification, and an independently coded P11/P12/P2 oracle on a deterministic parameter grid.
- `verification/model_s_check.py`: executable smoke check for representative regions and the crossover tie.
- `M7_MODEL_S_SPECIFICATION.md` and `M7_ACCEPTANCE_TEST_PLAN.md`: revised to document the implementation and numerical safeguards.
- `M7_SOURCE_CROSSWALK.md`: source-to-code traceability for the Model S implementation.

## Mathematical behavior

The implementation returns all optimal region labels under its documented deterministic supplier tie convention. It preserves the paper's set-valued penalty choices rather than inventing a unique penalty:

- S1: `p >= max(l1, l2)` with `X = s + c + p * (1 - theta * (1 + delta))`.
- S2: `s/theta <= p <= l1` with `X = s + p * (1 - theta)`; the representative penalty is the interval midpoint so the M6 weak effort-indifference tie does not induce effort.
- S3: no trade, `X=q=0`, no penalty.

The named boundaries are `l1 = c/(delta*theta)` and `l2 = (s+c)/((1+delta)*theta)`. `s/theta` is retained as the no-effort profitability threshold and is not renamed `l3`.

The implementation recomputes buyer profit from Equation (3) using `medsource.li_tang.supplier_best_response`. Trade-contract representatives are internally checked to induce the intended supplier action and bind supplier IR.

## Floating-point representative safeguard

The exact S1 penalty-family lower bound remains `max(l1, l2)`. At that mathematical weak-effort-indifference point, multiplication can occasionally round the M6 comparison one ULP against effort. M7 then shifts only the representative penalty by a negligible numerical guard into the same optimal half-line. The reported family lower bound and the paper's contract family are unchanged. M6 source and tie policy are not modified.

## WSL acceptance performed by the user

On branch `feat/m7-model-s`, based at `df76cbf149c0b1b055bdf8261e2c90a8b6d74881`:

- Full repository suite: **123 passed in 3.02s**; exit code 0.
- Existing M6 `verification/li_tang_prop1_check.py`: **PASS**; exit code 0.
- M7 `verification/model_s_check.py`: **PASS**; exit code 0.
- `python -m compileall -q src tests verification`: **PASS**; exit code 0.
- M6 source/test protection check: **PASS**; exit code 0.

The independent deterministic P11/P12/P2 oracle also checked **567 parameter/value combinations** in the isolated preflight workspace. This preflight was additional to, not a substitute for, the user's full WSL test run.

## Protected scope

No M0–M6 source or test file, Track A equation, solver dependency, or model equation is changed by M7. No runtime dependency is added. Models AR/AC, partial disruptions, continuous effort, Section 7, and reservation/call-off are excluded.

## Remaining gate before M7 acceptance

The implementation has passed its WSL execution checks. Review the complete staged diff, including the new untracked files, and ensure only the intended M7 deliverables plus this report/roadmap update are included. Do not push or merge until the user has reviewed the diff and the commit is approved.
