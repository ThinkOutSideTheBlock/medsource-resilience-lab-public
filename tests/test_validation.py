from __future__ import annotations

from dataclasses import replace
import math

import pytest

from medsource.config import CANONICAL_CONFIG, ModelConfig
from medsource.model import (
    build_deterministic_equivalent,
    scenarios_from_bundle,
    solve_deterministic_equivalent,
)
from medsource.policies import (
    FirstStagePlan,
    _calculate_metrics,
    _solve_common_recourse,
    run_policy_suite,
)
from medsource.scenarios import build_scenario_bundle


def _highs_or_skip() -> None:
    pytest.importorskip("pyomo.environ")
    import pyomo.environ as pyo

    solver = pyo.SolverFactory("highs")
    if solver is None or not solver.available(exception_flag=False):
        pytest.skip("HiGHS is unavailable; install the project solver extra.")


def _full_stochastic_objective(config: ModelConfig, solver_name: str = "highs") -> float:
    bundle = build_scenario_bundle(config)
    artifact = build_deterministic_equivalent(
        config,
        scenarios_from_bundle(bundle),
        allow_emergency=True,
    )
    return solve_deterministic_equivalent(artifact, solver_name=solver_name).objective


@pytest.fixture(scope="module")
def base_full_rp() -> float:
    _highs_or_skip()
    return _full_stochastic_objective(CANONICAL_CONFIG)


def test_no_disruption_degenerates_to_deterministic_solution_and_zero_vss() -> None:
    _highs_or_skip()
    config = replace(
        CANONICAL_CONFIG,
        p_local_survival=(1.0,) * len(CANONICAL_CONFIG.supplier_ids),
        regional_outage_probability=(0.0,) * len(CANONICAL_CONFIG.region_names),
    )
    bundle = build_scenario_bundle(config)
    assert len(bundle.primitive_scenarios) == 128
    assert len(bundle.availability_scenarios) == 1
    assert bundle.availability_scenarios[0].availability == (1,) * 5
    assert bundle.availability_scenarios[0].probability == pytest.approx(1.0)

    suite = run_policy_suite(config)
    assert suite.scenario_count == 1
    assert suite.value_of_stochastic_solution == pytest.approx(0.0, abs=1e-8)
    assert suite.value_of_emergency == pytest.approx(0.0, abs=1e-8)
    for key in ("B4_stochastic_no_emergency", "B5_full_stochastic"):
        result = suite.policies[key]
        assert result.metrics.expected_shortage_units == pytest.approx(0.0, abs=1e-8)
        assert result.metrics.expected_fill_rate == pytest.approx(1.0, abs=1e-8)


def test_zero_emergency_capacity_makes_b5_equal_b4() -> None:
    _highs_or_skip()
    config = replace(CANONICAL_CONFIG, emergency_capacity=0.0)
    suite = run_policy_suite(config)
    b4 = suite.policies["B4_stochastic_no_emergency"]
    b5 = suite.policies["B5_full_stochastic"]

    assert b5.emergency_capacity == pytest.approx(0.0, abs=1e-9)
    assert all(value == pytest.approx(0.0, abs=1e-9) for value in b5.scenario_emergency_usage)
    assert b5.metrics.expected_total_cost == pytest.approx(
        b4.metrics.expected_total_cost, abs=1e-7
    )
    assert suite.value_of_emergency == pytest.approx(0.0, abs=1e-7)


def test_zero_demand_returns_undefined_ratio_metrics_not_nan() -> None:
    _highs_or_skip()
    config = replace(CANONICAL_CONFIG, demand=0.0)
    suite = run_policy_suite(config)

    for result in suite.policies.values():
        metrics = result.metrics
        assert metrics.expected_total_cost == pytest.approx(0.0, abs=1e-8)
        assert metrics.expected_shortage_units == pytest.approx(0.0, abs=1e-8)
        assert metrics.expected_fill_rate is None
        assert metrics.supplier_reservation_hhi is None
        assert metrics.regional_reservation_hhi is None
        assert metrics.european_reserved_capacity_share is None
        assert metrics.expected_european_calloff_share is None
        assert all(
            math.isfinite(value)
            for value in (
                metrics.expected_total_cost,
                metrics.worst_case_total_cost,
                metrics.expected_shortage_units,
            )
        )


