from __future__ import annotations

from dataclasses import replace
import math

import pytest

from medsource.config import CANONICAL_CONFIG
from medsource.model import build_deterministic_equivalent, scenarios_from_bundle, solve_deterministic_equivalent
from medsource.multihospital import (
    DEFAULT_MULTI_HOSPITAL_CONFIG,
    MultiHospitalConfig,
    build_multihospital_model,
    solve_multihospital_model,
)
from medsource.scenarios import build_scenario_bundle


@pytest.fixture(scope="module")
def true_scenarios():
    return scenarios_from_bundle(build_scenario_bundle(CANONICAL_CONFIG))


def _highs_or_skip():
    pytest.importorskip("pyomo.environ")
    import pyomo.environ as pyo

    solver = pyo.SolverFactory("highs")
    if solver is None or not solver.available(exception_flag=False):
        pytest.skip("Pyomo is installed but HiGHS is unavailable.")


def test_default_fixture_is_explicitly_synthetic_and_balances_v1_demand():
    config = DEFAULT_MULTI_HOSPITAL_CONFIG
    assert config.hospital_ids == ("H1", "H2", "H3")
    assert config.hospital_demand == pytest.approx((30.0, 25.0, 15.0))
    assert sum(config.hospital_demand) == pytest.approx(CANONICAL_CONFIG.demand)
    assert config.emergency_site_ids == ("E1",)
    assert config.emergency_site_capacity == pytest.approx((CANONICAL_CONFIG.emergency_capacity,))
    assert all(all(row) for row in config.supplier_hospital_eligibility)
    assert all(all(row) for row in config.emergency_site_hospital_eligibility)


def test_config_rejects_nonpositive_hospital_demand():
    with pytest.raises(ValueError, match="strictly positive"):
        replace(DEFAULT_MULTI_HOSPITAL_CONFIG, hospital_demand=(30.0, 25.0, 0.0))


def test_config_rejects_bad_supplier_hospital_eligibility_shape():
    with pytest.raises(ValueError, match="shape"):
        MultiHospitalConfig(supplier_hospital_eligibility=((True, False),))


def test_config_rejects_non_boolean_site_eligibility():
    with pytest.raises(ValueError, match="only booleans"):
        replace(
            DEFAULT_MULTI_HOSPITAL_CONFIG,
            emergency_site_hospital_eligibility=((True, 1, True),),
        )


def test_fairness_threshold_must_be_in_unit_interval(true_scenarios):
    for threshold in (-0.01, 1.01, math.nan, math.inf, True):
        with pytest.raises(ValueError, match="threshold"):
            build_multihospital_model(
                DEFAULT_MULTI_HOSPITAL_CONFIG,
                true_scenarios,
                minimum_expected_worst_hospital_fill_rate=threshold,
            )


def test_three_hospital_model_balances_all_hospitals_and_respects_capacities(true_scenarios):
    _highs_or_skip()
    artifact = build_multihospital_model(DEFAULT_MULTI_HOSPITAL_CONFIG, true_scenarios)
    solution = solve_multihospital_model(artifact)

    assert len(solution.supplier_reservations) == len(CANONICAL_CONFIG.supplier_ids)
    assert len(solution.emergency_site_reservations) == 1
    assert len(solution.scenario_shortages) == len(true_scenarios)
    assert len(solution.expected_hospital_fill_rates) == 3
    assert 0.0 <= solution.expected_worst_hospital_fill_rate <= 1.0

    for s, scenario in enumerate(true_scenarios):
        for i, reservation in enumerate(solution.supplier_reservations):
            allocated = sum(solution.scenario_supplier_calloffs[s][i])
            assert allocated <= scenario.availability[i] * reservation + 1e-7
        assert sum(solution.scenario_site_allocations[s][0]) <= solution.emergency_site_reservations[0] + 1e-7
        for h, demand in enumerate(DEFAULT_MULTI_HOSPITAL_CONFIG.hospital_demand):
            delivered = sum(solution.scenario_supplier_calloffs[s][i][h] for i in range(len(CANONICAL_CONFIG.supplier_ids)))
            delivered += sum(solution.scenario_site_allocations[s][j][h] for j in range(1))
            assert delivered + solution.scenario_shortages[s][h] == pytest.approx(demand, abs=1e-7)


