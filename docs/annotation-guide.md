# Annotation Guide

How to turn a real operational trace into a StateGraph run you can `inspect` and
`explain`. The work is deliberately split: a tool extracts observations mechanically, and
a human authors the semantic layer explicitly.

```text
raw trace ──annotate──▶ extracted observations ──you──▶ StateGraph run ──▶ inspect / explain
```

## 1. Import & extract (`annotate`)

```bash
stategraph annotate corpus/openhands/deploy-timeout/trace.json \
  -o corpus/openhands/deploy-timeout/observations.yaml
```

`annotate` picks a source adapter (auto-detected, or `--source <name>`), reshapes the
trace into generic events, and writes a skeleton run: **observations only**, with
`claims: []` and `decisions: []`. Nothing is inferred. If the wrong observations come
through, fix the adapter — never paper over it in the annotation.

## 2. Author the semantic layer (the human step)

Open the skeleton and add the two things a machine must not guess:

**Claims** — the propositions the agent actually held, as `subject · predicate · value`,
each `supported_by` the observations that ground it. When a belief changes, add a new
claim that `supersedes:` the old one (the loader marks the old one superseded).

```yaml
claims:
  - id: C1
    subject: config.http.request_timeout
    predicate: value
    value: 30
    supported_by: [O2]
  - id: C2
    subject: config.http.request_timeout
    predicate: value
    value: 60
    supported_by: [O5]
    supersedes: C1
```

**Decisions** — the actions the agent took, and the claims each one *actually* depended
on (`depends_on`). This is the crux: record the belief the decision **used**, even if a
newer one existed. That mismatch is the bug StateGraph exists to surface.

```yaml
decisions:
  - id: D1
    action: Recommend raising request_timeout from 30s to 45s
    depends_on: [C1]      # the finish reasoned from the stale 30s reading, not C2
```

### The one rule (the invariant)

Every decision references the claims that justify it; every active claim traces back to
an observation or an explicitly declared assumption. Author to that invariant — the
warnings are exactly its violations.

### What *not* to do

- Don't invent observations the trace doesn't contain. Add an explicit assumption
  observation instead (`source: agent`, note it as an assumption).
- Don't "fix" the agent by pointing `depends_on` at the claim it *should* have used.
  Annotate what happened; let `inspect` flag the gap.
- Don't auto-derive claims from text. The explicit layer is the product.

## 3. Inspect & explain

```bash
stategraph inspect  annotations/coding/deploy-timeout.yaml
stategraph explain  annotations/coding/deploy-timeout.yaml D1
```

`inspect` shows current vs. superseded state and warns when a decision depends on
superseded state. `explain` walks one decision's dependency chain and names the
observation that superseded it.

## 4. File it

- Raw trace + observations → `corpus/<source>/<case>/` with a `README.md` recording
  provenance (captured vs. schema-faithful).
- The completed run → `annotations/<domain>/<case>.yaml`.
- If it demonstrates a distinct failure pattern, add it to
  [`bug-taxonomy.md`](bug-taxonomy.md).

## Node vocabulary (reference)

| Node | Meaning |
|---|---|
| **Observation** (evidence) | something observed — a tool result, a user statement, or an explicit assumption |
| **Claim** | a proposition, `subject · predicate · value`, with a lifecycle status |
| **Decision** | an action depending on one or more claims |
| **Transition** | an explicit claim→claim change (usually implied by `supersedes:`) |
| **Conflict** | contradictory claims about one subject, and how they resolved |

Claim lifecycle: `candidate · active · disputed · superseded · rejected · unknown`.
