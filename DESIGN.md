# StateGraph — design of record (v0.1)

## Thesis

> Agent behavior becomes more explainable when state transitions and their evidence
> are represented explicitly rather than reconstructed from raw execution logs.

Three research questions this repo exists to *falsify*, not demonstrate:

- **RQ1 / H1** — does explicit state provenance reduce the effort to localize an
  incorrect decision, vs. a conventional operational trace?
- **RQ2** — can provenance distinguish failures of retrieval / interpretation /
  conflict-resolution / state-update / decision-logic?
- **RQ3** — is state divergence a lower-noise basis for comparing two runs than raw
  event diffs?

## The one invariant (§31, the north star)

Every decision must reference the **active** claims that justify it, and every active
claim must trace back to **evidence or an explicitly declared assumption**. Any feature
that does not help enforce or test this invariant is deferred. `validation.check_invariant`
*is* the product; the queries and the diff exist to make violations legible.

## Relationship to AgentTrace (decided constraints)

AgentTrace = operational record; StateGraph = semantic record. Kept separate because
the core experiment **compares the two representations**, so both must stand alone.

1. StateGraph does not import AgentTrace (no required dependency).
2. Shared conventions, not a shared core package — yet.
3. StateGraph defines its **own** minimal record model; it does not reuse `TraceEvent`.
4. A future bridge maps AgentTrace events → **candidate** evidence, never auto-accepted claims.
5. Evaluation compares the representations, not their viewers or query APIs.

## Model (five node types)

`Evidence` (a tool result / user statement / assumption) · `Claim` (subject·predicate·
value + lifecycle status) · `Transition` (explicit claim→claim change + trigger +
resolution) · `Decision` (action depending on claims) · `Conflict` (contradictory
claims + resolution). No separate `Inference` node in v0.1 — derivation lives in a
claim's `derived_from` (claims) + `supported_by` (evidence).

Claim lifecycle: `candidate · active · disputed · superseded · rejected · unknown`.
The distinction is the point: agents tend to treat every retrieved statement as
immediately true; StateGraph forces acceptance/rejection to be explicit.

## Failure taxonomy (§17) and how each is localized

`F1` evidence acquisition · `F2` interpretation · `F3` conflict detection · `F4`
conflict resolution · `F5` state transition · `F6` dependency · `F7` action. The v0.1
experiment covers F1/F3/F4/F5/F6, each surfaced by a different mechanism (see the
README table). F4 is deliberately *not* an invariant violation — a wrongly-resolved
conflict is still structurally accountable; its tell is the resolution strategy, which
`explain_claim` exposes. This is a useful honesty check on the invariant's reach.

## Scope: what v0.1 is NOT

Deferred until the representation proves itself: JSONL storage & a general graph
engine, a CLI, an HTML viewer, framework adapters (Level-2 instrumentation), inferred
instrumentation (Level-3), counterfactual replay, and the full 20–30 case benchmark.
v0.1 is Level-1 (explicit) instrumentation only — the burden of that explicitness is
itself one of the things the research is meant to measure (H4: fully explicit
instrumentation may be too costly for normal use).

## Milestones

- **M0 Representation** — a hand-authored trace can explain why a decision occurred. ✅
- **M1 Queryability** — locate any active claim's provenance without reading the log. ✅ (four queries)
- **M2 Semantic diff** — identify the earliest meaningful state divergence. ✅ (`compare`)
- **M3 Evaluation** — the paired experiment produces evidence for/against H1. ✅ (first pass; 5 cases)
- **M4 Integration** — instrument one real workflow / TypedMem without unusable complexity. ⬜

## Open questions carried forward

Confidence on claims vs. edges; supersession vs. contradiction boundary; how cheaply
dependencies can be captured on real agents; whether semantic diff stays stable across
models/prompts; whether provenance improves agent *correctness* or only human debugging.
