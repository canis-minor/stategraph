"""SWE-agent trajectory (`.traj`) -> generic events.

Reshapes a SWE-agent trajectory file — the JSON SWE-agent writes for a run — into
StateGraph's generic events. A `.traj` is a JSON object:

    {
      "environment": "swe_main",
      "trajectory": [ {"action", "observation", "response", "state", "thought"}, ... ],
      "history":     [ {"role", "content", "agent"}, ... ],
      "info":        {"exit_status", "submission", "model_stats"}
    }

What counts as *observed information* (becomes a candidate observation downstream):

- the **task statement** — the issue the agent was asked to solve (a user message);
- every non-empty **step observation** — the tool output the agent actually saw
  (command output, file view, search result, the final submission diff).

What is dropped, because it is not observed information: the agent's ``thought``
(reasoning) and ``action`` (the command it *issued* — a request, not a result), the
``state``/``response`` bookkeeping, and the system prompt + demonstration that set the run
up. This mirrors the OpenHands adapter: we keep what the agent *saw* and what the user
*said*, not what the agent reasoned or asked to do.

Like every adapter this performs **no semantic reasoning** — it never decides what the
agent believed or concluded. The belief layer is authored by a human afterward.
"""

from __future__ import annotations

from typing import Any

from .base import Adapter, GenericEvent, event


def _steps(raw: Any) -> list[dict[str, Any]]:
    if isinstance(raw, dict) and isinstance(raw.get("trajectory"), list):
        return [s for s in raw["trajectory"] if isinstance(s, dict)]
    return []


def _detect(raw: Any) -> bool:
    """A SWE-agent trajectory: a dict whose ``trajectory`` steps carry thought+observation.

    The ``thought`` key is the discriminator — it distinguishes SWE-agent steps from the
    OpenHands events an ``observation``/``action`` key alone might otherwise resemble.
    """
    for step in _steps(raw):
        if "thought" in step and ("observation" in step or "action" in step):
            return True
    return False


def _task_statement(raw: Any) -> str | None:
    """The issue the agent was asked to solve: the last user message before it first acts.

    Robust across configs — whatever setup precedes it (system prompt, an optional
    demonstration) sits earlier; the task is always the final user turn before the first
    assistant turn.
    """
    history = raw.get("history") if isinstance(raw, dict) else None
    if not isinstance(history, list):
        return None
    first_assistant = next(
        (i for i, m in enumerate(history) if isinstance(m, dict) and m.get("role") == "assistant"),
        None,
    )
    if first_assistant is None or first_assistant == 0:
        return None
    prev = history[first_assistant - 1]
    if isinstance(prev, dict) and prev.get("role") == "user" and prev.get("content"):
        return str(prev["content"])
    return None


def _tool_of(action: Any) -> str:
    """Label a step's observation by the tool that produced it (the action's first token)."""
    token = str(action or "").strip().split(maxsplit=1)
    return token[0] if token else "environment"


def _to_events(raw: Any) -> list[GenericEvent]:
    events: list[GenericEvent] = []

    task = _task_statement(raw)
    if task:
        events.append(event("user_input", "task", task))

    for step in _steps(raw):
        obs = str(step.get("observation") or "").strip()
        if not obs:
            # A step whose command produced no output (e.g. `rm`) observed nothing.
            continue
        events.append(event("observation", _tool_of(step.get("action")), obs))

    return events


SWE_AGENT = Adapter(
    name="swe-agent",
    detect=_detect,
    to_events=_to_events,
    description="SWE-agent trajectory (.traj): task statement + per-step tool observations.",
)
