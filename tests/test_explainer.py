import pytest

from stategraph import (
    UnknownDecision,
    build_trace,
    explain_decision,
    explain_decision_text,
    load_run,
)
from pathlib import Path

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "certificate.yaml"


def test_explains_superseded_dependency() -> None:
    exp = explain_decision(load_run(EXAMPLE), "D1")
    assert exp.action == "Recommend certificate renewal"
    dep = exp.dependencies[0]
    assert dep.key == "certificate.status"
    assert dep.value == "expiring"
    assert dep.status == "superseded"
    assert dep.replacement_value == "valid"
    assert any(eid == "O2" for eid, _, _ in dep.superseded_by)
    assert any("superseded" in f for f in exp.findings)
    assert exp.recommendation and "newer observation" in exp.recommendation
    assert "O2" in exp.recommendation


def test_render_has_all_sections() -> None:
    out = explain_decision_text(load_run(EXAMPLE), "D1")
    for token in ("Decision", "D1", "Current Supporting State", "certificate.status = expiring",
                  "Supporting Observations", "O1", "Superseded By", "O2",
                  "Dependency Chain", "→", "Reasoning", "Recommendation"):
        assert token in out, token


def test_unknown_decision_raises() -> None:
    with pytest.raises(UnknownDecision):
        explain_decision(load_run(EXAMPLE), "D999")


def test_healthy_decision_has_no_recommendation() -> None:
    data = {
        "observations": [{"id": "O1", "content": "cert valid", "time": "2026-07-01"}],
        "claims": [{"id": "C1", "subject": "cert", "predicate": "status", "value": "valid",
                    "supported_by": ["O1"]}],
        "decisions": [{"id": "D1", "action": "no_action", "depends_on": ["C1"]}],
    }
    exp = explain_decision(build_trace(data), "D1")
    assert exp.recommendation is None
    assert exp.dependencies[0].status == "active"
    assert any("supported by current, active state" in f for f in
               [explain_decision_text(build_trace(data), "D1")])


def test_missing_dependency_is_flagged() -> None:
    data = {"decisions": [{"id": "D1", "action": "x", "depends_on": ["C_ghost"]}]}
    exp = explain_decision(build_trace(data), "D1")
    assert exp.dependencies[0].status == "missing"
    assert any("missing state" in f for f in exp.findings)
