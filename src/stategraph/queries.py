"""The four provenance queries.

The whole point of the representation is that these are answerable *without reading
the raw event log*:

    explain_claim(id)        why is this claim active — support, derivation, what it superseded
    active_state(trace)      the believed state right now (active claims, by slot)
    downstream(id)           what depends on this claim (claims + decisions)
    unresolved_conflicts()   contradictions still open (disputed claims / open conflicts)

They are plain functions over a :class:`Trace`; provenance is walked directly over
the records, not via a general graph engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import Claim, ClaimStatus
from .trace import Trace


@dataclass
class ClaimExplanation:
    claim_id: str
    key: str
    value: object
    status: str
    supporting_evidence: list[str] = field(default_factory=list)   # human-readable lines
    derived_from: list[str] = field(default_factory=list)
    contradicted_by: list[str] = field(default_factory=list)
    supersedes: str | None = None
    resolution: str | None = None

    def render(self) -> str:
        out = [f"{self.key} = {self.value!r}  ({self.status})"]
        if self.supporting_evidence:
            out.append("  supported by:")
            out += [f"    - {s}" for s in self.supporting_evidence]
        if self.derived_from:
            out.append("  derived from: " + ", ".join(self.derived_from))
        if self.contradicted_by:
            out.append("  contradicted by: " + ", ".join(self.contradicted_by))
        if self.supersedes:
            out.append(f"  supersedes: {self.supersedes}")
        if self.resolution:
            out.append(f"  resolved via: {self.resolution}")
        return "\n".join(out)


def explain_claim(trace: Trace, claim_id: str) -> ClaimExplanation:
    """Why does this claim hold? Its grounding, derivation, and what it replaced."""
    c = trace.claims[claim_id]
    ev_lines = []
    for eid in c.supported_by:
        ev = trace.evidence.get(eid)
        if ev is not None:
            tag = "assumption" if ev.is_assumption else ev.source
            when = f" @ {ev.observed_at}" if ev.observed_at else ""
            ev_lines.append(f"{eid} [{tag}{when}]: {ev.content!r}")

    contra = []
    for eid in c.contradicted_by:
        ev = trace.evidence.get(eid)
        contra.append(f"{eid} ({ev.source})" if ev else eid)

    # The transition that produced this claim, if any (for resolution strategy).
    resolution = None
    for t in trace.transitions:
        if t.new_claim_id == claim_id and t.resolution_strategy:
            resolution = t.resolution_strategy
            break

    return ClaimExplanation(
        claim_id=c.id, key=c.key, value=c.value, status=c.status.value,
        supporting_evidence=ev_lines, derived_from=list(c.derived_from),
        contradicted_by=contra, supersedes=c.supersedes, resolution=resolution,
    )


def active_state(trace: Trace) -> dict[str, Claim]:
    """The agent's current belief: the active claim for each state slot."""
    state: dict[str, Claim] = {}
    for _, cid in trace.log:                      # creation order → last active wins
        c = trace.claims.get(cid)
        if c is not None and c.status == ClaimStatus.ACTIVE:
            state[c.key] = c
    return state


def downstream(trace: Trace, claim_id: str, *, kind: str | None = None) -> list[object]:
    """Everything that depends on a claim: derived claims and/or decisions.

    ``kind`` filters to "decision" or "claim"; default returns both.
    """
    results: list[object] = []
    if kind in (None, "claim"):
        results += [c for c in trace.claims.values() if claim_id in c.derived_from]
    if kind in (None, "decision"):
        results += [d for d in trace.decisions.values() if claim_id in d.depends_on]
    return results


def unresolved_conflicts(trace: Trace) -> dict[str, list]:
    """Open contradictions: unresolved conflict records and any disputed claims."""
    return {
        "conflicts": [cf for cf in trace.conflicts.values() if cf.status != "resolved"],
        "disputed_claims": [c for c in trace.claims.values() if c.status == ClaimStatus.DISPUTED],
    }
