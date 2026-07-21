"""OpenHands trajectory -> generic events.

Reshapes the raw OpenHands trajectory format — the JSON the *Download Trajectory* button
and the evaluation pipelines emit — into StateGraph's generic events. An OpenHands
trajectory is a list of serialized events; each is either an **action** or an
**observation** (schema: https://github.com/All-Hands-AI/OpenHands,
``frontend/src/types/core/{base,actions,observations}.ts``):

    action event:      {"id", "source", "timestamp", "message", "action": <type>, "args": {...}}
    observation event: {"id", "source", "timestamp", "message", "cause", "observation": <type>,
                        "content": <str>, "extras": {...}}

What counts as *observed information* (and becomes a candidate observation downstream):

- environment/tool **observations** with content — ``run`` (command output), ``read``,
  ``browse``, ``mcp``, ``edit``/``write`` diffs, ``recall`` — these are what the agent saw;
- **user messages** — what the user told the agent;
- the agent's **message**/``finish`` text — the agent's own stated output.

What is *not* observed information, and is therefore emitted as a non-candidate so
``build_candidates`` drops it: tool *invocations* (``run``/``read``/``edit`` **actions** —
the agent asking to do something, not a result), agent-internal control
(``agent_state_changed``, ``system``, ``think``, ``task_tracking``), and errors
(consistent with the generic extractor, which already skips ``error``).

This adapter performs **no semantic reasoning**: it never decides what the agent
*believed* or *decided* — only which raw events carry observed text. The belief layer is
authored by a human afterward.
"""

from __future__ import annotations

import json
from typing import Any

from .base import Adapter, GenericEvent, event

# Observation types that carry no observed information (control / agent-internal / errors).
# ``error`` is also dropped by the generic extractor; listing it here keeps intent local.
_OBS_SKIP = {"agent_state_changed", "null", "system", "think", "task_tracking", "user_rejected", "error"}


def _events_of(raw: Any) -> list[dict[str, Any]]:
    """Locate the event list. A trajectory is usually a bare list; some exports wrap it."""
    if isinstance(raw, list):
        return [e for e in raw if isinstance(e, dict)]
    if isinstance(raw, dict):
        for key in ("history", "events", "trajectory"):
            v = raw.get(key)
            if isinstance(v, list):
                return [e for e in v if isinstance(e, dict)]
    return []


def _detect(raw: Any) -> bool:
    """A trajectory whose events carry OpenHands' ``action``/``observation`` discriminator."""
    for ev in _events_of(raw):
        if ("action" in ev or "observation" in ev) and "id" in ev:
            return True
    return False


def _stringify(v: Any) -> str:
    if isinstance(v, str):
        return v
    if v in (None, "", {}, []):
        return ""
    if isinstance(v, dict) and len(v) == 1:
        (k, val), = v.items()
        return f"{k} = {val}"
    return json.dumps(v, ensure_ascii=False)


def _obs_source(ev: dict[str, Any], obs_type: str) -> str:
    """A human-legible source label: the tool that produced the observation."""
    extras = ev.get("extras") or {}
    if obs_type == "mcp" and extras.get("name"):
        return f"mcp:{extras['name']}"
    if obs_type == "run":
        return "bash"
    return obs_type or str(ev.get("source") or "environment")


def _map(ev: dict[str, Any]) -> GenericEvent:
    src = str(ev.get("source") or "")
    time = ev.get("timestamp")

    if "action" in ev:
        action = ev["action"]
        args = ev.get("args") or {}
        if action == "message":
            content = _stringify(args.get("content") or args.get("thought"))
            kind = "user_input" if src == "user" else "agent_output"
            return event(kind, src or "agent", content, time)
        if action == "finish":
            content = _stringify(args.get("final_thought") or args.get("thought") or args.get("outputs"))
            return event("agent_output", src or "agent", content, time)
        # Every other action is a tool *invocation* (run/read/edit/browse/...), not a
        # result. Emit it with no content so the observations-only filter drops it.
        return event("tool_call", src or "agent", "", time)

    if "observation" in ev:
        obs = ev["observation"]
        if obs in _OBS_SKIP:
            return event(obs, src or "environment", "", time)
        extras = ev.get("extras") or {}
        content = _stringify(ev.get("content")) or _stringify(extras.get("diff"))
        if not content:
            # An observation with nothing observed (e.g. an empty edit result) is not a
            # candidate — dropping it beats inventing "(no content)".
            return event("event", src or "environment", "", time)
        return event("observation", _obs_source(ev, obs), content, time)

    # Neither action nor observation: not something we can reshape into an observation.
    return event("event", src or "trace", "", time)


def _to_events(raw: Any) -> list[GenericEvent]:
    return [_map(ev) for ev in _events_of(raw)]


OPENHANDS = Adapter(
    name="openhands",
    detect=_detect,
    to_events=_to_events,
    description="OpenHands trajectory (raw action/observation events, e.g. the Download Trajectory JSON).",
)
