"""Multi-hospital extension for the frozen MedSource v1.0 benchmark.

This module is deliberately separate from the v1.0 implementation. It reuses
v1.0 supplier inputs and availability scenarios while adding hospital-indexed
recourse and site-indexed emergency-compounding reservations.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isclose, isfinite
from numbers import Real
from typing import Any, Sequence

from .config import CANONICAL_CONFIG, ModelConfig
from .model import ScenarioInput, _validate_scenarios


BoolMatrix = tuple[tuple[bool, ...], ...]


def _finite_nonnegative_tuple(name: str, values: Sequence[Real]) -> tuple[float, ...]:
    checked: list[float] = []
    for index, value in enumerate(values):
        if isinstance(value, bool) or not isinstance(value, Real):
            raise ValueError(f"{name}[{index}] must be a finite real number.")
        number = float(value)
        if not isfinite(number) or number < 0.0:
            raise ValueError(f"{name}[{index}] must be finite and non-negative.")
        checked.append(number)
    return tuple(checked)


def _validate_ids(name: str, values: Sequence[str]) -> tuple[str, ...]:
    result = tuple(values)
    if not result or any(not isinstance(value, str) or not value.strip() for value in result):
        raise ValueError(f"{name} must contain non-empty strings.")
    if len(set(result)) != len(result):
        raise ValueError(f"{name} must contain unique values.")
    return result


def _validate_bool_matrix(
    name: str,
    matrix: Sequence[Sequence[bool]] | None,
    rows: int,
    columns: int,
) -> BoolMatrix:
    if matrix is None:
        return tuple(tuple(True for _ in range(columns)) for _ in range(rows))
    result = tuple(tuple(row) for row in matrix)
    if len(result) != rows or any(len(row) != columns for row in result):
        raise ValueError(f"{name} must have shape ({rows}, {columns}).")
    if any(type(value) is not bool for row in result for value in row):
        raise ValueError(f"{name} must contain only booleans.")
    return result


@dataclass(frozen=True, slots=True)
class MultiHospitalConfig:
    """Inputs for the initial one-product, one-period multi-hospital model.

    Eligibility matrices are indexed as supplier/site first, hospital second.
    ``None`` means all pairs are eligible. The default 30/25/15 demand split is
    an illustrative synthetic allocation whose total equals v1.0 demand (70).
    It is not hospital data.
    """

    base_config: ModelConfig = CANONICAL_CONFIG
    hospital_ids: tuple[str, ...] = ("H1", "H2", "H3")
    hospital_demand: tuple[float, ...] = (30.0, 25.0, 15.0)
    supplier_hospital_eligibility: BoolMatrix | None = None
    emergency_site_ids: tuple[str, ...] = ("E1",)
    emergency_site_capacity: tuple[float, ...] | None = None
    emergency_site_reservation_fee: tuple[float, ...] | None = None
    emergency_site_calloff_cost: tuple[float, ...] | None = None
    emergency_site_hospital_eligibility: BoolMatrix | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.base_config, ModelConfig):
            raise ValueError("base_config must be a ModelConfig instance.")

        hospitals = _validate_ids("hospital_ids", self.hospital_ids)
        sites = _validate_ids("emergency_site_ids", self.emergency_site_ids)
        demand = _finite_nonnegative_tuple("hospital_demand", self.hospital_demand)
        if len(demand) != len(hospitals):
            raise ValueError("hospital_demand must contain one entry per hospital.")
        if any(value <= 0.0 for value in demand):
            raise ValueError("Every hospital demand must be strictly positive for fill-rate metrics.")

        site_capacity = (
            (float(self.base_config.emergency_capacity),)
            if self.emergency_site_capacity is None and len(sites) == 1
            else self.emergency_site_capacity
        )
        site_reservation_fee = (
            (float(self.base_config.emergency_reservation_fee),)
            if self.emergency_site_reservation_fee is None and len(sites) == 1
            else self.emergency_site_reservation_fee
        )
        site_calloff_cost = (
            (float(self.base_config.emergency_calloff_cost),)
            if self.emergency_site_calloff_cost is None and len(sites) == 1
            else self.emergency_site_calloff_cost
        )
        if site_capacity is None or site_reservation_fee is None or site_calloff_cost is None:
            raise ValueError("Provide one capacity and both cost values per emergency site.")

        capacity_values = _finite_nonnegative_tuple("emergency_site_capacity", site_capacity)
        reservation_values = _finite_nonnegative_tuple(
            "emergency_site_reservation_fee", site_reservation_fee
        )
        calloff_values = _finite_nonnegative_tuple("emergency_site_calloff_cost", site_calloff_cost)
        for name, values in (
            ("emergency_site_capacity", capacity_values),
            ("emergency_site_reservation_fee", reservation_values),
            ("emergency_site_calloff_cost", calloff_values),
        ):
            if len(values) != len(sites):
                raise ValueError(f"{name} must contain one entry per emergency site.")

        supplier_eligibility = _validate_bool_matrix(
            "supplier_hospital_eligibility",
            self.supplier_hospital_eligibility,
            len(self.base_config.supplier_ids),
            len(hospitals),
        )
        site_eligibility = _validate_bool_matrix(
            "emergency_site_hospital_eligibility",
            self.emergency_site_hospital_eligibility,
            len(sites),
            len(hospitals),
        )

        object.__setattr__(self, "hospital_ids", hospitals)
        object.__setattr__(self, "emergency_site_ids", sites)
        object.__setattr__(self, "hospital_demand", demand)
        object.__setattr__(self, "emergency_site_capacity", capacity_values)
        object.__setattr__(self, "emergency_site_reservation_fee", reservation_values)
        object.__setattr__(self, "emergency_site_calloff_cost", calloff_values)
        object.__setattr__(self, "supplier_hospital_eligibility", supplier_eligibility)
        object.__setattr__(self, "emergency_site_hospital_eligibility", site_eligibility)


DEFAULT_MULTI_HOSPITAL_CONFIG = MultiHospitalConfig()


@dataclass(frozen=True, slots=True)
class MultiHospitalArtifact:
    """Pyomo deterministic equivalent and the data used to construct it."""

    model: Any
    config: MultiHospitalConfig
    scenarios: tuple[ScenarioInput, ...]
    minimum_expected_worst_hospital_fill_rate: float | None


@dataclass(frozen=True, slots=True)
class MultiHospitalSolution:
    """Auditable solution and hospital-level service metrics."""

    objective: float
    supplier_reservations: tuple[float, ...]
    emergency_site_reservations: tuple[float, ...]
    scenario_supplier_calloffs: tuple[tuple[tuple[float, ...], ...], ...]
    scenario_site_allocations: tuple[tuple[tuple[float, ...], ...], ...]
    scenario_shortages: tuple[tuple[float, ...], ...]
    scenario_costs: tuple[float, ...]
    scenario_hospital_fill_rates: tuple[tuple[float, ...], ...]
    scenario_worst_hospital_fill_rates: tuple[float, ...]
    expected_hospital_fill_rates: tuple[float, ...]
    expected_worst_hospital_fill_rate: float
    solver_name: str
    termination_condition: str


def build_multihospital_model(
    config: MultiHospitalConfig,
    scenarios: Sequence[ScenarioInput],
    *,
    minimum_expected_worst_hospital_fill_rate: float | None = None,
) -> MultiHospitalArtifact:
    """Build the two-stage multi-hospital stochastic LP.

    First-stage decisions reserve conventional supplier capacity and capacity
    at each emergency site. Scenario recourse allocates conventional call-offs
    and emergency output to hospitals, with hospital-specific unmet demand.

    The optional fairness threshold constrains the probability-weighted mean
    of the scenario-wise minimum hospital fill rate. It is an operational
    fill-rate benchmark, not Singh's fixed-population theorem-backed model.
    """
    base = config.base_config
    scenario_data = _validate_scenarios(scenarios, len(base.supplier_ids))

    threshold: float | None
    if minimum_expected_worst_hospital_fill_rate is None:
        threshold = None
    else:
        raw = minimum_expected_worst_hospital_fill_rate
        if isinstance(raw, bool) or not isinstance(raw, Real):
            raise ValueError("Fairness threshold must be a finite number in [0, 1].")
        threshold = float(raw)
        if not isfinite(threshold) or not 0.0 <= threshold <= 1.0:
            raise ValueError("Fairness threshold must be a finite number in [0, 1].")

    try:
        import pyomo.environ as pyo
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError(
            "Pyomo is required for M4. Install the project solver extra: "
            "python -m pip install -e '.[solver,test]'"
        ) from exc

    n_suppliers = len(base.supplier_ids)
    n_hospitals = len(config.hospital_ids)
    n_sites = len(config.emergency_site_ids)
    n_scenarios = len(scenario_data)

    model = pyo.ConcreteModel(name="MedSource_M4_MultiHospital_TwoStage_LP")
    model.I = pyo.RangeSet(0, n_suppliers - 1)
    model.H = pyo.RangeSet(0, n_hospitals - 1)
    model.J = pyo.RangeSet(0, n_sites - 1)
    model.S = pyo.RangeSet(0, n_scenarios - 1)

    model.r = pyo.Var(
        model.I,
        domain=pyo.NonNegativeReals,
        bounds=lambda m, i: (0.0, float(base.capacity[i])),
    )
    model.y = pyo.Var(
        model.J,
        domain=pyo.NonNegativeReals,
        bounds=lambda m, j: (0.0, float(config.emergency_site_capacity[j])),
    )
    model.q = pyo.Var(
        model.I,
        model.H,
        model.S,
        domain=pyo.NonNegativeReals,
        bounds=lambda m, i, h, s: (
            (0.0, None)
            if config.supplier_hospital_eligibility[i][h]
            else (0.0, 0.0)
        ),
    )
    model.x = pyo.Var(
        model.J,
        model.H,
        model.S,
        domain=pyo.NonNegativeReals,
        bounds=lambda m, j, h, s: (
            (0.0, None)
            if config.emergency_site_hospital_eligibility[j][h]
            else (0.0, 0.0)
        ),
    )
    model.u = pyo.Var(
        model.H,
        model.S,
        domain=pyo.NonNegativeReals,
        bounds=lambda m, h, s: (0.0, float(config.hospital_demand[h])),
    )

    model.supplier_capacity = pyo.Constraint(
        model.I,
        model.S,
        rule=lambda m, i, s: sum(m.q[i, h, s] for h in m.H)
        <= float(scenario_data[s].availability[i]) * m.r[i],
    )
    model.site_capacity = pyo.Constraint(
        model.J,
        model.S,
        rule=lambda m, j, s: sum(m.x[j, h, s] for h in m.H) <= m.y[j],
    )
    model.demand_balance = pyo.Constraint(
        model.H,
        model.S,
        rule=lambda m, h, s: sum(m.q[i, h, s] for i in m.I)
        + sum(m.x[j, h, s] for j in m.J)
        + m.u[h, s]
        == float(config.hospital_demand[h]),
    )

    reservation_cost = sum(
        float(base.effective_reservation_fee[i]) * model.r[i] for i in model.I
    ) + sum(
        float(config.emergency_site_reservation_fee[j]) * model.y[j] for j in model.J
    )
    expected_recourse_cost = sum(
        float(scenario_data[s].probability)
        * (
            sum(
                float(base.effective_calloff_cost[i]) * model.q[i, h, s]
                for i in model.I
                for h in model.H
            )
            + sum(
                float(config.emergency_site_calloff_cost[j]) * model.x[j, h, s]
                for j in model.J
                for h in model.H
            )
            + sum(float(base.shortage_penalty) * model.u[h, s] for h in model.H)
        )
        for s in model.S
    )
    model.total_cost = pyo.Objective(
        expr=reservation_cost + expected_recourse_cost,
        sense=pyo.minimize,
    )

    if threshold is not None:
        model.worst_hospital_fill_rate = pyo.Var(
            model.S, domain=pyo.NonNegativeReals, bounds=(0.0, 1.0)
        )
        model.worst_hospital_fill_definition = pyo.Constraint(
            model.H,
            model.S,
            rule=lambda m, h, s: m.worst_hospital_fill_rate[s]
            <= (float(config.hospital_demand[h]) - m.u[h, s])
            / float(config.hospital_demand[h]),
        )
        model.expected_worst_hospital_fill_constraint = pyo.Constraint(
            expr=sum(
                float(scenario_data[s].probability) * model.worst_hospital_fill_rate[s]
                for s in model.S
            )
            >= threshold
        )

    return MultiHospitalArtifact(
        model=model,
        config=config,
        scenarios=scenario_data,
        minimum_expected_worst_hospital_fill_rate=threshold,
    )


def solve_multihospital_model(
    artifact: MultiHospitalArtifact,
    *,
    solver_name: str = "highs",
    tee: bool = False,
) -> MultiHospitalSolution:
    """Solve the model and independently validate its primal solution/objective."""
    try:
        import pyomo.environ as pyo
        from pyomo.opt import SolverStatus, TerminationCondition
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError("Pyomo is required to solve the M4 model.") from exc

    solver = pyo.SolverFactory(solver_name)
    if solver is None or not solver.available(exception_flag=False):
        raise RuntimeError(
            f"Solver {solver_name!r} is unavailable. Install highspy or configure another LP solver."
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
    base = config.base_config
    reservations = tuple(float(pyo.value(model.r[i])) for i in model.I)
    site_reservations = tuple(float(pyo.value(model.y[j])) for j in model.J)
    calloffs = tuple(
        tuple(
            tuple(float(pyo.value(model.q[i, h, s])) for h in model.H)
            for i in model.I
        )
        for s in model.S
    )
    site_allocations = tuple(
        tuple(
            tuple(float(pyo.value(model.x[j, h, s])) for h in model.H)
            for j in model.J
        )
        for s in model.S
    )
    shortages = tuple(
        tuple(float(pyo.value(model.u[h, s])) for h in model.H)
        for s in model.S
    )
    objective = float(pyo.value(model.total_cost))

    numeric_values = (
        objective,
        *reservations,
        *site_reservations,
        *(value for scenario in calloffs for supplier in scenario for value in supplier),
        *(value for scenario in site_allocations for site in scenario for value in site),
        *(value for scenario in shortages for value in scenario),
    )
    if any(not isfinite(value) for value in numeric_values):
        raise RuntimeError("Solver returned a non-finite decision or objective value.")

    scale = max(
        1.0,
        abs(objective),
        sum(config.hospital_demand),
    )
    tolerance = 1e-7 * scale

    for i, value in enumerate(reservations):
        if value < -tolerance or value > float(base.capacity[i]) + tolerance:
            raise RuntimeError(f"Supplier reservation bound violated for supplier {i}.")
    for j, value in enumerate(site_reservations):
        if value < -tolerance or value > float(config.emergency_site_capacity[j]) + tolerance:
            raise RuntimeError(f"Emergency site reservation bound violated for site {j}.")

    reservation_cost = sum(
        float(base.effective_reservation_fee[i]) * reservations[i]
        for i in range(len(reservations))
    ) + sum(
        float(config.emergency_site_reservation_fee[j]) * site_reservations[j]
        for j in range(len(site_reservations))
    )
    scenario_costs: list[float] = []
    scenario_fill_rates: list[tuple[float, ...]] = []
    scenario_worst_fill_rates: list[float] = []
    expected_cost_reconstruction = 0.0

    for s, scenario in enumerate(artifact.scenarios):
        for i in range(len(reservations)):
            total_supplier_delivery = sum(calloffs[s][i])
            cap = scenario.availability[i] * reservations[i]
            if total_supplier_delivery > cap + tolerance:
                raise RuntimeError(f"Supplier capacity constraint violated for supplier {i}, scenario {s}.")
            for h, amount in enumerate(calloffs[s][i]):
                if not config.supplier_hospital_eligibility[i][h] and abs(amount) > tolerance:
                    raise RuntimeError("An ineligible supplier-to-hospital allocation is positive.")

        for j in range(len(site_reservations)):
            total_site_delivery = sum(site_allocations[s][j])
            if total_site_delivery > site_reservations[j] + tolerance:
                raise RuntimeError(f"Emergency site capacity violated for site {j}, scenario {s}.")
            for h, amount in enumerate(site_allocations[s][j]):
                if not config.emergency_site_hospital_eligibility[j][h] and abs(amount) > tolerance:
                    raise RuntimeError("An ineligible site-to-hospital allocation is positive.")

        rates: list[float] = []
        for h, demand in enumerate(config.hospital_demand):
            delivered = sum(calloffs[s][i][h] for i in range(len(reservations)))
            delivered += sum(
                site_allocations[s][j][h] for j in range(len(site_reservations))
            )
            shortage = shortages[s][h]
            if abs(delivered + shortage - demand) > tolerance:
                raise RuntimeError(f"Demand balance residual exceeds tolerance for hospital {h}, scenario {s}.")
            if shortage < -tolerance or shortage > demand + tolerance:
                raise RuntimeError(f"Shortage bound violated for hospital {h}, scenario {s}.")
            rates.append((demand - shortage) / demand)

        scenario_fill_rates.append(tuple(rates))
        scenario_worst_fill_rates.append(min(rates))

        recourse_cost = sum(
            float(base.effective_calloff_cost[i]) * sum(calloffs[s][i])
            for i in range(len(reservations))
        )
        recourse_cost += sum(
            float(config.emergency_site_calloff_cost[j]) * sum(site_allocations[s][j])
            for j in range(len(site_reservations))
        )
        recourse_cost += float(base.shortage_penalty) * sum(shortages[s])
        scenario_cost = reservation_cost + recourse_cost
        scenario_costs.append(scenario_cost)
        expected_cost_reconstruction += float(scenario.probability) * scenario_cost

    if abs(expected_cost_reconstruction - objective) > tolerance:
        raise RuntimeError(
            "Solver objective does not match independently reconstructed expected cost: "
            f"solver={objective:.12g}, reconstructed={expected_cost_reconstruction:.12g}."
        )

    probabilities = tuple(float(item.probability) for item in artifact.scenarios)
    expected_fill_by_hospital = tuple(
        sum(probabilities[s] * scenario_fill_rates[s][h] for s in range(len(probabilities)))
        for h in range(len(config.hospital_ids))
    )
    expected_worst_fill = sum(
        probabilities[s] * scenario_worst_fill_rates[s] for s in range(len(probabilities))
    )
    if artifact.minimum_expected_worst_hospital_fill_rate is not None:
        if expected_worst_fill + tolerance < artifact.minimum_expected_worst_hospital_fill_rate:
            raise RuntimeError("Solved allocation violates the requested expected fairness threshold.")

    return MultiHospitalSolution(
        objective=objective,
        supplier_reservations=reservations,
        emergency_site_reservations=site_reservations,
        scenario_supplier_calloffs=calloffs,
        scenario_site_allocations=site_allocations,
        scenario_shortages=shortages,
        scenario_costs=tuple(scenario_costs),
        scenario_hospital_fill_rates=tuple(scenario_fill_rates),
        scenario_worst_hospital_fill_rates=tuple(scenario_worst_fill_rates),
        expected_hospital_fill_rates=expected_fill_by_hospital,
        expected_worst_hospital_fill_rate=expected_worst_fill,
        solver_name=solver_name,
        termination_condition=str(termination),
    )
