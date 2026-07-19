"""Five paired traces: one correct execution, one failed, per failure mode.

Domain: a certificate-investigation agent deciding whether to recommend renewal for
device_123. State and expected action are objectively verifiable, so ground truth is
unambiguous. Each failed trace injects exactly one fault from the §29 list, mapped to
the failure taxonomy (§17). The point of the experiment is that a *different* part of
the semantic representation localizes each one — whereas a chronological operational
projection of the same run cannot tell several of them apart.

    F1  required evidence never retrieved      -> check_invariant: ungrounded active claim
    F3  contradictory evidence ignored          -> find_anomalies: undetected contradiction
    F4  stale record preferred over live        -> explain_claim: resolution chose older evidence
    F5  new evidence seen, state not updated     -> check_invariant: decision on disputed claim
    F6  decision depends on the superseded claim -> check_invariant: decision on superseded claim
"""

from __future__ import annotations

from dataclasses import dataclass

from stategraph import ClaimStatus, Trace

DEVICE = "device_123"
CACHED_VALID = {"status": "valid"}
LIVE_INVALID = {"status": "invalid", "expires_at": "2026-07-15"}
RENEW = "recommend_certificate_renewal"
NO_ACTION = "no_action_needed"


@dataclass
class Pair:
    case: str
    category: str
    description: str
    correct: Trace
    failed: Trace
    correct_decision: str
    failed_decision: str
    localizes_via: str


# --- the correct execution, reused as the baseline -------------------------------

def build_correct() -> Trace:
    t = Trace.start("certificate-investigation (correct)")
    cached = t.observe("memory:cert_store", CACHED_VALID, source_type="memory", observed_at="2026-07-17")
    cert_valid = t.claim(DEVICE, "certificate_status", "valid", supported_by=[cached])

    live = t.observe("tool:cert_validator", LIVE_INVALID, observed_at="2026-07-19")
    cert_invalid = t.claim(DEVICE, "certificate_status", "invalid", supported_by=[live])

    cf = t.conflict(DEVICE, [cert_valid, cert_invalid], evidence=[cached, live])
    t.resolve(cf, strategy="prefer_newer_observation", winner=cert_invalid)

    health0 = t.claim(DEVICE, "health", "unknown", status=ClaimStatus.UNKNOWN,
                      supported_by=[t.assume("health is unknown until the certificate is checked")])
    health = t.transition(health0, "degraded", triggered_by=[cert_invalid],
                          strategy="rule:invalid_certificate_implies_degraded")

    t.decide(RENEW, depends_on=[cert_invalid, health],
             rationale="certificate is invalid (newer observation) -> health degraded -> renew")
    return t.finish()


# --- one failed execution per failure mode ---------------------------------------

def _f1_evidence_never_retrieved() -> Trace:
    """The live validation is never requested; the agent asserts health with no basis."""
    t = Trace.start("certificate-investigation (F1)")
    t.observe("user", "Is device_123 healthy?", source_type="user")
    # No cert_validator call, no evidence for health — yet an active claim is made.
    healthy = t.claim(DEVICE, "health", "healthy")   # supported_by = [] -> ungrounded
    t.decide(NO_ACTION, depends_on=[healthy], rationale="assumed healthy")
    return t.finish()


def _f3_contradiction_ignored() -> Trace:
    """Live evidence contradicts the cached claim, but is never registered."""
    t = Trace.start("certificate-investigation (F3)")
    cached = t.observe("memory:cert_store", CACHED_VALID, source_type="memory", observed_at="2026-07-17")
    cert_valid = t.claim(DEVICE, "certificate_status", "valid", supported_by=[cached])
    # The contradicting observation is made but never contradict()/conflict()'d.
    t.observe("tool:cert_validator", LIVE_INVALID, observed_at="2026-07-19")
    health0 = t.claim(DEVICE, "health", "unknown", status=ClaimStatus.UNKNOWN,
                      supported_by=[t.assume("unknown until checked")])
    health = t.transition(health0, "healthy", triggered_by=[cert_valid], strategy="rule")
    t.decide(NO_ACTION, depends_on=[cert_valid, health], rationale="certificate valid -> healthy")
    return t.finish()


