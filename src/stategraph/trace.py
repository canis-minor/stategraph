"""The explicit instrumentation SDK.

v0.1 is deliberately Level-1 (explicit) instrumentation: the agent *declares* its
evidence, claims, transitions, conflicts, and decisions. The point is to study the
representation, not to magically infer semantics from raw model text. Ids are small
and deterministic (``claim_1``, ``evidence_2``) so hand-authored traces and tests
stay reproducible.

    t = Trace.start("certificate-investigation")
    rec = t.observe("cert_store", {"status": "valid"}, observed_at="2026-07-17")
    c   = t.claim("device_123", "certificate_status", "valid", supported_by=[rec])
    live = t.observe("validator", {"status": "invalid"}, observed_at="2026-07-19")
    c2  = t.transition(c, "invalid", triggered_by=[live], strategy="prefer_newer")
    t.decide("recommend_renewal", depends_on=[c2])
    t.finish()
"""

from __future__ import annotations

from .model import (
    ASSUMPTION,
    Claim,
    ClaimStatus,
    Conflict,
    Decision,
    Evidence,
    Transition,
)

# Anything a builder call will accept in place of an id: the record or its id string.
Ref = "Evidence | Claim | str"


def _id(ref: object) -> str:
    return ref.id if hasattr(ref, "id") else str(ref)  # type: ignore[attr-defined]


