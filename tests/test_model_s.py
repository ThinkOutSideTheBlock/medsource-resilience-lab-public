from itertools import product
from math import isclose

import pytest

from medsource.li_tang import supplier_best_response
from medsource.model_s import solve_model_s


def solve(theta=0.6, delta=0.2, s=10.0, c=4.0, v=40.0):
    return solve_model_s(
        reliability=theta,
        improvement_effect=delta,
        production_cost=s,
        improvement_cost=c,
        product_value=v,
    )


def _oracle_p11(theta, delta, s, c, v):
    effort_profit = theta * (1.0 + delta) * v - s - c
    return max(-c, effort_profit)


def _oracle_p12(theta, delta, s, c, v):
    margin = theta * v - s
    if margin < 0.0:
        return 0.0
    q12 = min(1.0, c / (s * delta))
    return margin * q12


def _oracle_p2(theta, delta, s, c, v):
    q_min = c / (s * delta)
    margin = theta * (1.0 + delta) * v - s
    if q_min > 1.0:
        return theta * (1.0 + delta) * v - s * q_min - c
    if margin >= 0.0:
        return margin - c
    return margin * q_min - c


def _subproblem_oracle(theta, delta, s, c, v):
    return max(0.0, _oracle_p11(theta, delta, s, c, v),
               _oracle_p12(theta, delta, s, c, v),
               _oracle_p2(theta, delta, s, c, v))


def test_golden_s1_high_improvement_cost():
    result = solve(v=40.0)
    family = result.contract_families[0]
    assert result.optimal_regions == ("S1",)
    assert result.improvement_cost_regime == "high_improvement_cost_relative_to_effect"
    assert result.l1 == pytest.approx(100.0 / 3.0)
    assert result.l2 == pytest.approx(175.0 / 9.0)
    assert result.no_effort_value_threshold == pytest.approx(50.0 / 3.0)
    assert result.buyer_profit == pytest.approx(14.8)
    assert family.penalty_lower_bound == pytest.approx(100.0 / 3.0)
    assert family.penalty_upper_bound is None
    assert family.representative_penalty == pytest.approx(100.0 / 3.0)
    assert family.representative_fixed_payment == pytest.approx(70.0 / 3.0)
    assert family.supplier_effort is True
    assert family.order_quantity == family.supplier_production_quantity == 1.0
    assert family.supplier_profit == pytest.approx(0.0, abs=1e-10)


def test_golden_s2_high_improvement_cost_uses_interior_penalty():
    result = solve(v=25.0)
    family = result.contract_families[0]
    assert result.optimal_regions == ("S2",)
    assert result.buyer_profit == pytest.approx(5.0)
    assert family.penalty_lower_bound == pytest.approx(50.0 / 3.0)
    assert family.penalty_upper_bound == pytest.approx(100.0 / 3.0)
    assert family.representative_penalty == pytest.approx(25.0)
    assert family.representative_fixed_payment == pytest.approx(20.0)
    assert family.supplier_effort is False
    assert family.supplier_profit == pytest.approx(0.0, abs=1e-10)


def test_golden_s3_high_improvement_cost():
    result = solve(v=15.0)
    family = result.contract_families[0]
    assert result.optimal_regions == ("S3",)
    assert result.buyer_profit == pytest.approx(0.0)
    assert family.order_quantity == family.supplier_production_quantity == 0.0
    assert family.representative_fixed_payment == 0.0
    assert family.representative_penalty is None
    assert family.supplier_effort is False


def test_golden_s1_low_improvement_cost():
    result = solve(theta=0.6, delta=0.5, s=10.0, c=2.0, v=20.0)
    family = result.contract_families[0]
    assert result.optimal_regions == ("S1",)
    assert result.buyer_profit == pytest.approx(6.0)
    assert result.l1 == pytest.approx(20.0 / 3.0)
    assert result.l2 == pytest.approx(40.0 / 3.0)
    assert family.penalty_lower_bound == pytest.approx(40.0 / 3.0)
    assert family.representative_fixed_payment == pytest.approx(40.0 / 3.0)


def test_golden_s3_low_improvement_cost():
    result = solve(theta=0.6, delta=0.5, s=10.0, c=2.0, v=10.0)
    assert result.optimal_regions == ("S3",)
    assert result.buyer_profit == pytest.approx(0.0)


def test_golden_crossover_returns_both_tied_families():
    result = solve(theta=0.6, delta=0.2, s=10.0, c=2.0, v=50.0 / 3.0)
    assert result.optimal_regions == ("S1", "S3")
    assert result.buyer_profit == pytest.approx(0.0, abs=1e-10)
    assert "delta_equals_c_over_s" in result.boundary_labels
    assert "v_equals_s_over_theta" in result.boundary_labels


def test_high_cost_l1_boundary_returns_s1_and_s2():
    theta, delta, s, c = 0.6, 0.2, 10.0, 4.0
    v = c / (delta * theta)
    result = solve(theta, delta, s, c, v)
    assert result.optimal_regions == ("S1", "S2")
    assert result.buyer_profit == pytest.approx(c / delta - s)
    assert "v_equals_l1" in result.boundary_labels


