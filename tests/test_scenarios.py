from __future__ import annotations

import math
from dataclasses import replace

import pytest

from medsource.config import CANONICAL_CONFIG, ModelConfig
from verification.independent_scenarios import availability_distribution

from medsource.scenarios import (
    availability_covariance,
    build_scenario_bundle,
    direct_availability_probability,
    marginal_availability,
)


TOL = 1e-12


def test_canonical_event_and_aggregate_counts() -> None:
    bundle = build_scenario_bundle(CANONICAL_CONFIG)
    assert len(bundle.primitive_scenarios) == 128
    assert len(bundle.availability_scenarios) == 32
    assert len({s.availability for s in bundle.availability_scenarios}) == 32
    assert all(s.probability > 0.0 for s in bundle.availability_scenarios)


def test_primitive_probabilities_sum_to_one() -> None:
    bundle = build_scenario_bundle(CANONICAL_CONFIG)
    assert math.isclose(
        sum(s.probability for s in bundle.primitive_scenarios), 1.0, abs_tol=TOL
    )
    assert math.isclose(
        sum(s.probability for s in bundle.availability_scenarios), 1.0, abs_tol=TOL
    )


def test_aggregate_mass_matches_primitive_mapping() -> None:
    bundle = build_scenario_bundle(CANONICAL_CONFIG)
    for aggregate_index, aggregate in enumerate(bundle.availability_scenarios):
        mapped_mass = sum(
            bundle.primitive_scenarios[index].probability
            for index in aggregate.primitive_indices
        )
        assert math.isclose(mapped_mass, aggregate.probability, abs_tol=TOL)
        assert all(
            bundle.primitive_to_aggregate[index] == aggregate_index
            for index in aggregate.primitive_indices
        )


def test_aggregate_mass_matches_closed_form_probability() -> None:
    bundle = build_scenario_bundle(CANONICAL_CONFIG)
    for scenario in bundle.availability_scenarios:
        expected = direct_availability_probability(scenario.availability, CANONICAL_CONFIG)
        assert math.isclose(scenario.probability, expected, abs_tol=TOL)


def test_marginal_availability_matches_analytical_value() -> None:
    bundle = build_scenario_bundle(CANONICAL_CONFIG)
    gamma_by_region = CANONICAL_CONFIG.outage_probability_by_region
    for i, region in enumerate(CANONICAL_CONFIG.supplier_regions):
        expected = (1.0 - gamma_by_region[region]) * CANONICAL_CONFIG.p_local_survival[i]
        assert math.isclose(marginal_availability(bundle, i), expected, abs_tol=TOL)


def test_within_region_covariance_matches_formula() -> None:
    bundle = build_scenario_bundle(CANONICAL_CONFIG)
    gamma_by_region = CANONICAL_CONFIG.outage_probability_by_region
    for i in range(len(CANONICAL_CONFIG.supplier_ids)):
        for j in range(i + 1, len(CANONICAL_CONFIG.supplier_ids)):
            region_i = CANONICAL_CONFIG.supplier_regions[i]
            region_j = CANONICAL_CONFIG.supplier_regions[j]
            if region_i == region_j:
                gamma = gamma_by_region[region_i]
                expected = (
                    gamma
                    * (1.0 - gamma)
                    * CANONICAL_CONFIG.p_local_survival[i]
                    * CANONICAL_CONFIG.p_local_survival[j]
                )
            else:
                expected = 0.0
            assert math.isclose(availability_covariance(bundle, i, j), expected, abs_tol=TOL)


def test_no_disruption_degenerate_case_has_one_positive_probability_state() -> None:
    config = replace(
        CANONICAL_CONFIG,
        p_local_survival=(1.0, 1.0, 1.0, 1.0, 1.0),
        regional_outage_probability=(0.0, 0.0),
    )
    bundle = build_scenario_bundle(config)
    assert len(bundle.primitive_scenarios) == 128
    assert len(bundle.availability_scenarios) == 1
    assert bundle.availability_scenarios[0].availability == (1, 1, 1, 1, 1)
    assert math.isclose(bundle.availability_scenarios[0].probability, 1.0, abs_tol=TOL)
    assert sum(index is None for index in bundle.primitive_to_aggregate) == 127


def test_regional_outage_only_case_aggregates_correctly() -> None:
    config = replace(
        CANONICAL_CONFIG,
        p_local_survival=(1.0, 1.0, 1.0, 1.0, 1.0),
    )
    bundle = build_scenario_bundle(config)
    assert len(bundle.availability_scenarios) == 4
    assert math.isclose(sum(s.probability for s in bundle.availability_scenarios), 1.0, abs_tol=TOL)


def test_config_rejects_misaligned_supplier_fields() -> None:
    with pytest.raises(ValueError, match="one entry per supplier"):
        ModelConfig(capacity=(10.0, 20.0))


def test_config_rejects_unknown_region() -> None:
    with pytest.raises(ValueError, match="Unknown supplier region"):
        replace(CANONICAL_CONFIG, supplier_regions=("A", "A", "B", "B", "C"))


def test_independent_closed_form_distribution_matches_m0_engine() -> None:
    independent = dict(availability_distribution(CANONICAL_CONFIG))
    bundle = build_scenario_bundle(CANONICAL_CONFIG)
    package_distribution = {
        scenario.availability: scenario.probability
        for scenario in bundle.availability_scenarios
    }
    assert len(independent) == 32
    assert set(independent) == set(package_distribution)
    for availability, probability in independent.items():
        assert math.isclose(
            probability, package_distribution[availability], abs_tol=TOL
        )


def test_config_rejects_non_finite_capacity() -> None:
    with pytest.raises(ValueError, match="finite"):
        replace(CANONICAL_CONFIG, capacity=(30.0, 25.0, math.nan, 25.0, 30.0))


def test_config_rejects_infinite_cost() -> None:
    with pytest.raises(ValueError, match="finite"):
        replace(
            CANONICAL_CONFIG,
            calloff_cost_base=(1.0, 1.12, 0.88, math.inf, 0.92),
        )


def test_config_rejects_non_boolean_european_flag() -> None:
    with pytest.raises(ValueError, match="booleans"):
        replace(CANONICAL_CONFIG, european_flags=(False, True, 0, True, False))
