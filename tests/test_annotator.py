from pathlib import Path

from stategraph import (
    annotate,
    build_candidates,
    build_summary,
    load_operational_trace,
    load_run,
)

TRACE = Path(__file__).resolve().parents[1] / "examples" / "meeting_trace.json"


def test_extracts_observations_not_control_events() -> None:
    cands = build_candidates(load_operational_trace(TRACE))
    # e1/e3 (tool_call, no content) and e5 (model_call, no content) are skipped;
    # e2/e4 (tool_result) and e6 (agent_output) become O1/O2/O3.
    assert [c.id for c in cands] == ["O1", "O2", "O3"]
    assert cands[0].content == "Meeting tomorrow at 9:00."
    assert cands[1].content == "Meeting cancelled."
    assert cands[2].content == "Leave home at 8:00."
    assert cands[0].source == "calendar"


def test_skeleton_has_no_claims_or_decisions() -> None:
    _, skeleton = annotate(TRACE)
    run = load_run  # noqa: F841  (documents the round-trip below)
    # The skeleton is a loadable run with observations but an empty semantic layer.
    tmp_data = skeleton
    assert "claims: []" in tmp_data
    assert "decisions: []" in tmp_data


def test_skeleton_round_trips_through_loader(tmp_path) -> None:
    _, skeleton = annotate(TRACE)
    out = tmp_path / "skeleton.yaml"
    out.write_text(skeleton)
    run = load_run(out)
    assert len(run.evidence) == 3          # three candidate observations
    assert run.claims == {}                # nothing inferred
    assert run.decisions == {}
    # Inspecting a skeleton is valid — it just has no believed state yet.
    s = build_summary(run)
    assert s.current_state == []
    assert s.warnings == []


def test_content_extraction_from_dict_output() -> None:
    events = [{"type": "tool_result", "source": "api", "outputs": {"status": "invalid"}}]
    cands = build_candidates(events)
    assert cands[0].content == "status = invalid"


def test_bare_list_and_jsonl_shapes(tmp_path) -> None:
    jsonl = tmp_path / "t.jsonl"
    jsonl.write_text('{"type":"observation","content":"a"}\n{"type":"retry","name":"x"}\n')
    cands = build_candidates(load_operational_trace(jsonl))
    assert [c.content for c in cands] == ["a"]   # retry skipped
