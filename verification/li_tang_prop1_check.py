"""Small executable acceptance check for Li & Tang (2026), Proposition 1."""

from medsource.li_tang import supplier_best_response


def main() -> int:
    cases = [
        (
            "P1(i): produce, no effort",
            dict(
                upfront_payment=5.0,
                order_quantity=1.0,
                shortage_penalty=3.0,
                reliability=0.8,
                improvement_effect=0.2,
                production_cost=2.0,
                improvement_cost=0.5,
            ),
            1.0,
            False,
        ),
        (
            "P1(i): produce with effort",
            dict(
                upfront_payment=5.0,
                order_quantity=1.0,
                shortage_penalty=4.0,
                reliability=0.8,
                improvement_effect=0.2,
                production_cost=2.0,
                improvement_cost=0.5,
            ),
            1.0,
            True,
        ),
        (
            "P1(ii): produce only with effort",
            dict(
                upfront_payment=5.0,
                order_quantity=1.0,
                shortage_penalty=2.2,
                reliability=0.8,
                improvement_effect=0.2,
                production_cost=2.0,
                improvement_cost=0.1,
            ),
            1.0,
            True,
        ),
        (
            "P1(iii): no production",
            dict(
                upfront_payment=5.0,
                order_quantity=1.0,
                shortage_penalty=1.0,
                reliability=0.8,
                improvement_effect=0.2,
                production_cost=2.0,
                improvement_cost=0.1,
            ),
            0.0,
            False,
        ),
    ]

    for label, args, expected_quantity, expected_effort in cases:
        response = supplier_best_response(**args)
        assert abs(response.production_quantity - expected_quantity) <= 1e-12
        assert response.effort is expected_effort
        print(
            f"{label}: z={response.production_quantity:.6f}, "
            f"e={int(response.effort)}, profit={response.expected_profit:.6f}"
        )

    print("LI & TANG PROPOSITION 1: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
