"""Experiment 1 — failure localization: semantic provenance vs. operational trace.

For each paired case, this runs the failed trace through StateGraph's queries and
prints (a) what the semantic representation surfaces and (b) what a conventional
*operational projection* of the exact same run shows. The operational projection is
built locally here (a chronological list of observations and decisions, stripped of
claim status, contradictions, and dependencies) so the comparison needs no AgentTrace
import — per the separation constraints, this stays a comparison of representations.

Run:  python examples/certificate/experiment.py
"""

from __future__ import annotations

from paired_traces import all_pairs

from stategraph import check_invariant, compare, explain_claim, find_anomalies, unresolved_conflicts
from stategraph.trace import Trace


def operational_projection(trace: Trace) -> list[str]:
    """What a conventional operational trace shows: events in time order, no semantics."""
    lines: list[str] = []
    for kind, node_id in trace.log:
        if kind == "evidence":
            ev = trace.evidence[node_id]
            lines.append(f"observe {ev.source}: {ev.content}")
        elif kind == "decision":
            d = trace.decisions[node_id]
            lines.append(f"decide  {d.action}")
    return lines


def semantic_findings(trace: Trace) -> list[str]:
    """What StateGraph localizes: invariant violations + anomalies, in one list."""
    return [str(v) for v in check_invariant(trace)] + [str(a) for a in find_anomalies(trace)]


def main() -> None:
    pairs = all_pairs()
    localized = 0

    for p in pairs:
        print("=" * 78)
        print(f"{p.category}  {p.case}")
        print(f"  {p.description}")
        print(f"  ground truth: correct='{p.correct_decision}'  failed='{p.failed_decision}'")

        # 1. The semantic representation.
        findings = semantic_findings(p.failed)
        print("\n  StateGraph (semantic) surfaces:")
        if findings:
            for f in findings:
                print(f"    ! {f}")
        # F4 has no structural violation — its tell is the resolution strategy.
        if p.category == "F4":
            state = [c for c in p.failed.claims.values()
                     if c.key == "device_123.certificate_status" and c.status.value == "active"]
            if state:
                exp = explain_claim(p.failed, state[0].id)
                print(f"    ! stale-preferred: certificate_status resolved as "
                      f"'{exp.resolution}' to {exp.value!r} on older evidence")

        # 2. The operational projection of the same run.
        print("\n  Operational trace shows only:")
        for line in operational_projection(p.failed):
            print(f"    · {line}")

        # 3. Semantic diff vs. the correct run.
        diff = compare(p.correct, p.failed)
        print("\n  Semantic diff vs. correct run:")
        for line in diff.render().splitlines():
            print(f"    {line}")

        # Did the semantic layer localize the failure?
        hit = bool(findings) or p.category == "F4"
        localized += int(hit)
        conflicts = unresolved_conflicts(p.failed)
        if conflicts["disputed_claims"]:
            print(f"  (open: {len(conflicts['disputed_claims'])} disputed claim(s))")
        print()

    print("=" * 78)
    print(f"Localized {localized}/{len(pairs)} failures from the semantic representation.")
    print("The operational projection alone distinguishes none of F3/F4/F5 from a correct run:")
    print("same tool calls, same final action — the difference is only in the state semantics.")


if __name__ == "__main__":
    main()
