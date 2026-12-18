"""M4 stress test combining asymmetric eligibility with true M0 scenarios.

The fixture is synthetic. It preserves the exact regional/local dependence
structure from the v1.0 scenario generator; it is not empirical procurement data.
"""

from __future__ import annotations

import csv
from dataclasses import replace
from pathlib import Path

from medsource.config import CANONICAL_CONFIG
from medsource.model import ScenarioInput, scenarios_from_bundle
from medsource.multihospital import (
    MultiHospitalConfig,
    MultiHospitalSolution,
    build_multihospital_model,
    solve_multihospital_model,
)
from medsource.scenarios import build_scenario_bundle

FRONTIER_FRACTIONS = (0.0, 0.25, 0.50, 0.75, 1.0)


def build_stochastic_asymmetric_case() -> tuple[MultiHospitalConfig, tuple[ScenarioInput, ...]]:
    """Return the dedicated-lane stress fixture and all positive M0 scenarios."""
    stress_base = replace(
        CANONICAL_CONFIG,
        capacity=(0.0, 25.0, 30.0, 15.0, 0.0),
        calloff_cost_base=(1.00, 10.00, 0.88, 1.20, 0.92),
        emergency_capacity=0.0,
        european_premium=0.0,
        shortage_penalty=8.0,
    )
    supplier_eligibility = (
        (False, False, False),  # S1: no usable capacity
        (False, True, False),   # S2 -> H2 only
        (True, False, False),   # S3 -> H1 only
        (False, False, True),   # S4 -> H3 only
        (False, False, False),  # S5: no usable capacity
    )
    config = MultiHospitalConfig(
        base_config=stress_base,
        hospital_ids=("H1", "H2", "H3"),
        hospital_demand=(30.0, 25.0, 15.0),
        supplier_hospital_eligibility=supplier_eligibility,
        emergency_site_ids=("E1",),
        emergency_site_capacity=(0.0,),
        emergency_site_reservation_fee=(0.0,),
        emergency_site_calloff_cost=(0.0,),
        emergency_site_hospital_eligibility=((False, False, False),),
    )
    scenarios = scenarios_from_bundle(build_scenario_bundle(stress_base))
    return config, scenarios


def joint_availability_probability(
    config: MultiHospitalConfig, scenarios: tuple[ScenarioInput, ...]
) -> float:
    """Probability S2, S3, and S4 are simultaneously available."""
    empirical_sum = sum(
        scenario.probability
        for scenario in scenarios
        if scenario.availability[1] == 1
        and scenario.availability[2] == 1
        and scenario.availability[3] == 1
    )
    base = config.base_config
    gamma = base.outage_probability_by_region
    region_a = (1.0 - gamma[base.supplier_regions[1]]) * base.p_local_survival[1]
    region_b_joint = (
        (1.0 - gamma[base.supplier_regions[2]])
        * base.p_local_survival[2]
        * base.p_local_survival[3]
    )
    analytical = region_a * region_b_joint
    if abs(empirical_sum - analytical) > 1e-12:
        raise RuntimeError(
            "Joint availability probability disagrees with the regional/local closed form: "
            f"scenario_sum={empirical_sum:.12g}, analytical={analytical:.12g}."
        )
    return empirical_sum


def _solve(
    config: MultiHospitalConfig,
    scenarios: tuple[ScenarioInput, ...],
    target: float | None,
) -> MultiHospitalSolution:
    artifact = build_multihospital_model(
        config,
        scenarios,
        minimum_expected_worst_hospital_fill_rate=target,
    )
    return solve_multihospital_model(artifact, solver_name="highs")


def run_stochastic_frontier() -> list[dict[str, float]]:
    """Compute the expected-cost / expected worst-fill frontier."""
    config, scenarios = build_stochastic_asymmetric_case()
    p_joint = joint_availability_probability(config, scenarios)
    cost_only = _solve(config, scenarios, None)
    rows: list[dict[str, float]] = []

    for fraction in FRONTIER_FRACTIONS:
        target = p_joint * fraction
        solution = _solve(config, scenarios, target)
        rows.append(
            {
                "frontier_fraction_of_max": fraction,
                "minimum_expected_worst_hospital_fill_rate": target,
                "expected_total_cost": solution.objective,
                "expected_worst_hospital_fill_rate": solution.expected_worst_hospital_fill_rate,
                "H1_expected_fill_rate": solution.expected_hospital_fill_rates[0],
                "H2_expected_fill_rate": solution.expected_hospital_fill_rates[1],
                "H3_expected_fill_rate": solution.expected_hospital_fill_rates[2],
                "S2_reserved_capacity": solution.supplier_reservations[1],
                "cost_increase_vs_cost_only": solution.objective - cost_only.objective,
                "joint_availability_probability": p_joint,
            }
        )
    return rows


def main() -> int:
    config, scenarios = build_stochastic_asymmetric_case()
    p_joint = joint_availability_probability(config, scenarios)
    rows = run_stochastic_frontier()
    output = Path("outputs/m4/stochastic_asymmetric_frontier.csv")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print("M4 stochastic asymmetric-eligibility frontier (synthetic; not empirical)")
    print(f"Availability scenarios: {len(scenarios)}")
    print(f"Joint availability P(S2,S3,S4): {p_joint:.9f}")
    print(
        f"{'Target':>12} {'Achieved':>12} {'Cost':>14} "
        f"{'H2 fill':>10} {'S2 reserve':>12} {'Delta cost':>13}"
    )
    for row in rows:
        print(
            f"{row['minimum_expected_worst_hospital_fill_rate']:12.6f} "
            f"{row['expected_worst_hospital_fill_rate']:12.6f} "
            f"{row['expected_total_cost']:14.6f} "
            f"{row['H2_expected_fill_rate']:10.6f} "
            f"{row['S2_reserved_capacity']:12.6f} "
            f"{row['cost_increase_vs_cost_only']:13.6f}"
        )
    print(f"\nCSV: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
