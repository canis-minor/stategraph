"""The §31 invariant is the product; test it hardest."""

from stategraph import Trace, check_invariant


def test_correct_trace_has_no_violations() -> None:
    t = Trace.start("ok")
    ev = t.observe("validator", {"status": "invalid"}, observed_at="2026-07-19")
    c = t.claim("d1", "certificate_status", "invalid", supported_by=[ev])
    t.decide("renew", depends_on=[c])
    assert check_invariant(t.finish()) == []


def test_ungrounded_active_claim_is_flagged() -> None:
    t = Trace.start("f1")
    c = t.claim("d1", "health", "healthy")   # no evidence, no assumption
    t.decide("no_action", depends_on=[c])
    codes = {v.code for v in check_invariant(t.finish())}
    assert "ungrounded_active_claim" in codes


def test_assumption_grounds_a_claim() -> None:
    t = Trace.start("assume")
    a = t.assume("device is healthy unless told otherwise")
    c = t.claim("d1", "health", "healthy", supported_by=[a])
    assert check_invariant(t.finish()) == []


def test_derived_claim_grounds_through_parent() -> None:
    t = Trace.start("derive")
    ev = t.observe("validator", {"status": "invalid"})
    cert = t.claim("d1", "certificate_status", "invalid", supported_by=[ev])
    health = t.claim("d1", "health", "degraded", derived_from=[cert])
    assert check_invariant(t.finish()) == []


def test_decision_on_superseded_claim_is_flagged() -> None:
    t = Trace.start("f6")
    ev1 = t.observe("cache", {"status": "valid"}, observed_at="2026-07-17")
    old = t.claim("d1", "certificate_status", "valid", supported_by=[ev1])
    ev2 = t.observe("validator", {"status": "invalid"}, observed_at="2026-07-19")
    t.transition(old, "invalid", triggered_by=[ev2], strategy="prefer_newer")
    t.decide("renew", depends_on=[old])   # cites the superseded claim
    codes = {v.code for v in check_invariant(t.finish())}
    assert "decision_on_inactive_claim" in codes


def test_decision_on_disputed_claim_is_flagged() -> None:
    t = Trace.start("f5")
    ev1 = t.observe("cache", {"status": "valid"})
    c = t.claim("d1", "certificate_status", "valid", supported_by=[ev1])
    ev2 = t.observe("validator", {"status": "invalid"})
    t.contradict(c, ev2)
    t.decide("no_action", depends_on=[c])
    codes = {v.code for v in check_invariant(t.finish())}
    assert "decision_on_inactive_claim" in codes
