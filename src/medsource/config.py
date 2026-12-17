"""Immutable canonical model inputs and validation."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from numbers import Real
from typing import Final


def _numeric_tuple(name: str, values: tuple[float, ...]) -> tuple[float, ...]:
    """Validate numeric inputs and return their float representation."""
    checked: list[float] = []
    for index, value in enumerate(values):
        if isinstance(value, bool) or not isinstance(value, Real):
            raise ValueError(f"{name}[{index}] must be a finite real number.")
        number = float(value)
        if not isfinite(number):
            raise ValueError(f"{name}[{index}] must be finite.")
        checked.append(number)
    return tuple(checked)


@dataclass(frozen=True, slots=True)
class ModelConfig:
    """Inputs for the one-product, one-period MedSource v1.0 model.

    Supplier-indexed tuples use the same order everywhere. ``p_local_survival``
    is conditional on the supplier's region not being in a regional outage.
    All cost and quantity values are synthetic normalized units.
    """

    supplier_ids: tuple[str, ...] = ("S1", "S2", "S3", "S4", "S5")
    region_names: tuple[str, ...] = ("A", "B")
    supplier_regions: tuple[str, ...] = ("A", "A", "B", "B", "B")
    european_flags: tuple[bool, ...] = (False, True, False, True, False)

    capacity: tuple[float, ...] = (30.0, 25.0, 30.0, 25.0, 30.0)
    p_local_survival: tuple[float, ...] = (0.97, 0.94, 0.95, 0.98, 0.90)
    regional_outage_probability: tuple[float, ...] = (0.06, 0.08)
    reservation_fee_base: tuple[float, ...] = (0.22, 0.25, 0.18, 0.27, 0.20)
    calloff_cost_base: tuple[float, ...] = (1.00, 1.12, 0.88, 1.20, 0.92)

    demand: float = 70.0
    emergency_capacity: float = 20.0
    emergency_reservation_fee: float = 0.40
    emergency_calloff_cost: float = 2.20
    shortage_penalty: float = 8.00
    european_premium: float = 0.10

    def __post_init__(self) -> None:
        if not self.supplier_ids or any(
            not isinstance(item, str) or not item.strip() for item in self.supplier_ids
        ):
            raise ValueError("supplier_ids must contain non-empty strings.")
        n = len(self.supplier_ids)
        if len(set(self.supplier_ids)) != n:
            raise ValueError("supplier_ids must be unique.")
        if not self.region_names or any(
            not isinstance(item, str) or not item.strip() for item in self.region_names
        ):
            raise ValueError("region_names must contain non-empty strings.")
        if len(set(self.region_names)) != len(self.region_names):
            raise ValueError("region_names must be unique.")

        supplier_fields = {
            "supplier_regions": self.supplier_regions,
            "european_flags": self.european_flags,
            "capacity": self.capacity,
            "p_local_survival": self.p_local_survival,
            "reservation_fee_base": self.reservation_fee_base,
            "calloff_cost_base": self.calloff_cost_base,
        }
        for field_name, values in supplier_fields.items():
            if len(values) != n:
                raise ValueError(f"{field_name} must contain one entry per supplier.")

        if any(type(flag) is not bool for flag in self.european_flags):
            raise ValueError("european_flags must contain booleans.")

        g = len(self.region_names)
        if len(self.regional_outage_probability) != g:
            raise ValueError("regional_outage_probability must contain one entry per region.")
        unknown_regions = set(self.supplier_regions).difference(self.region_names)
        if unknown_regions:
            raise ValueError(f"Unknown supplier region(s): {sorted(unknown_regions)}")
        empty_regions = set(self.region_names).difference(self.supplier_regions)
        if empty_regions:
            raise ValueError(
                f"Every configured region must contain a supplier: {sorted(empty_regions)}"
            )

        probability_fields = {
            "p_local_survival": self.p_local_survival,
            "regional_outage_probability": self.regional_outage_probability,
            "european_premium": (self.european_premium,),
        }
        for name, raw_values in probability_fields.items():
            values = _numeric_tuple(name, raw_values)
            if any(not 0.0 <= value <= 1.0 for value in values):
                raise ValueError(f"{name} values must lie in [0, 1].")

        nonnegative_fields = {
            "capacity": self.capacity,
            "reservation_fee_base": self.reservation_fee_base,
            "calloff_cost_base": self.calloff_cost_base,
            "demand": (self.demand,),
            "emergency_capacity": (self.emergency_capacity,),
            "emergency_reservation_fee": (self.emergency_reservation_fee,),
            "emergency_calloff_cost": (self.emergency_calloff_cost,),
            "shortage_penalty": (self.shortage_penalty,),
        }
        for name, raw_values in nonnegative_fields.items():
            values = _numeric_tuple(name, raw_values)
            if any(value < 0.0 for value in values):
                raise ValueError(f"{name} values must be non-negative.")

    @property
    def region_index_by_name(self) -> dict[str, int]:
        """Map region names to stable zero-based positions."""
        return {name: index for index, name in enumerate(self.region_names)}

    @property
    def effective_reservation_fee(self) -> tuple[float, ...]:
        """Reservation fee including the synthetic European premium."""
        return tuple(
            base * (1.0 + self.european_premium * is_european)
            for base, is_european in zip(self.reservation_fee_base, self.european_flags)
        )

    @property
    def effective_calloff_cost(self) -> tuple[float, ...]:
        """Call-off cost including the synthetic European premium."""
        return tuple(
            base * (1.0 + self.european_premium * is_european)
            for base, is_european in zip(self.calloff_cost_base, self.european_flags)
        )

    @property
    def outage_probability_by_region(self) -> dict[str, float]:
        return dict(zip(self.region_names, self.regional_outage_probability))


CANONICAL_CONFIG: Final[ModelConfig] = ModelConfig()
