"""Independent numerical reproduction of the canonical LP snapshot.

This verification-only LP is assembled directly with SciPy's linprog and a
closed-form scenario distribution in ``independent_scenarios.py``. It does not
import the production M0 scenario generator or the Pyomo optimization model.
The canonical parameter object is shared intentionally as the single source
of synthetic input values.

Run from the project root after installing the optional validation extra:
    python verification/reference_lp_reproduction.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from medsource.config import CANONICAL_CONFIG as cfg
from verification.independent_scenarios import availability_distribution

TOL = 1e-9
true_scenarios = [
    (np.asarray(state, dtype=float), float(probability))
    for state, probability in availability_distribution(cfg)
]

n_suppliers = len(cfg.supplier_ids)
K = np.asarray(cfg.capacity, dtype=float)
f = np.asarray(cfg.effective_reservation_fee, dtype=float)
c = np.asarray(cfg.effective_calloff_cost, dtype=float)
D = float(cfg.demand)
KE = float(cfg.emergency_capacity)
h = float(cfg.emergency_reservation_fee)
cE = float(cfg.emergency_calloff_cost)
rho = float(cfg.shortage_penalty)
region_by_supplier = cfg.supplier_regions
region_names = cfg.region_names
EU = np.asarray(cfg.european_flags, dtype=float)


def _rows_to_sparse(rows: list[dict[int, float]], n_columns: int):
    row_idx: list[int] = []
    col_idx: list[int] = []
    values: list[float] = []
    for row_number, row in enumerate(rows):
        for column, value in row.items():
            row_idx.append(row_number)
            col_idx.append(column)
            values.append(value)
    return coo_matrix((values, (row_idx, col_idx)), shape=(len(rows), n_columns)).tocsr()


def solve_first_stage(
    scenarios: Sequence[tuple[np.ndarray, float]],
    *,
    allow_emergency: bool,
    min_region_reserve: float | None = None,
):
    """Solve a deterministic or stochastic two-stage LP instance."""
    n_scenarios = len(scenarios)
    block_size = n_suppliers + 2  # q[0:n], emergency e, shortage u
    n_variables = n_suppliers + 1 + n_scenarios * block_size
    y_index = n_suppliers

    objective = np.zeros(n_variables, dtype=float)
    objective[:n_suppliers] = f
    objective[y_index] = h if allow_emergency else 0.0

    ub_rows: list[dict[int, float]] = []
    ub_rhs: list[float] = []
    eq_rows: list[dict[int, float]] = []
    eq_rhs: list[float] = []

    for s, (availability, probability) in enumerate(scenarios):
        offset = n_suppliers + 1 + s * block_size
        q_start = offset
        e_index = offset + n_suppliers
        u_index = e_index + 1

        for i in range(n_suppliers):
            ub_rows.append({i: -float(availability[i]), q_start + i: 1.0})
            ub_rhs.append(0.0)

        ub_rows.append({y_index: -1.0, e_index: 1.0})
        ub_rhs.append(0.0)

        for i in range(n_suppliers):
            objective[q_start + i] = probability * c[i]
        objective[e_index] = probability * cE if allow_emergency else 0.0
        objective[u_index] = probability * rho

        eq_rows.append(
            {**{q_start + i: 1.0 for i in range(n_suppliers)}, e_index: 1.0, u_index: 1.0}
        )
        eq_rhs.append(D)

    if min_region_reserve is not None:
        for region in region_names:
            row = {
                i: -1.0
                for i, supplier_region in enumerate(region_by_supplier)
                if supplier_region == region
            }
            ub_rows.append(row)
            ub_rhs.append(-float(min_region_reserve))

    bounds: list[tuple[float, float | None]] = [(0.0, float(K[i])) for i in range(n_suppliers)]
    bounds.append((0.0, KE if allow_emergency else 0.0))
    for _ in scenarios:
        bounds.extend([(0.0, None)] * n_suppliers)
        bounds.append((0.0, None))
        bounds.append((0.0, D))

    result = linprog(
        objective,
        A_ub=_rows_to_sparse(ub_rows, n_variables),
        b_ub=np.asarray(ub_rhs, dtype=float),
        A_eq=_rows_to_sparse(eq_rows, n_variables),
        b_eq=np.asarray(eq_rhs, dtype=float),
        bounds=bounds,
        method="highs",
    )
    if not result.success:
        raise RuntimeError(f"Reference LP failed: {result.message}")
    return result


def extract_first_stage(result) -> tuple[np.ndarray, float]:
    return result.x[:n_suppliers].copy(), float(result.x[n_suppliers])


def solve_recourse(availability: np.ndarray, r: np.ndarray, y: float):
    """Solve one post-observation recourse LP for a fixed first-stage plan."""
    objective = np.r_[c, cE, rho]
    ub = []
    rhs = []
    for i in range(n_suppliers):
        row = np.zeros(n_suppliers + 2)
        row[i] = 1.0
        ub.append(row)
        rhs.append(float(availability[i] * r[i]))
    row = np.zeros(n_suppliers + 2)
    row[n_suppliers] = 1.0
    ub.append(row)
    rhs.append(float(y))

    eq = np.ones((1, n_suppliers + 2), dtype=float)
    result = linprog(
        objective,
        A_ub=np.asarray(ub),
        b_ub=np.asarray(rhs),
        A_eq=eq,
        b_eq=np.asarray([D]),
        bounds=[(0.0, None)] * (n_suppliers + 2),
        method="highs",
    )
    if not result.success:
        raise RuntimeError(f"Reference recourse LP failed: {result.message}")
    return result


def evaluate_plan(
    r: np.ndarray,
    y: float,
    *,
    allow_emergency: bool,
) -> dict[str, Any]:
    """Evaluate a first-stage plan with common optimal scenario recourse."""
    if not allow_emergency and abs(float(y)) > TOL:
        raise ValueError("A plan evaluated with allow_emergency=False must have y=0.")
    first_stage_cost = float(f @ r + (h * y if allow_emergency else 0.0))
    total_costs: list[tuple[float, float]] = []
    expected_shortage = 0.0
    shortage_probability = 0.0
    expected_eu_calloffs = 0.0
    expected_supplier_calloffs = 0.0
    expected_supplier_calloff_cost = 0.0
    expected_emergency_variable_cost = 0.0
    expected_shortage_penalty = 0.0
    expected_emergency_usage = 0.0
    worst_case_shortage = 0.0

    for availability, probability in true_scenarios:
        recourse = solve_recourse(availability, r, y)
        q = recourse.x[:n_suppliers]
        e = float(recourse.x[n_suppliers])
        u = float(recourse.x[n_suppliers + 1])
        scenario_cost = first_stage_cost + float(c @ q + cE * e + rho * u)
        total_costs.append((probability, scenario_cost))
        expected_shortage += probability * u
        if u > 1e-7:
            shortage_probability += probability
        expected_eu_calloffs += probability * float(EU @ q)
        expected_supplier_calloffs += probability * float(np.sum(q))
        expected_supplier_calloff_cost += probability * float(c @ q)
        expected_emergency_variable_cost += probability * cE * e
        expected_shortage_penalty += probability * rho * u
        expected_emergency_usage += probability * e
        worst_case_shortage = max(worst_case_shortage, u)

    expected_cost = sum(probability * cost for probability, cost in total_costs)
    worst_cost = max(cost for probability, cost in total_costs if probability > 0.0)
    total_reserved = float(np.sum(r))
    if total_reserved > TOL:
        supplier_hhi = float(np.sum((r / total_reserved) ** 2))
        region_totals = {
            region: float(
                sum(
                    r[i]
                    for i, supplier_region in enumerate(region_by_supplier)
                    if supplier_region == region
                )
            )
            for region in region_names
        }
        regional_hhi = float(
            sum((value / total_reserved) ** 2 for value in region_totals.values())
        )
    else:
        supplier_hhi = None
        regional_hhi = None
    return {
        "r": [float(value) for value in r],
        "y": float(y),
        "first_stage_cost": first_stage_cost,
        "expected_supplier_calloff_cost": expected_supplier_calloff_cost,
        "expected_emergency_variable_cost": expected_emergency_variable_cost,
        "expected_shortage_penalty": expected_shortage_penalty,
        "expected_total_cost": expected_cost,
        "expected_shortage_units": expected_shortage,
        "fill_rate": (1.0 - expected_shortage / D) if D > TOL else None,
        "worst_case_shortage_units": worst_case_shortage,
        "expected_emergency_usage": expected_emergency_usage,
        "expected_supplier_calloff_units": expected_supplier_calloffs,
        "shortage_scenario_probability": shortage_probability,
        "worst_case_total_cost": worst_cost,
        "supplier_reservation_hhi": supplier_hhi,
        "regional_reservation_hhi": regional_hhi,
        "eu_reserved_capacity_share": (
            float(EU @ r / total_reserved) if total_reserved > 0 else None
        ),
        "eu_expected_calloff_share": (
            expected_eu_calloffs / expected_supplier_calloffs
            if expected_supplier_calloffs > TOL else None
        ),
    }


def run() -> dict:
    gamma_by_region = cfg.outage_probability_by_region
    mean_availability = np.asarray([
        (1.0 - gamma_by_region[region_by_supplier[i]]) * cfg.p_local_survival[i]
        for i in range(n_suppliers)
    ])

    policy_specs = {
        "B1_nominal_cost_led": {
            "scenarios": [(np.ones(n_suppliers), 1.0)],
            "allow_emergency": False,
        },
        "B2_mean_availability_EV": {
            "scenarios": [(mean_availability, 1.0)],
            "allow_emergency": True,
        },
        "B3_geographic_rule": {
            "scenarios": [(np.ones(n_suppliers), 1.0)],
            "allow_emergency": False,
            "min_region_reserve": 0.20 * D,
        },
        "B4_stochastic_no_emergency": {
            "scenarios": true_scenarios,
            "allow_emergency": False,
        },
        "B5_full_stochastic": {
            "scenarios": true_scenarios,
            "allow_emergency": True,
        },
    }

    policy_results = {}
    for policy_name, specification in policy_specs.items():
        solve_result = solve_first_stage(**specification)
        r, y = extract_first_stage(solve_result)
        policy_results[policy_name] = evaluate_plan(
            r, y, allow_emergency=specification["allow_emergency"]
        )

    rp = policy_results["B5_full_stochastic"]["expected_total_cost"]
    rp_no_emergency = policy_results["B4_stochastic_no_emergency"]["expected_total_cost"]
    eev = policy_results["B2_mean_availability_EV"]["expected_total_cost"]

    return {
        "validation_method": (
            "Independent closed-form availability enumeration + "
            "SciPy linprog deterministic-equivalent LP (HiGHS backend)"
        ),
        "scenario_parameter_source_shared": "medsource.config.CANONICAL_CONFIG",
        "scenario_generator_shared_with_production": False,
        "is_empirical": False,
        "primitive_state_count": 2 ** (len(cfg.region_names) + n_suppliers),
        "positive_probability_availability_state_count": len(true_scenarios),
        "probability_mass": sum(probability for _, probability in true_scenarios),
        "RP": rp,
        "RP_no_emergency": rp_no_emergency,
        "EEV": eev,
        "VSS": eev - rp,
        "VoE": rp_no_emergency - rp,
        "policies": policy_results,
    }


def write_results(output: dict, destination: Path) -> None:
    """Persist a reference result, creating parent directories on clean runs."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    output = run()
    destination = Path("verification/canonical_reference_results.json")
    write_results(output, destination)
    print(json.dumps(output, indent=2))
