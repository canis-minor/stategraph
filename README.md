> This repository is part of the **[Reliable Long-Running Agents (RLRA)](https://github.com/canis-minor)** research initiative.

# StateGraph

**Semantic debugging for long-running AI agents.**

> **Boundary.** StateGraph models semantic provenance and decision justification. It is
> not an execution tracing system or a benchmark.

![status: research prototype](https://img.shields.io/badge/status-research%20prototype-orange)

An agent can take the **right action for the wrong reason** — deciding on a belief that
a newer observation already made obsolete. An execution trace won't catch it: the tool
calls succeeded and the answer looks fine. StateGraph makes the agent's **beliefs** and
the **reasons behind its decisions** inspectable, so you can find that class of bug.

**Two commands:**

```bash
stategraph inspect run.yaml       # what does the agent believe now — and what became obsolete?
stategraph explain run.yaml D1    # why does this decision exist — and is it still valid?
```

Under the hood it records what the agent *believed* (not what it executed): the
**claims** it held, the **evidence** behind them, how **conflicts** resolved, the
**transitions** its state went through, and which **decisions** each claim justified.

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
stategraph inspect examples/certificate.yaml    # semantic summary of the run (v0.2)
stategraph explain examples/certificate.yaml D1 # why one decision exists (v0.3)
pytest -q
```

## Semantic Inspector (v0.2)

`stategraph inspect <run>` reads a semantic run and answers, in one screen, *what is
believed now, why, what became obsolete, which decisions are affected, and what looks
wrong* — no graph, no web UI:

```text
$ stategraph inspect examples/certificate.yaml
Semantic Summary
================

Current State
  Certificate
    status: valid

Superseded Observations
  O1  (superseded by O2)
    Certificate expires tomorrow.

Affected Decisions
  D1  Recommend certificate renewal
    depends on: certificate.status = expiring  [superseded]

Warnings
  ⚠ Decision D1 depends on superseded state.
```

It consumes an **explicit** StateGraph run (claims + dependencies) — not a benchmark
case's neutral raw facts, which deliberately omit the semantics. That keeps StateGraph
from inferring (a non-goal) and keeps the benchmark neutral: to inspect a Semantic-Track
case, inspect a StateGraph *annotation* of it.

### Explain one decision (v0.3)

`stategraph explain <run> <decision>` answers *why does this decision exist?* — the
state it depends on, the observations behind it, whether any of it has been superseded,
the dependency chain, and what to do about it:

```text
$ stategraph explain examples/certificate.yaml D1
Decision

D1
Recommend certificate renewal
────────────────────────────────────────────
Current Supporting State

certificate.status = expiring   [superseded]
────────────────────────────────────────────
Superseded By

O2  (2026-07-02 14:00:00+00:00)
  Certificate renewed.
────────────────────────────────────────────
Reasoning

Decision D1 depends on a semantic state that has already been superseded.
────────────────────────────────────────────
Recommendation

Review whether the decision should instead depend on the newer observation (O2).
```

Reserved for later: `stategraph diff` (v0.4, semantic change between two runs — the
library function `compare` already exists) and `stategraph timeline` (v0.5). Since
StateGraph has no persistence, `explain` takes the run file plus the decision id.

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

Small on purpose: the semantic model, the invariant validator, the four queries, a
semantic diff, the paired experiment, and the terminal `inspect` (v0.2) / `explain`
(v0.3) commands. **Still deferred:** an HTML/web viewer, interactive graph
visualization, framework adapters, automatic extraction from AgentTrace, and
counterfactual replay. See [DESIGN.md](DESIGN.md).

## Roadmap

The product loop is **inspect → explain → user feedback → next feature** — *not* a fixed
pipeline. `inspect` (what's true) and `explain` (why) are the coherent MVP; the next
command is deliberately **not** pre-decided. Candidates like `diff` (what changed) and
`timeline` (when did it change) wait on real feedback — a feature ships when engineers
building agents ask for it, not because a roadmap listed it.

Every feature must answer one question: *does this help an engineer understand an
agent's semantic state better than they could yesterday?* If the honest answer is "it's
kind of neat," it doesn't ship.

## Status

**Research prototype.** Model, invariant, queries, diff, the 5-case experiment, and the
`stategraph inspect` / `stategraph explain` CLI work and are tested (`pytest`, 26 tests).
The open research question is H1: *does explicit state provenance localize failures
better than a conventional operational trace?* — this repo is built to test that, not to
assume it.
