"""Li & Tang complete-information benchmark (Model S), Proposition 2.

This module adds the buyer's closed-form Model S contract choice on top of the
supplier best response already implemented in :mod:`medsource.li_tang`.
It intentionally excludes Models AR/AC, partial disruptions, continuous
effort, and any connection to the Track A optimization models.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isclose, isfinite
from numbers import Real

from medsource.li_tang import SupplierResponse, supplier_best_response


_BOUNDARY_REL_TOL = 1e-10
_BOUNDARY_ABS_TOL = 1e-12
_PROFIT_TOL = 1e-9
_REPRESENTATIVE_EPS = 1e-12


@dataclass(frozen=True, slots=True)
class ContractFamily:
    """A set of optimal contracts sharing one induced supplier action.

    For a trade family, the upfront payment is affine in the penalty:
    ``X = fixed_payment_intercept + fixed_payment_penalty_slope * p``.
    ``penalty_upper_bound=None`` denotes an unbounded interval.
    """

    region: str
    order_quantity: float
    supplier_effort: bool
    supplier_production_quantity: float
    penalty_lower_bound: float | None
    penalty_upper_bound: float | None
    fixed_payment_intercept: float
    fixed_payment_penalty_slope: float
    representative_penalty: float | None
    representative_fixed_payment: float
    buyer_profit: float
    supplier_profit: float
    note: str | None = None

    def fixed_payment_at(self, penalty: Real) -> float:
        """Return the binding-IR fixed payment for a penalty in this family."""
        if self.penalty_lower_bound is None:
            raise ValueError(f"{self.region} is a no-trade outcome; it has no penalty.")
        if isinstance(penalty, bool) or not isinstance(penalty, Real):
            raise ValueError("penalty must be a finite real number.")
        value = float(penalty)
        if not isfinite(value) or value < 0.0:
            raise ValueError("penalty must be finite and non-negative.")
        if value < self.penalty_lower_bound and not isclose(
            value, self.penalty_lower_bound,
            rel_tol=_BOUNDARY_REL_TOL,
            abs_tol=_BOUNDARY_ABS_TOL,
        ):
            raise ValueError("penalty is below this contract family's lower bound.")
        if (
            self.penalty_upper_bound is not None
            and value > self.penalty_upper_bound
            and not isclose(
                value,
                self.penalty_upper_bound,
                rel_tol=_BOUNDARY_REL_TOL,
                abs_tol=_BOUNDARY_ABS_TOL,
            )
        ):
            raise ValueError("penalty is above this contract family's upper bound.")
        return self.fixed_payment_intercept + self.fixed_payment_penalty_slope * value


@dataclass(frozen=True, slots=True)
class ModelSResult:
    """Set-valued optimal solution and the Model S decision boundaries."""

    reliability: float
    improvement_effect: float
    production_cost: float
    improvement_cost: float
    product_value: float
    improvement_cost_regime: str
    l1: float
    l2: float
    no_effort_value_threshold: float
    optimal_regions: tuple[str, ...]
    boundary_labels: tuple[str, ...]
    buyer_profit: float
    supplier_profit: float
    contract_families: tuple[ContractFamily, ...]


def _finite_real(name: str, value: Real) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite real number.")
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite real number.") from exc
    if not isfinite(result):
        raise ValueError(f"{name} must be finite.")
    return result


def _compare(left: float, right: float) -> int:
    """Three-way comparison with one centralized boundary tolerance."""
    if isclose(
        left,
        right,
        rel_tol=_BOUNDARY_REL_TOL,
        abs_tol=_BOUNDARY_ABS_TOL,
    ):
        return 0
    return -1 if left < right else 1


def _buyer_profit_from_contract(
    *,
    product_value: float,
    order_quantity: float,
    penalty: float,
    upfront_payment: float,
    response: SupplierResponse,
) -> float:
    """Recompute Equation (3) from the M6 supplier response."""
    z = response.production_quantity
    reliability = response.effective_reliability
    expected_delivered = reliability * min(z, 1.0)
    expected_shortage = (
        reliability * max(order_quantity - z, 0.0)
        + (1.0 - reliability) * order_quantity
    )
    return product_value * expected_delivered - upfront_payment + penalty * expected_shortage


def _trade_family(
    *,
    region: str,
    effort: bool,
    penalty_min: float,
    penalty_max: float | None,
    representative_penalty: float,
    reliability: float,
    improvement_effect: float,
    production_cost: float,
    improvement_cost: float,
    product_value: float,
    representative_note: str | None = None,
) -> ContractFamily:
    """Build and internally verify one binding-IR family of optimal contracts."""
    q = 1.0
    if effort:
        intercept = production_cost + improvement_cost
        slope = 1.0 - reliability * (1.0 + improvement_effect)
    else:
        intercept = production_cost
        slope = 1.0 - reliability

    x = intercept + slope * representative_penalty
    if not isfinite(x):
        raise ValueError("derived fixed payment overflows the finite numeric range.")
    response = supplier_best_response(
        upfront_payment=x,
        order_quantity=q,
        shortage_penalty=representative_penalty,
        reliability=reliability,
        improvement_effect=improvement_effect,
        production_cost=production_cost,
        improvement_cost=improvement_cost,
    )

    if response.production_quantity != q or response.effort is not effort:
        raise ArithmeticError(
            f"Internal Model S contract error: {region} representative does not induce "
            "its stated supplier action under the M6 best response."
        )
    if not isclose(
        response.expected_profit,
        0.0,
        rel_tol=_BOUNDARY_REL_TOL,
        abs_tol=_PROFIT_TOL,
    ):
        raise ArithmeticError(
            f"Internal Model S contract error: {region} representative violates binding IR."
        )

    buyer_profit = _buyer_profit_from_contract(
        product_value=product_value,
        order_quantity=q,
        penalty=representative_penalty,
        upfront_payment=x,
        response=response,
    )
    if not isfinite(buyer_profit):
        raise ValueError("derived buyer profit overflows the finite numeric range.")
    default_note = (
        "The penalty interval is a set of optimal contracts; no unique penalty is "
        "selected by the paper."
        if region == "S1"
        else "The upper endpoint is an effort-indifference point. The representative "
             "uses an interior penalty so M6's effort-on-weak-tie rule induces no effort."
    )
    return ContractFamily(
        region=region,
        order_quantity=q,
        supplier_effort=effort,
        supplier_production_quantity=q,
        penalty_lower_bound=penalty_min,
        penalty_upper_bound=penalty_max,
        fixed_payment_intercept=intercept,
        fixed_payment_penalty_slope=slope,
        representative_penalty=representative_penalty,
        representative_fixed_payment=x,
        buyer_profit=buyer_profit,
        supplier_profit=response.expected_profit,
        note=representative_note or default_note,
    )


def _no_trade_family(
    *,
    reliability: float,
    improvement_effect: float,
    production_cost: float,
    improvement_cost: float,
) -> ContractFamily:
    response = supplier_best_response(
        upfront_payment=0.0,
        order_quantity=0.0,
        shortage_penalty=0.0,
        reliability=reliability,
        improvement_effect=improvement_effect,
        production_cost=production_cost,
        improvement_cost=improvement_cost,
    )
    return ContractFamily(
        region="S3",
        order_quantity=0.0,
        supplier_effort=False,
        supplier_production_quantity=0.0,
        penalty_lower_bound=None,
        penalty_upper_bound=None,
        fixed_payment_intercept=0.0,
        fixed_payment_penalty_slope=0.0,
        representative_penalty=None,
        representative_fixed_payment=0.0,
        buyer_profit=0.0,
        supplier_profit=response.expected_profit,
        note="No order; penalty is not applicable.",
    )


def solve_model_s(
    *,
    reliability: Real,
    improvement_effect: Real,
    production_cost: Real,
    improvement_cost: Real,
    product_value: Real,
) -> ModelSResult:
    """Solve Li & Tang's complete-information Model S.

    The returned ``contract_families`` contains every optimal outcome on
    equality boundaries. The function is standard-library only apart from
    reusing the already accepted M6 supplier response.
    """
    theta = _finite_real("reliability", reliability)
    delta = _finite_real("improvement_effect", improvement_effect)
    s = _finite_real("production_cost", production_cost)
    c = _finite_real("improvement_cost", improvement_cost)
    v = _finite_real("product_value", product_value)

    if not 0.0 < theta < 1.0:
        raise ValueError("reliability must lie strictly between zero and one.")
    if delta <= 0.0:
        raise ValueError("improvement_effect must be strictly positive.")
    if s <= 0.0:
        raise ValueError("production_cost must be strictly positive.")
    if not 0.0 < c < s:
        raise ValueError("improvement_cost must be strictly between zero and production_cost.")
    if theta * (1.0 + delta) >= 1.0:
        raise ValueError("Require reliability*(1+improvement_effect) < 1.")
    if v < 0.0:
        raise ValueError("product_value must be non-negative.")

    l1 = c / (delta * theta)
    l2 = (s + c) / ((1.0 + delta) * theta)
    no_effort_threshold = s / theta
    if not all(isfinite(value) for value in (l1, l2, no_effort_threshold)):
        raise ValueError("derived Model S boundaries overflow the finite numeric range.")
    cost_ratio = c / s
    branch_cmp = _compare(delta, cost_ratio)
    value_l1_cmp = _compare(v, l1)
    value_l2_cmp = _compare(v, l2)
    value_no_effort_cmp = _compare(v, no_effort_threshold)

    if branch_cmp < 0:
        regime = "high_improvement_cost_relative_to_effect"
        if value_l1_cmp > 0:
            regions = ("S1",)
        elif value_l1_cmp == 0:
            regions = ("S1", "S2")
        elif value_no_effort_cmp > 0:
            regions = ("S2",)
        elif value_no_effort_cmp == 0:
            regions = ("S2", "S3")
        else:
            regions = ("S3",)
    elif branch_cmp > 0:
        regime = "low_improvement_cost_relative_to_effect"
        if value_l2_cmp > 0:
            regions = ("S1",)
        elif value_l2_cmp == 0:
            regions = ("S1", "S3")
        else:
            regions = ("S3",)
    else:
        regime = "crossover"
        if value_no_effort_cmp > 0:
            regions = ("S1",)
        elif value_no_effort_cmp == 0:
            regions = ("S1", "S3")
        else:
            regions = ("S3",)

    boundaries: list[str] = []
    if branch_cmp == 0:
        boundaries.append("delta_equals_c_over_s")
    if value_l1_cmp == 0:
        boundaries.append("v_equals_l1")
    if value_l2_cmp == 0:
        boundaries.append("v_equals_l2")
    if value_no_effort_cmp == 0:
        boundaries.append("v_equals_s_over_theta")

    contracts: list[ContractFamily] = []
    for region in regions:
        if region == "S1":
            p_min = max(l1, l2)
            p_rep = p_min
            try:
                family = _trade_family(
                    region="S1",
                    effort=True,
                    penalty_min=p_min,
                    penalty_max=None,
                    representative_penalty=p_rep,
                    reliability=theta,
                    improvement_effect=delta,
                    production_cost=s,
                    improvement_cost=c,
                    product_value=v,
                )
            except ArithmeticError as exc:
                # The exact mathematical lower endpoint is an effort-indifference
                # point. Floating multiplication can round the M6 weak-inequality
                # check one ulp against effort. Move a negligible distance into the
                # same optimal half-line rather than modifying the accepted M6 code.
                if "does not induce" not in str(exc):
                    raise
                p_rep = p_min + max(1.0, abs(p_min)) * _REPRESENTATIVE_EPS
                if not isfinite(p_rep):
                    raise ValueError(
                        "S1 representative penalty overflows the finite numeric range."
                    )
                family = _trade_family(
                    region="S1",
                    effort=True,
                    penalty_min=p_min,
                    penalty_max=None,
                    representative_penalty=p_rep,
                    reliability=theta,
                    improvement_effect=delta,
                    production_cost=s,
                    improvement_cost=c,
                    product_value=v,
                    representative_note=(
                        "The full optimal family starts at the exact lower bound. "
                        "The representative is shifted by a negligible numerical guard "
                        "only because floating-point evaluation at the weak "
                        "effort-indifference boundary did not trigger M6's <= tie rule."
                    ),
                )
            contracts.append(family)
        elif region == "S2":
            p_min = no_effort_threshold
            p_max = l1
            p_rep = (p_min + p_max) / 2.0
            contracts.append(
                _trade_family(
                    region="S2",
                    effort=False,
                    penalty_min=p_min,
                    penalty_max=p_max,
                    representative_penalty=p_rep,
                    reliability=theta,
                    improvement_effect=delta,
                    production_cost=s,
                    improvement_cost=c,
                    product_value=v,
                )
            )
        else:
            contracts.append(
                _no_trade_family(
                    reliability=theta,
                    improvement_effect=delta,
                    production_cost=s,
                    improvement_cost=c,
                )
            )

    profits = tuple(contract.buyer_profit for contract in contracts)
    best_profit = max(profits)
    profit_scale = max(1.0, abs(v * theta * (1.0 + delta)), abs(s), abs(c))
    tie_profit_tolerance = _BOUNDARY_REL_TOL * profit_scale + _BOUNDARY_ABS_TOL
    if any(abs(p - best_profit) > tie_profit_tolerance for p in profits):
        raise ArithmeticError(
            "Internal Model S error: returned tied regions have unequal buyer profits."
        )

    return ModelSResult(
        reliability=theta,
        improvement_effect=delta,
        production_cost=s,
        improvement_cost=c,
        product_value=v,
        improvement_cost_regime=regime,
        l1=l1,
        l2=l2,
        no_effort_value_threshold=no_effort_threshold,
        optimal_regions=regions,
        boundary_labels=tuple(boundaries),
        buyer_profit=best_profit,
        supplier_profit=0.0,
        contract_families=tuple(contracts),
    )