def test_one_hospital_recovers_v1_cost_and_decisions(true_scenarios):
    _highs_or_skip()
    one_hospital = replace(
        DEFAULT_MULTI_HOSPITAL_CONFIG,
        hospital_ids=("H1",),
        hospital_demand=(CANONICAL_CONFIG.demand,),
        supplier_hospital_eligibility=None,
        emergency_site_hospital_eligibility=None,
    )

    baseline_artifact = build_deterministic_equivalent(
        CANONICAL_CONFIG,
        true_scenarios,
        allow_emergency=True,
    )
    baseline = solve_deterministic_equivalent(baseline_artifact)

    multi_artifact = build_multihospital_model(one_hospital, true_scenarios)
    multi = solve_multihospital_model(multi_artifact)

    assert multi.objective == pytest.approx(baseline.objective, abs=1e-7)
    assert multi.supplier_reservations == pytest.approx(baseline.reservations, abs=1e-7)
    assert multi.emergency_site_reservations == pytest.approx((baseline.emergency_capacity,), abs=1e-7)

    for s in range(len(true_scenarios)):
        assert tuple(row[0] for row in multi.scenario_supplier_calloffs[s]) == pytest.approx(
            baseline.calloffs[s], abs=1e-7
        )
        assert multi.scenario_site_allocations[s][0][0] == pytest.approx(
            baseline.emergency_usage[s], abs=1e-7
        )
        assert multi.scenario_shortages[s][0] == pytest.approx(baseline.shortages[s], abs=1e-7)


def test_ineligible_supplier_and_site_allocations_are_zero(true_scenarios):
    _highs_or_skip()
    supplier_eligibility = tuple(
        (True, False, False) if i == 0 else (True, True, True)
        for i in range(len(CANONICAL_CONFIG.supplier_ids))
    )
    config = replace(
        DEFAULT_MULTI_HOSPITAL_CONFIG,
        supplier_hospital_eligibility=supplier_eligibility,
        emergency_site_hospital_eligibility=((False, True, True),),
    )
    solution = solve_multihospital_model(build_multihospital_model(config, true_scenarios))

    for s in range(len(true_scenarios)):
        assert solution.scenario_supplier_calloffs[s][0][1] == pytest.approx(0.0, abs=1e-9)
        assert solution.scenario_supplier_calloffs[s][0][2] == pytest.approx(0.0, abs=1e-9)
        assert solution.scenario_site_allocations[s][0][0] == pytest.approx(0.0, abs=1e-9)


def test_expected_worst_fill_threshold_is_enforced_without_cost_under_homogeneous_lanes(
    true_scenarios,
):
    """With every lane eligible and no destination cost, fair splitting is cost-neutral.

    The unconstrained LP may return an arbitrary hospital split because its objective
    depends on source totals, not on which hospital receives each unit. For any
    scenario, the same source/site totals can be split in proportion to hospital
    demand, giving every hospital the aggregate scenario fill rate. This creates a
    feasible expected worst-hospital fill target without changing the v1.0 source
    decisions or expected cost.
    """
    _highs_or_skip()
    config = DEFAULT_MULTI_HOSPITAL_CONFIG
    unconstrained = solve_multihospital_model(
        build_multihospital_model(config, true_scenarios)
    )

    total_demand = sum(config.hospital_demand)
    aggregate_expected_fill = sum(
        scenario.probability
        * (1.0 - sum(unconstrained.scenario_shortages[s]) / total_demand)
        for s, scenario in enumerate(true_scenarios)
    )
    target = max(0.0, aggregate_expected_fill - 1e-6)

    constrained = solve_multihospital_model(
        build_multihospital_model(
            config,
            true_scenarios,
            minimum_expected_worst_hospital_fill_rate=target,
        )
    )

    assert constrained.expected_worst_hospital_fill_rate + 1e-7 >= target
    # Under the default homogeneous all-eligible fixture, changing only the
    # hospital split cannot alter supplier/site totals or objective cost.
    assert constrained.objective == pytest.approx(unconstrained.objective, abs=1e-7)



