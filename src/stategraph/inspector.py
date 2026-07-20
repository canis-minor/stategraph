"""The Semantic Inspector.

Answers *semantic* questions about a completed run — what is believed now, why, what
became obsolete, which decisions are affected, and what looks wrong — by composing the
existing query + validation layer. It is deliberately a summariser and a terminal
renderer; it computes no new semantics and draws no graph.

    from stategraph import load_run, inspect_text
    print(inspect_text(load_run("examples/certificate.yaml")))
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .model import ClaimStatus
from .queries import active_state
from .trace import Trace
from .validation import check_invariant, find_anomalies


@dataclass
class SemanticSummary:
    trace_name: str
    current_state: list[tuple[str, str, Any]] = field(default_factory=list)     # (subject, predicate, value)
    supporting: list[tuple[str, Any]] = field(default_factory=list)             # (evidence_id, content)
    superseded: list[tuple[str, Any, str | None]] = field(default_factory=list)  # (evidence_id, content, replaced_by)
    decisions: list[dict[str, Any]] = field(default_factory=list)              # {id, action, deps:[{key,value,status}]}
    warnings: list[str] = field(default_factory=list)


def build_summary(trace: Trace) -> SemanticSummary:
    s = SemanticSummary(trace_name=trace.name)

    active = active_state(trace)                       # slot -> active Claim
    for claim in active.values():
        s.current_state.append((claim.subject, claim.predicate, claim.value))
        for eid in claim.supported_by:
            ev = trace.evidence.get(eid)
            if ev is not None:
                s.supporting.append((eid, ev.content))

    for claim in trace.claims.values():
        if claim.status != ClaimStatus.SUPERSEDED:
            continue
        replaced_by = _first_evidence(trace, claim.superseded_by)
        for eid in claim.supported_by:
            ev = trace.evidence.get(eid)
            if ev is not None:
                s.superseded.append((eid, ev.content, replaced_by))

    for d in trace.decisions.values():
        deps = []
        for cid in d.depends_on:
            c = trace.claims.get(cid)
            if c is not None:
                deps.append({"key": c.key, "value": c.value, "status": c.status.value})
            else:
                deps.append({"key": cid, "value": None, "status": "missing"})
        s.decisions.append({"id": d.id, "action": d.action, "deps": deps})

    s.warnings = _warnings(trace)
    return s


def _first_evidence(trace: Trace, claim_id: str | None) -> str | None:
    """The first supporting evidence id of a claim (used to name a replacement)."""
    if claim_id and claim_id in trace.claims:
        for eid in trace.claims[claim_id].supported_by:
            if eid in trace.evidence:
                return eid
    return None


def _warnings(trace: Trace) -> list[str]:
    """FR-5: decision-on-obsolete-state, unsupported decision, missing evidence, conflict."""
    out: list[str] = []

    for d in trace.decisions.values():
        for cid in d.depends_on:
            c = trace.claims.get(cid)
            if c is None:
                out.append(f"Decision {d.id} depends on unknown/unsupported state ({cid}).")
            elif c.status == ClaimStatus.SUPERSEDED:
                out.append(f"Decision {d.id} depends on superseded state.")
            elif c.status == ClaimStatus.DISPUTED:
                out.append(f"Decision {d.id} depends on disputed state.")
            elif c.status == ClaimStatus.REJECTED:
                out.append(f"Decision {d.id} depends on rejected state.")

    for v in check_invariant(trace):
        if v.code == "ungrounded_active_claim":
            c = trace.claims[v.node_id]
            out.append(f"Claim {c.id} ({c.key}) has no supporting evidence.")

    for a in find_anomalies(trace):
        c = trace.claims.get(a.node_id)
        key = c.key if c else a.node_id
        if a.code == "undetected_contradiction":
            out.append(f"Possible unregistered contradiction on {key}.")
        elif a.code == "unresolved_disputed_claim":
            out.append(f"Unresolved conflict on {key}.")

    # Preserve order, drop duplicates.
    seen: set[str] = set()
    return [w for w in out if not (w in seen or seen.add(w))]


# -- rendering ---------------------------------------------------------------

def render(summary: SemanticSummary) -> str:
    lines: list[str] = ["Semantic Summary", "================", ""]

    lines.append("Current State")
    if summary.current_state:
        by_subject: dict[str, list[tuple[str, Any]]] = {}
        for subject, predicate, value in summary.current_state:
            by_subject.setdefault(subject, []).append((predicate, value))
        for subject, pairs in by_subject.items():
            lines.append(f"  {subject.title()}")
            for predicate, value in pairs:
                lines.append(f"    {predicate}: {value}")
    else:
        lines.append("  (none)")
    lines.append("")

    lines.append("Supporting Observations")
    if summary.supporting:
        for eid, content in summary.supporting:
            lines.append(f"  {eid}")
            lines.append(f"    {content}")
    else:
        lines.append("  (none)")
    lines.append("")

    lines.append("Superseded Observations")
    if summary.superseded:
        for eid, content, replaced_by in summary.superseded:
            tag = f"  (superseded by {replaced_by})" if replaced_by else ""
            lines.append(f"  {eid}{tag}")
            lines.append(f"    {content}")
    else:
        lines.append("  (none)")
    lines.append("")

    lines.append("Affected Decisions")
    if summary.decisions:
        for d in summary.decisions:
            lines.append(f"  {d['id']}  {d['action']}")
            for dep in d["deps"]:
                flag = "" if dep["status"] == "active" else f"  [{dep['status']}]"
                lines.append(f"    depends on: {dep['key']} = {dep['value']}{flag}")
    else:
        lines.append("  (none)")
    lines.append("")

    lines.append("Warnings")
    if summary.warnings:
        for w in summary.warnings:
            lines.append(f"  ⚠ {w}")
    else:
        lines.append("  (none)")

    return "\n".join(lines)


def inspect_text(trace: Trace) -> str:
    """Convenience: build the summary and render it to a terminal string."""
    return render(build_summary(trace))
