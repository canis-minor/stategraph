"""StateGraph — semantic state provenance for AI agents.

Where AgentTrace records what an agent *executed*, StateGraph records what it
*believed*, why the belief changed, and which decisions depended on it. The v0.1
invariant: every decision references the active claims that justify it, and every
active claim traces back to evidence or an explicitly declared assumption.

    from stategraph import Trace, check_invariant, explain_claim

    t = Trace.start("run")
    ev = t.observe("validator", {"status": "invalid"}, observed_at="2026-07-19")
    c  = t.claim("device_1", "certificate_status", "invalid", supported_by=[ev])
    t.decide("recommend_renewal", depends_on=[c])
    assert not check_invariant(t.finish())
"""

from .adapters import Adapter, adapter_names, detect_source, load_source
from .annotator import (
    CandidateObservation,
    annotate,
    build_candidates,
    load_operational_trace,
    render_candidates,
    to_skeleton_yaml,
)
from .diff import TraceDiff, compare
from .explainer import (
    DecisionExplanation,
    UnknownDecision,
    explain_decision,
    explain_decision_text,
    render_decision,
)
from .inspector import SemanticSummary, build_summary, inspect_text, render
from .loader import build_trace, load_run
from .model import Claim, ClaimStatus, Conflict, Decision, Evidence, Transition
from .queries import active_state, downstream, explain_claim, unresolved_conflicts
from .trace import Trace
from .validation import Violation, check_invariant, find_anomalies

__all__ = [
    "Trace",
    "Evidence",
    "Claim",
    "ClaimStatus",
    "Transition",
    "Decision",
    "Conflict",
    "check_invariant",
    "find_anomalies",
    "Violation",
    "explain_claim",
    "active_state",
    "downstream",
    "unresolved_conflicts",
    "compare",
    "TraceDiff",
    # semantic inspector (v0.2)
    "load_run",
    "build_trace",
    "build_summary",
    "render",
    "inspect_text",
    "SemanticSummary",
    # decision explainer (v0.3)
    "explain_decision",
    "explain_decision_text",
    "render_decision",
    "DecisionExplanation",
    "UnknownDecision",
    # trace annotator (v0.4)
    "annotate",
    "build_candidates",
    "load_operational_trace",
    "render_candidates",
    "to_skeleton_yaml",
    "CandidateObservation",
    # trace source adapters (v0.5)
    "Adapter",
    "adapter_names",
    "detect_source",
    "load_source",
]
