"""Policy runners and common recourse evaluation for MedSource v1.0."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from math import isclose, isfinite
from pathlib import Path
from typing import Any, Mapping, Sequence

from .config import CANONICAL_CONFIG, ModelConfig
from .model import (
    ModelSolution,
    ScenarioInput,
    build_deterministic_equivalent,
    expected_availability_scenario,
    scenarios_from_bundle,
    solve_deterministic_equivalent,
)
from .scenarios import ScenarioBundle, build_scenario_bundle

METRIC_TOLERANCE = 1e-7
SHORTAGE_TOLERANCE = 1e-7


@dataclass(frozen=True, slots=True)
class PolicyDefinition:
    """A first-stage policy rule and the information used to optimize it."""

    key: str
    label: str
    description: str
    scenarios: tuple[ScenarioInput, ...]
    allow_emergency: bool
    minimum_region_reservation: Mapping[str, float] | None = None


@dataclass(frozen=True, slots=True)
class FirstStagePlan:
    """Fixed first-stage reservation plan produced by one policy."""

    policy_key: str
    reservations: tuple[float, ...]
    emergency_capacity: float
    allow_emergency: bool


@dataclass(frozen=True, slots=True)
class PolicyMetrics:
    """Cost, service, and portfolio metrics from common true-scenario recourse."""

    first_stage_reservation_cost: float
    expected_supplier_calloff_cost: float
    expected_emergency_variable_cost: float
    expected_shortage_penalty: float
    expected_total_cost: float
    worst_case_total_cost: float
    expected_shortage_units: float
    expected_fill_rate: float | None
    shortage_scenario_probability: float
    worst_case_shortage_units: float
    expected_emergency_usage: float
    expected_supplier_calloff_units: float
    supplier_reservation_hhi: float | None
    regional_reservation_hhi: float | None
    european_reserved_capacity_share: float | None
    expected_european_calloff_share: float | None


@dataclass(frozen=True, slots=True)
class PolicyResult:
    """A policy's first-stage decision and its true-scenario evaluation."""

    key: str
    label: str
    description: str
    reservations: tuple[float, ...]
    emergency_capacity: float
    metrics: PolicyMetrics
    scenario_names: tuple[str, ...]
    scenario_availability: tuple[tuple[float, ...], ...]
    scenario_calloffs: tuple[tuple[float, ...], ...]
    scenario_probabilities: tuple[float, ...]
    scenario_total_costs: tuple[float, ...]
    scenario_shortages: tuple[float, ...]
    scenario_emergency_usage: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class PolicySuiteResult:
    """Complete five-policy comparison and value metrics."""

    solver_name: str
    supplier_ids: tuple[str, ...]
    scenario_count: int
    policies: Mapping[str, PolicyResult]
    value_of_stochastic_solution: float
    value_of_emergency: float

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible, deterministic representation."""
        return {
            "model": "MedSource v1.0 two-stage stochastic LP",
            "is_empirical": False,
            "solver": self.solver_name,
            "supplier_ids": list(self.supplier_ids),
            "true_scenario_count": self.scenario_count,
            "value_of_stochastic_solution": self.value_of_stochastic_solution,
            "value_of_emergency": self.value_of_emergency,
            "policies": {
                key: {
                    "key": result.key,
                    "label": result.label,
                    "description": result.description,
                    "reservations": list(result.reservations),
                    "emergency_capacity": result.emergency_capacity,
                    "metrics": asdict(result.metrics),
                    "scenario_names": list(result.scenario_names),
                    "scenario_availability": [list(row) for row in result.scenario_availability],
                    "scenario_calloffs": [list(row) for row in result.scenario_calloffs],
                    "scenario_probabilities": list(result.scenario_probabilities),
                    "scenario_total_costs": list(result.scenario_total_costs),
                    "scenario_shortages": list(result.scenario_shortages),
                    "scenario_emergency_usage": list(result.scenario_emergency_usage),
                }
                for key, result in self.policies.items()
            },
        }


def build_policy_definitions(
    config: ModelConfig,
    true_scenarios: Sequence[ScenarioInput],
    *,
    geographic_minimum_share: float = 0.20,
) -> tuple[PolicyDefinition, ...]:
    """Build the five pre-specified policies without solving them."""
    if isinstance(geographic_minimum_share, bool):
        raise ValueError("geographic_minimum_share must be numeric, not boolean.")
    share = float(geographic_minimum_share)
    if not isfinite(share) or not 0.0 <= share:
        raise ValueError("geographic_minimum_share must be finite and non-negative.")
    if share * config.demand < 0.0:
        raise ValueError("Regional minimum reservation cannot be negative.")

    n_suppliers = len(config.supplier_ids)
    nominal = (ScenarioInput("nominal_all_available", (1.0,) * n_suppliers, 1.0),)
    ev = expected_availability_scenario(config)
    minimum_per_region = share * float(config.demand)
    regional_minimum = {region: minimum_per_region for region in config.region_names}

    return (
        PolicyDefinition(
            key="B1_nominal_cost_led",
            label="Nominal cost-led",
            description=(
                "Optimizes reservations under nominal full supplier availability; "
                "emergency capacity is disabled."
            ),
            scenarios=nominal,
            allow_emergency=False,
        ),
        PolicyDefinition(
            key="B2_mean_availability_EV",
            label="Mean-availability EV",
            description=(
                "Optimizes against deterministic fractional mean availability and "
                "retains the emergency option; evaluated under true binary scenarios."
            ),
            scenarios=ev,
            allow_emergency=True,
        ),
        PolicyDefinition(
            key="B3_geographic_rule",
            label="Geographic diversification rule",
            description=(
                f"Uses nominal availability, disables emergency capacity, and requires "
                f"at least {share:.0%} of demand-equivalent reservation in each region."
            ),
            scenarios=nominal,
            allow_emergency=False,
            minimum_region_reservation=regional_minimum,
        ),
        PolicyDefinition(
            key="B4_stochastic_no_emergency",
            label="Stochastic without emergency",
            description=(
                "Optimizes supplier reservations against the full true scenario "
                "distribution with emergency capacity disabled."
            ),
            scenarios=tuple(true_scenarios),
            allow_emergency=False,
        ),
        PolicyDefinition(
            key="B5_full_stochastic",
            label="Full stochastic with emergency",
            description=(
                "Optimizes supplier reservations and pre-contracted emergency "
                "capacity against the full true scenario distribution."
            ),
            scenarios=tuple(true_scenarios),
            allow_emergency=True,
        ),
    )


def _solve_first_stage_plans(
    config: ModelConfig,
    definitions: Sequence[PolicyDefinition],
    *,
    solver_name: str,
    tee: bool,
) -> tuple[FirstStagePlan, ...]:
    plans: list[FirstStagePlan] = []
    for definition in definitions:
        artifact = build_deterministic_equivalent(
            config,
            definition.scenarios,
            allow_emergency=definition.allow_emergency,
            minimum_region_reservation=definition.minimum_region_reservation,
        )
        solution: ModelSolution = solve_deterministic_equivalent(
            artifact,
            solver_name=solver_name,
            tee=tee,
        )
        if not definition.allow_emergency and abs(solution.emergency_capacity) > METRIC_TOLERANCE:
            raise RuntimeError(f"{definition.key} unexpectedly reserved emergency capacity.")
        plans.append(
            FirstStagePlan(
                policy_key=definition.key,
                reservations=solution.reservations,
                emergency_capacity=solution.emergency_capacity,
                allow_emergency=definition.allow_emergency,
            )
        )
    return tuple(plans)


def _solve_common_recourse(
    config: ModelConfig,
    scenarios: Sequence[ScenarioInput],
    plans: Sequence[FirstStagePlan],
    *,
    solver_name: str,
    tee: bool,
) -> tuple[
    tuple[tuple[tuple[float, ...], ...], ...],
    tuple[tuple[float, ...], ...],
    tuple[tuple[float, ...], ...],
]:
    """Optimize each policy-scenario recourse block in one separable Pyomo LP.

    The objective is the probability-weighted sum of all recourse blocks. Since
    blocks have no shared decisions or constraints, this is equivalent to
    solving each scenario recourse problem separately, while reducing solver
    startup overhead and guaranteeing a common recourse formulation.
    """
    try:
        import pyomo.environ as pyo
        from pyomo.opt import SolverStatus, TerminationCondition
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError("Pyomo is required to evaluate policy recourse.") from exc

    if not plans or not scenarios:
        raise ValueError("At least one first-stage plan and one scenario are required.")

    n_policies = len(plans)
    n_suppliers = len(config.supplier_ids)
    n_scenarios = len(scenarios)
    model = pyo.ConcreteModel(name="MedSource_Common_Policy_Recourse")
    model.P = pyo.RangeSet(0, n_policies - 1)
    model.I = pyo.RangeSet(0, n_suppliers - 1)
    model.S = pyo.RangeSet(0, n_scenarios - 1)

    model.q = pyo.Var(model.P, model.I, model.S, domain=pyo.NonNegativeReals)
    model.e = pyo.Var(model.P, model.S, domain=pyo.NonNegativeReals)
    model.u = pyo.Var(
        model.P,
        model.S,
        domain=pyo.NonNegativeReals,
        bounds=(0.0, float(config.demand)),
    )

    model.supplier_capacity = pyo.Constraint(
        model.P,
        model.I,
        model.S,
        rule=lambda m, p, i, s: m.q[p, i, s]
        <= float(scenarios[s].availability[i]) * plans[p].reservations[i],
    )
    model.emergency_capacity = pyo.Constraint(
        model.P,
        model.S,
        rule=lambda m, p, s: m.e[p, s] <= plans[p].emergency_capacity,
    )
    model.demand_balance = pyo.Constraint(
        model.P,
        model.S,
        rule=lambda m, p, s: sum(m.q[p, i, s] for i in m.I)
        + m.e[p, s]
        + m.u[p, s]
        == float(config.demand),
    )

    c = config.effective_calloff_cost
    model.recourse_objective = pyo.Objective(
        expr=sum(
            float(scenarios[s].probability)
            * (
                sum(float(c[i]) * model.q[p, i, s] for i in model.I)
                + float(config.emergency_calloff_cost) * model.e[p, s]
                + float(config.shortage_penalty) * model.u[p, s]
            )
            for p in model.P
            for s in model.S
        ),
        sense=pyo.minimize,
    )

    solver = pyo.SolverFactory(solver_name)
    if solver is None or not solver.available(exception_flag=False):
        raise RuntimeError(f"Solver {solver_name!r} is unavailable for common recourse evaluation.")
    result = solver.solve(model, tee=tee)
    status = result.solver.status
    termination = result.solver.termination_condition
    if status != SolverStatus.ok or termination != TerminationCondition.optimal:
        raise RuntimeError(
            "Common recourse LP did not prove optimality: "
            f"status={status}, termination={termination}."
        )

    calloffs: list[tuple[tuple[float, ...], ...]] = []
    emergency_usage: list[tuple[float, ...]] = []
    shortages: list[tuple[float, ...]] = []
    tolerance = METRIC_TOLERANCE * max(1.0, float(config.demand))
    recomputed_recourse_objective = 0.0
    for p, plan in enumerate(plans):
        policy_calloffs: list[tuple[float, ...]] = []
        policy_emergency: list[float] = []
        policy_shortages: list[float] = []
        for s, scenario in enumerate(scenarios):
            q_values = tuple(float(pyo.value(model.q[p, i, s])) for i in model.I)
            e_value = float(pyo.value(model.e[p, s]))
            u_value = float(pyo.value(model.u[p, s]))
            values = (*q_values, e_value, u_value)
            if any(not isfinite(value) for value in values):
                raise RuntimeError("Common recourse solver returned a non-finite value.")
            if any(value < -tolerance for value in values):
                raise RuntimeError("Common recourse solver returned a negative decision.")
            if e_value > plan.emergency_capacity + tolerance:
                raise RuntimeError("Common recourse solution violates emergency capacity.")
            if abs(sum(q_values) + e_value + u_value - config.demand) > tolerance:
                raise RuntimeError("Common recourse solution violates demand balance.")
            for i, quantity in enumerate(q_values):
                if quantity > scenario.availability[i] * plan.reservations[i] + tolerance:
                    raise RuntimeError("Common recourse solution violates supplier availability.")
            recourse_cost = sum(
                config.effective_calloff_cost[i] * q_values[i]
                for i in range(n_suppliers)
            )
            recourse_cost += config.emergency_calloff_cost * e_value
            recourse_cost += config.shortage_penalty * u_value
            recomputed_recourse_objective += scenario.probability * recourse_cost
            policy_calloffs.append(q_values)
            policy_emergency.append(e_value)
            policy_shortages.append(u_value)
        calloffs.append(tuple(policy_calloffs))
        emergency_usage.append(tuple(policy_emergency))
        shortages.append(tuple(policy_shortages))

    solver_objective = float(pyo.value(model.recourse_objective))
    if not isfinite(solver_objective):
        raise RuntimeError("Common recourse solver returned a non-finite objective.")
    objective_tolerance = METRIC_TOLERANCE * max(
        1.0, abs(solver_objective), float(config.demand) * len(plans)
    )
    if abs(solver_objective - recomputed_recourse_objective) > objective_tolerance:
        raise RuntimeError(
            "Common recourse objective does not match independent reconstruction: "
            f"solver={solver_objective:.12g}, "
            f"recomputed={recomputed_recourse_objective:.12g}."
        )

    return tuple(calloffs), tuple(emergency_usage), tuple(shortages)


def _calculate_metrics(
    config: ModelConfig,
    plan: FirstStagePlan,
    scenarios: Sequence[ScenarioInput],
    calloffs: Sequence[Sequence[float]],
    emergency_usage: Sequence[float],
    shortages: Sequence[float],
) -> tuple[PolicyMetrics, tuple[float, ...]]:
    """Calculate every metric from the extracted recourse decisions."""
    f = config.effective_reservation_fee
    c = config.effective_calloff_cost
    r = plan.reservations
    y = plan.emergency_capacity
    if len(r) != len(config.supplier_ids):
        raise ValueError("Reservation vector has the wrong supplier dimension.")
    if not plan.allow_emergency and abs(y) > METRIC_TOLERANCE:
        raise ValueError("A no-emergency policy cannot carry a positive emergency reservation.")

    first_stage_cost = sum(float(f[i]) * r[i] for i in range(len(r)))
    first_stage_cost += float(config.emergency_reservation_fee) * y
    expected_supplier_calloff_cost = 0.0
    expected_emergency_variable_cost = 0.0
    expected_shortage_penalty = 0.0
    expected_shortage_units = 0.0
    expected_emergency_usage = 0.0
    expected_supplier_calloff_units = 0.0
    expected_european_calloff_units = 0.0
    shortage_probability = 0.0
    scenario_costs: list[float] = []

    if not (
        len(scenarios) == len(calloffs) == len(emergency_usage) == len(shortages)
    ):
        raise ValueError("Scenario recourse arrays are not aligned.")

    for s, scenario in enumerate(scenarios):
        probability = float(scenario.probability)
        q = tuple(float(value) for value in calloffs[s])
        e = float(emergency_usage[s])
        u = float(shortages[s])
        supplier_cost = sum(float(c[i]) * q[i] for i in range(len(r)))
        emergency_cost = float(config.emergency_calloff_cost) * e
        shortage_cost = float(config.shortage_penalty) * u
        scenario_costs.append(first_stage_cost + supplier_cost + emergency_cost + shortage_cost)
        expected_supplier_calloff_cost += probability * supplier_cost
        expected_emergency_variable_cost += probability * emergency_cost
        expected_shortage_penalty += probability * shortage_cost
        expected_shortage_units += probability * u
        expected_emergency_usage += probability * e
        supplier_units = sum(q)
        expected_supplier_calloff_units += probability * supplier_units
        expected_european_calloff_units += probability * sum(
            q[i] for i, is_european in enumerate(config.european_flags) if is_european
        )
        if u > SHORTAGE_TOLERANCE:
            shortage_probability += probability

    expected_total_cost = (
        first_stage_cost
        + expected_supplier_calloff_cost
        + expected_emergency_variable_cost
        + expected_shortage_penalty
    )
    reserved_total = sum(r)
    if reserved_total > METRIC_TOLERANCE:
        supplier_hhi = sum((value / reserved_total) ** 2 for value in r)
        region_totals = {
            region: sum(
                r[i]
                for i, supplier_region in enumerate(config.supplier_regions)
                if supplier_region == region
            )
            for region in config.region_names
        }
        regional_hhi = sum((value / reserved_total) ** 2 for value in region_totals.values())
        european_reserved_share = sum(
            r[i] for i, flag in enumerate(config.european_flags) if flag
        ) / reserved_total
    else:
        supplier_hhi = None
        regional_hhi = None
        european_reserved_share = None

    expected_european_calloff_share = (
        expected_european_calloff_units / expected_supplier_calloff_units
        if expected_supplier_calloff_units > METRIC_TOLERANCE
        else None
    )
    fill_rate = (
        1.0 - expected_shortage_units / float(config.demand)
        if config.demand > METRIC_TOLERANCE
        else None
    )

    metrics = PolicyMetrics(
        first_stage_reservation_cost=first_stage_cost,
        expected_supplier_calloff_cost=expected_supplier_calloff_cost,
        expected_emergency_variable_cost=expected_emergency_variable_cost,
        expected_shortage_penalty=expected_shortage_penalty,
        expected_total_cost=expected_total_cost,
        worst_case_total_cost=max(scenario_costs),
        expected_shortage_units=expected_shortage_units,
        expected_fill_rate=fill_rate,
        shortage_scenario_probability=shortage_probability,
        worst_case_shortage_units=max(float(value) for value in shortages),
        expected_emergency_usage=expected_emergency_usage,
        expected_supplier_calloff_units=expected_supplier_calloff_units,
        supplier_reservation_hhi=supplier_hhi,
        regional_reservation_hhi=regional_hhi,
        european_reserved_capacity_share=european_reserved_share,
        expected_european_calloff_share=expected_european_calloff_share,
    )
    return metrics, tuple(scenario_costs)


def run_policy_suite(
    config: ModelConfig = CANONICAL_CONFIG,
    *,
    bundle: ScenarioBundle | None = None,
    solver_name: str = "highs",
    tee: bool = False,
    geographic_minimum_share: float = 0.20,
) -> PolicySuiteResult:
    """Solve all five first-stage policies and evaluate them on common scenarios."""
    scenario_bundle = bundle if bundle is not None else build_scenario_bundle(config)
    true_scenarios = scenarios_from_bundle(scenario_bundle)
    total_probability = sum(scenario.probability for scenario in true_scenarios)
    if not isclose(total_probability, 1.0, rel_tol=0.0, abs_tol=1e-10):
        raise ValueError(f"True scenario probabilities sum to {total_probability:.16g}, not one.")

    definitions = build_policy_definitions(
        config,
        true_scenarios,
        geographic_minimum_share=geographic_minimum_share,
    )
    plans = _solve_first_stage_plans(
        config,
        definitions,
        solver_name=solver_name,
        tee=tee,
    )
    calloffs, emergency_usage, shortages = _solve_common_recourse(
        config,
        true_scenarios,
        plans,
        solver_name=solver_name,
        tee=tee,
    )

    definitions_by_key = {definition.key: definition for definition in definitions}
    policy_results: dict[str, PolicyResult] = {}
    for index, plan in enumerate(plans):
        definition = definitions_by_key[plan.policy_key]
        metrics, scenario_costs = _calculate_metrics(
            config,
            plan,
            true_scenarios,
            calloffs[index],
            emergency_usage[index],
            shortages[index],
        )
        policy_results[plan.policy_key] = PolicyResult(
            key=plan.policy_key,
            label=definition.label,
            description=definition.description,
            reservations=plan.reservations,
            emergency_capacity=plan.emergency_capacity,
            metrics=metrics,
            scenario_names=tuple(s.name for s in true_scenarios),
            scenario_availability=tuple(s.availability for s in true_scenarios),
            scenario_calloffs=tuple(calloffs[index]),
            scenario_probabilities=tuple(s.probability for s in true_scenarios),
            scenario_total_costs=scenario_costs,
            scenario_shortages=tuple(shortages[index]),
            scenario_emergency_usage=tuple(emergency_usage[index]),
        )

    rp = policy_results["B5_full_stochastic"].metrics.expected_total_cost
    eev = policy_results["B2_mean_availability_EV"].metrics.expected_total_cost
    rp_no_emergency = policy_results["B4_stochastic_no_emergency"].metrics.expected_total_cost
    vss = eev - rp
    voe = rp_no_emergency - rp
    if vss < -METRIC_TOLERANCE:
        raise RuntimeError(f"VSS is negative beyond tolerance: {vss:.12g}.")
    if voe < -METRIC_TOLERANCE:
        raise RuntimeError(f"Value of emergency is negative beyond tolerance: {voe:.12g}.")

    return PolicySuiteResult(
        solver_name=solver_name,
        supplier_ids=tuple(config.supplier_ids),
        scenario_count=len(true_scenarios),
        policies=policy_results,
        value_of_stochastic_solution=max(0.0, vss) if abs(vss) <= METRIC_TOLERANCE else vss,
        value_of_emergency=max(0.0, voe) if abs(voe) <= METRIC_TOLERANCE else voe,
    )


def write_policy_outputs(
    result: PolicySuiteResult,
    output_directory: str | Path,
) -> dict[str, Path]:
    """Write stable JSON and CSV outputs for the five-policy comparison."""
    destination = Path(output_directory)
    destination.mkdir(parents=True, exist_ok=True)
    json_path = destination / "policy_suite.json"
    metrics_path = destination / "policy_metrics.csv"
    decisions_path = destination / "policy_decisions.csv"
    scenario_path = destination / "policy_scenario_results.csv"

    json_path.write_text(
        json.dumps(result.to_dict(), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    metric_fields = list(asdict(next(iter(result.policies.values())).metrics).keys())
    with metrics_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["policy", *metric_fields])
        writer.writeheader()
        for key, policy in result.policies.items():
            writer.writerow({"policy": key, **asdict(policy.metrics)})

    with decisions_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["policy", "supplier_id", "reserved_capacity", "emergency_capacity"],
        )
        writer.writeheader()
        # One row per supplier; emergency capacity repeats to keep the table tidy and explicit.
        for key, policy in result.policies.items():
            for supplier_index, reserved in enumerate(policy.reservations):
                writer.writerow(
                    {
                        "policy": key,
                        "supplier_id": result.supplier_ids[supplier_index],
                        "reserved_capacity": reserved,
                        "emergency_capacity": policy.emergency_capacity,
                    }
                )

    with scenario_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "policy",
                "scenario_index",
                "scenario_name",
                "availability_vector",
                "probability",
                "total_cost",
                "shortage_units",
                "emergency_usage",
                *[f"calloff_{supplier_id}" for supplier_id in result.supplier_ids],
            ],
        )
        writer.writeheader()
        for key, policy in result.policies.items():
            scenario_rows = zip(
                policy.scenario_names,
                policy.scenario_availability,
                policy.scenario_probabilities,
                policy.scenario_total_costs,
                policy.scenario_shortages,
                policy.scenario_emergency_usage,
                policy.scenario_calloffs,
                strict=True,
            )
            for index, scenario_row in enumerate(scenario_rows):
                name, availability, probability, cost, shortage, emergency, q = scenario_row
                writer.writerow(
                    {
                        "policy": key,
                        "scenario_index": index,
                        "scenario_name": name,
                        "availability_vector": "".join(
                            str(int(round(value))) for value in availability
                        ),
                        "probability": probability,
                        "total_cost": cost,
                        "shortage_units": shortage,
                        "emergency_usage": emergency,
                        **{
                            f"calloff_{supplier_id}": q[supplier_index]
                            for supplier_index, supplier_id in enumerate(result.supplier_ids)
                        },
                    }
                )

    return {
        "json": json_path,
        "metrics_csv": metrics_path,
        "decisions_csv": decisions_path,
        "scenario_csv": scenario_path,
    }
