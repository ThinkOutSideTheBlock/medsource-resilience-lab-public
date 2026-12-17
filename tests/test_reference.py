from __future__ import annotations

from pathlib import Path

import pytest


def _reference_module():
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    from verification import reference_lp_reproduction

    return reference_lp_reproduction


def test_reference_evaluator_rejects_emergency_capacity_when_disabled() -> None:
    reference = _reference_module()
    with pytest.raises(ValueError, match="must have y=0"):
        reference.evaluate_plan(
            [0.0] * 5,
            1.0,
            allow_emergency=False,
        )


def test_reference_writer_creates_missing_output_directory(tmp_path: Path) -> None:
    reference = _reference_module()
    destination = tmp_path / "not-created-yet" / "nested" / "result.json"
    reference.write_results({"status": "ok"}, destination)
    assert destination.exists()
    assert destination.read_text(encoding="utf-8").strip() == '{\n  "status": "ok"\n}'
