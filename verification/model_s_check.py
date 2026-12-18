"""Executable smoke/acceptance check for Li & Tang Model S (M7)."""

from medsource.model_s import solve_model_s


def main() -> None:
    cases = (
        ("S1 high-cost", 0.6, 0.2, 10.0, 4.0, 40.0),
        ("S2 high-cost", 0.6, 0.2, 10.0, 4.0, 25.0),
        ("S3 high-cost", 0.6, 0.2, 10.0, 4.0, 15.0),
        ("S1 low-cost", 0.6, 0.5, 10.0, 2.0, 20.0),
        ("S3 low-cost", 0.6, 0.5, 10.0, 2.0, 10.0),
        ("crossover tie", 0.6, 0.2, 10.0, 2.0, 50.0 / 3.0),
    )
    for name, theta, delta, s, c, v in cases:
        result = solve_model_s(
            reliability=theta,
            improvement_effect=delta,
            production_cost=s,
            improvement_cost=c,
            product_value=v,
        )
        print(
            f"{name}: regions={','.join(result.optimal_regions)}, "
            f"buyer_profit={result.buyer_profit:.10f}, "
            f"supplier_profit={result.supplier_profit:.10f}"
        )
        for family in result.contract_families:
            if family.region == "S3":
                print("  S3: q=0, X=0, p=n/a, effort=0")
            else:
                p_max = (
                    "inf"
                    if family.penalty_upper_bound is None
                    else f"{family.penalty_upper_bound:.10f}"
                )
                print(
                    f"  {family.region}: p in [{family.penalty_lower_bound:.10f}, {p_max}], "
                    f"representative p={family.representative_penalty:.10f}, "
                    f"X={family.representative_fixed_payment:.10f}, "
                    f"effort={int(family.supplier_effort)}"
                )

    print("MODEL S M7 SMOKE CHECK: PASS")


if __name__ == "__main__":
    main()