def test_high_cost_no_effort_threshold_returns_s2_and_s3():
    theta, delta, s, c = 0.6, 0.2, 10.0, 4.0
    result = solve(theta, delta, s, c, s / theta)
    assert result.optimal_regions == ("S2", "S3")
    assert result.buyer_profit == pytest.approx(0.0, abs=1e-10)
    assert "v_equals_s_over_theta" in result.boundary_labels


def test_low_cost_l2_boundary_returns_s1_and_s3():
    theta, delta, s, c = 0.6, 0.5, 10.0, 2.0
    result = solve(theta, delta, s, c, (s + c) / ((1.0 + delta) * theta))
    assert result.optimal_regions == ("S1", "S3")
    assert result.buyer_profit == pytest.approx(0.0, abs=1e-10)
    assert "v_equals_l2" in result.boundary_labels


def test_just_below_and_above_high_cost_value_boundaries():
    theta, delta, s, c = 0.6, 0.2, 10.0, 4.0
    l1 = c / (delta * theta)
    no_effort = s / theta
    assert solve(theta, delta, s, c, l1 - 1e-5).optimal_regions == ("S2",)
    assert solve(theta, delta, s, c, l1 + 1e-5).optimal_regions == ("S1",)
    assert solve(theta, delta, s, c, no_effort - 1e-5).optimal_regions == ("S3",)
    assert solve(theta, delta, s, c, no_effort + 1e-5).optimal_regions == ("S2",)


def test_just_below_and_above_low_cost_value_boundary():
    theta, delta, s, c = 0.6, 0.5, 10.0, 2.0
    l2 = (s + c) / ((1.0 + delta) * theta)
    assert solve(theta, delta, s, c, l2 - 1e-5).optimal_regions == ("S3",)
    assert solve(theta, delta, s, c, l2 + 1e-5).optimal_regions == ("S1",)


def test_crossover_above_and_below_boundary():
    theta, s, c = 0.6, 10.0, 2.0
    delta = c / s
    threshold = s / theta
    assert solve(theta, delta, s, c, threshold + 1e-4).optimal_regions == ("S1",)
    assert solve(theta, delta, s, c, threshold - 1e-4).optimal_regions == ("S3",)


def test_s1_representative_handles_floating_point_effort_indifference_at_lower_bound():
    # At the exact paper boundary, binary floating-point evaluation of
    # theta*(1+delta)*p - s can round just below c for this valid instance.
    # The family lower bound remains exact; only its representative moves an
    # immaterial amount into the same optimal half-line to satisfy M6's rule.
    result = solve(theta=0.2, delta=0.3, s=2.0, c=0.4, v=20.0)
    family = result.contract_families[0]
    assert result.optimal_regions == ("S1",)
    assert family.penalty_lower_bound == pytest.approx(result.l2)
    assert family.representative_penalty >= family.penalty_lower_bound
    assert family.representative_penalty == pytest.approx(family.penalty_lower_bound, rel=1e-10)
    response = supplier_best_response(
        upfront_payment=family.representative_fixed_payment,
        order_quantity=1.0,
        shortage_penalty=family.representative_penalty,
        reliability=0.2,
        improvement_effect=0.3,
        production_cost=2.0,
        improvement_cost=0.4,
    )
    assert response.effort is True
    assert family.note is not None and "numerical guard" in family.note


def test_s2_upper_penalty_endpoint_is_effort_indifference_but_representative_is_interior():
    result = solve(v=25.0)
    family = result.contract_families[0]
    theta, delta, s, c = 0.6, 0.2, 10.0, 4.0
    upper = family.penalty_upper_bound
    assert upper == pytest.approx(c / (delta * theta))
    assert family.representative_penalty < upper
    assert isclose(c, theta * delta * upper * 1.0, rel_tol=1e-12, abs_tol=1e-12)

    # At the exact upper endpoint M6's weak tie convention selects effort.
    endpoint_response = supplier_best_response(
        upfront_payment=family.fixed_payment_at(upper),
        order_quantity=1.0,
        shortage_penalty=upper,
        reliability=theta,
        improvement_effect=delta,
        production_cost=s,
        improvement_cost=c,
    )
    assert endpoint_response.effort is True

    # The chosen interior representative must produce without effort.
    representative_response = supplier_best_response(
        upfront_payment=family.representative_fixed_payment,
        order_quantity=1.0,
        shortage_penalty=family.representative_penalty,
        reliability=theta,
        improvement_effect=delta,
        production_cost=s,
        improvement_cost=c,
    )
    assert representative_response.production_quantity == pytest.approx(1.0)
    assert representative_response.effort is False