def test_asymmetric_eligibility_creates_a_nonflat_cost_fairness_frontier():
    """A synthetic restricted-lane case must exhibit a real cost/fill trade-off."""
    _highs_or_skip()
    from verification.m4_asymmetric_eligibility_stress import (
        FAIRNESS_TARGETS,
        build_asymmetric_eligibility_case,
        run_frontier,
    )

    config, scenarios = build_asymmetric_eligibility_case()
    cost_only = solve_multihospital_model(build_multihospital_model(config, scenarios))
    assert cost_only.expected_worst_hospital_fill_rate == pytest.approx(0.0, abs=1e-8)
    assert cost_only.expected_hospital_fill_rates == pytest.approx((1.0, 0.0, 1.0), abs=1e-8)
    assert cost_only.supplier_reservations[1] == pytest.approx(0.0, abs=1e-8)

    frontier = run_frontier()
    assert len(frontier) == len(FAIRNESS_TARGETS)
    costs = [row["expected_total_cost"] for row in frontier]
    achieved = [row["expected_worst_hospital_fill_rate"] for row in frontier]
    assert achieved == pytest.approx(FAIRNESS_TARGETS, abs=1e-7)
    assert all(later > earlier + 1e-7 for earlier, later in zip(costs, costs[1:]))

    # Each H2 unit forced through S2 costs 0.25 reservation + 10 call-off,
    # while avoiding 8 units of shortage penalty: net increment 2.25.
    # H2 demand is 25, hence Delta cost = 25 * 2.25 * target.
    for target, row in zip(FAIRNESS_TARGETS, frontier):
        assert row["expected_total_cost"] == pytest.approx(
            cost_only.objective + 56.25 * target, abs=1e-6
        )
        assert row["H1_expected_fill_rate"] == pytest.approx(1.0, abs=1e-7)
        assert row["H2_expected_fill_rate"] == pytest.approx(target, abs=1e-7)
        assert row["H3_expected_fill_rate"] == pytest.approx(1.0, abs=1e-7)
        assert row["S2_reserved_capacity"] == pytest.approx(25.0 * target, abs=1e-7)



def test_stochastic_asymmetric_frontier_preserves_m0_dependence_and_matches_analytic_cost():
    """The fairness frontier must remain correct under the original 32 joint scenarios."""
    _highs_or_skip()
    from verification.m4_stochastic_asymmetric_frontier import (
        FRONTIER_FRACTIONS,
        build_stochastic_asymmetric_case,
        joint_availability_probability,
        run_stochastic_frontier,
    )

    config, scenarios = build_stochastic_asymmetric_case()
    assert len(scenarios) == 32
    p_joint = joint_availability_probability(config, scenarios)
    assert p_joint == pytest.approx(0.756821072, abs=1e-12)

    baseline = solve_multihospital_model(build_multihospital_model(config, scenarios))
    assert baseline.objective == pytest.approx(290.8004, abs=1e-7)
    assert baseline.expected_worst_hospital_fill_rate == pytest.approx(0.0, abs=1e-8)
    assert baseline.supplier_reservations == pytest.approx((0.0, 0.0, 30.0, 15.0, 0.0), abs=1e-7)

    rows = run_stochastic_frontier()
    assert len(rows) == len(FRONTIER_FRACTIONS)
    for fraction, row in zip(FRONTIER_FRACTIONS, rows):
        target = p_joint * fraction
        expected_reservation = 25.0 * fraction
        expected_incremental_cost = (
            0.25 + p_joint * (10.0 - CANONICAL_CONFIG.shortage_penalty)
        ) * expected_reservation

        assert row["minimum_expected_worst_hospital_fill_rate"] == pytest.approx(target, abs=1e-10)
        assert row["expected_worst_hospital_fill_rate"] == pytest.approx(target, abs=1e-7)
        assert row["H2_expected_fill_rate"] == pytest.approx(target, abs=1e-7)
        assert row["H1_expected_fill_rate"] == pytest.approx(0.874, abs=1e-7)
        assert row["H3_expected_fill_rate"] == pytest.approx(0.9016, abs=1e-7)
        assert row["S2_reserved_capacity"] == pytest.approx(expected_reservation, abs=1e-7)
        assert row["expected_total_cost"] == pytest.approx(
            baseline.objective + expected_incremental_cost, abs=1e-6
        )


