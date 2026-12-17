from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from medsource.config import CANONICAL_CONFIG
from medsource.model import scenarios_from_bundle
from medsource.policies import build_policy_definitions, run_policy_suite, write_policy_outputs
from medsource.scenarios import build_scenario_bundle

REFERENCE_PATH = Path(__file__).parents[1] / "verification" / "canonical_reference_results.json"
EXPECTED_POLICY_KEYS = (
    "B1_nominal_cost_led",
    "B2_mean_availability_EV",
    "B3_geographic_rule",
    "B4_stochastic_no_emergency",
    "B5_full_stochastic",
)


@pytest.fixture(scope="module")
def policy_suite():
    pytest.importorskip("pyomo.environ")
    import pyomo.environ as pyo

    solver = pyo.SolverFactory("highs")
    if solver is None or not solver.available(exception_flag=False):
        pytest.skip("Pyomo is installed but the HiGHS solver is unavailable.")
    return run_policy_suite(CANONICAL_CONFIG, solver_name="highs")


def test_policy_definitions_match_the_frozen_five_policy_protocol() -> None:
    bundle = build_scenario_bundle(CANONICAL_CONFIG)
    definitions = build_policy_definitions(
        CANONICAL_CONFIG,
        scenarios_from_bundle(bundle),
    )

    assert tuple(item.key for item in definitions) == EXPECTED_POLICY_KEYS
    assert definitions[0].scenarios[0].availability == (1.0,) * 5
    assert definitions[0].allow_emergency is False
    assert definitions[1].scenarios[0].name == "mean_availability"
    assert definitions[1].allow_emergency is True
    assert definitions[2].minimum_region_reservation == {"A": 14.0, "B": 14.0}
    assert definitions[2].allow_emergency is False
    assert len(definitions[3].scenarios) == 32
    assert len(definitions[4].scenarios) == 32


def test_policy_definitions_reject_invalid_geographic_share() -> None:
    scenarios = scenarios_from_bundle(build_scenario_bundle(CANONICAL_CONFIG))
    with pytest.raises(ValueError, match="finite and non-negative"):
        build_policy_definitions(CANONICAL_CONFIG, scenarios, geographic_minimum_share=-0.1)
    with pytest.raises(ValueError, match="exceeds its total capacity"):
        definitions = build_policy_definitions(
            CANONICAL_CONFIG,
            scenarios,
            geographic_minimum_share=0.9,
        )
        # The error is raised by the model builder when capacity feasibility is checked.
        from medsource.model import build_deterministic_equivalent

        build_deterministic_equivalent(
            CANONICAL_CONFIG,
            definitions[2].scenarios,
            allow_emergency=False,
            minimum_region_reservation=definitions[2].minimum_region_reservation,
        )


def test_policy_suite_matches_independent_reference(policy_suite) -> None:
    reference = json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))
    assert tuple(policy_suite.policies) == EXPECTED_POLICY_KEYS
    assert policy_suite.scenario_count == 32

    metric_mapping = {
        "first_stage_reservation_cost": "first_stage_cost",
        "expected_supplier_calloff_cost": "expected_supplier_calloff_cost",
        "expected_emergency_variable_cost": "expected_emergency_variable_cost",
        "expected_shortage_penalty": "expected_shortage_penalty",
        "expected_total_cost": "expected_total_cost",
        "worst_case_total_cost": "worst_case_total_cost",
        "expected_shortage_units": "expected_shortage_units",
        "expected_fill_rate": "fill_rate",
        "shortage_scenario_probability": "shortage_scenario_probability",
        "worst_case_shortage_units": "worst_case_shortage_units",
        "expected_emergency_usage": "expected_emergency_usage",
        "expected_supplier_calloff_units": "expected_supplier_calloff_units",
        "supplier_reservation_hhi": "supplier_reservation_hhi",
        "regional_reservation_hhi": "regional_reservation_hhi",
        "european_reserved_capacity_share": "eu_reserved_capacity_share",
        "expected_european_calloff_share": "eu_expected_calloff_share",
    }

    for policy_key in EXPECTED_POLICY_KEYS:
        result = policy_suite.policies[policy_key]
        expected = reference["policies"][policy_key]
        assert result.reservations == pytest.approx(expected["r"], abs=1e-7)
        assert result.emergency_capacity == pytest.approx(expected["y"], abs=1e-7)
        for actual_name, expected_name in metric_mapping.items():
            actual_value = getattr(result.metrics, actual_name)
            expected_value = expected[expected_name]
            if expected_value is None:
                assert actual_value is None
            else:
                assert actual_value == pytest.approx(expected_value, abs=1e-7)
        assert len(result.scenario_total_costs) == 32
        assert len(result.scenario_shortages) == 32
        assert len(result.scenario_emergency_usage) == 32

    assert policy_suite.value_of_stochastic_solution == pytest.approx(reference["VSS"], abs=1e-7)
    assert policy_suite.value_of_emergency == pytest.approx(reference["VoE"], abs=1e-7)


