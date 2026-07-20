> This repository is part of the **[Reliable Long-Running Agents (RLRA)](https://github.com/canis-minor)** research initiative.

# StateGraph

**A semantic debugger for long-running AI agents.**

![status: research prototype](https://img.shields.io/badge/status-research%20prototype-orange)

StateGraph helps you understand **why an agent made a decision** — even when the
execution trace looks completely correct.

## The problem

An agent can produce the right output while reasoning from an outdated or unsupported
belief. Execution traces show **what happened** — the tool calls, the retries, the final
answer. They don't show **why the decision was justified**. So when a run looks fine but
the reasoning was wrong, the trace can't help you.

```text
                Agent Run
                     │
        ┌────────────┴────────────┐
        │                         │
 Operational Trace         Semantic State
        │                         │
  What happened?          Why is it believed?
        │                         │
    AgentTrace              StateGraph
```

## Two commands

```bash
stategraph inspect run.yaml     # what does the agent believe now — and what became obsolete?
stategraph explain run.yaml D1  # why does this decision exist — and is it still valid?
```

## Debug a semantic failure

An agent recommends renewing a certificate. The action is reasonable and the execution
trace is clean — but `inspect` shows the belief it acted on is already stale:

```text
$ stategraph inspect examples/certificate.yaml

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

`explain` pins the exact decision and says what to do about it:

```text
$ stategraph explain examples/certificate.yaml D1

Reasoning
  Decision D1 depends on a semantic state that has already been superseded.

Recommendation
  Review whether the decision should instead depend on the newer observation (O2).
```

The final action looked correct. The *reason* behind it was stale — and only the
semantic view makes that visible.

## When should I use StateGraph?

Use StateGraph if:

- ✓ your agent runs for minutes, hours, or days
- ✓ you need to understand *why* a decision exists
- ✓ you suspect stale or unsupported beliefs
- ✓ execution traces alone aren't enough

Reach for a sibling instead if you need to capture execution
([AgentTrace](https://github.com/canis-minor/agenttrace)), store memory
([TypedMem](https://github.com/canis-minor/typedmem)), or benchmark representations
([ReliAgent-Bench](https://github.com/canis-minor/reliagent-bench)).

## Quick start

```bash
pip install -e '.[dev]'
stategraph inspect examples/certificate.yaml
stategraph explain examples/certificate.yaml D1
pytest -q
```

A run is a small YAML/JSON file of observations, claims, and decisions — see
[`examples/certificate.yaml`](examples/certificate.yaml). Use it as a library too:

```python
from stategraph import load_run, inspect_text, explain_decision_text

run = load_run("examples/certificate.yaml")
print(inspect_text(run))
print(explain_decision_text(run, "D1"))
```

## How it works

```text
run.yaml → loader → resolve state & provenance → inspector / explainer → terminal
```

The loader reads the run; queries resolve the active belief state and each decision's
provenance; `inspect` and `explain` render it. No graph engine, no web UI, no LLM.
StateGraph consumes an **explicit** run — it does not infer beliefs from raw text, which
keeps it honest and keeps any benchmark that uses it neutral.

> **The invariant everything serves:** every decision must reference the *active* claims
> that justify it, and every active claim must trace back to evidence or an explicitly
> declared assumption. The warnings above are exactly its violations.

## StateGraph vs. AgentTrace

> **Boundary.** StateGraph models semantic provenance and decision justification. It is
> not an execution tracing system or a benchmark.

[AgentTrace](https://github.com/canis-minor/agenttrace) records **operational** execution
(tool calls, retries, latency). StateGraph records the **semantic** state lineage
(beliefs, evidence, decisions). They stay independent — StateGraph does not import
AgentTrace and keeps its own record model; a future one-way bridge may turn AgentTrace
events into *candidate* evidence, never auto-accepted claims. AgentTrace makes execution
**observable**; StateGraph makes state changes **accountable**.

## The model

A run is built from five node types:

| Node | Meaning |
|---|---|
| **Evidence** | something observed — a tool result, a user statement, or an explicit assumption |
| **Claim** | a proposition, held as `active` / `disputed` / `superseded` / `rejected` / `unknown` |
| **Transition** | an explicit change from one claim to another, with its trigger |
| **Decision** | an action that depends on one or more claims |
| **Conflict** | contradictory claims about one subject, and how they resolved |

## Experiment

The sharpest evidence for semantic provenance is the case above (**F6**): the execution
trace shows the *correct* final action, yet the decision was justified by a superseded
claim — invisible operationally. Four more failure classes (F1/F3/F4/F5), each localized
by a different part of the representation, are in [`docs/experiments.md`](docs/experiments.md)
(`python examples/certificate/experiment.py`). The neutral, cross-representation version
lives in [ReliAgent-Bench](https://github.com/canis-minor/reliagent-bench) — StateGraph
doesn't grade itself.

## Roadmap

The product loop is **inspect → explain → user feedback → next feature** — not a fixed
pipeline. Candidates like `diff` (what changed) and `timeline` (when did it change) wait
on real feedback. Every feature must answer one question: *does this help an engineer
understand an agent's semantic state better than yesterday?* If it's "kind of neat," it
doesn't ship.

## Status & research

**Research prototype**, tested (`pytest`, 26 tests). The thesis, design, and open research
question — *does semantic provenance localize failures better than an operational trace?*
— are in [DESIGN.md](DESIGN.md).
