from __future__ import annotations

import json
from pathlib import Path

import math
import pytest

from medsource.config import CANONICAL_CONFIG
from medsource.model import (
    _validate_scenarios,
    expected_availability_scenario,
    scenarios_from_bundle,
)
from medsource.scenarios import build_scenario_bundle


def test_expected_value_scenario_uses_fractional_mean_availability() -> None:
    scenario = expected_availability_scenario(CANONICAL_CONFIG)[0]
    gamma = CANONICAL_CONFIG.outage_probability_by_region
    expected = tuple(
        (1.0 - gamma[region]) * CANONICAL_CONFIG.p_local_survival[index]
        for index, region in enumerate(CANONICAL_CONFIG.supplier_regions)
    )
    assert scenario.name == "mean_availability"
    assert scenario.probability == 1.0
    assert scenario.availability == pytest.approx(expected)
    assert any(value not in (0.0, 1.0) for value in scenario.availability)


def test_solver_scenario_validation_rejects_probability_mass_error() -> None:
    from medsource.model import ScenarioInput

    invalid = (ScenarioInput("bad", (1.0,) * 5, 0.9),)
    with pytest.raises(ValueError, match="sum to one"):
        _validate_scenarios(invalid, supplier_count=5)


def test_solver_scenario_validation_rejects_fraction_outside_bounds() -> None:
    from medsource.model import ScenarioInput

    invalid = (ScenarioInput("bad", (1.0, 1.0, 1.2, 1.0, 1.0), 1.0),)
    with pytest.raises(ValueError, match="availability values"):
        _validate_scenarios(invalid, supplier_count=5)


def _highs_or_skip():
    pytest.importorskip("pyomo.environ")
    import pyomo.environ as pyo

    solver = pyo.SolverFactory("highs")
    if solver is None or not solver.available(exception_flag=False):
        pytest.skip("Pyomo is installed but the HiGHS solver is unavailable.")
    return pyo


def test_pyomo_full_stochastic_objective_matches_independent_reference() -> None:
    _highs_or_skip()
    from medsource.model import build_deterministic_equivalent, solve_deterministic_equivalent

    bundle = build_scenario_bundle(CANONICAL_CONFIG)
    artifact = build_deterministic_equivalent(
        CANONICAL_CONFIG,
        scenarios_from_bundle(bundle),
        allow_emergency=True,
    )
    solution = solve_deterministic_equivalent(artifact)

    reference_path = Path(__file__).parents[1] / "verification" / "canonical_reference_results.json"
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    assert math.isclose(solution.objective, reference["RP"], rel_tol=0.0, abs_tol=1e-7)
    assert len(solution.reservations) == 5
    assert len(solution.calloffs) == 32
    assert solution.emergency_capacity >= 0.0

    for s, scenario in enumerate(artifact.scenarios):
        assert math.isclose(
            sum(solution.calloffs[s]) + solution.emergency_usage[s] + solution.shortages[s],
            CANONICAL_CONFIG.demand,
            rel_tol=0.0,
            abs_tol=1e-7,
        )
        for i, calloff in enumerate(solution.calloffs[s]):
            assert calloff <= scenario.availability[i] * solution.reservations[i] + 1e-7
        assert solution.emergency_usage[s] <= solution.emergency_capacity + 1e-7


def test_pyomo_no_emergency_objective_matches_independent_reference() -> None:
    _highs_or_skip()
    from medsource.model import build_deterministic_equivalent, solve_deterministic_equivalent

    bundle = build_scenario_bundle(CANONICAL_CONFIG)
    artifact = build_deterministic_equivalent(
        CANONICAL_CONFIG,
        scenarios_from_bundle(bundle),
        allow_emergency=False,
    )
    solution = solve_deterministic_equivalent(artifact)

    reference_path = Path(__file__).parents[1] / "verification" / "canonical_reference_results.json"
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    assert math.isclose(
        solution.objective,
        reference["RP_no_emergency"],
        rel_tol=0.0,
        abs_tol=1e-7,
    )
    assert solution.emergency_capacity == pytest.approx(0.0, abs=1e-9)
    assert all(value == pytest.approx(0.0, abs=1e-9) for value in solution.emergency_usage)
