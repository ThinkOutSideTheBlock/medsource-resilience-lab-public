"""Pyomo deterministic-equivalent model for the MedSource two-stage LP."""

from __future__ import annotations

from dataclasses import dataclass
from math import isclose, isfinite
from typing import Any, Mapping, Sequence

from .config import ModelConfig


@dataclass(frozen=True, slots=True)
class ScenarioInput:
    """Solver-facing scenario; availability may be fractional for the EV baseline."""

    name: str
    availability: tuple[float, ...]
    probability: float


@dataclass(frozen=True, slots=True)
class ModelArtifact:
    """A Pyomo model plus the input data needed to audit its solution."""

    model: Any
    scenarios: tuple[ScenarioInput, ...]
    allow_emergency: bool
    config: ModelConfig


@dataclass(frozen=True, slots=True)
class ModelSolution:
    """Numerical solution extracted from an optimal deterministic equivalent."""

    objective: float
    reservations: tuple[float, ...]
    emergency_capacity: float
    calloffs: tuple[tuple[float, ...], ...]
    emergency_usage: tuple[float, ...]
    shortages: tuple[float, ...]
    solver_name: str
    termination_condition: str


def scenarios_from_bundle(bundle: Any) -> tuple[ScenarioInput, ...]:
    """Adapt exact M0 availability scenarios to the optimization interface."""
    return tuple(
        ScenarioInput(
            name=f"availability_{index:02d}",
            availability=tuple(float(bit) for bit in item.availability),
            probability=float(item.probability),
        )
        for index, item in enumerate(bundle.availability_scenarios)
    )


def expected_availability_scenario(config: ModelConfig) -> tuple[ScenarioInput, ...]:
    """Create the one-scenario mean-availability EV approximation."""
    gamma = config.outage_probability_by_region
    mean_availability = tuple(
        (1.0 - gamma[region]) * config.p_local_survival[index]
        for index, region in enumerate(config.supplier_regions)
    )
    return (
        ScenarioInput(
            name="mean_availability",
            availability=mean_availability,
            probability=1.0,
        ),
    )


def _validate_scenarios(
    scenarios: Sequence[ScenarioInput], supplier_count: int
) -> tuple[ScenarioInput, ...]:
    if supplier_count <= 0:
        raise ValueError("supplier_count must be positive.")

    normalized: list[ScenarioInput] = []
    names: set[str] = set()
    total_probability = 0.0
    for scenario in scenarios:
        if not isinstance(scenario.name, str) or not scenario.name.strip():
            raise ValueError("Scenario names must be non-empty strings.")
        if scenario.name in names:
            raise ValueError("Scenario names must be unique.")
        names.add(scenario.name)
        if len(scenario.availability) != supplier_count:
            raise ValueError(
                f"Scenario {scenario.name!r} must have one availability value per supplier."
            )
        try:
            probability = float(scenario.probability)
            availability = tuple(float(value) for value in scenario.availability)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Scenario probabilities and availability must be numeric.") from exc
        if not isfinite(probability) or probability <= 0.0:
            raise ValueError("Solver-facing scenario probabilities must be finite and positive.")
        if any(not isfinite(value) or not 0.0 <= value <= 1.0 for value in availability):
            raise ValueError("Scenario availability values must be finite and lie in [0, 1].")
        normalized.append(
            ScenarioInput(
                name=scenario.name,
                availability=availability,
                probability=probability,
            )
        )
        total_probability += probability

    if not normalized:
        raise ValueError("At least one scenario is required.")
    if not isclose(total_probability, 1.0, rel_tol=0.0, abs_tol=1e-10):
        raise ValueError(f"Scenario probabilities must sum to one; got {total_probability:.16g}.")
    return tuple(normalized)


