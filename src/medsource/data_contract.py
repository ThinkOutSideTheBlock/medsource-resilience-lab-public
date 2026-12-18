"""Versioned JSON input contract and adapters for the MedSource M5 milestone.

The module deliberately uses only the Python standard library. It converts a
validated, ID-keyed JSON instance into the existing M0/M4 dataclasses; it does
not change the optimization model or infer a joint distribution from marginal
reliabilities.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import date
from math import isclose, isfinite
from numbers import Real
from pathlib import Path
from typing import Any, Mapping, Sequence

from .config import ModelConfig
from .model import ScenarioInput, scenarios_from_bundle
from .multihospital import MultiHospitalConfig
from .scenarios import build_scenario_bundle

SCHEMA_VERSION = "1.0"
MANIFEST_SCHEMA_VERSION = "1.0"
_EVIDENCE_STATUSES = {"synthetic", "observed", "published", "estimated", "assumption"}
_REVIEW_STATUSES = {"not_reviewed", "reviewed", "verified"}
_PROBABILITY_TOLERANCE = 1e-10


@dataclass(frozen=True, slots=True)
class InstanceBundle:
    """Validated, solver-ready interpretation of one M5 instance file."""

    instance_id: str
    schema_version: str
    metadata: Mapping[str, Any]
    quantity_unit: str
    cost_unit: str
    currency_code: str | None
    product_id: str
    product_description: str
    period_id: str
    period_start_date: str | None
    period_end_date: str | None
    base_config: ModelConfig
    multi_hospital_config: MultiHospitalConfig
    scenarios: tuple[ScenarioInput, ...]
    scenario_origin: str
    provenance: tuple[Mapping[str, Any], ...]
    source_sha256: str
    scenario_source_sha256: str | None = None


def _error(path: str, message: str) -> ValueError:
    return ValueError(f"{path}: {message}")


def _require_object(value: Any, path: str, required: set[str], allowed: set[str] | None = None) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise _error(path, "must be a JSON object.")
    missing = required.difference(value)
    if missing:
        raise _error(path, f"missing required key(s): {', '.join(sorted(missing))}.")
    if allowed is not None:
        unknown = set(value).difference(allowed)
        if unknown:
            raise _error(path, f"unknown key(s): {', '.join(sorted(unknown))}.")
    return value


def _require_string(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _error(path, "must be a non-empty string.")
    return value.strip()


def _require_iso_date(value: Any, path: str) -> str:
    if (
        not isinstance(value, str)
        or len(value) != 10
        or value[4] != "-"
        or value[7] != "-"
        or not (value[:4] + value[5:7] + value[8:]).isdigit()
    ):
        raise _error(path, "must be an ISO-8601 calendar date in YYYY-MM-DD format.")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise _error(path, "must be a valid ISO-8601 calendar date in YYYY-MM-DD format.") from exc
    return value


def _require_number(
    value: Any,
    path: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
    strictly_positive: bool = False,
) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise _error(path, "must be a JSON number, not a string or boolean.")
    number = float(value)
    if not isfinite(number):
        raise _error(path, "must be finite.")
    if strictly_positive and number <= 0.0:
        raise _error(path, "must be strictly positive.")
    if minimum is not None and number < minimum:
        raise _error(path, f"must be at least {minimum}.")
    if maximum is not None and number > maximum:
        raise _error(path, f"must be at most {maximum}.")
    return number


def _require_string_list(value: Any, path: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise _error(path, "must be a non-empty JSON array.")
    result = tuple(_require_string(item, f"{path}[{index}]") for index, item in enumerate(value))
    if len(set(result)) != len(result):
        raise _error(path, "values must be unique.")
    return result


def _validate_units(value: Any) -> tuple[str, str, str | None]:
    units = _require_object(
        value,
        "units",
        {"quantity_unit", "cost_unit", "currency_code"},
        {"quantity_unit", "cost_unit", "currency_code"},
    )
    quantity_unit = _require_string(units["quantity_unit"], "units.quantity_unit")
    cost_unit = _require_string(units["cost_unit"], "units.cost_unit")
    currency = units["currency_code"]
    if currency is not None:
        currency = _require_string(currency, "units.currency_code")
        if len(currency) != 3 or not currency.isalpha() or currency.upper() != currency:
            raise _error("units.currency_code", "must be null or a three-letter uppercase currency code.")
    return quantity_unit, cost_unit, currency


def _validate_product_and_period(product_value: Any, period_value: Any) -> tuple[str, str, str, str | None, str | None]:
    product = _require_object(
        product_value,
        "product",
        {"product_id", "description"},
        {"product_id", "description"},
    )
    product_id = _require_string(product["product_id"], "product.product_id")
    product_description = _require_string(product["description"], "product.description")

    period = _require_object(
        period_value,
        "planning_period",
        {"period_id", "start_date", "end_date"},
        {"period_id", "start_date", "end_date"},
    )
    period_id = _require_string(period["period_id"], "planning_period.period_id")
    start_date = period["start_date"]
    end_date = period["end_date"]
    for key, raw_date in (("start_date", start_date), ("end_date", end_date)):
        if raw_date is not None:
            _require_iso_date(raw_date, f"planning_period.{key}")
    if (start_date is None) != (end_date is None):
        raise _error("planning_period", "start_date and end_date must either both be provided or both be null.")
    if start_date is not None and date.fromisoformat(start_date) > date.fromisoformat(end_date):
        raise _error("planning_period", "start_date cannot be after end_date.")
    return product_id, product_description, period_id, start_date, end_date


def _validate_provenance(value: Any) -> tuple[Mapping[str, Any], ...]:
    if not isinstance(value, list) or not value:
        raise _error("provenance", "must be a non-empty array of provenance records.")

    required = {
        "field_path",
        "status",
        "source",
        "reference",
        "observation_start",
        "observation_end",
        "unit",
        "aggregation",
        "method",
        "value_range",
        "review_status",
        "notes",
    }
    allowed = required
    records: list[Mapping[str, Any]] = []
    seen_paths: set[str] = set()
    covered_roots: set[str] = set()

    for index, raw in enumerate(value):
        path = f"provenance[{index}]"
        record = _require_object(raw, path, required, allowed)
        field_path = _require_string(record["field_path"], f"{path}.field_path")
        if field_path in seen_paths:
            raise _error(f"{path}.field_path", "provenance field_path values must be unique.")
        seen_paths.add(field_path)
        covered_roots.add(field_path.split(".", 1)[0])

        status = _require_string(record["status"], f"{path}.status")
        if status not in _EVIDENCE_STATUSES:
            raise _error(f"{path}.status", f"must be one of {sorted(_EVIDENCE_STATUSES)}.")
        review_status = _require_string(record["review_status"], f"{path}.review_status")
        if review_status not in _REVIEW_STATUSES:
            raise _error(f"{path}.review_status", f"must be one of {sorted(_REVIEW_STATUSES)}.")

        source = _require_string(record["source"], f"{path}.source")
        unit = _require_string(record["unit"], f"{path}.unit")
        aggregation = _require_string(record["aggregation"], f"{path}.aggregation")
        method = _require_string(record["method"], f"{path}.method")
        notes = record["notes"]
        if not isinstance(notes, str):
            raise _error(f"{path}.notes", "must be a string.")

        observation_dates: dict[str, date | None] = {}
        for date_key in ("observation_start", "observation_end"):
            date_value = record[date_key]
            if date_value is None:
                observation_dates[date_key] = None
            else:
                _require_iso_date(date_value, f"{path}.{date_key}")
                observation_dates[date_key] = date.fromisoformat(date_value)
        if status == "observed" and (observation_dates["observation_start"] is None or observation_dates["observation_end"] is None):
            raise _error(path, "observed evidence requires observation_start and observation_end.")
        if (
            observation_dates["observation_start"] is not None
            and observation_dates["observation_end"] is not None
            and observation_dates["observation_start"] > observation_dates["observation_end"]
        ):
            raise _error(path, "observation_start cannot be after observation_end.")

        reference = record["reference"]
        if reference is not None and (not isinstance(reference, str) or not reference.strip()):
            raise _error(f"{path}.reference", "must be null or a non-empty string.")
        if status == "published" and reference is None:
            raise _error(path, "published evidence requires a reference.")

        value_range = record["value_range"]
        if value_range is not None:
            if not isinstance(value_range, list) or len(value_range) != 2:
                raise _error(f"{path}.value_range", "must be null or a [minimum, maximum] pair.")
            lower = _require_number(value_range[0], f"{path}.value_range[0]")
            upper = _require_number(value_range[1], f"{path}.value_range[1]")
            if lower > upper:
                raise _error(f"{path}.value_range", "minimum cannot exceed maximum.")

        # Keep the source record intact; downstream manifests include these exact labels.
        records.append(dict(record))

    required_roots = {"base_model", "multi_hospital", "scenario_source"}
    missing_roots = required_roots.difference(covered_roots)
    if missing_roots:
        raise _error("provenance", f"missing coverage for: {', '.join(sorted(missing_roots))}.")
    return tuple(records)


def _build_base_config(value: Any) -> ModelConfig:
    base = _require_object(
        value,
        "base_model",
        {
            "regions",
            "suppliers",
            "demand",
            "emergency_capacity",
            "emergency_reservation_fee",
            "emergency_calloff_cost",
            "shortage_penalty",
            "european_premium",
        },
        {
            "regions",
            "suppliers",
            "demand",
            "emergency_capacity",
            "emergency_reservation_fee",
            "emergency_calloff_cost",
            "shortage_penalty",
            "european_premium",
        },
    )

    if not isinstance(base["regions"], list) or not base["regions"]:
        raise _error("base_model.regions", "must be a non-empty array.")
    regions: list[str] = []
    regional_outage_probability: list[float] = []
    for index, raw in enumerate(base["regions"]):
        path = f"base_model.regions[{index}]"
        region = _require_object(raw, path, {"region_id", "outage_probability"}, {"region_id", "outage_probability"})
        regions.append(_require_string(region["region_id"], f"{path}.region_id"))
        regional_outage_probability.append(
            _require_number(region["outage_probability"], f"{path}.outage_probability", minimum=0.0, maximum=1.0)
        )
    if len(set(regions)) != len(regions):
        raise _error("base_model.regions", "region_id values must be unique.")

    if not isinstance(base["suppliers"], list) or not base["suppliers"]:
        raise _error("base_model.suppliers", "must be a non-empty array.")
    supplier_ids: list[str] = []
    supplier_regions: list[str] = []
    european_flags: list[bool] = []
    capacities: list[float] = []
    local_survival: list[float] = []
    reservation_fees: list[float] = []
    calloff_costs: list[float] = []
    supplier_required = {
        "supplier_id",
        "region_id",
        "european_flag",
        "capacity",
        "p_local_survival",
        "reservation_fee_base",
        "calloff_cost_base",
    }
    for index, raw in enumerate(base["suppliers"]):
        path = f"base_model.suppliers[{index}]"
        supplier = _require_object(raw, path, supplier_required, supplier_required)
        supplier_ids.append(_require_string(supplier["supplier_id"], f"{path}.supplier_id"))
        supplier_regions.append(_require_string(supplier["region_id"], f"{path}.region_id"))
        european_flag = supplier["european_flag"]
        if type(european_flag) is not bool:
            raise _error(f"{path}.european_flag", "must be a JSON boolean.")
        european_flags.append(european_flag)
        capacities.append(_require_number(supplier["capacity"], f"{path}.capacity", minimum=0.0))
        local_survival.append(
            _require_number(supplier["p_local_survival"], f"{path}.p_local_survival", minimum=0.0, maximum=1.0)
        )
        reservation_fees.append(
            _require_number(supplier["reservation_fee_base"], f"{path}.reservation_fee_base", minimum=0.0)
        )
        calloff_costs.append(
            _require_number(supplier["calloff_cost_base"], f"{path}.calloff_cost_base", minimum=0.0)
        )
    if len(set(supplier_ids)) != len(supplier_ids):
        raise _error("base_model.suppliers", "supplier_id values must be unique.")
    unknown_regions = set(supplier_regions).difference(regions)
    if unknown_regions:
        raise _error("base_model.suppliers", f"unknown region_id value(s): {', '.join(sorted(unknown_regions))}.")
    unused_regions = set(regions).difference(supplier_regions)
    if unused_regions:
        raise _error("base_model.regions", f"each region must contain at least one supplier; unused: {', '.join(sorted(unused_regions))}.")

    return ModelConfig(
        supplier_ids=tuple(supplier_ids),
        region_names=tuple(regions),
        supplier_regions=tuple(supplier_regions),
        european_flags=tuple(european_flags),
        capacity=tuple(capacities),
        p_local_survival=tuple(local_survival),
        regional_outage_probability=tuple(regional_outage_probability),
        reservation_fee_base=tuple(reservation_fees),
        calloff_cost_base=tuple(calloff_costs),
        demand=_require_number(base["demand"], "base_model.demand", strictly_positive=True),
        emergency_capacity=_require_number(base["emergency_capacity"], "base_model.emergency_capacity", minimum=0.0),
        emergency_reservation_fee=_require_number(base["emergency_reservation_fee"], "base_model.emergency_reservation_fee", minimum=0.0),
        emergency_calloff_cost=_require_number(base["emergency_calloff_cost"], "base_model.emergency_calloff_cost", minimum=0.0),
        shortage_penalty=_require_number(base["shortage_penalty"], "base_model.shortage_penalty", minimum=0.0),
        european_premium=_require_number(base["european_premium"], "base_model.european_premium", minimum=0.0, maximum=1.0),
    )


def _build_multi_hospital_config(value: Any, base_config: ModelConfig) -> MultiHospitalConfig:
    multi = _require_object(
        value,
        "multi_hospital",
        {"hospitals", "supplier_hospital_eligibility", "emergency_sites"},
        {"hospitals", "supplier_hospital_eligibility", "emergency_sites"},
    )
    if not isinstance(multi["hospitals"], list) or not multi["hospitals"]:
        raise _error("multi_hospital.hospitals", "must be a non-empty array.")

    hospital_ids: list[str] = []
    hospital_demand: list[float] = []
    for index, raw in enumerate(multi["hospitals"]):
        path = f"multi_hospital.hospitals[{index}]"
        hospital = _require_object(raw, path, {"hospital_id", "demand"}, {"hospital_id", "demand"})
        hospital_ids.append(_require_string(hospital["hospital_id"], f"{path}.hospital_id"))
        hospital_demand.append(_require_number(hospital["demand"], f"{path}.demand", strictly_positive=True))
    if len(set(hospital_ids)) != len(hospital_ids):
        raise _error("multi_hospital.hospitals", "hospital_id values must be unique.")
    if not isclose(sum(hospital_demand), base_config.demand, rel_tol=0.0, abs_tol=1e-9):
        raise _error(
            "multi_hospital.hospitals",
            f"hospital demand must reconcile to base_model.demand ({sum(hospital_demand):.12g} != {base_config.demand:.12g}).",
        )

    eligibility_rows = multi["supplier_hospital_eligibility"]
    if not isinstance(eligibility_rows, list):
        raise _error("multi_hospital.supplier_hospital_eligibility", "must be an array.")
    rows_by_supplier: dict[str, tuple[str, ...]] = {}
    for index, raw in enumerate(eligibility_rows):
        path = f"multi_hospital.supplier_hospital_eligibility[{index}]"
        row = _require_object(raw, path, {"supplier_id", "eligible_hospital_ids"}, {"supplier_id", "eligible_hospital_ids"})
        supplier_id = _require_string(row["supplier_id"], f"{path}.supplier_id")
        if supplier_id in rows_by_supplier:
            raise _error(f"{path}.supplier_id", "supplier eligibility rows must be unique.")
        eligible = row["eligible_hospital_ids"]
        if not isinstance(eligible, list):
            raise _error(f"{path}.eligible_hospital_ids", "must be a JSON array (empty is allowed).")
        eligible_ids = tuple(_require_string(item, f"{path}.eligible_hospital_ids[{j}]") for j, item in enumerate(eligible))
        if len(set(eligible_ids)) != len(eligible_ids):
            raise _error(f"{path}.eligible_hospital_ids", "hospital IDs must be unique.")
        unknown = set(eligible_ids).difference(hospital_ids)
        if unknown:
            raise _error(f"{path}.eligible_hospital_ids", f"unknown hospital ID(s): {', '.join(sorted(unknown))}.")
        rows_by_supplier[supplier_id] = eligible_ids
    if set(rows_by_supplier) != set(base_config.supplier_ids):
        missing = set(base_config.supplier_ids).difference(rows_by_supplier)
        extra = set(rows_by_supplier).difference(base_config.supplier_ids)
        details = []
        if missing:
            details.append(f"missing {sorted(missing)}")
        if extra:
            details.append(f"unknown {sorted(extra)}")
        raise _error("multi_hospital.supplier_hospital_eligibility", "supplier IDs must match base_model.suppliers exactly (" + "; ".join(details) + ").")
    supplier_matrix = tuple(
        tuple(hospital_id in set(rows_by_supplier[supplier_id]) for hospital_id in hospital_ids)
        for supplier_id in base_config.supplier_ids
    )

    if not isinstance(multi["emergency_sites"], list) or not multi["emergency_sites"]:
        raise _error("multi_hospital.emergency_sites", "must be a non-empty array.")
    site_ids: list[str] = []
    site_capacity: list[float] = []
    site_reservation_fee: list[float] = []
    site_calloff_cost: list[float] = []
    site_eligibility_rows: list[tuple[str, ...]] = []
    for index, raw in enumerate(multi["emergency_sites"]):
        path = f"multi_hospital.emergency_sites[{index}]"
        site = _require_object(
            raw,
            path,
            {"site_id", "capacity", "reservation_fee", "calloff_cost", "eligible_hospital_ids"},
            {"site_id", "capacity", "reservation_fee", "calloff_cost", "eligible_hospital_ids"},
        )
        site_ids.append(_require_string(site["site_id"], f"{path}.site_id"))
        site_capacity.append(_require_number(site["capacity"], f"{path}.capacity", minimum=0.0))
        site_reservation_fee.append(_require_number(site["reservation_fee"], f"{path}.reservation_fee", minimum=0.0))
        site_calloff_cost.append(_require_number(site["calloff_cost"], f"{path}.calloff_cost", minimum=0.0))
        eligible = site["eligible_hospital_ids"]
        if not isinstance(eligible, list):
            raise _error(f"{path}.eligible_hospital_ids", "must be a JSON array (empty is allowed).")
        eligible_ids = tuple(_require_string(item, f"{path}.eligible_hospital_ids[{j}]") for j, item in enumerate(eligible))
        if len(set(eligible_ids)) != len(eligible_ids):
            raise _error(f"{path}.eligible_hospital_ids", "hospital IDs must be unique.")
        unknown = set(eligible_ids).difference(hospital_ids)
        if unknown:
            raise _error(f"{path}.eligible_hospital_ids", f"unknown hospital ID(s): {', '.join(sorted(unknown))}.")
        site_eligibility_rows.append(eligible_ids)
    if len(set(site_ids)) != len(site_ids):
        raise _error("multi_hospital.emergency_sites", "site_id values must be unique.")
    site_matrix = tuple(
        tuple(hospital_id in set(site_eligibility_rows[j]) for hospital_id in hospital_ids)
        for j in range(len(site_ids))
    )

    return MultiHospitalConfig(
        base_config=base_config,
        hospital_ids=tuple(hospital_ids),
        hospital_demand=tuple(hospital_demand),
        supplier_hospital_eligibility=supplier_matrix,
        emergency_site_ids=tuple(site_ids),
        emergency_site_capacity=tuple(site_capacity),
        emergency_site_reservation_fee=tuple(site_reservation_fee),
        emergency_site_calloff_cost=tuple(site_calloff_cost),
        emergency_site_hospital_eligibility=site_matrix,
    )


def _parse_scenario_source(value: Any, supplier_ids: Sequence[str], base_config: ModelConfig | None = None) -> tuple[str, tuple[ScenarioInput, ...]]:
    source = _require_object(
        value,
        "scenario_source",
        {"type", "description"},
        {"type", "description", "scenarios"},
    )
    origin = _require_string(source["type"], "scenario_source.type")
    _require_string(source["description"], "scenario_source.description")

    if origin == "canonical_m0":
        if "scenarios" in source:
            raise _error("scenario_source", "canonical_m0 generates scenarios from base_model and cannot include a supplied scenarios array.")
        if base_config is None:
            raise _error("scenario_source", "canonical_m0 requires a complete base_model configuration.")
        bundle = build_scenario_bundle(base_config)
        return origin, scenarios_from_bundle(bundle)

    if origin != "provided_joint_scenarios":
        raise _error("scenario_source.type", "must be 'canonical_m0' or 'provided_joint_scenarios'.")
    if "scenarios" not in source:
        raise _error("scenario_source.scenarios", "is required for provided_joint_scenarios.")
    raw_scenarios = source["scenarios"]
    if not isinstance(raw_scenarios, list) or not raw_scenarios:
        raise _error("scenario_source.scenarios", "must be a non-empty array.")

    expected_suppliers = tuple(supplier_ids)
    expected_set = set(expected_suppliers)
    names: set[str] = set()
    scenarios: list[ScenarioInput] = []
    probability_sum = 0.0
    for index, raw in enumerate(raw_scenarios):
        path = f"scenario_source.scenarios[{index}]"
        scenario = _require_object(
            raw,
            path,
            {"scenario_id", "probability", "availability_by_supplier"},
            {"scenario_id", "probability", "availability_by_supplier"},
        )
        name = _require_string(scenario["scenario_id"], f"{path}.scenario_id")
        if name in names:
            raise _error(f"{path}.scenario_id", "scenario IDs must be unique.")
        names.add(name)
        probability = _require_number(scenario["probability"], f"{path}.probability", strictly_positive=True)
        availability = scenario["availability_by_supplier"]
        if not isinstance(availability, dict):
            raise _error(f"{path}.availability_by_supplier", "must be a supplier_id-to-number JSON object.")
        actual_set = set(availability)
        if actual_set != expected_set:
            missing = expected_set.difference(actual_set)
            extra = actual_set.difference(expected_set)
            details = []
            if missing:
                details.append(f"missing {sorted(missing)}")
            if extra:
                details.append(f"unknown {sorted(extra)}")
            raise _error(f"{path}.availability_by_supplier", "supplier IDs must match base_model.suppliers exactly (" + "; ".join(details) + ").")
        values = tuple(
            _require_number(availability[supplier_id], f"{path}.availability_by_supplier.{supplier_id}", minimum=0.0, maximum=1.0)
            for supplier_id in expected_suppliers
        )
        scenarios.append(ScenarioInput(name=name, availability=values, probability=probability))
        probability_sum += probability

    if not isclose(probability_sum, 1.0, rel_tol=0.0, abs_tol=_PROBABILITY_TOLERANCE):
        raise _error("scenario_source.scenarios", f"probabilities must sum to 1 within {_PROBABILITY_TOLERANCE:g}; got {probability_sum:.16g}.")
    return origin, tuple(scenarios)


def instance_from_dict(data: Any, *, source_sha256: str | None = None) -> InstanceBundle:
    """Validate a decoded JSON object and adapt it to the existing M0/M4 API."""
    required = {
        "schema_version",
        "instance_id",
        "metadata",
        "units",
        "product",
        "planning_period",
        "base_model",
        "multi_hospital",
        "scenario_source",
        "provenance",
    }
    top = _require_object(data, "instance", required, required)
    schema_version = _require_string(top["schema_version"], "schema_version")
    if schema_version != SCHEMA_VERSION:
        raise _error("schema_version", f"unsupported version {schema_version!r}; expected {SCHEMA_VERSION!r}.")
    instance_id = _require_string(top["instance_id"], "instance_id")

    metadata = _require_object(
        top["metadata"],
        "metadata",
        {"title", "description", "classification"},
        {"title", "description", "classification"},
    )
    metadata_copy = {
        "title": _require_string(metadata["title"], "metadata.title"),
        "description": _require_string(metadata["description"], "metadata.description"),
        "classification": _require_string(metadata["classification"], "metadata.classification"),
    }
    quantity_unit, cost_unit, currency_code = _validate_units(top["units"])
    product_id, product_description, period_id, period_start_date, period_end_date = (
        _validate_product_and_period(top["product"], top["planning_period"])
    )
    base_config = _build_base_config(top["base_model"])
    multi_config = _build_multi_hospital_config(top["multi_hospital"], base_config)
    scenario_origin, scenarios = _parse_scenario_source(top["scenario_source"], base_config.supplier_ids, base_config)
    provenance = _validate_provenance(top["provenance"])

    if source_sha256 is None:
        canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
        source_sha256 = hashlib.sha256(canonical).hexdigest()
    if not isinstance(source_sha256, str) or len(source_sha256) != 64:
        raise _error("source_sha256", "internal source hash must be a SHA-256 hex digest.")

    return InstanceBundle(
        instance_id=instance_id,
        schema_version=schema_version,
        metadata=metadata_copy,
        quantity_unit=quantity_unit,
        cost_unit=cost_unit,
        currency_code=currency_code,
        product_id=product_id,
        product_description=product_description,
        period_id=period_id,
        period_start_date=period_start_date,
        period_end_date=period_end_date,
        base_config=base_config,
        multi_hospital_config=multi_config,
        scenarios=scenarios,
        scenario_origin=scenario_origin,
        provenance=provenance,
        source_sha256=source_sha256,
        scenario_source_sha256=None,
    )


def _read_json(path: str | Path) -> tuple[Any, str]:
    file_path = Path(path)
    try:
        raw = file_path.read_bytes()
    except OSError as exc:
        raise ValueError(f"Cannot read JSON input {file_path}: {exc}") from exc
    try:
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"JSON input {file_path} must be UTF-8 encoded.") from exc
    try:
        data = json.loads(decoded, parse_constant=lambda token: (_ for _ in ()).throw(ValueError(f"non-standard numeric token {token!r}")))
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"Invalid JSON in {file_path}: {exc}") from exc
    return data, hashlib.sha256(raw).hexdigest()


def load_instance(path: str | Path) -> InstanceBundle:
    """Load a versioned instance JSON file and retain its exact-file SHA-256."""
    data, digest = _read_json(path)
    return instance_from_dict(data, source_sha256=digest)


def load_joint_scenario_file(path: str | Path, supplier_ids: Sequence[str]) -> tuple[ScenarioInput, ...]:
    """Load a standalone external joint-scenario file without factorization.

    The supplier ID list may be presented in a different order because each
    availability vector is keyed by ID; the adapter reorders it to the instance
    supplier order and requires an exact set match.
    """
    data, _ = _read_json(path)
    top = _require_object(data, "joint_scenario_file", {"schema_version", "supplier_ids", "scenario_source"}, {"schema_version", "supplier_ids", "scenario_source"})
    version = _require_string(top["schema_version"], "joint_scenario_file.schema_version")
    if version != SCHEMA_VERSION:
        raise _error("joint_scenario_file.schema_version", f"unsupported version {version!r}.")
    file_supplier_ids = _require_string_list(top["supplier_ids"], "joint_scenario_file.supplier_ids")
    if set(file_supplier_ids) != set(supplier_ids):
        raise _error("joint_scenario_file.supplier_ids", "must account for exactly the supplier IDs in the instance.")
    origin, scenarios = _parse_scenario_source(top["scenario_source"], supplier_ids, None)
    if origin != "provided_joint_scenarios":
        raise _error("joint_scenario_file.scenario_source.type", "standalone files must use provided_joint_scenarios.")
    return scenarios


def with_joint_scenario_file(instance: InstanceBundle, path: str | Path) -> InstanceBundle:
    """Return an instance using an external joint-scenario file, without factorization."""
    scenarios = load_joint_scenario_file(path, instance.base_config.supplier_ids)
    _, digest = _read_json(path)
    return replace(
        instance,
        scenarios=scenarios,
        scenario_origin="provided_joint_scenarios",
        scenario_source_sha256=digest,
    )


def build_result_manifest(
    instance: InstanceBundle,
    *,
    execution: Mapping[str, Any] | None = None,
    metrics: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a provenance-aware input/result manifest; does not run the solver."""
    execution_data = dict(execution) if execution is not None else {"status": "not_run"}
    metric_data = dict(metrics) if metrics is not None else {}
    try:
        json.dumps({"execution": execution_data, "metrics": metric_data}, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("execution and metrics must be finite JSON-serializable mappings.") from exc

    counts = {status: 0 for status in sorted(_EVIDENCE_STATUSES)}
    for record in instance.provenance:
        counts[str(record["status"])] += 1
    probability_sum = sum(scenario.probability for scenario in instance.scenarios)
    return {
        "manifest_schema_version": MANIFEST_SCHEMA_VERSION,
        "instance": {
            "instance_id": instance.instance_id,
            "schema_version": instance.schema_version,
            "input_sha256": instance.source_sha256,
            "scenario_source_sha256": instance.scenario_source_sha256,
        },
        "scenario_source": {
            "type": instance.scenario_origin,
            "scenario_count": len(instance.scenarios),
            "probability_sum": probability_sum,
            "scenario_ids": [scenario.name for scenario in instance.scenarios],
            "availability_semantics": "fractional supplier availability in [0, 1], ordered by base_model.suppliers",
        },
        "model_scope": {
            "products": 1,
            "planning_periods": 1,
            "hospital_count": len(instance.multi_hospital_config.hospital_ids),
            "supplier_count": len(instance.base_config.supplier_ids),
            "emergency_site_count": len(instance.multi_hospital_config.emergency_site_ids),
            "optimization_equations_changed": False,
        },
        "product": {
            "product_id": instance.product_id,
            "description": instance.product_description,
        },
        "planning_period": {
            "period_id": instance.period_id,
            "start_date": instance.period_start_date,
            "end_date": instance.period_end_date,
        },
        "units": {
            "quantity_unit": instance.quantity_unit,
            "cost_unit": instance.cost_unit,
            "currency_code": instance.currency_code,
        },
        "provenance_summary": {
            "record_count": len(instance.provenance),
            "counts_by_status": counts,
            "records": [dict(record) for record in instance.provenance],
        },
        "execution": execution_data,
        "metrics": metric_data,
    }


def write_result_manifest(
    instance: InstanceBundle,
    path: str | Path,
    *,
    execution: Mapping[str, Any] | None = None,
    metrics: Mapping[str, Any] | None = None,
) -> Path:
    """Write a deterministic, UTF-8 JSON result manifest."""
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    manifest = build_result_manifest(instance, execution=execution, metrics=metrics)
    output_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return output_path
