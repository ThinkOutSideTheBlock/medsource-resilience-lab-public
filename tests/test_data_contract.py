from __future__ import annotations

import json
from pathlib import Path

import pytest

from medsource.config import CANONICAL_CONFIG
from medsource.data_contract import (
    build_result_manifest,
    instance_from_dict,
    load_instance,
    load_joint_scenario_file,
    with_joint_scenario_file,
)
from medsource.multihospital import DEFAULT_MULTI_HOSPITAL_CONFIG
from medsource.model import scenarios_from_bundle
from medsource.scenarios import build_scenario_bundle

ROOT = Path(__file__).resolve().parents[1]
INSTANCE_PATH = ROOT / "data" / "instances" / "canonical_m4.json"
JOINT_SCENARIO_PATH = ROOT / "data" / "scenarios" / "example_joint_scenarios.json"


def _raw_instance() -> dict:
    return json.loads(INSTANCE_PATH.read_text(encoding="utf-8"))


def test_canonical_json_round_trips_into_existing_m0_m4_configs():
    instance = load_instance(INSTANCE_PATH)

    assert instance.instance_id == "canonical_m4"
    assert instance.schema_version == "1.0"
    assert instance.base_config == CANONICAL_CONFIG
    assert instance.multi_hospital_config == DEFAULT_MULTI_HOSPITAL_CONFIG
    assert instance.scenario_origin == "canonical_m0"
    assert len(instance.scenarios) == 32
    assert sum(scenario.probability for scenario in instance.scenarios) == pytest.approx(1.0, abs=1e-10)


def test_product_and_planning_period_identifiers_are_preserved():
    instance = load_instance(INSTANCE_PATH)

    assert instance.product_id == "PRODUCT_1"
    assert instance.period_id == "PERIOD_1"
    assert instance.period_start_date is None
    assert instance.period_end_date is None


def test_rejects_invalid_or_one_sided_planning_period_dates():
    raw = _raw_instance()
    raw["planning_period"]["start_date"] = "2026-02-30"
    raw["planning_period"]["end_date"] = "2026-03-01"
    with pytest.raises(ValueError, match="valid ISO-8601 calendar date"):
        instance_from_dict(raw)

    raw = _raw_instance()
    raw["planning_period"]["start_date"] = "2026-01-01"
    with pytest.raises(ValueError, match="must either both be provided or both be null"):
        instance_from_dict(raw)


def test_canonical_m0_scenarios_match_the_existing_generator_exactly():
    instance = load_instance(INSTANCE_PATH)
    expected = scenarios_from_bundle(build_scenario_bundle(CANONICAL_CONFIG))

    assert instance.scenarios == expected


def test_external_joint_scenario_file_is_ingested_as_given_without_factorization():
    instance = load_instance(INSTANCE_PATH)
    scenarios = load_joint_scenario_file(JOINT_SCENARIO_PATH, instance.base_config.supplier_ids)
    reversed_order = load_joint_scenario_file(
        JOINT_SCENARIO_PATH, tuple(reversed(instance.base_config.supplier_ids))
    )

    assert len(scenarios) == 3
    assert [scenario.name for scenario in scenarios] == [
        "J_ALL_AVAILABLE",
        "J_REGION_A_OUTAGE",
        "J_PARTIAL_CAPACITY",
    ]
    assert scenarios[1].availability == (0.0, 0.0, 1.0, 1.0, 1.0)
    assert scenarios[2].availability == (0.5, 1.0, 0.0, 1.0, 0.5)
    assert [scenario.probability for scenario in scenarios] == pytest.approx((0.7, 0.2, 0.1))
    assert reversed_order[1].availability == tuple(reversed(scenarios[1].availability))


def test_provided_joint_scenarios_are_not_reduced_to_marginal_availability():
    raw = _raw_instance()
    raw["scenario_source"] = {
        "type": "provided_joint_scenarios",
        "description": "Explicit joint input fixture.",
        "scenarios": [
            {
                "scenario_id": "J1",
                "probability": 0.25,
                "availability_by_supplier": {"S1": 1, "S2": 1, "S3": 0, "S4": 1, "S5": 0},
            },
            {
                "scenario_id": "J2",
                "probability": 0.75,
                "availability_by_supplier": {"S1": 0, "S2": 0, "S3": 1, "S4": 1, "S5": 1},
            },
        ],
    }
    instance = instance_from_dict(raw)

    assert len(instance.scenarios) == 2
    assert instance.scenarios[0].name == "J1"
    assert instance.scenarios[0].availability == (1.0, 1.0, 0.0, 1.0, 0.0)
    assert instance.scenarios[1].name == "J2"
    assert instance.scenarios[1].availability == (0.0, 0.0, 1.0, 1.0, 1.0)


def test_external_joint_file_can_replace_canonical_source_and_is_hashed_in_manifest():
    instance = load_instance(INSTANCE_PATH)
    external_instance = with_joint_scenario_file(instance, JOINT_SCENARIO_PATH)
    manifest = build_result_manifest(external_instance)

    assert external_instance.scenario_origin == "provided_joint_scenarios"
    assert len(external_instance.scenarios) == 3
    assert external_instance.scenario_source_sha256
    assert manifest["instance"]["scenario_source_sha256"] == external_instance.scenario_source_sha256
    assert manifest["scenario_source"]["scenario_count"] == 3


def test_rejects_duplicate_supplier_ids():
    raw = _raw_instance()
    raw["base_model"]["suppliers"][1]["supplier_id"] = "S1"
    with pytest.raises(ValueError, match="supplier_id values must be unique"):
        instance_from_dict(raw)


