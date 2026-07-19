from stategraph import (
    Trace,
    active_state,
    compare,
    downstream,
    explain_claim,
    find_anomalies,
    unresolved_conflicts,
)


def _resolved_flip() -> Trace:
    t = Trace.start("flip")
    cached = t.observe("cache", {"status": "valid"}, source_type="memory", observed_at="2026-07-17")
    valid = t.claim("d1", "certificate_status", "valid", supported_by=[cached])
    live = t.observe("validator", {"status": "invalid"}, observed_at="2026-07-19")
    invalid = t.claim("d1", "certificate_status", "invalid", supported_by=[live])
    cf = t.conflict("d1", [valid, invalid], evidence=[cached, live])
    t.resolve(cf, strategy="prefer_newer_observation", winner=invalid)
    health = t.claim("d1", "health", "degraded", derived_from=[invalid])
    t.decide("renew", depends_on=[invalid, health])
    return t.finish()


def test_active_state_reflects_current_belief() -> None:
    t = _resolved_flip()
    state = {k: c.value for k, c in active_state(t).items()}
    assert state["d1.certificate_status"] == "invalid"
    assert state["d1.health"] == "degraded"


def test_explain_claim_shows_support_and_resolution() -> None:
    t = _resolved_flip()
    invalid = next(c for c in t.claims.values()
                   if c.key == "d1.certificate_status" and c.status.value == "active")
    exp = explain_claim(t, invalid.id)
    assert exp.value == "invalid"
    assert exp.resolution == "prefer_newer_observation"
    assert any("validator" in s for s in exp.supporting_evidence)


def test_downstream_finds_dependent_decision() -> None:
    t = _resolved_flip()
    invalid = next(c for c in t.claims.values()
                   if c.key == "d1.certificate_status" and c.status.value == "active")
    deps = downstream(t, invalid.id, kind="decision")
    assert len(deps) == 1 and deps[0].action == "renew"


def test_undetected_contradiction_is_an_anomaly() -> None:
    t = Trace.start("f3")
    cached = t.observe("cache", {"status": "valid"})
    t.claim("d1", "certificate_status", "valid", supported_by=[cached])
    t.observe("validator", {"status": "invalid"})   # observed, never registered
    codes = {a.code for a in find_anomalies(t.finish())}
    assert "undetected_contradiction" in codes


def test_acknowledged_conflict_is_not_an_anomaly() -> None:
    t = _resolved_flip()   # the live/cached conflict was explicitly resolved
    assert find_anomalies(t) == []
    assert unresolved_conflicts(t)["conflicts"] == []


def test_semantic_diff_first_divergence() -> None:
    good = _resolved_flip()
    bad = Trace.start("stale")
    cached = bad.observe("cache", {"status": "valid"}, observed_at="2026-07-17")
    valid = bad.claim("d1", "certificate_status", "valid", supported_by=[cached])
    bad.claim("d1", "health", "healthy", derived_from=[valid])
    bad.decide("no_action", depends_on=[valid])
    diff = compare(good, bad.finish())
    assert diff.first_divergence == "d1.certificate_status"
    assert diff.claim_diffs["d1.certificate_status"] == ("invalid", "valid")
