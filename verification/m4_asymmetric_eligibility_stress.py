"""Reproducible M4 stress case: asymmetric supplier-hospital eligibility.

This deterministic fixture is synthetic, not empirical hospital or
pharmaceutical procurement data.
"""

from __future__ import annotations

import csv
from dataclasses import replace
from pathlib import Path

from medsource.config import CANONICAL_CONFIG
from medsource.model import ScenarioInput
from medsource.multihospital import (
    MultiHospitalConfig,
    MultiHospitalSolution,
    build_multihospital_model,
    solve_multihospital_model,
)

FAIRNESS_TARGETS = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)


def build_asymmetric_eligibility_case() -> tuple[MultiHospitalConfig, tuple[ScenarioInput, ...]]:
    """Build the documented one-scenario synthetic eligibility stress case."""
    stress_base = replace(
        CANONICAL_CONFIG,
        capacity=(0.0, 25.0, 30.0, 15.0, 0.0),
        calloff_cost_base=(1.00, 10.00, 0.88, 1.20, 0.92),
        emergency_capacity=0.0,
        european_premium=0.0,
        shortage_penalty=8.0,
    )
    eligibility = (
        (False, False, False),  # S1: no eligible lane
        (False, True, False),   # S2: H2 only; intentionally costly
        (True, False, False),   # S3: H1 only
        (False, False, True),   # S4: H3 only
        (False, False, False),  # S5: no eligible lane
    )
    config = MultiHospitalConfig(
        base_config=stress_base,
        hospital_ids=("H1", "H2", "H3"),
        hospital_demand=(30.0, 25.0, 15.0),
        supplier_hospital_eligibility=eligibility,
        emergency_site_ids=("E1",),
        emergency_site_capacity=(0.0,),
        emergency_site_hospital_eligibility=((False, False, False),),
    )
    scenarios = (
        ScenarioInput(
            name="deterministic_all_suppliers_available",
            availability=(1.0, 1.0, 1.0, 1.0, 1.0),
            probability=1.0,
        ),
    )
    return config, scenarios


def _solve(config: MultiHospitalConfig, scenarios: tuple[ScenarioInput, ...], target: float | None) -> MultiHospitalSolution:
    artifact = build_multihospital_model(
        config, scenarios, minimum_expected_worst_hospital_fill_rate=target
    )
    return solve_multihospital_model(artifact, solver_name="highs")


def run_frontier() -> list[dict[str, float]]:
    """Solve the cost-only point and the fairness-threshold points."""
    config, scenarios = build_asymmetric_eligibility_case()
    baseline = _solve(config, scenarios, None)
    rows: list[dict[str, float]] = []
    for target in FAIRNESS_TARGETS:
        solution = _solve(config, scenarios, target)
        rows.append(
            {
                "minimum_expected_worst_hospital_fill_rate": target,
                "expected_total_cost": solution.objective,
                "expected_worst_hospital_fill_rate": solution.expected_worst_hospital_fill_rate,
                "H1_expected_fill_rate": solution.expected_hospital_fill_rates[0],
                "H2_expected_fill_rate": solution.expected_hospital_fill_rates[1],
                "H3_expected_fill_rate": solution.expected_hospital_fill_rates[2],
                "S2_reserved_capacity": solution.supplier_reservations[1],
                "cost_increase_vs_cost_only": solution.objective - baseline.objective,
            }
        )
    return rows


def main() -> int:
    rows = run_frontier()
    output = Path("outputs/m4/asymmetric_eligibility_frontier.csv")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print("M4 asymmetric-eligibility frontier (synthetic; not empirical)")
    print(f"{'Target':>8} {'Cost':>14} {'Achieved':>12} {'H1':>8} {'H2':>8} {'H3':>8} {'S2 reserve':>12} {'Delta cost':>13}")
    for row in rows:
        print(
            f"{row['minimum_expected_worst_hospital_fill_rate']:8.3f} "
            f"{row['expected_total_cost']:14.6f} "
            f"{row['expected_worst_hospital_fill_rate']:12.6f} "
            f"{row['H1_expected_fill_rate']:8.4f} "
            f"{row['H2_expected_fill_rate']:8.4f} "
            f"{row['H3_expected_fill_rate']:8.4f} "
            f"{row['S2_reserved_capacity']:12.6f} "
            f"{row['cost_increase_vs_cost_only']:13.6f}"
        )
    print(f"\nCSV: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
