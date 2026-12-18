"""Verified base-model supplier response from Li & Tang (2026), Proposition 1.

This module implements only the paper's base all-or-nothing disruption model.
It does not implement the partial-disruption or continuous-effort extensions,
nor any of the buyer's optimal-contract problems (Models S, AR, or AC).
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from numbers import Real


@dataclass(frozen=True, slots=True)
class SupplierResponse:
    """Optimal supplier action for one contract and one supplier type."""

    production_quantity: float
    effort: bool
    effective_reliability: float
    regime: str
    expected_profit: float


def _finite_real(name: str, value: Real) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite real number.")
    result = float(value)
    if not isfinite(result):
        raise ValueError(f"{name} must be finite.")
    return result


def expected_supplier_profit(
    *,
    upfront_payment: Real,
    order_quantity: Real,
    shortage_penalty: Real,
    reliability: Real,
    improvement_effect: Real,
    production_cost: Real,
    improvement_cost: Real,
    production_quantity: Real,
    effort: bool,
) -> float:
    """Evaluate Equation (1) for a specified production/effort action.

    Under the base all-or-nothing model, output rate is one with probability
    theta*(1 + delta*effort) and zero otherwise. Production cost is paid on all
    produced units, including units lost when disruption occurs.
    """
    x = _finite_real("upfront_payment", upfront_payment)
    q = _finite_real("order_quantity", order_quantity)
    p = _finite_real("shortage_penalty", shortage_penalty)
    theta = _finite_real("reliability", reliability)
    delta = _finite_real("improvement_effect", improvement_effect)
    s = _finite_real("production_cost", production_cost)
    c = _finite_real("improvement_cost", improvement_cost)
    z = _finite_real("production_quantity", production_quantity)

    if type(effort) is not bool:
        raise ValueError("effort must be a boolean.")
    if x < 0.0 or q < 0.0 or p < 0.0 or s < 0.0 or c < 0.0 or z < 0.0:
        raise ValueError("Payments, quantities, costs, and penalties must be non-negative.")
    if not 0.0 < theta < 1.0:
        raise ValueError("reliability must lie strictly between zero and one.")
    if delta < 0.0 or theta * (1.0 + delta) >= 1.0:
        raise ValueError("Require delta >= 0 and reliability*(1+delta) < 1.")

    effective_reliability = theta * (1.0 + delta * int(effort))
    expected_shortage = (
        effective_reliability * max(q - z, 0.0)
        + (1.0 - effective_reliability) * q
    )
    return x - s * z - p * expected_shortage - c * int(effort)


def supplier_best_response(
    *,
    upfront_payment: Real,
    order_quantity: Real,
    shortage_penalty: Real,
    reliability: Real,
    improvement_effect: Real,
    production_cost: Real,
    improvement_cost: Real,
) -> SupplierResponse:
    """Return the Proposition 1 best response for a non-negative contract.

    Proposition 1 divides the penalty space at s/[theta*(1+delta)] and s/theta.
    At the lower boundary we select no production (the paper's part (iii)); at
    the upper boundary we use part (i). At an effort-indifference boundary in
    parts (i) and (ii), effort is selected, matching the paper's weak ``<=``.
    These are explicit tie-breaks only; they do not change optimal profit.
    """
    x = _finite_real("upfront_payment", upfront_payment)
    q = _finite_real("order_quantity", order_quantity)
    p = _finite_real("shortage_penalty", shortage_penalty)
    theta = _finite_real("reliability", reliability)
    delta = _finite_real("improvement_effect", improvement_effect)
    s = _finite_real("production_cost", production_cost)
    c = _finite_real("improvement_cost", improvement_cost)

    if x < 0.0 or q < 0.0 or p < 0.0 or s <= 0.0 or c < 0.0:
        raise ValueError(
            "Require non-negative payment, quantity, penalty and improvement cost, "
            "with strictly positive production cost."
        )
    if not 0.0 < theta < 1.0:
        raise ValueError("reliability must lie strictly between zero and one.")
    if delta < 0.0 or theta * (1.0 + delta) >= 1.0:
        raise ValueError("Require delta >= 0 and reliability*(1+delta) < 1.")

    if q == 0.0:
        production = 0.0
        effort = False
        regime = "zero_order"
    else:
        effort_penalty_threshold = s / (theta * (1.0 + delta))
        no_effort_penalty_threshold = s / theta

        if p <= effort_penalty_threshold:
            # Proposition 1(iii): neither process has a strictly positive
            # expected operating margin. At equality, no production is chosen.
            production = 0.0
            effort = False
            regime = "no_production"
        elif p >= no_effort_penalty_threshold:
            # Proposition 1(i): producing q is profitable without effort;
            # effort is worthwhile when its avoided expected penalty exceeds c.
            effort = c <= theta * delta * p * q
            production = q
            regime = "full_production_with_effort" if effort else "full_production_without_effort"
        else:
            # Proposition 1(ii): only the improved process can make production
            # profitable. The weak inequality implements the paper's stated tie.
            effort_margin = theta * (1.0 + delta) * p * q - s * q
            effort = c <= effort_margin
            production = q if effort else 0.0
            regime = "full_production_with_effort" if effort else "no_production"

    effective_reliability = theta * (1.0 + delta * int(effort))
    profit = expected_supplier_profit(
        upfront_payment=x,
        order_quantity=q,
        shortage_penalty=p,
        reliability=theta,
        improvement_effect=delta,
        production_cost=s,
        improvement_cost=c,
        production_quantity=production,
        effort=effort,
    )
    return SupplierResponse(
        production_quantity=production,
        effort=effort,
        effective_reliability=effective_reliability,
        regime=regime,
        expected_profit=profit,
    )