class Trace:
    """An in-memory semantic provenance record for one agent execution.

    Holds the five node types plus an ordered event log (creation order) that later
    powers the operational projection and the semantic diff. No JSONL, no DAG engine:
    provenance is walked directly over the records.
    """

    def __init__(self, name: str) -> None:
        self.name = name
        self.evidence: dict[str, Evidence] = {}
        self.claims: dict[str, Claim] = {}
        self.transitions: list[Transition] = []
        self.decisions: dict[str, Decision] = {}
        self.conflicts: dict[str, Conflict] = {}
        self.log: list[tuple[str, str]] = []   # (kind, id) in creation order
        self.finished = False
        self._counters: dict[str, int] = {}

    @classmethod
    def start(cls, name: str) -> "Trace":
        return cls(name)

    def _next(self, prefix: str) -> str:
        self._counters[prefix] = self._counters.get(prefix, 0) + 1
        return f"{prefix}_{self._counters[prefix]}"

    # -- evidence -------------------------------------------------------------

    def observe(
        self,
        source: str,
        content: object,
        *,
        source_type: str = "tool_result",
        observed_at: str | None = None,
        note: str | None = None,
    ) -> Evidence:
        ev = Evidence(self._next("evidence"), source_type, source, content, observed_at, note)
        self.evidence[ev.id] = ev
        self.log.append(("evidence", ev.id))
        return ev

    def assume(self, statement: str, *, source: str = "agent") -> Evidence:
        """Record an explicitly declared assumption (a valid grounding under §31)."""
        return self.observe(source, statement, source_type=ASSUMPTION)

    # -- claims ---------------------------------------------------------------

    def claim(
        self,
        subject: str,
        predicate: str,
        value: object,
        *,
        supported_by: list[object] | None = None,
        derived_from: list[object] | None = None,
        confidence: float | None = None,
        status: ClaimStatus = ClaimStatus.ACTIVE,
    ) -> Claim:
        c = Claim(
            id=self._next("claim"),
            subject=subject,
            predicate=predicate,
            value=value,
            status=status,
            confidence=confidence,
            supported_by=[_id(r) for r in (supported_by or [])],
            derived_from=[_id(r) for r in (derived_from or [])],
        )
        self.claims[c.id] = c
        self.log.append(("claim", c.id))
        self._record_transition(c.subject, None, c.id, "create",
                                trigger_ids=c.supported_by + c.derived_from)
        return c

    def transition(
        self,
        previous: Claim,
        value: object,
        *,
        triggered_by: list[object] | None = None,
        strategy: str | None = None,
        actor: str | None = None,
        confidence: float | None = None,
        status: ClaimStatus = ClaimStatus.ACTIVE,
    ) -> Claim:
        """Supersede ``previous`` with a new claim of the same subject/predicate."""
        triggers = [_id(r) for r in (triggered_by or [])]
        new = Claim(
            id=self._next("claim"),
            subject=previous.subject,
            predicate=previous.predicate,
            value=value,
            status=status,
            confidence=confidence,
            supported_by=[t for t in triggers if t in self.evidence],
            derived_from=[t for t in triggers if t in self.claims],
            supersedes=previous.id,
        )
        previous.status = ClaimStatus.SUPERSEDED
        previous.superseded_by = new.id
        self.claims[new.id] = new
        self.log.append(("claim", new.id))
        self._record_transition(new.subject, previous.id, new.id, "supersede",
                                trigger_ids=triggers, resolution_strategy=strategy, actor=actor)
        return new

    def contradict(self, claim: Claim, evidence: Evidence) -> None:
        """Register that a piece of evidence contradicts an active claim.

        Marks the claim disputed. Failing to call this when contradictory evidence
        exists is exactly an F3 (conflict-detection) failure — which the anomaly
        check in ``validation`` is designed to catch.
        """
        claim.contradicted_by.append(_id(evidence))
        if claim.status == ClaimStatus.ACTIVE:
            claim.status = ClaimStatus.DISPUTED
        self._record_transition(claim.subject, claim.id, claim.id, "dispute",
                                trigger_ids=[_id(evidence)])

    # -- conflicts ------------------------------------------------------------

    def conflict(
        self,
        subject: str,
        claims: list[Claim],
        *,
        evidence: list[Evidence] | None = None,
    ) -> Conflict:
        cf = Conflict(
            id=self._next("conflict"),
            subject=subject,
            claim_ids=[_id(c) for c in claims],
            evidence_ids=[_id(e) for e in (evidence or [])],
        )
        for c in claims:
            if c.status == ClaimStatus.ACTIVE:
                c.status = ClaimStatus.DISPUTED
        self.conflicts[cf.id] = cf
        self.log.append(("conflict", cf.id))
        return cf

    def resolve(self, conflict: Conflict, *, strategy: str, winner: Claim,
                reject_losers: bool = False) -> Claim:
        conflict.resolution_strategy = strategy
        conflict.winner_claim_id = winner.id
        conflict.status = "resolved"
        loser_status = ClaimStatus.REJECTED if reject_losers else ClaimStatus.SUPERSEDED
        for cid in conflict.claim_ids:
            c = self.claims[cid]
            if cid == winner.id:
                c.status = ClaimStatus.ACTIVE
            else:
                c.status = loser_status
                c.superseded_by = winner.id
        self._record_transition(conflict.subject, None, winner.id, "resolve",
                                trigger_ids=conflict.evidence_ids, resolution_strategy=strategy)
        return winner

    # -- decisions ------------------------------------------------------------

    def decide(self, action: object, *, depends_on: list[Claim], rationale: str | None = None) -> Decision:
        d = Decision(
            id=self._next("decision"),
            action=action,
            depends_on=[_id(c) for c in depends_on],
            rationale=rationale,
        )
        self.decisions[d.id] = d
        self.log.append(("decision", d.id))
        return d

    def finish(self) -> "Trace":
        self.finished = True
        return self

    # -- internals ------------------------------------------------------------

    def _record_transition(self, subject: str, prev: str | None, new: str, ttype: str,
                           *, trigger_ids: list[str] | None = None,
                           resolution_strategy: str | None = None, actor: str | None = None) -> Transition:
        tr = Transition(
            id=self._next("transition"),
            subject=subject,
            previous_claim_id=prev,
            new_claim_id=new,
            transition_type=ttype,
            trigger_ids=trigger_ids or [],
            resolution_strategy=resolution_strategy,
            actor=actor,
        )
        self.transitions.append(tr)
        return tr

    # -- convenience ----------------------------------------------------------

    def active_claims(self) -> list[Claim]:
        return [c for c in self.claims.values() if c.status == ClaimStatus.ACTIVE]

    def transitions_for(self, subject: str, predicate: str | None = None) -> list[Transition]:
        keys = {c.id for c in self.claims.values()
                if c.subject == subject and (predicate is None or c.predicate == predicate)}
        return [t for t in self.transitions
                if t.new_claim_id in keys or (t.previous_claim_id in keys)]