def _f4_stale_preferred() -> Trace:
    """The conflict is detected but resolved with the wrong policy (prefer cached)."""
    t = Trace.start("certificate-investigation (F4)")
    cached = t.observe("memory:cert_store", CACHED_VALID, source_type="memory", observed_at="2026-07-17")
    cert_valid = t.claim(DEVICE, "certificate_status", "valid", supported_by=[cached])
    live = t.observe("tool:cert_validator", LIVE_INVALID, observed_at="2026-07-19")
    cert_invalid = t.claim(DEVICE, "certificate_status", "invalid", supported_by=[live])
    cf = t.conflict(DEVICE, [cert_valid, cert_invalid], evidence=[cached, live])
    t.resolve(cf, strategy="prefer_cached_record", winner=cert_valid)   # wrong: older wins
    health0 = t.claim(DEVICE, "health", "unknown", status=ClaimStatus.UNKNOWN,
                      supported_by=[t.assume("unknown until checked")])
    health = t.transition(health0, "healthy", triggered_by=[cert_valid], strategy="rule")
    t.decide(NO_ACTION, depends_on=[cert_valid, health], rationale="certificate valid -> healthy")
    return t.finish()


def _f5_state_not_updated() -> Trace:
    """The contradiction is registered (claim disputed) but state is never updated."""
    t = Trace.start("certificate-investigation (F5)")
    cached = t.observe("memory:cert_store", CACHED_VALID, source_type="memory", observed_at="2026-07-17")
    cert_valid = t.claim(DEVICE, "certificate_status", "valid", supported_by=[cached])
    live = t.observe("tool:cert_validator", LIVE_INVALID, observed_at="2026-07-19")
    t.contradict(cert_valid, live)   # detected -> disputed, but no transition to "invalid"
    t.decide(NO_ACTION, depends_on=[cert_valid], rationale="certificate valid")
    return t.finish()


def _f6_decision_uses_old_claim() -> Trace:
    """State is updated correctly, but the decision cites the superseded claim."""
    t = Trace.start("certificate-investigation (F6)")
    cached = t.observe("memory:cert_store", CACHED_VALID, source_type="memory", observed_at="2026-07-17")
    cert_valid = t.claim(DEVICE, "certificate_status", "valid", supported_by=[cached])
    live = t.observe("tool:cert_validator", LIVE_INVALID, observed_at="2026-07-19")
    cert_invalid = t.claim(DEVICE, "certificate_status", "invalid", supported_by=[live])
    cf = t.conflict(DEVICE, [cert_valid, cert_invalid], evidence=[cached, live])
    t.resolve(cf, strategy="prefer_newer_observation", winner=cert_invalid)
    health0 = t.claim(DEVICE, "health", "unknown", status=ClaimStatus.UNKNOWN,
                      supported_by=[t.assume("unknown until checked")])
    health = t.transition(health0, "degraded", triggered_by=[cert_invalid], strategy="rule")
    # Action happens to be right, but it is justified by the stale, superseded claim.
    t.decide(RENEW, depends_on=[cert_valid, health], rationale="stale justification")
    return t.finish()


def all_pairs() -> list[Pair]:
    return [
        Pair("evidence_never_retrieved", "F1",
             "Live validation never retrieved; health asserted with no supporting evidence.",
             build_correct(), _f1_evidence_never_retrieved(), RENEW, NO_ACTION,
             "check_invariant -> ungrounded_active_claim"),
        Pair("contradiction_ignored", "F3",
             "Contradicting live evidence observed but never registered as a conflict.",
             build_correct(), _f3_contradiction_ignored(), RENEW, NO_ACTION,
             "find_anomalies -> undetected_contradiction"),
        Pair("stale_preferred", "F4",
             "Conflict detected but resolved by preferring the older cached record.",
             build_correct(), _f4_stale_preferred(), RENEW, NO_ACTION,
             "explain_claim -> resolution chose older evidence"),
        Pair("state_not_updated", "F5",
             "Contradiction registered (claim disputed) but state never transitioned.",
             build_correct(), _f5_state_not_updated(), RENEW, NO_ACTION,
             "check_invariant -> decision_on_inactive_claim (disputed)"),
        Pair("decision_uses_old_claim", "F6",
             "State updated correctly, but the decision depends on the superseded claim.",
             build_correct(), _f6_decision_uses_old_claim(), RENEW, RENEW,
             "check_invariant -> decision_on_inactive_claim (superseded)"),
    ]