def test_boundary_ordering_invariants():
    for theta, s, ratio, delta in product(
        (0.2, 0.4, 0.6),
        (2.0, 5.0, 10.0),
        (0.2, 0.5, 0.8),
        (0.1, 0.3, 0.6),
    ):
        if theta * (1.0 + delta) >= 1.0:
            continue
        c = ratio * s
        if delta < ratio:
            # Inputs are valid even if the product value selects no trade.
            result = solve_model_s(
                reliability=theta, improvement_effect=delta,
                production_cost=s, improvement_cost=c, product_value=0.0,
            )
            assert result.l1 > result.l2 > result.no_effort_value_threshold
        elif delta > ratio:
            result = solve_model_s(
                reliability=theta, improvement_effect=delta,
                production_cost=s, improvement_cost=c, product_value=0.0,
            )
            assert result.no_effort_value_threshold > result.l2 > result.l1
        else:
            result = solve_model_s(
                reliability=theta, improvement_effect=delta,
                production_cost=s, improvement_cost=c, product_value=0.0,
            )
            assert result.l1 == pytest.approx(result.l2)
            assert result.l1 == pytest.approx(result.no_effort_value_threshold)


def test_s1_penalty_family_samples_all_induce_effort_and_bind_ir():
    result = solve(v=40.0)
    family = result.contract_families[0]
    for penalty in (
        family.penalty_lower_bound,
        family.penalty_lower_bound + 1.0,
        family.penalty_lower_bound + 100.0,
    ):
        upfront = family.fixed_payment_at(penalty)
        response = supplier_best_response(
            upfront_payment=upfront,
            order_quantity=1.0,
            shortage_penalty=penalty,
            reliability=0.6,
            improvement_effect=0.2,
            production_cost=10.0,
            improvement_cost=4.0,
        )
        assert response.production_quantity == pytest.approx(1.0)
        assert response.effort is True
        assert response.expected_profit == pytest.approx(0.0, abs=1e-9)


def test_derived_boundary_overflow_is_rejected():
    with pytest.raises(ValueError, match="boundaries overflow"):
        solve_model_s(
            reliability=0.1,
            improvement_effect=0.1,
            production_cost=1e308,
            improvement_cost=5e307,
            product_value=1.0,
        )


def test_fixed_payment_formula_accepts_values_within_family_and_rejects_outside():
    family = solve(v=25.0).contract_families[0]
    assert family.fixed_payment_at(25.0) == pytest.approx(20.0)
    with pytest.raises(ValueError, match="below"):
        family.fixed_payment_at(10.0)
    with pytest.raises(ValueError, match="above"):
        family.fixed_payment_at(40.0)


def test_representative_contracts_recompute_analytic_buyer_profit():
    cases = [
        (0.6, 0.2, 10.0, 4.0, 40.0),
        (0.6, 0.2, 10.0, 4.0, 25.0),
        (0.6, 0.5, 10.0, 2.0, 20.0),
    ]
    for theta, delta, s, c, v in cases:
        result = solve(theta, delta, s, c, v)
        for family in result.contract_families:
            if family.region == "S3":
                expected = 0.0
            elif family.region == "S1":
                expected = theta * (1.0 + delta) * v - s - c
            else:
                expected = theta * v - s
            assert family.buyer_profit == pytest.approx(expected)
            assert family.supplier_profit == pytest.approx(0.0, abs=1e-10)


def test_independent_p11_p12_p2_oracle_on_deterministic_grid():
    combinations = 0
    for s, c_ratio, delta, theta in product(
        (2.0, 5.0, 10.0),
        (0.2, 0.5, 0.8),
        (0.1, 0.3, 0.6),
        (0.2, 0.4, 0.6),
    ):
        if theta * (1.0 + delta) >= 1.0:
            continue
        c = c_ratio * s
        l1 = c / (delta * theta)
        l2 = (s + c) / ((1.0 + delta) * theta)
        no_effort = s / theta
        values = {
            0.5 * no_effort,
            no_effort,
            (no_effort + l1) / 2.0,
            l1,
            (l1 + l2) / 2.0,
            l2,
            1.5 * max(l1, l2),
        }
        for v in sorted(values):
            result = solve_model_s(
                reliability=theta,
                improvement_effect=delta,
                production_cost=s,
                improvement_cost=c,
                product_value=v,
            )
            oracle = _subproblem_oracle(theta, delta, s, c, v)
            assert result.buyer_profit == pytest.approx(oracle, rel=1e-9, abs=1e-9), (
                theta, delta, s, c, v, result.optimal_regions, result.buyer_profit, oracle
            )
            combinations += 1
    assert combinations >= 300


@pytest.mark.parametrize(
    "overrides",
    [
        {"reliability": True},
        {"reliability": 0.0},
        {"reliability": 1.0},
        {"reliability": float("nan")},
        {"improvement_effect": 0.0},
        {"improvement_effect": -0.1},
        {"improvement_effect": float("inf")},
        {"production_cost": 0.0},
        {"production_cost": -1.0},
        {"improvement_cost": 0.0},
        {"improvement_cost": 10.0},
        {"improvement_cost": -0.1},
        {"product_value": -0.1},
        {"product_value": float("nan")},
        {"improvement_effect": 0.8, "reliability": 0.6},
    ],
)
def test_invalid_inputs_are_rejected(overrides):
    values = {
        "reliability": 0.6,
        "improvement_effect": 0.2,
        "production_cost": 10.0,
        "improvement_cost": 4.0,
        "product_value": 40.0,
    }
    values.update(overrides)
    with pytest.raises(ValueError):
        solve_model_s(**values)
