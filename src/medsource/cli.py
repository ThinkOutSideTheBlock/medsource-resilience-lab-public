"""Command-line entry point for the MedSource five-policy comparison."""

from __future__ import annotations

import argparse

from .policies import run_policy_suite, write_policy_outputs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the MedSource v1.0 five-policy stochastic sourcing comparison."
    )
    parser.add_argument(
        "--output",
        default="outputs/m2",
        help="Directory for JSON/CSV outputs (default: outputs/m2).",
    )
    parser.add_argument(
        "--solver",
        default="highs",
        help="Pyomo solver name (default: highs).",
    )
    parser.add_argument(
        "--tee",
        action="store_true",
        help="Show solver output for each optimization run.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result = run_policy_suite(solver_name=args.solver, tee=args.tee)
    paths = write_policy_outputs(result, args.output)

    print(f"Solver: {result.solver_name}")
    print(f"True availability scenarios: {result.scenario_count}")
    print()
    print(f"{'Policy':36s} {'Expected cost':>14s} {'Fill rate':>12s} {'Worst case':>14s}")
    print("-" * 80)
    for key, policy in result.policies.items():
        metrics = policy.metrics
        fill = "N/A" if metrics.expected_fill_rate is None else f"{metrics.expected_fill_rate:.4%}"
        print(
            f"{key:36s} {metrics.expected_total_cost:14.6f} "
            f"{fill:>12s} {metrics.worst_case_total_cost:14.6f}"
        )
    print()
    print(f"VSS: {result.value_of_stochastic_solution:.10f}")
    print(f"Value of Emergency: {result.value_of_emergency:.10f}")
    print("Outputs:")
    for kind, path in paths.items():
        print(f"  {kind}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
