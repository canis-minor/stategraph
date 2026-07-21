# The Semantic Bug Zoo

A catalog of **semantic** failure patterns — bugs in what an agent *believed* and how it
*justified* a decision, not in whether a tool call succeeded. Each entry is meant to be
reproducible from a real trace in the [corpus](../corpus/README.md).

The corpus grows around these patterns, not around size: a new trace earns its place by
teaching a failure mode the raw operational log can't show.

## Why a taxonomy

An operational trace answers *what happened*. These bugs are invisible there — every step
succeeds. They live in the semantic layer: a belief went stale, a contradiction was
ignored, a decision rested on nothing. StateGraph's value is measured by how well its
representation **localizes** each one.

## Map to the failure taxonomy

The design doc's failure classes (DESIGN.md §17) name *where* in the representation each
bug shows up:

| Class | Failure of | Localized by |
|---|---|---|
| F1 | evidence acquisition | a missing supporting observation |
| F2 | interpretation | a claim its observation doesn't support |
| F3 | conflict detection | contradictory observations, no `disputed` claim |
| F4 | conflict resolution | a resolution strategy that picked wrong |
| F5 | state transition | a supersession that didn't happen (or happened wrong) |
| F6 | dependency | a decision depending on superseded/inactive state |
| F7 | action | a decision inconsistent with its own active claims |

## Cases

### 🟢 stale belief / superseded dependency  (F6)

A decision is justified by a claim that a later observation already superseded. Every tool
call succeeds; the final action even looks reasonable — but it rests on a value that
changed underneath it.

- **Trace:** [`corpus/openhands/deploy-timeout`](../corpus/openhands/deploy-timeout/README.md) (OpenHands)
- **Annotation:** [`annotations/coding/deploy-timeout.yaml`](../annotations/coding/deploy-timeout.yaml)
- **Tell:** `inspect` → *"Decision D1 depends on superseded state."*
- **Reproduce:** `stategraph inspect annotations/coding/deploy-timeout.yaml`

This is the sharpest case for semantic provenance: the operational trace shows a clean run
and a plausible recommendation; only the state lineage shows the recommendation reasoned
from a superseded reading.

### ⚪ no semantic failure  (negative result)

Not every real trace hides a semantic bug — and the corpus records that honestly rather
than inventing one. A clean trace is a data point about *where* semantic debugging pays
off.

- **Trace:** [`corpus/swe-agent/trace-001`](../corpus/swe-agent/trace-001/report.md)
  (SWE-agent, captured — a real SWE-bench pydicom fix)
- **Why clean:** the submit decision rested on a current, verified belief (the fix passed
  its reproduction). Its real trouble — three failed edits — was *operational* and visible
  in the log, not a hidden semantic fault.
- **Signal:** coding-agent traces tend to carry little semantic-debugging signal
  (design-doc Outcome C), which is why the Zoo needs calendar / shopping / support domains
  where beliefs actually go stale.

## Wanted (M3 targets)

Twenty documented cases is the M3 goal. Each needs a real trace and a reproducible tell.
Open slots, by pattern:

- **ignored contradiction** (F3) — two observations conflict; no claim is marked disputed.
- **unsupported decision** (F7) — a decision whose `depends_on` claims aren't active.
- **missing evidence** (F1) — an active claim with no supporting observation.
- **misinterpretation** (F2) — a claim whose value the cited observation doesn't state.
- **wrong conflict resolution** (F4) — a conflict resolved toward the weaker evidence.
- **incorrect state transition** (F5) — a supersession applied to the wrong claim/subject.
- **entity confusion** — one claim's observations actually describe two different subjects.
- **temporal inconsistency** — a claim supported by an observation that postdates the decision.

Contributions welcome — see the [annotation guide](annotation-guide.md).
