# Contributing and development workflow

MedSource is maintained as a small, test-first applied-OR project. The v1.0 model scope is frozen in `SPECIFICATION_v1.0_FINAL.md`.

## Branch policy

- `main` contains the latest milestone that has passed its acceptance gate.
- Work on the next milestone in a short-lived branch, e.g. `feat/m2-policy-metrics`.
- For this owner-maintained repository, merge an accepted milestone branch into `main` with a fast-forward merge after local tests and GitHub Actions pass; pull requests are not required.
- Do not force-push shared milestone branches or rewrite the published history.
- Do not create a release tag until M4 has passed and the repository owner approves the release.

## Local verification

```bash
python -m pip install -e ".[solver,test,validation]"
pytest -v
python verification/reference_lp_reproduction.py
# M3: install CBC, then run the independent cross-solver check
sudo apt-get install --yes coinor-cbc
MEDSOURCE_CROSS_SOLVER=cbc MEDSOURCE_CROSS_SOLVER_REQUIRED=1 pytest -m cross_solver -v
python verification/cross_solver_check.py --solver cbc
```

A milestone is not complete because a solver returns `optimal`; the implementation must also pass its independent feasibility, objective-reconstruction, and metric checks.

## Scope control

Only mathematical defects, failed acceptance tests, contract-economics inconsistencies, or material prior-art corrections can reopen the v1.0 specification. Other ideas belong in a future-work issue.
