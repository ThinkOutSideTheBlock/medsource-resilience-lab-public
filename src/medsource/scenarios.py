"""Exact enumeration and probability aggregation for MedSource v1.0."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from itertools import product
from math import prod
from typing import Iterable

from .config import ModelConfig


@dataclass(frozen=True, slots=True)
class PrimitiveScenario:
    """One of the 2^(|G|+|I|) primitive regional/local event combinations."""

    regional_outages: tuple[int, ...]
    local_failures: tuple[int, ...]
    availability: tuple[int, ...]
    probability: float


@dataclass(frozen=True, slots=True)
class AvailabilityScenario:
    """A unique supplier-availability vector with its exact probability mass."""

    availability: tuple[int, ...]
    probability: float
    primitive_indices: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class ScenarioBundle:
    """Primitive records, exact aggregates, and an auditable index mapping.

    ``primitive_to_aggregate[k]`` is the aggregate index for primitive state k.
    It is ``None`` only when that primitive state has zero probability and its
    availability vector therefore has no positive aggregate probability.
    """

    primitive_scenarios: tuple[PrimitiveScenario, ...]
    availability_scenarios: tuple[AvailabilityScenario, ...]
    primitive_to_aggregate: tuple[int | None, ...]


def enumerate_primitive_scenarios(config: ModelConfig) -> tuple[PrimitiveScenario, ...]:
    """Enumerate all regional outage and local failure event combinations.

    Event bit order is stable: configured regions first, then suppliers in the
    configured supplier order. A bit value of 1 denotes an outage/failure.
    Zero-probability primitive combinations are retained for auditability.
    """
    region_index = config.region_index_by_name
    supplier_region_indices = tuple(region_index[name] for name in config.supplier_regions)
    gamma = config.regional_outage_probability
    p = config.p_local_survival

    records: list[PrimitiveScenario] = []
    for bits in product((0, 1), repeat=len(config.region_names) + len(config.supplier_ids)):
        regional_outages = tuple(bits[: len(config.region_names)])
        local_failures = tuple(bits[len(config.region_names) :])

        regional_mass = prod(
            gamma[g] if regional_outages[g] else (1.0 - gamma[g])
            for g in range(len(config.region_names))
        )
        local_mass = prod(
            (1.0 - p[i]) if local_failures[i] else p[i]
            for i in range(len(config.supplier_ids))
        )
        probability = regional_mass * local_mass

        availability = tuple(
            (1 - regional_outages[supplier_region_indices[i]]) * (1 - local_failures[i])
            for i in range(len(config.supplier_ids))
        )
        records.append(
            PrimitiveScenario(
                regional_outages=regional_outages,
                local_failures=local_failures,
                availability=availability,
                probability=probability,
            )
        )

    return tuple(records)


def direct_availability_probability(
    availability: Iterable[int], config: ModelConfig
) -> float:
    """Compute an aggregate vector's probability from the closed-form formula.

    This is deliberately separate from primitive enumeration so it can be used
    as an independent cross-check in tests and diagnostics.
    """
    a = tuple(int(bit) for bit in availability)
    if len(a) != len(config.supplier_ids) or any(bit not in (0, 1) for bit in a):
        raise ValueError("availability must be a binary vector with one bit per supplier.")

    gamma_by_region = config.outage_probability_by_region
    region_masses: list[float] = []
    for region in config.region_names:
        indices = [
            i
            for i, supplier_region in enumerate(config.supplier_regions)
            if supplier_region == region
        ]
        if any(a[i] == 1 for i in indices):
            mass = (1.0 - gamma_by_region[region]) * prod(
                config.p_local_survival[i] if a[i] else (1.0 - config.p_local_survival[i])
                for i in indices
            )
        else:
            mass = gamma_by_region[region] + (1.0 - gamma_by_region[region]) * prod(
                1.0 - config.p_local_survival[i] for i in indices
            )
        region_masses.append(mass)
    return prod(region_masses)


def build_scenario_bundle(config: ModelConfig) -> ScenarioBundle:
    """Build all primitive states and aggregate equal availability vectors.

    Aggregation is exact because the v1.0 recourse model depends on primitive
    events only through the binary supplier-availability vector.
    """
    primitive = enumerate_primitive_scenarios(config)
    mass_by_availability: dict[tuple[int, ...], float] = defaultdict(float)
    primitive_indices_by_availability: dict[tuple[int, ...], list[int]] = defaultdict(list)

    for index, state in enumerate(primitive):
        mass_by_availability[state.availability] += state.probability
        primitive_indices_by_availability[state.availability].append(index)

    positive_vectors = sorted(
        availability for availability, mass in mass_by_availability.items() if mass > 0.0
    )
    aggregate_index = {availability: index for index, availability in enumerate(positive_vectors)}

    aggregated = tuple(
        AvailabilityScenario(
            availability=availability,
            probability=mass_by_availability[availability],
            primitive_indices=tuple(primitive_indices_by_availability[availability]),
        )
        for availability in positive_vectors
    )
    primitive_to_aggregate = tuple(
        aggregate_index.get(state.availability) for state in primitive
    )

    return ScenarioBundle(
        primitive_scenarios=primitive,
        availability_scenarios=aggregated,
        primitive_to_aggregate=primitive_to_aggregate,
    )


def marginal_availability(bundle: ScenarioBundle, supplier_index: int) -> float:
    """Return the probability that a supplier is available."""
    return sum(
        scenario.probability * scenario.availability[supplier_index]
        for scenario in bundle.availability_scenarios
    )


def availability_covariance(
    bundle: ScenarioBundle, supplier_i: int, supplier_j: int
) -> float:
    """Return covariance between two suppliers' availability indicators."""
    mean_i = marginal_availability(bundle, supplier_i)
    mean_j = marginal_availability(bundle, supplier_j)
    cross_moment = sum(
        scenario.probability
        * scenario.availability[supplier_i]
        * scenario.availability[supplier_j]
        for scenario in bundle.availability_scenarios
    )
    return cross_moment - mean_i * mean_j
