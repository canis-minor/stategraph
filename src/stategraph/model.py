"""StateGraph's own minimal record model.

Deliberately *not* the AgentTrace ``TraceEvent`` envelope. AgentTrace records what
the system *executed*; StateGraph records what the agent *believed*, why it changed,
and which decisions depended on it. The two are compared as representations, so
StateGraph keeps its own semantic vocabulary:

    Evidence   — something observed (a tool result, a user statement, an assumption)
    Claim      — a proposition the agent treats as true/false/unknown/disputed
    Transition — an explicit change from one claim to another, with its trigger
    Decision   — an action that depends on one or more claims
    Conflict   — contradictory claims about one subject, and how (if) they resolved

There is intentionally no separate Inference node in v0.1: derivation is captured by
a claim's ``derived_from`` (the claims it was inferred from) plus ``supported_by``
(the evidence grounding it).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ClaimStatus(StrEnum):
    """Where a claim sits in its lifecycle.

    The distinction matters because agents often treat every retrieved statement as
    immediately true. StateGraph forces acceptance and rejection to be explicit.
    """

    CANDIDATE = "candidate"    # proposed, not yet accepted
    ACTIVE = "active"          # currently treated as true
    DISPUTED = "disputed"      # supported and contradicted, unresolved
    SUPERSEDED = "superseded"  # replaced by a newer claim
    REJECTED = "rejected"      # explicitly determined incorrect
    UNKNOWN = "unknown"        # insufficient evidence


# Evidence source_type used for an explicitly declared assumption. The §31 invariant
# lets an active claim ground out in "evidence OR an explicitly declared assumption";
# modeling an assumption as evidence keeps the node count at five.
ASSUMPTION = "assumption"


@dataclass
class Evidence:
    id: str
    source_type: str          # tool_result | user | memory | document | model | environment | assumption
    source: str
    content: Any
    observed_at: str | None = None   # ISO-ish string; enables "prefer newer" resolution
    note: str | None = None

    kind: str = field(default="evidence", init=False)

    @property
    def is_assumption(self) -> bool:
        return self.source_type == ASSUMPTION


@dataclass
class Claim:
    id: str
    subject: str
    predicate: str
    value: Any
    status: ClaimStatus = ClaimStatus.ACTIVE
    confidence: float | None = None

    supported_by: list[str] = field(default_factory=list)     # evidence ids (incl. assumptions)
    derived_from: list[str] = field(default_factory=list)     # claim ids this was inferred from
    contradicted_by: list[str] = field(default_factory=list)  # evidence ids that conflict with it
    supersedes: str | None = None
    superseded_by: str | None = None

    kind: str = field(default="claim", init=False)

    @property
    def key(self) -> str:
        """The state slot this claim is about, e.g. ``device_123.certificate_status``."""
        return f"{self.subject}.{self.predicate}"


@dataclass
class Transition:
    id: str
    subject: str
    previous_claim_id: str | None
    new_claim_id: str
    transition_type: str                 # create | update | supersede | dispute | resolve | reject
    trigger_ids: list[str] = field(default_factory=list)   # evidence/claim ids that caused it
    resolution_strategy: str | None = None
    actor: str | None = None

    kind: str = field(default="transition", init=False)


@dataclass
class Decision:
    id: str
    action: Any
    depends_on: list[str] = field(default_factory=list)     # claim ids
    rationale: str | None = None                            # concise, externally useful (not private CoT)

    kind: str = field(default="decision", init=False)


@dataclass
class Conflict:
    id: str
    subject: str
    claim_ids: list[str] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)
    resolution_strategy: str | None = None
    winner_claim_id: str | None = None
    status: str = "unresolved"           # unresolved | resolved

    kind: str = field(default="conflict", init=False)
