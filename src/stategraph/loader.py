"""Load a serialized semantic run into the in-memory model.

The inspector operates on an *explicit* StateGraph run — observations, claims, and
the decisions that depend on them. It does **not** infer claims or dependencies from
raw facts (that would need the model reasoning the design lists as a non-goal, and
would bake a particular ontology into an otherwise-neutral benchmark input). So a
run file carries the semantics explicitly; this loader just deserializes it,
preserving the authored ids (``O1``, ``C1``, ``D1``) so output is stable.

Supported input: YAML (needs PyYAML) or JSON (stdlib).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .model import Claim, ClaimStatus, Conflict, Decision, Evidence
from .trace import Trace


def load_run(path: str | Path) -> Trace:
    """Read a run file (``.yaml``/``.yml``/``.json``) into a :class:`Trace`."""
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        data = json.loads(text)
    else:
        try:
            import yaml
        except ModuleNotFoundError as exc:  # pragma: no cover
            raise RuntimeError("PyYAML is required to load YAML runs; `pip install pyyaml`") from exc
        data = yaml.safe_load(text)
    return build_trace(data)


def build_trace(data: dict[str, Any]) -> Trace:
    """Build a :class:`Trace` from a plain dict (already parsed from YAML/JSON)."""
    t = Trace(str(data.get("trace_id") or data.get("id") or "run"))

    # Observations == evidence. Accept either key.
    for o in data.get("observations", []) or data.get("evidence", []):
        ev = Evidence(
            id=o["id"],
            source_type=o.get("source_type", "observation"),
            source=o.get("source", "unknown"),
            content=o.get("content"),
            observed_at=o.get("time") or o.get("observed_at"),
            note=o.get("note"),
        )
        t.evidence[ev.id] = ev
        t.log.append(("evidence", ev.id))

    for c in data.get("claims", []):
        claim = Claim(
            id=c["id"],
            subject=c["subject"],
            predicate=c["predicate"],
            value=c.get("value"),
            status=_status(c.get("status", "active")),
            confidence=c.get("confidence"),
            supported_by=list(c.get("supported_by", [])),
            derived_from=list(c.get("derived_from", [])),
            contradicted_by=list(c.get("contradicted_by", [])),
            supersedes=c.get("supersedes"),
        )
        t.claims[claim.id] = claim
        t.log.append(("claim", claim.id))

    # Resolve supersession: a claim that supersedes X marks X superseded (if X was
    # still active) and records the back-link, so status is consistent even when the
    # file only states `supersedes:` on the newer claim.
    for claim in list(t.claims.values()):
        if claim.supersedes and claim.supersedes in t.claims:
            prev = t.claims[claim.supersedes]
            prev.superseded_by = claim.id
            if prev.status == ClaimStatus.ACTIVE:
                prev.status = ClaimStatus.SUPERSEDED

    for d in data.get("decisions", []):
        dec = Decision(
            id=d["id"],
            action=d.get("action"),
            depends_on=list(d.get("depends_on", [])),
            rationale=d.get("rationale"),
        )
        t.decisions[dec.id] = dec
        t.log.append(("decision", dec.id))

    for cf in data.get("conflicts", []):
        conflict = Conflict(
            id=cf["id"],
            subject=cf.get("subject", ""),
            claim_ids=list(cf.get("claims", [])),
            evidence_ids=list(cf.get("evidence", [])),
            resolution_strategy=cf.get("resolution_strategy"),
            winner_claim_id=cf.get("winner"),
            status=cf.get("status", "unresolved"),
        )
        t.conflicts[conflict.id] = conflict
        t.log.append(("conflict", conflict.id))

    return t.finish()


def _status(value: Any) -> ClaimStatus:
    return value if isinstance(value, ClaimStatus) else ClaimStatus(str(value))
