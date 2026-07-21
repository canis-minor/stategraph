"""The adapter registry: pick a reshaper for a trace, run it, hand back generic events.

    stategraph annotate trace.json                 # auto-detect the source
    stategraph annotate trace.json --source openhands

Adapters are tried in registry order; ``generic`` is last because it matches anything.
Each converts a source's own trace format into generic events — a pure reshape, never
semantic inference (see ``adapters.base``). Adding a source = adding one ``Adapter`` here.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .base import Adapter, GenericEvent, event
from .generic import GENERIC
from .openhands import OPENHANDS
from .swe_agent import SWE_AGENT

# Order matters: specific adapters first, the universal ``generic`` fallback last.
# The specific adapters are mutually exclusive (each detects a distinct discriminator).
ADAPTERS: list[Adapter] = [OPENHANDS, SWE_AGENT, GENERIC]
_BY_NAME: dict[str, Adapter] = {a.name: a for a in ADAPTERS}


def adapter_names() -> list[str]:
    return [a.name for a in ADAPTERS]


def _parse(path: str | Path) -> Any:
    """Read a trace as parsed JSON, falling back to JSONL (one object per line)."""
    text = Path(path).read_text(encoding="utf-8").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]


def choose_adapter(raw: Any, source: str = "auto") -> Adapter:
    """Resolve which adapter to use — by name, or by auto-detection."""
    if source != "auto":
        try:
            return _BY_NAME[source]
        except KeyError:
            known = ", ".join(adapter_names())
            raise ValueError(f"unknown source '{source}'; known: {known}") from None
    for adapter in ADAPTERS:
        if adapter.detect(raw):
            return adapter
    return GENERIC  # unreachable (generic always matches), kept explicit


def load_source(path: str | Path, source: str = "auto") -> tuple[str, list[GenericEvent]]:
    """Read a trace and reshape it into generic events.

    Returns ``(adapter_name, events)`` so callers can report which format was recognized.
    """
    raw = _parse(path)
    adapter = choose_adapter(raw, source)
    return adapter.name, adapter.to_events(raw)


def detect_source(path: str | Path, source: str = "auto") -> str:
    """Report which adapter would handle this trace, without extracting events."""
    return choose_adapter(_parse(path), source).name


__all__ = [
    "Adapter",
    "GenericEvent",
    "event",
    "ADAPTERS",
    "adapter_names",
    "choose_adapter",
    "load_source",
    "detect_source",
]
