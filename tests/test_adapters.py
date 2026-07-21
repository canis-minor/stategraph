"""Adapters reshape a source's trace into generic events — and nothing more.

The invariant under test across every case: an adapter renames/flattens fields and
decides which events *carry observed text*; it never invents claims, decisions, or
contradictions. The semantic layer stays empty until a human authors it.
"""

from pathlib import Path

import pytest

from stategraph import (
    adapter_names,
    annotate,
    build_candidates,
    build_summary,
    detect_source,
    load_operational_trace,
    load_run,
    load_source,
)
from stategraph.adapters import choose_adapter

ROOT = Path(__file__).resolve().parents[1]
OH_TRACE = ROOT / "corpus" / "openhands" / "deploy-timeout" / "trace.json"
GENERIC_TRACE = ROOT / "examples" / "meeting_trace.json"


# -- registry ----------------------------------------------------------------

def test_registry_lists_known_adapters() -> None:
    names = adapter_names()
    assert "openhands" in names
    assert names[-1] == "generic"  # the universal fallback is tried last


def test_unknown_source_is_rejected() -> None:
    with pytest.raises(ValueError):
        choose_adapter([], source="does-not-exist")


# -- auto-detection ----------------------------------------------------------

def test_generic_trace_still_auto_detects_as_generic() -> None:
    # A StateGraph-native trace must not be captured by a source adapter.
    assert detect_source(GENERIC_TRACE) == "generic"


def test_openhands_trace_auto_detects() -> None:
    assert detect_source(OH_TRACE) == "openhands"


def test_generic_behavior_is_unchanged() -> None:
    # The generic path produces exactly the events it always did.
    events = load_operational_trace(GENERIC_TRACE)
    assert [c.content for c in build_candidates(events)] == [
        "Meeting tomorrow at 9:00.",
        "Meeting cancelled.",
        "Leave home at 8:00.",
    ]


# -- OpenHands mapping -------------------------------------------------------

def test_openhands_extracts_observations_not_tool_calls_or_control() -> None:
    name, events = load_source(OH_TRACE)
    assert name == "openhands"
    cands = build_candidates(events)
    # user msg + two run outputs + agent msg + grep output + finish = 6 observations.
    # run/edit *actions*, `think`, and `agent_state_changed` are dropped.
    assert [c.id for c in cands] == [f"O{i}" for i in range(1, 7)]
    assert cands[0].source == "user"
    assert "request_timeout: 30" in cands[1].content   # first read
    assert "request_timeout: 60" in cands[4].content   # re-read (superseded the first)
    assert cands[5].content.startswith("Root cause")    # finish action


def test_openhands_run_observation_source_is_bash() -> None:
    _, events = load_source(OH_TRACE)
    obs = [e for e in events if e["type"] == "observation"]
    assert any(e["source"] == "bash" for e in obs)


def test_openhands_action_message_direction_depends_on_source() -> None:
    traj = [
        {"id": 1, "source": "user", "action": "message", "args": {"content": "hi"}},
        {"id": 2, "source": "agent", "action": "message", "args": {"thought": "hello"}},
        {"id": 3, "source": "agent", "action": "run", "args": {"command": "ls"}},
    ]
    adapter = choose_adapter(traj)
    events = adapter.to_events(traj)
    assert [e["type"] for e in events] == ["user_input", "agent_output", "tool_call"]
    assert build_candidates(events)[0].source == "user"


def test_openhands_infers_nothing_semantic() -> None:
    # The whole point: import yields observations, an empty semantic layer, no warnings.
    _, skeleton = annotate(OH_TRACE)
    assert "claims: []" in skeleton and "decisions: []" in skeleton


def test_openhands_skeleton_round_trips_through_loader(tmp_path) -> None:
    _, skeleton = annotate(OH_TRACE)
    out = tmp_path / "skeleton.yaml"
    out.write_text(skeleton)
    run = load_run(out)
    assert len(run.evidence) == 6
    assert run.claims == {}
    assert run.decisions == {}
    summary = build_summary(run)
    assert summary.warnings == []   # nothing believed yet, so nothing can be stale


def test_explicit_source_flag_overrides_detection() -> None:
    # Forcing `generic` on an OpenHands trace treats the events verbatim (no reshape),
    # so the action/observation events don't become clean observations.
    name, events = load_source(OH_TRACE, source="generic")
    assert name == "generic"
    assert all("action" in e or "observation" in e for e in events)


# -- the worked annotation localizes the semantic bug ------------------------

def test_worked_annotation_flags_stale_dependency() -> None:
    run = load_run(ROOT / "annotations" / "coding" / "deploy-timeout.yaml")
    summary = build_summary(run)
    assert any("superseded" in w.lower() for w in summary.warnings)
    # Current believed value is the re-read 60, not the stale 30.
    assert any(value == 60 for _subject, _predicate, value in summary.current_state)
