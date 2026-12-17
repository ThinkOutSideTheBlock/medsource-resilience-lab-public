"""Run the canonical five-policy suite with HiGHS and an independent LP solver."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pyomo.environ as pyo

from medsource.config import CANONICAL_CONFIG
from medsource.policies import run_policy_suite

COST_VALUE_ATOL = 5e-7
SERVICE_ATOL = 1e-7
COST_METRICS = {"expected_total_cost", "worst_case_total_cost"}
SERVICE_METRICS = {
    "expected_shortage_units",
    "expected_fill_rate",
    "shortage_scenario_probability",
    "worst_case_shortage_units",
    "expected_emergency_usage",
}


def _summary(suite: Any) -> dict[str, Any]:
    return {
        "solver": suite.solver_name,
        "scenario_count": suite.scenario_count,
        "vss": suite.value_of_stochastic_solution,
        "value_of_emergency": suite.value_of_emergency,
        "policies": {
            key: {
                "expected_total_cost": result.metrics.expected_total_cost,
                "worst_case_total_cost": result.metrics.worst_case_total_cost,
                "expected_shortage_units": result.metrics.expected_shortage_units,
                "expected_fill_rate": result.metrics.expected_fill_rate,
                "shortage_scenario_probability": result.metrics.shortage_scenario_probability,
                "worst_case_shortage_units": result.metrics.worst_case_shortage_units,
                "expected_emergency_usage": result.metrics.expected_emergency_usage,
            }
            for key, result in suite.policies.items()
        },
    }


def _check_difference(
    label: str, first: float, second: float, tolerance: float
) -> float:
    difference = abs(first - second)
    if difference > tolerance:
        raise SystemExit(
            f"Cross-solver mismatch: {label}, absolute difference={difference:.12g}, "
            f"allowed={tolerance:.12g}"
        )
    return difference


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver", default="cbc", help="Independent solver name (default: cbc).")
    parser.add_argument(
        "--output",
        default="outputs/m3/cross_solver_results.json",
        help="Output JSON path (default is ignored local output).",
    )
    args = parser.parse_args()

    for name in ("highs", args.solver):
        solver = pyo.SolverFactory(name)
        if solver is None or not solver.available(exception_flag=False):
            raise SystemExit(f"Required solver {name!r} is unavailable.")

    highs = run_policy_suite(CANONICAL_CONFIG, solver_name="highs")
    cross = run_policy_suite(CANONICAL_CONFIG, solver_name=args.solver)
    highs_summary = _summary(highs)
    cross_summary = _summary(cross)

    max_abs_difference = 0.0
    for key, highs_policy in highs.policies.items():
        cross_policy = cross.policies[key]
        for metric in sorted(COST_METRICS | SERVICE_METRICS):
            tolerance = COST_VALUE_ATOL if metric in COST_METRICS else SERVICE_ATOL
            difference = _check_difference(
                f"{key}.{metric}",
                getattr(highs_policy.metrics, metric),
                getattr(cross_policy.metrics, metric),
                tolerance,
            )
            max_abs_difference = max(max_abs_difference, difference)

    for metric, first, second in (
        ("VSS", highs.value_of_stochastic_solution, cross.value_of_stochastic_solution),
        ("VoE", highs.value_of_emergency, cross.value_of_emergency),
    ):
        difference = _check_difference(metric, first, second, COST_VALUE_ATOL)
        max_abs_difference = max(max_abs_difference, difference)

    payload = {
        "validation": "PASS",
        "reference_solver": "highs",
        "cross_solver": args.solver,
        "tolerances": {
            "cost_and_value_metrics_absolute": COST_VALUE_ATOL,
            "service_metrics_absolute": SERVICE_ATOL,
            "relative": 0.0,
        },
        "maximum_absolute_metric_difference": max_abs_difference,
        "highs": highs_summary,
        "cross_solver_results": cross_summary,
        "note": (
            "Cost/value tolerance accounts for the observed six-decimal B2 primal-value "
            "serialization on the current CBC/Pyomo shell path. Service metrics retain "
            "the stricter tolerance. Model feasibility and objective-reconstruction "
            "checks are separate and remain mandatory."
        ),
    }
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: payload[key] for key in (
        "validation", "reference_solver", "cross_solver", "tolerances",
        "maximum_absolute_metric_difference"
    )}, indent=2))
    print(f"Full result: {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
