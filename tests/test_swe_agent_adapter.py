"""The SWE-agent adapter reshapes a captured `.traj` — and infers nothing.

These run against the real captured trajectory in the corpus (SWE-bench pydicom-1458),
so they also serve as an end-to-end check that `annotate → inspect → explain` operate on
genuine data without changes to the semantic model.
"""

from pathlib import Path

from stategraph import build_candidates, build_summary, detect_source, load_run, load_source
from stategraph.adapters import choose_adapter
from stategraph.adapters.swe_agent import _task_statement, _tool_of

ROOT = Path(__file__).resolve().parents[1]
TRAJ = ROOT / "corpus" / "swe-agent" / "trace-001" / "raw" / "pydicom__pydicom-1458.traj"
ANNOTATION = ROOT / "corpus" / "swe-agent" / "trace-001" / "annotation" / "pydicom-1458.yaml"


# -- detection ---------------------------------------------------------------

def test_captured_traj_auto_detects_as_swe_agent() -> None:
    assert detect_source(TRAJ) == "swe-agent"


def test_swe_agent_does_not_claim_openhands_or_generic_traces() -> None:
    # OpenHands events (with `id`) and generic events must not look like SWE-agent steps.
    openhands = [{"id": 1, "action": "message", "args": {"content": "x"}}]
    generic = {"events": [{"type": "observation", "content": "x"}]}
    assert choose_adapter(openhands).name == "openhands"
    assert choose_adapter(generic).name == "generic"


# -- mapping -----------------------------------------------------------------

def test_extracts_task_plus_nonempty_observations() -> None:
    name, events = load_source(TRAJ)
    assert name == "swe-agent"
    kinds = [e["type"] for e in events]
    # Exactly one task statement, then observations; the empty `rm` step is dropped.
    assert kinds[0] == "user_input"
    assert set(kinds[1:]) == {"observation"}
    assert len(events) == 12


def test_observation_sources_name_the_tool() -> None:
    _, events = load_source(TRAJ)
    sources = {e["source"] for e in events}
    # Derived from each step's action verb.
    assert {"task", "python", "edit", "find_file", "open", "submit"} <= sources


def test_drops_agent_thoughts_and_actions() -> None:
    # The reproduction traceback (an observation) is kept; no agent `thought` text leaks in.
    cands = build_candidates(load_source(TRAJ)[1])
    joined = "\n".join(c.content for c in cands)
    assert "AttributeError" in joined                 # a tool output survived
    assert "First, I'll create a new Python script" not in joined  # a thought did not


def test_task_statement_is_last_user_message_before_first_action() -> None:
    raw = {
        "trajectory": [{"thought": "t", "action": "ls", "observation": "out"}],
        "history": [
            {"role": "system", "content": "setup"},
            {"role": "user", "content": "demonstration"},
            {"role": "user", "content": "THE TASK"},
            {"role": "assistant", "content": "acting"},
        ],
    }
    assert _task_statement(raw) == "THE TASK"


def test_tool_of_uses_first_token() -> None:
    assert _tool_of("python reproduce_bug.py\n") == "python"
    assert _tool_of("") == "environment"


def test_import_infers_no_semantics() -> None:
    _, events = load_source(TRAJ)
    # Reshape only: generic events carry no claims/decisions/contradictions.
    assert all(set(e) <= {"type", "source", "content", "time"} for e in events)


# -- end-to-end: the captured trace is semantically clean (a valid negative result) -----

def test_captured_annotation_has_no_warnings() -> None:
    summary = build_summary(load_run(ANNOTATION))
    assert summary.warnings == []                     # the run is sound; nothing is stale
    # The submit decision depends on the active "fixed" belief.
    assert any(value is False for _s, _p, value in summary.current_state)