def test_rejects_hospital_demand_that_does_not_reconcile_to_total_demand():
    raw = _raw_instance()
    raw["multi_hospital"]["hospitals"][0]["demand"] = 29.0
    with pytest.raises(ValueError, match="hospital demand must reconcile"):
        instance_from_dict(raw)


def test_observed_provenance_requires_valid_ordered_dates():
    raw = _raw_instance()
    record = raw["provenance"][0]
    record["status"] = "observed"
    record["observation_start"] = "2026-02-01"
    record["observation_end"] = "2026-01-31"
    with pytest.raises(ValueError, match="observation_start cannot be after"):
        instance_from_dict(raw)

    raw = _raw_instance()
    record = raw["provenance"][0]
    record["status"] = "observed"
    record["observation_start"] = "2026-02-30"
    record["observation_end"] = "2026-03-01"
    with pytest.raises(ValueError, match="valid ISO-8601 calendar date"):
        instance_from_dict(raw)


def test_rejects_missing_supplier_from_external_joint_scenario():
    raw = _raw_instance()
    raw["scenario_source"] = {
        "type": "provided_joint_scenarios",
        "description": "Invalid supplier mapping.",
        "scenarios": [
            {
                "scenario_id": "J1",
                "probability": 1.0,
                "availability_by_supplier": {"S1": 1, "S2": 1, "S3": 1, "S4": 1},
            }
        ],
    }
    with pytest.raises(ValueError, match="supplier IDs must match"):
        instance_from_dict(raw)


def test_rejects_joint_scenario_probabilities_that_do_not_sum_to_one():
    raw = _raw_instance()
    raw["scenario_source"] = {
        "type": "provided_joint_scenarios",
        "description": "Invalid probability mass.",
        "scenarios": [
            {
                "scenario_id": "J1",
                "probability": 0.6,
                "availability_by_supplier": {"S1": 1, "S2": 1, "S3": 1, "S4": 1, "S5": 1},
            }
        ],
    }
    with pytest.raises(ValueError, match="probabilities must sum to 1"):
        instance_from_dict(raw)


def test_rejects_boolean_availability_values():
    raw = _raw_instance()
    raw["scenario_source"] = {
        "type": "provided_joint_scenarios",
        "description": "A boolean is not a numeric availability value.",
        "scenarios": [
            {
                "scenario_id": "J1",
                "probability": 1.0,
                "availability_by_supplier": {"S1": True, "S2": 1, "S3": 1, "S4": 1, "S5": 1},
            }
        ],
    }
    with pytest.raises(ValueError, match="JSON number, not a string or boolean"):
        instance_from_dict(raw)


def test_rejects_unlabelled_or_uncovered_provenance():
    raw = _raw_instance()
    raw["provenance"] = [record for record in raw["provenance"] if not record["field_path"].startswith("scenario_source")]
    with pytest.raises(ValueError, match="missing coverage for: scenario_source"):
        instance_from_dict(raw)


def test_rejects_unknown_top_level_keys_instead_of_silently_ignoring_them():
    raw = _raw_instance()
    raw["unreviewed_extra"] = "should not be silently accepted"
    with pytest.raises(ValueError, match="unknown key"):
        instance_from_dict(raw)


def test_result_manifest_contains_hash_scenario_and_provenance_summary():
    instance = load_instance(INSTANCE_PATH)
    manifest = build_result_manifest(
        instance,
        execution={"solver": "highs", "termination_condition": "optimal"},
        metrics={"objective": 123.45},
    )

    assert manifest["instance"]["input_sha256"] == instance.source_sha256
    assert manifest["scenario_source"]["scenario_count"] == 32
    assert manifest["scenario_source"]["probability_sum"] == pytest.approx(1.0, abs=1e-10)
    assert manifest["model_scope"]["optimization_equations_changed"] is False
    assert manifest["product"]["product_id"] == "PRODUCT_1"
    assert manifest["planning_period"]["period_id"] == "PERIOD_1"
    assert manifest["provenance_summary"]["record_count"] == len(instance.provenance)
    assert manifest["execution"]["termination_condition"] == "optimal"
    assert manifest["metrics"]["objective"] == 123.45


def test_result_manifest_rejects_non_finite_metric_values():
    instance = load_instance(INSTANCE_PATH)
    with pytest.raises(ValueError, match="finite JSON-serializable"):
        build_result_manifest(instance, metrics={"objective": float("nan")})


def test_manifest_writer_creates_valid_json(tmp_path):
    instance = load_instance(INSTANCE_PATH)
    target = tmp_path / "nested" / "manifest.json"

    from medsource.data_contract import write_result_manifest
    written = write_result_manifest(instance, target)
    data = json.loads(written.read_text(encoding="utf-8"))

    assert written == target
    assert data["instance"]["instance_id"] == "canonical_m4"
    assert data["execution"]["status"] == "not_run"


def test_solver_objective_parity_against_direct_m4_config():
    pyo = pytest.importorskip("pyomo.environ")
    from medsource.multihospital import build_multihospital_model, solve_multihospital_model

    solver = pyo.SolverFactory("highs")
    if solver is None or not solver.available(exception_flag=False):
        pytest.skip("HiGHS is not available in this environment.")

    instance = load_instance(INSTANCE_PATH)
    direct_scenarios = scenarios_from_bundle(build_scenario_bundle(CANONICAL_CONFIG))
    from_json = solve_multihospital_model(
        build_multihospital_model(instance.multi_hospital_config, instance.scenarios)
    )
    direct = solve_multihospital_model(
        build_multihospital_model(DEFAULT_MULTI_HOSPITAL_CONFIG, direct_scenarios)
    )

    assert from_json.objective == pytest.approx(direct.objective, abs=1e-7)