def test_two_emergency_sites_enforce_independent_capacity_and_eligibility(true_scenarios):
    """Two firm sites must respect separate capacities and hospital eligibility.

    This deterministic-capacity fixture is evaluated over all 32 M0 supplier
    scenarios. Conventional suppliers are ineligible for every hospital, so the
    test isolates the site-indexed emergency layer. The sites have disjoint /
    overlapping eligibility as specified and distinct capacities and costs.
    """
    _highs_or_skip()
    base = replace(CANONICAL_CONFIG, emergency_capacity=0.0)
    config = MultiHospitalConfig(
        base_config=base,
        hospital_ids=("H1", "H2", "H3"),
        hospital_demand=(10.0, 10.0, 10.0),
        supplier_hospital_eligibility=tuple(
            (False, False, False) for _ in CANONICAL_CONFIG.supplier_ids
        ),
        emergency_site_ids=("E1", "E2"),
        emergency_site_capacity=(7.0, 5.0),
        emergency_site_reservation_fee=(0.20, 0.30),
        emergency_site_calloff_cost=(1.00, 1.20),
        emergency_site_hospital_eligibility=(
            (True, False, False),   # E1 may serve H1 only.
            (False, True, True),    # E2 may serve H2 and H3 only.
        ),
    )

    artifact = build_multihospital_model(config, true_scenarios)
    solution = solve_multihospital_model(artifact)

    # Both sites are worth reserving to their separate limits: each site's
    # reservation fee plus call-off cost is below the avoided shortage penalty.
    assert solution.emergency_site_reservations == pytest.approx((7.0, 5.0), abs=1e-7)
    assert solution.supplier_reservations == pytest.approx((0.0,) * 5, abs=1e-7)
    assert solution.objective == pytest.approx(159.9, abs=1e-7)

    for s in range(len(true_scenarios)):
        site_1 = solution.scenario_site_allocations[s][0]
        site_2 = solution.scenario_site_allocations[s][1]

        # Each site's flow is constrained by its own reservation, not by a
        # pooled or interchangeable emergency-capacity total.
        assert sum(site_1) == pytest.approx(7.0, abs=1e-7)
        assert sum(site_2) == pytest.approx(5.0, abs=1e-7)
        assert sum(site_1) <= solution.emergency_site_reservations[0] + 1e-7
        assert sum(site_2) <= solution.emergency_site_reservations[1] + 1e-7

        # Eligibility is enforced at the (site, hospital) level.
        assert site_1[0] == pytest.approx(7.0, abs=1e-7)
        assert site_1[1:] == pytest.approx((0.0, 0.0), abs=1e-9)
        assert site_2[0] == pytest.approx(0.0, abs=1e-9)

        # The two-site allocation and shortages must still balance each
        # hospital's demand exactly in every retained M0 scenario.
        for h, demand in enumerate(config.hospital_demand):
            conventional = sum(
                solution.scenario_supplier_calloffs[s][i][h]
                for i in range(len(CANONICAL_CONFIG.supplier_ids))
            )
            emergency = site_1[h] + site_2[h]
            assert conventional + emergency + solution.scenario_shortages[s][h] == pytest.approx(
                demand, abs=1e-7
            )

        assert sum(solution.scenario_shortages[s]) == pytest.approx(18.0, abs=1e-7)
