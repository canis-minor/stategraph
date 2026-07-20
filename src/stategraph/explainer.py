"""Explain one semantic decision.

Where the Inspector answers *what is happening?* across a whole run, the Explainer
answers *why does this one decision exist?* — the state it depends on, the observations
behind that state, whether any of it has been superseded, the dependency chain, and
what (if anything) looks wrong. It introduces no new ontology: it reads the same model
the rest of StateGraph uses.

    from stategraph import load_run, explain_decision_text
    print(explain_decision_text(load_run("examples/certificate.yaml"), "D1"))
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .model import ClaimStatus
from .trace import Trace

Obs = tuple[str, Any, str | None]   # (evidence_id, content, observed_at)


@dataclass
class DependencyExplanation:
    key: str
    value: Any
    status: str
    supporting: list[Obs] = field(default_factory=list)      # observations behind this state
    superseded_by: list[Obs] = field(default_factory=list)   # observations behind the replacement
    replacement_value: Any = None


@dataclass
class DecisionExplanation:
    decision_id: str
    action: Any
    dependencies: list[DependencyExplanation] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)
    recommendation: str | None = None


class UnknownDecision(KeyError):
    pass


def explain_decision(trace: Trace, decision_id: str) -> DecisionExplanation:
    """Build the explanation for a single decision. Raises ``UnknownDecision``."""
    decision = trace.decisions.get(decision_id)
    if decision is None:
        raise UnknownDecision(decision_id)

    exp = DecisionExplanation(decision_id=decision_id, action=decision.action)

    for cid in decision.depends_on:
        claim = trace.claims.get(cid)
        if claim is None:
            exp.dependencies.append(DependencyExplanation(key=cid, value=None, status="missing"))
            exp.findings.append(f"Decision {decision_id} depends on missing state ({cid}).")
            continue

        supporting = _observations(trace, claim.supported_by)
        dep = DependencyExplanation(
            key=claim.key, value=claim.value, status=claim.status.value, supporting=supporting
        )

        if claim.status == ClaimStatus.SUPERSEDED and claim.superseded_by in trace.claims:
            repl = trace.claims[claim.superseded_by]
            dep.replacement_value = repl.value
            dep.superseded_by = _observations(trace, repl.supported_by)
            exp.findings.append(
                f"Decision {decision_id} depends on a semantic state that has already been superseded."
            )
        elif claim.status == ClaimStatus.DISPUTED:
            exp.findings.append(f"Decision {decision_id} depends on disputed state ({claim.key}).")
        elif claim.status == ClaimStatus.REJECTED:
            exp.findings.append(f"Decision {decision_id} depends on rejected state ({claim.key}).")
        elif not supporting and not claim.derived_from:
            exp.findings.append(
                f"Decision {decision_id} depends on {claim.key} with no supporting observation."
            )

        exp.dependencies.append(dep)

    exp.findings = _dedupe(exp.findings)
    exp.recommendation = _recommend(exp)
    return exp


def _observations(trace: Trace, evidence_ids: list[str]) -> list[Obs]:
    out: list[Obs] = []
    for eid in evidence_ids:
        ev = trace.evidence.get(eid)
        if ev is not None:
            out.append((eid, ev.content, ev.observed_at))
    return out


def _recommend(exp: DecisionExplanation) -> str | None:
    superseded = [d for d in exp.dependencies if d.status == "superseded"]
    if superseded:
        repl_ids = [eid for d in superseded for eid, _, _ in d.superseded_by]
        hint = f" ({', '.join(repl_ids)})" if repl_ids else ""
        return f"Review whether the decision should instead depend on the newer observation{hint}."
    if any(d.status == "missing" or (not d.supporting and d.status == "active") for d in exp.dependencies):
        return "Review whether the decision has adequate supporting evidence."
    if any(d.status == "disputed" for d in exp.dependencies):
        return "Resolve the outstanding conflict before relying on this decision."
    return None


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    return [x for x in items if not (x in seen or seen.add(x))]


# -- rendering ---------------------------------------------------------------

_DIV = "─" * 44


def render_decision(exp: DecisionExplanation) -> str:
    blocks: list[list[str]] = []

    blocks.append(["Decision", "", str(exp.decision_id), str(exp.action)])

    state_lines = ["Current Supporting State", ""]
    for d in exp.dependencies:
        tag = "" if d.status == "active" else f"   [{d.status}]"
        state_lines.append(f"{d.key} = {d.value}{tag}")
    blocks.append(state_lines)

    obs_lines = ["Supporting Observations", ""]
    any_obs = False
    for d in exp.dependencies:
        for eid, content, when in d.supporting:
            any_obs = True
            obs_lines.append(eid + (f"  ({when})" if when else ""))
            obs_lines.append(f"  {content}")
    if not any_obs:
        obs_lines.append("(none)")
    blocks.append(obs_lines)

    superseded = [d for d in exp.dependencies if d.superseded_by]
    if superseded:
        sup_lines = ["Superseded By", ""]
        for d in superseded:
            for eid, content, when in d.superseded_by:
                sup_lines.append(eid + (f"  ({when})" if when else ""))
                sup_lines.append(f"  {content}")
        blocks.append(sup_lines)

    chain_lines = ["Dependency Chain", ""]
    for d in exp.dependencies:
        srcs = ", ".join(eid for eid, _, _ in d.supporting) or "(no observation)"
        chain_lines.append(f"{srcs} → {d.key} = {d.value} → {exp.decision_id}")
    blocks.append(chain_lines)

    reasoning = ["Reasoning", ""]
    reasoning += exp.findings or [f"Decision {exp.decision_id} is supported by current, active state."]
    blocks.append(reasoning)

    if exp.recommendation:
        blocks.append(["Recommendation", "", exp.recommendation])

    out: list[str] = []
    for i, block in enumerate(blocks):
        if i:
            out += ["", _DIV, ""]
        out += block
    return "\n".join(out)


def explain_decision_text(trace: Trace, decision_id: str) -> str:
    return render_decision(explain_decision(trace, decision_id))
