> This repository is part of the **[Reliable Long-Running Agents (RLRA)](https://github.com/canis-minor)** research initiative.

# StateGraph

**Semantic state provenance for AI agents.**

![status: research prototype](https://img.shields.io/badge/status-research%20prototype-orange)

StateGraph records not what an agent *executed*, but what it *believed*, why the
belief changed, and which decisions depended on it. Where a conventional trace shows
`tool called → memory read → answer`, StateGraph shows the **claims** the agent held,
the **evidence** that supported or contradicted them, how **conflicts** were resolved,
the **transitions** its state went through, and the **decisions** each claim justified.

> **The v0.1 invariant** (everything else serves it): *every decision must reference
> the active claims that justify it, and every active claim must trace back to
> evidence or an explicitly declared assumption.*

## Why this is a separate project from AgentTrace

[AgentTrace](https://github.com/canis-minor/agenttrace) records the **operational**
execution (tool calls, retries, latency, cost). StateGraph records the **semantic**
state lineage. They are kept separate on purpose:

- The core experiment *compares the two representations* — so both must exist
  independently. AgentTrace is the operational baseline StateGraph is measured against.
- StateGraph does **not** import AgentTrace and defines its own minimal record model
  (no shared `TraceEvent`). A future one-way bridge will translate AgentTrace events
  into *candidate evidence* — never into automatically-accepted claims.

```text
AgentTrace   what the system executed     tool calls · retries · memory reads · cost
                     │  (optional one-way bridge, later: events → candidate evidence)
StateGraph   what the agent believed      evidence · claims · contradictions · decisions
```

AgentTrace makes agent execution **observable**. StateGraph makes agent state changes
**accountable**.

## The model (five node types)

| Node | Meaning |
|---|---|
| **Evidence** | something observed — a tool result, a user statement, or an explicit assumption |
| **Claim** | a proposition the agent treats as `active` / `disputed` / `superseded` / `rejected` / `unknown` |
| **Transition** | an explicit change from one claim to another, with its trigger and resolution strategy |
| **Decision** | an action that depends on one or more claims |
| **Conflict** | contradictory claims about one subject, and how (if) they were resolved |

## Quick start

```bash
pip install -e '.[dev]'
python examples/certificate/experiment.py   # the failure-localization experiment
pytest -q
```

```python
from stategraph import Trace, check_invariant, explain_claim

t = Trace.start("certificate-investigation")
cached = t.observe("memory:cert_store", {"status": "valid"}, observed_at="2026-07-17")
cert   = t.claim("device_123", "certificate_status", "valid", supported_by=[cached])

live = t.observe("tool:cert_validator", {"status": "invalid"}, observed_at="2026-07-19")
new  = t.claim("device_123", "certificate_status", "invalid", supported_by=[live])
cf   = t.conflict("device_123", [cert, new], evidence=[cached, live])
t.resolve(cf, strategy="prefer_newer_observation", winner=new)

t.decide("recommend_certificate_renewal", depends_on=[new])
assert check_invariant(t.finish()) == []          # accountable
print(explain_claim(t, new.id).render())          # why the agent believes it
```

## The experiment (`examples/certificate/`)

Five paired traces — one correct execution, one with a single injected failure —
across the failure taxonomy. Each failure is localized by a *different* part of the
representation, while the operational projection of the same run often can't tell it
from a correct run (same tool calls, sometimes the same final action):

| Case | Failure | Localized by |
|---|---|---|
| **F1** | required evidence never retrieved | `check_invariant` → ungrounded active claim |
| **F3** | contradictory evidence ignored | `find_anomalies` → undetected contradiction |
| **F4** | stale record preferred over live | `explain_claim` → resolution chose older evidence |
| **F5** | new evidence seen, state not updated | `check_invariant` → decision on a disputed claim |
| **F6** | decision depends on the superseded claim | `check_invariant` → decision on a superseded claim |

F6 is the sharpest: the operational trace shows the *correct* final action, yet the
decision was justified by a stale claim — visible only in the state lineage.

## The four provenance queries

```python
explain_claim(trace, claim_id)   # why is this claim active — support, derivation, what it superseded
active_state(trace)              # the believed state now (active claims, by slot)
downstream(trace, claim_id)      # what depends on this claim (derived claims + decisions)
unresolved_conflicts(trace)      # open contradictions (disputed claims / unresolved conflicts)
```

## Scope

v0.1 is intentionally small: the semantic model, the invariant validator, the four
queries, a semantic diff, and the paired experiment. **Deferred on purpose:** JSONL
storage, a general graph engine, a CLI, an HTML viewer, framework adapters, and
counterfactual replay. Reuse *ideas* from AgentTrace, not its product shell — validate
the representation before building infrastructure around it. See [DESIGN.md](DESIGN.md).

## Status

**Research prototype.** Model, invariant, queries, diff, and the 5-case experiment
work and are tested (`pytest`, 15 tests). The open research question is H1: *does
explicit state provenance localize failures better than a conventional operational
trace?* — this repo is built to test that, not to assume it.
