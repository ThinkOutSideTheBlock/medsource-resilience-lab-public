from itertools import product

import pytest

from medsource.li_tang import expected_supplier_profit, supplier_best_response


def call(**overrides):
    values = {
        "upfront_payment": 5.0,
        "order_quantity": 1.0,
        "shortage_penalty": 3.0,
        "reliability": 0.8,
        "improvement_effect": 0.2,
        "production_cost": 2.0,
        "improvement_cost": 0.1,
    }
    values.update(overrides)
    return supplier_best_response(**values)


def test_proposition_1_i_produces_without_effort_when_effort_is_too_costly():
    result = call(shortage_penalty=3.0, improvement_cost=0.5)
    assert result.production_quantity == pytest.approx(1.0)
    assert result.effort is False
    assert result.regime == "full_production_without_effort"
    assert result.effective_reliability == pytest.approx(0.8)


def test_proposition_1_i_effort_if_avoided_penalty_covers_effort_cost():
    # theta * delta * p * q = 0.8 * 0.2 * 4 * 1 = 0.64
    result = call(shortage_penalty=4.0, improvement_cost=0.6)
    assert result.production_quantity == pytest.approx(1.0)
    assert result.effort is True
    assert result.effective_reliability == pytest.approx(0.96)


def test_proposition_1_i_effort_indifference_uses_weak_inequality():
    result = call(shortage_penalty=4.0, improvement_cost=0.64)
    assert result.effort is True
    assert result.production_quantity == pytest.approx(1.0)


def test_proposition_1_ii_produces_only_with_effort_when_profitable():
    # Lower threshold = 2/(0.8*1.2) ~= 2.0833; upper = 2/0.8 = 2.5.
    # At p=2.2 the effort operating margin is 0.8*1.2*2.2 - 2 = 0.112.
    result = call(shortage_penalty=2.2, improvement_cost=0.1)
    assert result.production_quantity == pytest.approx(1.0)
    assert result.effort is True
    assert result.expected_profit == pytest.approx(5.0 - 2.0 - 2.2 * 0.04 - 0.1)


def test_proposition_1_ii_does_not_produce_when_effort_is_too_costly():
    result = call(shortage_penalty=2.2, improvement_cost=0.2)
    assert result.production_quantity == pytest.approx(0.0)
    assert result.effort is False
    assert result.regime == "no_production"


def test_lower_penalty_boundary_uses_no_production_tie_break():
    theta, delta, s = 0.8, 0.2, 2.0
    lower = s / (theta * (1.0 + delta))
    result = call(shortage_penalty=lower, improvement_cost=0.0)
    assert result.production_quantity == pytest.approx(0.0)
    assert result.effort is False


def test_upper_penalty_boundary_follows_proposition_1_i():
    theta, s = 0.8, 2.0
    upper = s / theta
    result = call(shortage_penalty=upper, improvement_cost=0.3)
    assert result.production_quantity == pytest.approx(1.0)
    assert result.effort is True


def test_zero_order_does_not_trigger_effort():
    result = call(order_quantity=0.0, improvement_cost=0.0)
    assert result.production_quantity == pytest.approx(0.0)
    assert result.effort is False
    assert result.regime == "zero_order"


def test_supplier_profit_matches_equation_1_for_nonproduction():
    result = call(shortage_penalty=1.0)
    expected = expected_supplier_profit(
        upfront_payment=5.0,
        order_quantity=1.0,
        shortage_penalty=1.0,
        reliability=0.8,
        improvement_effect=0.2,
        production_cost=2.0,
        improvement_cost=0.1,
        production_quantity=0.0,
        effort=False,
    )
    assert result.expected_profit == pytest.approx(expected)
    assert result.expected_profit == pytest.approx(4.0)


def test_best_response_profit_is_global_over_endpoint_actions_on_parameter_grid():
    # For fixed effort, the objective in z is piecewise linear with a kink at
    # z=q. Therefore checking z in {0,q} for both effort choices independently
    # verifies the selected response against the direct expected-profit formula.
    for theta, delta, s, q, p, c in product(
        (0.25, 0.5, 0.8),
        (0.1, 0.25),
        (0.5, 2.0),
        (0.5, 1.0, 2.0),
        (0.1, 1.0, 2.5, 5.0),
        (0.0, 0.1, 0.5, 1.5),
    ):
        if theta * (1.0 + delta) >= 1.0:
            continue
        args = {
            "upfront_payment": 3.0,
            "order_quantity": q,
            "shortage_penalty": p,
            "reliability": theta,
            "improvement_effect": delta,
            "production_cost": s,
            "improvement_cost": c,
        }
        response = supplier_best_response(**args)
        selected_profit = expected_supplier_profit(
            **args,
            production_quantity=response.production_quantity,
            effort=response.effort,
        )
        candidate_profits = [
            expected_supplier_profit(
                **args,
                production_quantity=z,
                effort=effort,
            )
            for z, effort in product((0.0, q), (False, True))
        ]
        assert selected_profit == pytest.approx(max(candidate_profits), abs=1e-10)


@pytest.mark.parametrize(
    "overrides",
    [
        {"reliability": 0.0},
        {"reliability": 1.0},
        {"improvement_effect": -0.1},
        {"improvement_effect": 0.5, "reliability": 0.8},
        {"production_cost": 0.0},
        {"shortage_penalty": -1.0},
        {"order_quantity": -1.0},
        {"improvement_cost": -0.1},
        {"upfront_payment": float("nan")},
    ],
)
def test_invalid_inputs_are_rejected(overrides):
    with pytest.raises(ValueError):
        call(**overrides)
