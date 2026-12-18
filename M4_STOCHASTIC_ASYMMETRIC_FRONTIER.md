# M4 Stochastic Asymmetric-Eligibility Frontier — Analytical Reference

**Status:** Implemented as a synthetic stress fixture using the original 32 M0 availability scenarios. WSL solver execution is the acceptance authority.

## Purpose

The deterministic asymmetric test established that destination eligibility and a high-cost dedicated supplier can create a non-flat cost/fill frontier. This second test asks whether that conclusion persists when the original regional/local availability uncertainty is restored.

## Synthetic structure

- H1 demand 30; only S3 can serve it.
- H2 demand 25; only S2 can serve it.
- H3 demand 15; only S4 can serve it.
- S1 and S5 have zero capacity; emergency capacity is zero.
- S2 call-off cost is 10, S3 is 0.88, S4 is 1.20; reservation fees are 0.25, 0.18, 0.27.
- Shortage penalty is 8; European premium is zero.
- All 32 positive-probability M0 scenarios are retained; no independent-supplier approximation is introduced.

## Analytical checks

S2 is in Region A; S3 and S4 share Region B. Therefore:

\[
P_{joint}=P(S2,S3,S4\text{ available})
=(1-0.06)(0.94)(1-0.08)(0.95)(0.98)
=0.756821072.
\]

The cost-only solution reserves S3=30 and S4=15, but does not reserve S2. Its expected objective is 290.800400. A positive expected worst-hospital fill can occur only when all three dedicated suppliers are simultaneously available. For target \(\tau\in[0,P_{joint}]\), the required S2 reservation is:

\[
r_2=25\tau/P_{joint}.
\]

In scenarios where H1 or H3 is unavailable, an S2 call-off does not improve the scenario-wise minimum fill; since S2's call-off cost exceeds the shortage penalty, the cost-minimizing recourse does not call it off in those states. In joint-availability scenarios it is called off to satisfy the fairness threshold. The incremental expected cost per reserved S2 unit is \(0.25+P_{joint}(10-8)\). Hence:

\[
C(\tau)=290.800400+25\left(\frac{0.25}{P_{joint}}+2\right)\tau.
\]

Reference outputs for fractions of the maximum feasible target:

| Fraction of maximum | Target / achieved expected worst fill | Expected cost | H2 expected fill | S2 reservation |
|---:|---:|---:|---:|---:|
| 0.00 | 0.000000000 | 290.800400 | 0.000000000 | 0.00 |
| 0.25 | 0.189205268 | 301.823163 | 0.189205268 | 6.25 |
| 0.50 | 0.378410536 | 312.845927 | 0.378410536 | 12.50 |
| 0.75 | 0.567615804 | 323.868690 | 0.567615804 | 18.75 |
| 1.00 | 0.756821072 | 334.891454 | 0.756821072 | 25.00 |

## Interpretation boundary

The maximum expected worst-hospital fill is below one because the three dedicated suppliers must all be available in the same scenario. This is a property of the constructed eligibility graph and the M0 dependence structure. It is not a real-world pharmaceutical service-level estimate or a clinical fairness claim.

Run `python verification/m4_stochastic_asymmetric_frontier.py`. The command writes `outputs/m4/stochastic_asymmetric_frontier.csv`.
