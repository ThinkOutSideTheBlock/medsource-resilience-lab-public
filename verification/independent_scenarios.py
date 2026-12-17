"""Independent closed-form availability probabilities for verification.

This module intentionally does not import ``medsource.scenarios``. It shares
only the canonical parameter object, then derives the 2^N availability
probabilities directly from the regional/local probability model.
"""

from __future__ import annotations

from itertools import product
from math import prod
from typing import Iterable

from medsource.config import ModelConfig


def availability_distribution(
    config: ModelConfig,
) -> tuple[tuple[tuple[int, ...], float], ...]:
    """Enumerate all supplier availability vectors and their closed-form mass."""
    supplier_indices_by_region = {
        region: tuple(
            index
            for index, supplier_region in enumerate(config.supplier_regions)
            if supplier_region == region
        )
        for region in config.region_names
    }
    gamma = dict(zip(config.region_names, config.regional_outage_probability))
    p_local = config.p_local_survival
    records: list[tuple[tuple[int, ...], float]] = []

    for vector in product((0, 1), repeat=len(config.supplier_ids)):
        region_probabilities: list[float] = []
        for region, indices in supplier_indices_by_region.items():
            if any(vector[index] for index in indices):
                regional_mass = (1.0 - gamma[region]) * prod(
                    p_local[index] if vector[index] else 1.0 - p_local[index]
                    for index in indices
                )
            else:
                local_all_fail = prod(1.0 - p_local[index] for index in indices)
                regional_mass = gamma[region] + (1.0 - gamma[region]) * local_all_fail
            region_probabilities.append(regional_mass)

        probability = prod(region_probabilities)
        if probability > 0.0:
            records.append((tuple(vector), probability))

    return tuple(records)


def probability_total(
    records: Iterable[tuple[tuple[int, ...], float]],
) -> float:
    return sum(probability for _, probability in records)
