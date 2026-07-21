"""What an adapter *is* — and the one rule every adapter obeys.

An adapter turns a source's own trace format into StateGraph's **generic event**
vocabulary. That is *all* it does. It renames and flattens fields; it never invents
claims, decisions, or contradictions, and it performs no semantic reasoning. The
semantic layer stays explicit and hand-authored — that boundary is the whole point of
StateGraph, so adapters are deliberately, provably dumb.

A *generic event* is a plain ``dict`` that :func:`stategraph.annotator.build_candidates`
already understands:

    {"type": str, "source": str, "content": str, "time": str | None}

``type`` routes the event (``observation`` / ``user_input`` / ``agent_output`` carry
observed information; ``tool_call`` and control types are dropped downstream). Emitting a
generic event does **not** make it an observation — ``build_candidates`` still applies its
observations-only filter. An adapter's job ends at the reshape.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

# A generic operational event: keys ``type``, ``source``, ``content``, ``time``.
GenericEvent = dict[str, Any]


@dataclass(frozen=True)
class Adapter:
    """A named reshaper: does this trace look like mine, and if so, flatten it.

    ``detect`` receives the *parsed* trace (a ``list`` for a JSON array / JSONL, or a
    ``dict`` for an object) and returns whether this adapter recognizes it. ``to_events``
    turns that same parsed trace into generic events. Neither reasons about meaning.
    """

    name: str
    detect: Callable[[Any], bool]
    to_events: Callable[[Any], list[GenericEvent]]
    description: str = field(default="")


def event(kind: str, source: str, content: str, time: str | None = None) -> GenericEvent:
    """Build one generic event. Adapters use this so the shape stays consistent."""
    return {"type": kind, "source": source or "trace", "content": content, "time": time}