def build_deterministic_equivalent(
    config: ModelConfig,
    scenarios: Sequence[ScenarioInput],
    *,
    allow_emergency: bool = True,
    minimum_region_reservation: Mapping[str, float] | None = None,
) -> ModelArtifact:
    """Build the two-stage deterministic-equivalent LP using Pyomo.

    First-stage reservations are shared across all scenarios. Recourse variables
    are scenario-indexed. No binary variables are introduced.
    """
    if type(allow_emergency) is not bool:
        raise ValueError("allow_emergency must be a boolean.")
    minimums: dict[str, float] = {}
    if minimum_region_reservation is not None:
        unknown = set(minimum_region_reservation).difference(config.region_names)
        if unknown:
            raise ValueError(f"Unknown region(s) in minimum reservation: {sorted(unknown)}")
        for region, raw_value in minimum_region_reservation.items():
            if isinstance(raw_value, bool):
                raise ValueError("Minimum regional reservations must be numeric, not boolean.")
            try:
                value = float(raw_value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError("Minimum regional reservations must be numeric.") from exc
            if not isfinite(value) or value < 0.0:
                raise ValueError("Minimum regional reservations must be finite and non-negative.")
            region_capacity = sum(
                config.capacity[i]
                for i, supplier_region in enumerate(config.supplier_regions)
                if supplier_region == region
            )
            if value > region_capacity + 1e-10:
                raise ValueError(
                    f"Minimum reservation for region {region!r} exceeds its total capacity."
                )
            minimums[region] = value
    scenario_data = _validate_scenarios(scenarios, len(config.supplier_ids))

    try:
        import pyomo.environ as pyo
    except ImportError as exc:  # pragma: no cover - depends on optional extra
        raise RuntimeError(
            "Pyomo is required for M1. Install the project solver extra: "
            "python -m pip install -e '.[solver,test]'"
        ) from exc

    n_suppliers = len(config.supplier_ids)
    n_scenarios = len(scenario_data)
    model = pyo.ConcreteModel(name="MedSource_TwoStage_Stochastic_LP")
    model.I = pyo.RangeSet(0, n_suppliers - 1)
    model.S = pyo.RangeSet(0, n_scenarios - 1)
    model.G = pyo.Set(initialize=config.region_names, ordered=True)

    model.r = pyo.Var(
        model.I,
        domain=pyo.NonNegativeReals,
        bounds=lambda m, i: (0.0, float(config.capacity[i])),
    )
    model.y = pyo.Var(
        domain=pyo.NonNegativeReals,
        bounds=(0.0, float(config.emergency_capacity) if allow_emergency else 0.0),
    )
    model.q = pyo.Var(
        model.I,
        model.S,
        domain=pyo.NonNegativeReals,
        bounds=lambda m, i, s: (0.0, float(config.capacity[i])),
    )
    model.e = pyo.Var(
        model.S,
        domain=pyo.NonNegativeReals,
        bounds=(0.0, float(config.emergency_capacity) if allow_emergency else 0.0),
    )
    model.u = pyo.Var(
        model.S,
        domain=pyo.NonNegativeReals,
        bounds=(0.0, float(config.demand)),
    )

    model.supplier_capacity = pyo.Constraint(
        model.I,
        model.S,
        rule=lambda m, i, s: m.q[i, s]
        <= float(scenario_data[s].availability[i]) * m.r[i],
    )
    model.emergency_capacity_limit = pyo.Constraint(
        model.S, rule=lambda m, s: m.e[s] <= m.y
    )
    if minimums:
        model.minimum_region_reservation = pyo.Constraint(
            model.G,
            rule=lambda m, region: sum(
                m.r[i]
                for i, supplier_region in enumerate(config.supplier_regions)
                if supplier_region == region
            ) >= minimums.get(region, 0.0),
        )
    model.demand_balance = pyo.Constraint(
        model.S,
        rule=lambda m, s: sum(m.q[i, s] for i in m.I) + m.e[s] + m.u[s]
        == float(config.demand),
    )

    f = config.effective_reservation_fee
    c = config.effective_calloff_cost
    model.total_cost = pyo.Objective(
        expr=(
            sum(float(f[i]) * model.r[i] for i in model.I)
            + float(config.emergency_reservation_fee) * model.y
            + sum(
                float(scenario_data[s].probability)
                * (
                    sum(float(c[i]) * model.q[i, s] for i in model.I)
                    + float(config.emergency_calloff_cost) * model.e[s]
                    + float(config.shortage_penalty) * model.u[s]
                )
                for s in model.S
            )
        ),
        sense=pyo.minimize,
    )

    return ModelArtifact(
        model=model,
        scenarios=scenario_data,
        allow_emergency=allow_emergency,
        config=config,
    )


def solve_deterministic_equivalent(
    artifact: ModelArtifact,
    *,
    solver_name: str = "highs",
    tee: bool = False,
) -> ModelSolution:
    """Solve a built model and return values only after an optimal termination."""
    try:
        import pyomo.environ as pyo
        from pyomo.opt import SolverStatus, TerminationCondition
    except ImportError as exc:  # pragma: no cover - depends on optional extra
        raise RuntimeError("Pyomo is required to solve the MedSource model.") from exc

    solver = pyo.SolverFactory(solver_name)
    if solver is None or not solver.available(exception_flag=False):
        raise RuntimeError(
            f"Solver {solver_name!r} is unavailable. Install highspy or configure "
            "another LP solver."
        )

    results = solver.solve(artifact.model, tee=tee)
    status = results.solver.status
    termination = results.solver.termination_condition
    if status != SolverStatus.ok or termination != TerminationCondition.optimal:
        raise RuntimeError(
            f"Solver did not prove optimality: status={status}, termination={termination}."
        )

    model = artifact.model
    config = artifact.config
    reservations = tuple(float(pyo.value(model.r[i])) for i in model.I)
    emergency_capacity = float(pyo.value(model.y))
    calloffs = tuple(
        tuple(float(pyo.value(model.q[i, s])) for i in model.I)
        for s in model.S
    )
    emergency_usage = tuple(float(pyo.value(model.e[s])) for s in model.S)
    shortages = tuple(float(pyo.value(model.u[s])) for s in model.S)
    objective = float(pyo.value(model.total_cost))

    all_values = (
        objective,
        emergency_capacity,
        *reservations,
        *(value for row in calloffs for value in row),
        *emergency_usage,
        *shortages,
    )
    if any(not isfinite(value) for value in all_values):
        raise RuntimeError("Solver returned a non-finite decision or objective value.")

    # Independently check the primal solution and recompute its objective before
    # exposing it to downstream metrics/reporting code.
    tolerance = 1e-7 * max(1.0, abs(objective), float(config.demand))
    if any(
        value < -tolerance or value > float(config.capacity[i]) + tolerance
        for i, value in enumerate(reservations)
    ):
        raise RuntimeError("Solver returned a supplier reservation outside its bounds.")
    emergency_upper = float(config.emergency_capacity) if artifact.allow_emergency else 0.0
    if emergency_capacity < -tolerance or emergency_capacity > emergency_upper + tolerance:
        raise RuntimeError("Solver returned an emergency reservation outside its bounds.")

    recomputed_objective = sum(
        float(config.effective_reservation_fee[i]) * reservations[i]
        for i in range(len(reservations))
    ) + float(config.emergency_reservation_fee) * emergency_capacity
    for s, scenario in enumerate(artifact.scenarios):
        delivered = sum(calloffs[s]) + emergency_usage[s]
        if abs(delivered + shortages[s] - float(config.demand)) > tolerance:
            raise RuntimeError(f"Demand balance residual exceeds tolerance in scenario {s}.")
        if emergency_usage[s] < -tolerance or emergency_usage[s] > emergency_capacity + tolerance:
            raise RuntimeError(f"Emergency capacity constraint violated in scenario {s}.")
        if shortages[s] < -tolerance or shortages[s] > float(config.demand) + tolerance:
            raise RuntimeError(f"Shortage bound violated in scenario {s}.")
        for i, quantity in enumerate(calloffs[s]):
            capacity_limit = scenario.availability[i] * reservations[i]
            if quantity < -tolerance or quantity > capacity_limit + tolerance:
                raise RuntimeError(
                    f"Supplier capacity constraint violated for supplier {i}, scenario {s}."
                )
        recourse_cost = sum(
            float(config.effective_calloff_cost[i]) * calloffs[s][i]
            for i in range(len(reservations))
        )
        recourse_cost += float(config.emergency_calloff_cost) * emergency_usage[s]
        recourse_cost += float(config.shortage_penalty) * shortages[s]
        recomputed_objective += scenario.probability * recourse_cost

    if abs(recomputed_objective - objective) > tolerance:
        raise RuntimeError(
            "Solver objective does not match the independently recomputed cost: "
            f"solver={objective:.12g}, recomputed={recomputed_objective:.12g}."
        )

    return ModelSolution(
        objective=objective,
        reservations=reservations,
        emergency_capacity=emergency_capacity,
        calloffs=calloffs,
        emergency_usage=emergency_usage,
        shortages=shortages,
        solver_name=solver_name,
        termination_condition=str(termination),
    )
