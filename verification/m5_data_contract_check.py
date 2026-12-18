#!/usr/bin/env python3
"""End-to-end acceptance check for the M5 input contract and M4 parity."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from medsource.config import CANONICAL_CONFIG
from medsource.data_contract import (
    load_instance,
    load_joint_scenario_file,
    with_joint_scenario_file,
    write_result_manifest,
)
from medsource.model import scenarios_from_bundle
from medsource.multihospital import (
    DEFAULT_MULTI_HOSPITAL_CONFIG,
    build_multihospital_model,
    solve_multihospital_model,
)
from medsource.scenarios import build_scenario_bundle


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        default="outputs/m5/canonical_m4_manifest.json",
        help="Output path for the provenance-aware JSON manifest.",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    instance = load_instance(root / "data" / "instances" / "canonical_m4.json")
    assert instance.base_config == CANONICAL_CONFIG
    assert instance.multi_hospital_config == DEFAULT_MULTI_HOSPITAL_CONFIG
    assert len(instance.scenarios) == 32
    assert abs(sum(s.probability for s in instance.scenarios) - 1.0) <= 1e-10

    generated = scenarios_from_bundle(build_scenario_bundle(CANONICAL_CONFIG))
    assert instance.scenarios == generated

    external = load_joint_scenario_file(
        root / "data" / "scenarios" / "example_joint_scenarios.json",
        instance.base_config.supplier_ids,
    )
    assert len(external) == 3
    assert external[2].availability == (0.5, 1.0, 0.0, 1.0, 0.5)

    from_json = solve_multihospital_model(
        build_multihospital_model(instance.multi_hospital_config, instance.scenarios)
    )
    direct_scenarios = scenarios_from_bundle(build_scenario_bundle(CANONICAL_CONFIG))
    direct = solve_multihospital_model(
        build_multihospital_model(DEFAULT_MULTI_HOSPITAL_CONFIG, direct_scenarios)
    )
    objective_difference = abs(from_json.objective - direct.objective)
    assert objective_difference <= 1e-7, (
        f"M4 objective parity failed: difference={objective_difference:.12g}"
    )

    manifest_path = Path(args.manifest)
    if not manifest_path.is_absolute():
        manifest_path = root / manifest_path
    write_result_manifest(
        instance,
        manifest_path,
        execution={
            "status": "optimal",
            "solver": from_json.solver_name,
            "termination_condition": from_json.termination_condition,
        },
        metrics={
            "objective": from_json.objective,
            "direct_configuration_objective": direct.objective,
            "absolute_objective_difference": objective_difference,
        },
    )

    print("M5 DATA CONTRACT: PASS")
    print(f"instance: {instance.instance_id}")
    print(f"canonical M0 scenarios: {len(instance.scenarios)}; probability sum: {sum(s.probability for s in instance.scenarios):.12f}")
    print(f"provided joint scenarios: {len(external)}; fractional availability preserved")
    print(f"M4 objective (JSON): {from_json.objective:.10f}")
    print(f"M4 objective (direct): {direct.objective:.10f}")
    print(f"absolute objective difference: {objective_difference:.3g}")
    external_instance = with_joint_scenario_file(
        instance, root / "data" / "scenarios" / "example_joint_scenarios.json"
    )
    external_manifest_path = manifest_path.with_name("external_joint_scenario_manifest.json")
    write_result_manifest(
        external_instance,
        external_manifest_path,
        execution={"status": "not_run", "note": "validation fixture only"},
    )

    print(f"manifest: {manifest_path}")
    print(f"external-scenario manifest: {external_manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
