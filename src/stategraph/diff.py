"""Semantic diff between two traces.

Raw execution-trace diffs are noisy: prompts, token counts, and event order vary
without behavior changing. StateGraph compares at the level where behavior actually
lives — the believed state and the decisions it drove:

    1. claim-set diff          differing active values, keyed by state slot
    2. transition diff         differing update sequences per slot
    3. decision-dependency diff differing actions and the claims they cited

``first_divergence`` reports the earliest slot where the two runs' beliefs part —
the single most useful line when asking "where did these two runs diverge?"
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .queries import active_state
from .trace import Trace


@dataclass
class TraceDiff:
    claim_diffs: dict[str, tuple] = field(default_factory=dict)      # slot -> (value_a, value_b)
    transition_diffs: dict[str, tuple] = field(default_factory=dict)  # slot -> (seq_a, seq_b)
    decision_diffs: list[tuple] = field(default_factory=list)        # (action_a, deps_a, action_b, deps_b)
    first_divergence: str | None = None

    def render(self) -> str:
        out: list[str] = []
        if self.first_divergence:
            out.append(f"first semantic divergence: {self.first_divergence}")
        for slot, (a, b) in self.claim_diffs.items():
            out.append(f"  claim  {slot}: {a!r} vs {b!r}")
        for slot, (a, b) in self.transition_diffs.items():
            out.append(f"  path   {slot}: {a} vs {b}")
        for aa, da, ab, db in self.decision_diffs:
            out.append(f"  decide {aa!r}{list(da)} vs {ab!r}{list(db)}")
        return "\n".join(out) if out else "no semantic difference"


def _value_path(trace: Trace, slot: str) -> list:
    """The ordered sequence of values a slot took (its transition history)."""
    subject, _, predicate = slot.partition(".")
    seq = []
    for _, cid in trace.log:
        c = trace.claims.get(cid)
        if c is not None and c.subject == subject and c.predicate == predicate:
            if not seq or seq[-1] != c.value:
                seq.append(c.value)
    return seq


def compare(trace_a: Trace, trace_b: Trace) -> TraceDiff:
    state_a = {k: c.value for k, c in active_state(trace_a).items()}
    state_b = {k: c.value for k, c in active_state(trace_b).items()}

    diff = TraceDiff()
    for slot in sorted(set(state_a) | set(state_b)):
        va, vb = state_a.get(slot), state_b.get(slot)
        if va != vb:
            diff.claim_diffs[slot] = (va, vb)
            pa, pb = _value_path(trace_a, slot), _value_path(trace_b, slot)
            if pa != pb:
                diff.transition_diffs[slot] = (pa, pb)

    # Decision-dependency diff: pair decisions by index (v0.1 keeps it simple).
    da, db = list(trace_a.decisions.values()), list(trace_b.decisions.values())
    for i in range(max(len(da), len(db))):
        a = da[i] if i < len(da) else None
        b = db[i] if i < len(db) else None
        a_act, a_dep = (a.action, tuple(a.depends_on)) if a else (None, ())
        b_act, b_dep = (b.action, tuple(b.depends_on)) if b else (None, ())
        if (a_act, a_dep) != (b_act, b_dep):
            # Report the *claim keys* the decisions cited, not raw ids (ids differ per run).
            ka = tuple(_dep_keys(trace_a, a_dep))
            kb = tuple(_dep_keys(trace_b, b_dep))
            diff.decision_diffs.append((a_act, ka, b_act, kb))

    # First divergence: earliest slot (by A's creation order) whose active value differs.
    for _, cid in trace_a.log:
        c = trace_a.claims.get(cid)
        if c is not None and c.key in diff.claim_diffs:
            diff.first_divergence = c.key
            break
    if diff.first_divergence is None and diff.decision_diffs:
        diff.first_divergence = "decision"
    return diff


def _dep_keys(trace: Trace, dep_ids) -> list[str]:
    """Render each cited claim as ``key=value`` so a stale dependency is visible even
    when two decisions cite the same slot (the F6 case: same slot, different value)."""
    out = []
    for cid in dep_ids:
        c = trace.claims.get(cid)
        if c is not None:
            out.append(f"{c.key}={c.value!r}")
    return out
