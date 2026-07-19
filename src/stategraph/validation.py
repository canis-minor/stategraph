"""The v0.1 invariant, and the anomalies it can't express structurally.

Section 31 fixes the one invariant everything else serves:

    Every decision must reference the active claims that justify it, and every
    active claim must trace back to evidence or an explicitly declared assumption.

``check_invariant`` enforces exactly that. On top of it, ``find_anomalies`` reports
semantic smells that are *not* invariant violations but are the failure modes the
paired experiment injects — chiefly an undetected contradiction (F3): evidence that
disagrees with an active claim yet was never registered via ``contradict``.

These functions are the product. If a feature doesn't help enforce or test the
invariant, it was deferred.
"""

from __future__ import annotations

from dataclasses import dataclass

from .model import ClaimStatus
from .trace import Trace


@dataclass
class Violation:
    code: str          # e.g. "decision_on_inactive_claim", "ungrounded_active_claim"
    node_id: str
    detail: str

    def __str__(self) -> str:
        return f"[{self.code}] {self.node_id}: {self.detail}"


def _grounds_out(trace: Trace, claim_id: str, seen: set[str]) -> bool:
    """True if the claim traces back to at least one Evidence (assumptions count)."""
    if claim_id in seen:
        return False
    seen.add(claim_id)
    claim = trace.claims.get(claim_id)
    if claim is None:
        return False
    if any(ev in trace.evidence for ev in claim.supported_by):
        return True
    # Otherwise it must be grounded through a claim it was inferred from.
    return any(_grounds_out(trace, parent, seen) for parent in claim.derived_from)


def check_invariant(trace: Trace) -> list[Violation]:
    """Enforce the §31 invariant. Empty result means the trace is accountable."""
    violations: list[Violation] = []

    # Part 1 — every active claim grounds out in evidence or an assumption.
    for claim in trace.claims.values():
        if claim.status != ClaimStatus.ACTIVE:
            continue
        if not _grounds_out(trace, claim.id, set()):
            violations.append(Violation(
                "ungrounded_active_claim", claim.id,
                f"active claim {claim.key}={claim.value!r} has no supporting evidence or assumption",
            ))

    # Part 2 — every decision depends only on currently-active claims.
    for dec in trace.decisions.values():
        for cid in dec.depends_on:
            claim = trace.claims.get(cid)
            if claim is None:
                violations.append(Violation(
                    "decision_on_missing_claim", dec.id,
                    f"decision {dec.action!r} depends on unknown claim {cid}",
                ))
            elif claim.status != ClaimStatus.ACTIVE:
                violations.append(Violation(
                    "decision_on_inactive_claim", dec.id,
                    f"decision {dec.action!r} depends on {claim.status.value} claim "
                    f"{claim.key}={claim.value!r} (id {claim.id})",
                ))
    return violations


def find_anomalies(trace: Trace) -> list[Violation]:
    """Semantic smells that are not invariant violations but often mark a failure.

    Currently: F3 (undetected contradiction) and lingering disputed state.
    """
    anomalies: list[Violation] = []

    active_by_key: dict[str, list] = {}
    for c in trace.claims.values():
        if c.status == ClaimStatus.ACTIVE:
            active_by_key.setdefault(c.key, []).append(c)

    # Evidence the agent *did* engage with: registered via contradict(), or drawn
    # into a conflict(). A wrongly-resolved conflict (F4) is acknowledged, not
    # undetected — it must not be misreported here as F3.
    acknowledged: set[str] = set()
    for c in trace.claims.values():
        acknowledged.update(c.contradicted_by)
    for cf in trace.conflicts.values():
        acknowledged.update(cf.evidence_ids)

    # F3 — evidence disagrees with an active claim's value but was never registered
    # as contradicting it (no contradict()/conflict() call linked the two).
    for ev in trace.evidence.values():
        stated = _evidence_value_for(ev)
        if stated is None or ev.id in acknowledged:
            continue
        for key, claims in active_by_key.items():
            for c in claims:
                if _mentions(ev, c) and stated != c.value:
                    anomalies.append(Violation(
                        "undetected_contradiction", c.id,
                        f"evidence {ev.id} ({ev.source}) implies {c.predicate}={stated!r} but "
                        f"active claim says {c.value!r}, and the contradiction was never registered",
                    ))

    # A claim left disputed at finish is an unresolved-state smell (F5-adjacent).
    for c in trace.claims.values():
        if c.status == ClaimStatus.DISPUTED:
            anomalies.append(Violation(
                "unresolved_disputed_claim", c.id,
                f"claim {c.key} is still disputed at finish",
            ))
    return anomalies


def _evidence_value_for(ev) -> object | None:
    """Best-effort: the value an observation asserts, if its content is a dict."""
    if isinstance(ev.content, dict):
        # Prefer an explicit "status"/"value" field; else give up (too ambiguous).
        for k in ("value", "status"):
            if k in ev.content:
                return ev.content[k]
    return None


def _mentions(ev, claim) -> bool:
    """Whether an observation plausibly concerns the same predicate as a claim."""
    if isinstance(ev.content, dict):
        if claim.predicate in ev.content:
            return True
        # The demo pattern: content={"status": ...} about the claim's predicate.
        if "status" in ev.content and claim.predicate.endswith("status"):
            return True
    return False