def test_zero_first_stage_reservations_force_full_shortage() -> None:
    _highs_or_skip()
    config = CANONICAL_CONFIG
    scenarios = scenarios_from_bundle(build_scenario_bundle(config))
    plan = FirstStagePlan(
        policy_key="zero_plan",
        reservations=(0.0,) * len(config.supplier_ids),
        emergency_capacity=0.0,
        allow_emergency=False,
    )
    calloffs, emergency, shortages = _solve_common_recourse(
        config,
        scenarios,
        (plan,),
        solver_name="highs",
        tee=False,
    )
    assert all(value == pytest.approx(0.0, abs=1e-9) for row in calloffs[0] for value in row)
    assert all(value == pytest.approx(0.0, abs=1e-9) for value in emergency[0])
    assert all(value == pytest.approx(config.demand, abs=1e-8) for value in shortages[0])

    metrics, _ = _calculate_metrics(
        config, plan, scenarios, calloffs[0], emergency[0], shortages[0]
    )
    assert metrics.expected_shortage_units == pytest.approx(config.demand, abs=1e-8)
    assert metrics.expected_fill_rate == pytest.approx(0.0, abs=1e-8)
    assert metrics.supplier_reservation_hhi is None


def test_no_disruption_and_sufficient_capacity_avoid_shortage() -> None:
    _highs_or_skip()
    config = replace(
        CANONICAL_CONFIG,
        p_local_survival=(1.0,) * len(CANONICAL_CONFIG.supplier_ids),
        regional_outage_probability=(0.0,) * len(CANONICAL_CONFIG.region_names),
    )
    suite = run_policy_suite(config)
    for key in ("B4_stochastic_no_emergency", "B5_full_stochastic"):
        result = suite.policies[key]
        assert sum(result.reservations) + result.emergency_capacity >= config.demand - 1e-7
        assert max(result.scenario_shortages) == pytest.approx(0.0, abs=1e-8)


def test_capacity_increase_cannot_worsen_optimal_expected_cost(base_full_rp: float) -> None:
    capacity = list(CANONICAL_CONFIG.capacity)
    capacity[0] += 10.0
    expanded = replace(CANONICAL_CONFIG, capacity=tuple(capacity))
    assert _full_stochastic_objective(expanded) <= base_full_rp + 1e-7


def test_cost_increase_cannot_lower_optimal_expected_cost(base_full_rp: float) -> None:
    higher_costs = tuple(value * 1.10 for value in CANONICAL_CONFIG.calloff_cost_base)
    more_expensive = replace(CANONICAL_CONFIG, calloff_cost_base=higher_costs)
    assert _full_stochastic_objective(more_expensive) >= base_full_rp - 1e-7


def test_demand_increase_cannot_lower_optimal_expected_cost(base_full_rp: float) -> None:
    higher_demand = replace(CANONICAL_CONFIG, demand=CANONICAL_CONFIG.demand + 5.0)
    assert _full_stochastic_objective(higher_demand) >= base_full_rp - 1e-7


def test_worse_supplier_availability_cannot_lower_optimal_expected_cost(
    base_full_rp: float,
) -> None:
    lower_survival = tuple(
        max(0.0, value - 0.02) for value in CANONICAL_CONFIG.p_local_survival
    )
    higher_outage = tuple(
        min(1.0, value + 0.01) for value in CANONICAL_CONFIG.regional_outage_probability
    )
    less_reliable = replace(
        CANONICAL_CONFIG,
        p_local_survival=lower_survival,
        regional_outage_probability=higher_outage,
    )
    assert _full_stochastic_objective(less_reliable) >= base_full_rp - 1e-7


def test_value_metrics_remain_nonnegative_under_stress_configuration() -> None:
    _highs_or_skip()
    stressed = replace(
        CANONICAL_CONFIG,
        p_local_survival=tuple(
            max(0.0, value - 0.08) for value in CANONICAL_CONFIG.p_local_survival
        ),
        regional_outage_probability=tuple(
            min(1.0, value + 0.05) for value in CANONICAL_CONFIG.regional_outage_probability
        ),
    )
    suite = run_policy_suite(stressed)
    assert suite.value_of_stochastic_solution >= -1e-7
    assert suite.value_of_emergency >= -1e-7
    assert all(
        0.0 <= result.metrics.expected_fill_rate <= 1.0 + 1e-8
        for result in suite.policies.values()
        if result.metrics.expected_fill_rate is not None
    )