def test_policy_suite_enforces_no_emergency_and_geographic_reservation(policy_suite) -> None:
    for key in ("B1_nominal_cost_led", "B3_geographic_rule", "B4_stochastic_no_emergency"):
        result = policy_suite.policies[key]
        assert result.emergency_capacity == pytest.approx(0.0, abs=1e-9)
        assert all(
            value == pytest.approx(0.0, abs=1e-9)
            for value in result.scenario_emergency_usage
        )

    geographic = policy_suite.policies["B3_geographic_rule"]
    region_a = sum(
        geographic.reservations[i]
        for i, region in enumerate(CANONICAL_CONFIG.supplier_regions)
        if region == "A"
    )
    region_b = sum(
        geographic.reservations[i]
        for i, region in enumerate(CANONICAL_CONFIG.supplier_regions)
        if region == "B"
    )
    assert region_a >= 14.0 - 1e-7
    assert region_b >= 14.0 - 1e-7


def test_policy_metrics_accounting_identities(policy_suite) -> None:
    for result in policy_suite.policies.values():
        metrics = result.metrics
        component_sum = (
            metrics.first_stage_reservation_cost
            + metrics.expected_supplier_calloff_cost
            + metrics.expected_emergency_variable_cost
            + metrics.expected_shortage_penalty
        )
        assert metrics.expected_total_cost == pytest.approx(component_sum, abs=1e-8)
        assert metrics.shortage_scenario_probability <= 1.0 + 1e-10
        assert metrics.expected_shortage_units >= -1e-10
        assert metrics.worst_case_shortage_units <= CANONICAL_CONFIG.demand + 1e-7
        assert metrics.expected_emergency_usage <= result.emergency_capacity + 1e-7
        if metrics.supplier_reservation_hhi is not None:
            assert (
                1.0 / len(CANONICAL_CONFIG.supplier_ids) - 1e-9
                <= metrics.supplier_reservation_hhi
                <= 1.0 + 1e-9
            )
        if metrics.regional_reservation_hhi is not None:
            assert (
                1.0 / len(CANONICAL_CONFIG.region_names) - 1e-9
                <= metrics.regional_reservation_hhi
                <= 1.0 + 1e-9
            )
        if metrics.expected_fill_rate is not None:
            assert 0.0 <= metrics.expected_fill_rate <= 1.0 + 1e-9

    assert policy_suite.value_of_stochastic_solution >= -1e-8
    assert policy_suite.value_of_emergency >= -1e-8


def test_policy_output_writer_creates_auditable_json_and_csv(
    policy_suite,
    tmp_path: Path,
) -> None:
    output_dir = tmp_path / "nested" / "m2"
    paths = write_policy_outputs(policy_suite, output_dir)

    assert set(paths) == {"json", "metrics_csv", "decisions_csv", "scenario_csv"}
    assert all(path.is_file() for path in paths.values())

    payload = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert payload["true_scenario_count"] == 32
    assert tuple(payload["policies"]) == EXPECTED_POLICY_KEYS

    with paths["metrics_csv"].open(encoding="utf-8", newline="") as handle:
        metric_rows = list(csv.DictReader(handle))
    assert len(metric_rows) == 5

    with paths["decisions_csv"].open(encoding="utf-8", newline="") as handle:
        decision_rows = list(csv.DictReader(handle))
    assert len(decision_rows) == 25
    assert {row["supplier_id"] for row in decision_rows} == set(CANONICAL_CONFIG.supplier_ids)

    with paths["scenario_csv"].open(encoding="utf-8", newline="") as handle:
        scenario_rows = list(csv.DictReader(handle))
    assert len(scenario_rows) == 5 * 32
    assert all(
        f"calloff_{supplier_id}" in scenario_rows[0]
        for supplier_id in CANONICAL_CONFIG.supplier_ids
    )
    assert {row["availability_vector"] for row in scenario_rows} == {
        "".join(str(bit) for bit in scenario.availability)
        for scenario in build_scenario_bundle(CANONICAL_CONFIG).availability_scenarios
    }
