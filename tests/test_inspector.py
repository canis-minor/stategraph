from pathlib import Path

from stategraph import build_summary, build_trace, inspect_text, load_run

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "certificate.yaml"


def test_loads_example_and_resolves_supersession() -> None:
    t = load_run(EXAMPLE)
    # C1 was superseded by C2; C2 is the active belief.
    assert t.claims["C1"].status.value == "superseded"
    assert t.claims["C2"].status.value == "active"
    assert t.claims["C1"].superseded_by == "C2"


def test_summary_matches_the_scenario() -> None:
    s = build_summary(load_run(EXAMPLE))
    assert ("certificate", "status", "valid") in s.current_state
    assert any(eid == "O2" for eid, _ in s.supporting)          # renewed observation supports current belief
    assert any(eid == "O1" for eid, _, _ in s.superseded)       # expiring observation is superseded
    assert s.superseded[0][2] == "O2"                            # replaced by O2
    d1 = next(d for d in s.decisions if d["id"] == "D1")
    assert d1["deps"][0]["status"] == "superseded"


def test_warns_on_superseded_dependency() -> None:
    s = build_summary(load_run(EXAMPLE))
    assert any("D1 depends on superseded state" in w for w in s.warnings)


def test_render_is_readable_terminal_text() -> None:
    out = inspect_text(load_run(EXAMPLE))
    assert out.startswith("Semantic Summary")
    for token in ("Current State", "valid", "Supporting Observations", "O2",
                  "Superseded Observations", "O1", "Affected Decisions", "D1", "Warnings", "⚠"):
        assert token in out


def test_json_dict_input_via_build_trace() -> None:
    data = {
        "trace_id": "j",
        "observations": [{"id": "O1", "content": "x"}],
        "claims": [{"id": "C1", "subject": "d", "predicate": "s", "value": "v", "supported_by": ["O1"]}],
        "decisions": [{"id": "D1", "action": "act", "depends_on": ["C1"]}],
    }
    s = build_summary(build_trace(data))
    assert ("d", "s", "v") in s.current_state
    assert s.warnings == []            # decision depends on an active, grounded claim


def test_meeting_demo_is_the_readme_hook() -> None:
    """Guards the front-page 5-second demo (examples/meeting.yaml)."""
    run = load_run(EXAMPLE.parent / "meeting.yaml")
    s = build_summary(run)
    assert ("meeting", "status", "cancelled") in s.current_state
    assert any(eid == "O1" for eid, _, _ in s.superseded)
    assert any("D1 depends on superseded state" in w for w in s.warnings)


def test_missing_evidence_warning() -> None:
    data = {
        "claims": [{"id": "C1", "subject": "d", "predicate": "s", "value": "v"}],  # no support
        "decisions": [{"id": "D1", "action": "act", "depends_on": ["C1"]}],
    }
    s = build_summary(build_trace(data))
    assert any("no supporting evidence" in w for w in s.warnings)
