"""The native adapter: events that are already in StateGraph's generic shape.

This is the fallback — it matches anything, so it sits last in the registry. It reproduces
the original ``annotate`` behavior exactly: unwrap ``{"events": [...]}``, or take a bare
list / JSONL as-is. The events are passed straight through to ``build_candidates``.
"""

from __future__ import annotations

from typing import Any

from .base import Adapter, GenericEvent


def _detect(_raw: Any) -> bool:
    # The generic adapter is the universal fallback; it always matches.
    return True


def _to_events(raw: Any) -> list[GenericEvent]:
    if isinstance(raw, dict):
        return list(raw.get("events", []))
    return list(raw)


GENERIC = Adapter(
    name="generic",
    detect=_detect,
    to_events=_to_events,
    description="StateGraph-native operational events: {\"events\": [...]}, a bare JSON list, or JSONL.",
)
