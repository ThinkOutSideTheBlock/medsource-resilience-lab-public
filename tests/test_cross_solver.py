from __future__ import annotations

import os

import pytest

from medsource.config import CANONICAL_CONFIG
from medsource.policies import run_policy_suite

pytestmark = pytest.mark.cross_solver

# CBC 2.10.11 through the current Pyomo shell interface returns the B2
# reservation value at six decimal places even when precisionOutput is set.
# Cost/value metrics therefore get a narrowly bounded serialization-aware
# comparison tolerance. Service metrics remain at the stricter tolerance.
COST_VALUE_ATOL = 5e-7
SERVICE_ATOL = 1e-7


def test_cbc_policy_suite_matches_highs() -> None:
    pytest.importorskip("pyomo.environ")
    import pyomo.environ as pyo

    solver_name = os.getenv("MEDSOURCE_CROSS_SOLVER", "cbc")
    solver = pyo.SolverFactory(solver_name)
    if solver is None or not solver.available(exception_flag=False):
        if os.getenv("MEDSOURCE_CROSS_SOLVER_REQUIRED") == "1":
            pytest.fail(f"Required cross-solver {solver_name!r} is unavailable.")
        pytest.skip(
            f"Cross-solver {solver_name!r} is unavailable. "
            "Install coinor-cbc (or set another solver)."
        )

    highs = run_policy_suite(CANONICAL_CONFIG, solver_name="highs")
    cross = run_policy_suite(CANONICAL_CONFIG, solver_name=solver_name)

    assert cross.scenario_count == highs.scenario_count == 32
    assert cross.value_of_stochastic_solution == pytest.approx(
        highs.value_of_stochastic_solution, abs=COST_VALUE_ATOL, rel=0
    )
    assert cross.value_of_emergency == pytest.approx(
        highs.value_of_emergency, abs=COST_VALUE_ATOL, rel=0
    )

    metric_tolerances = {
        "expected_total_cost": COST_VALUE_ATOL,
        "worst_case_total_cost": COST_VALUE_ATOL,
        "expected_shortage_units": SERVICE_ATOL,
        "expected_fill_rate": SERVICE_ATOL,
        "shortage_scenario_probability": SERVICE_ATOL,
        "worst_case_shortage_units": SERVICE_ATOL,
        "expected_emergency_usage": SERVICE_ATOL,
    }
    for key, highs_result in highs.policies.items():
        other_result = cross.policies[key]
        for metric_name, tolerance in metric_tolerances.items():
            expected = getattr(highs_result.metrics, metric_name)
            actual = getattr(other_result.metrics, metric_name)
            if expected is None:
                assert actual is None
            else:
                assert actual == pytest.approx(expected, abs=tolerance, rel=0), (
                    key,
                    metric_name,
                    expected,
                    actual,
                    tolerance,
                )
