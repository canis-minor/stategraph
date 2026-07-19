"""Every injected failure must be localized by the semantic representation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples" / "certificate"))

from paired_traces import all_pairs  # noqa: E402

from stategraph import check_invariant, explain_claim, find_anomalies  # noqa: E402


def test_correct_traces_are_clean() -> None:
    for p in all_pairs():
        assert check_invariant(p.correct) == [], p.case
        assert find_anomalies(p.correct) == [], p.case


def test_each_failure_is_localized() -> None:
    for p in all_pairs():
        if p.category == "F4":
            # No structural violation; the tell is the resolution strategy.
            active = next(c for c in p.failed.claims.values()
                          if c.key == "device_123.certificate_status" and c.status.value == "active")
            assert explain_claim(p.failed, active.id).resolution == "prefer_cached_record"
            continue
        findings = check_invariant(p.failed) + find_anomalies(p.failed)
        assert findings, f"{p.category} {p.case} was not localized"


def test_expected_localization_signal_per_case() -> None:
    signals = {}
    for p in all_pairs():
        codes = {v.code for v in check_invariant(p.failed)} | {a.code for a in find_anomalies(p.failed)}
        signals[p.category] = codes
    assert "ungrounded_active_claim" in signals["F1"]
    assert "undetected_contradiction" in signals["F3"]
    assert "decision_on_inactive_claim" in signals["F5"]
    assert "decision_on_inactive_claim" in signals["F6"]
