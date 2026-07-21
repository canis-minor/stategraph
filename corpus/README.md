# StateGraph Corpus

A growing collection of **real operational agent traces** paired with **explicit
semantic annotations**, for studying semantic debugging on real-world executions.

> Why a corpus and not more commands? StateGraph's hand-built examples prove the
> *concept*. They don't answer the question that matters next: **does semantic debugging
> stay useful on real agent traces?** Only real data answers that. (Design doc v0.5.)

## Layout

Captured cases (v0.5.1 onward) are **self-contained per trace** — raw input, extraction,
annotation, and complete provenance travel together:

```text
corpus/
  <source>/                 # grouped by the tracing system that produced the raw trace
    <case>/
      raw/                  # the raw trace, exactly as downloaded (byte-for-byte)
      observations/         # `stategraph annotate` output — observations only, nothing inferred
      annotation/           # the human-authored semantic layer (a loadable StateGraph run)
      metadata.yaml         # provenance: url, repo, commit, license, checksum, retrieval date
      report.md             # the experimental report (extraction, finding, research questions)
docs/
  corpus.md                 # what the corpus is and how import works
  annotation-guide.md       # how to turn a raw trace into a StateGraph run
  bug-taxonomy.md           # the semantic Bug Zoo — failure patterns, each from a real trace
```

The raw trace is neutral evidence; the observations are a mechanical extraction; the
annotation is an explicit, auditable interpretation. They stay in separate files on purpose.

> **Earlier layout.** The first case, `openhands/deploy-timeout` (v0.5,
> schema-faithful), predates this structure: its raw trace + `observations.yaml` sit
> directly in the case folder and its annotation lives under `annotations/coding/`. New
> captured cases use the self-contained layout above.

## The pipeline

```text
raw trace ──annotate──▶ extracted observations ──human annotation──▶ StateGraph run ──▶ inspect / explain
```

`annotate` reshapes a source's trace into candidate **observations** and stops. It never
invents claims, decisions, or contradictions — that boundary is the whole point (a
benchmark built on auto-inferred semantics would grade the inference, not the agent). See
[`docs/annotation-guide.md`](../docs/annotation-guide.md).

## Sources

| Source | Adapter | Status |
|---|---|---|
| SWE-agent | `swe-agent` | ✅ `trace-001` (captured) |
| OpenHands | `openhands` | ✅ `deploy-timeout` (schema-faithful) |
| generic JSON / JSONL | `generic` | ✅ built in |
| LangGraph | — | planned |
| OpenAI Agents SDK | — | planned |

Import any of them with `stategraph annotate <trace> --source <name>` (or let `auto`
detect the format).

## Provenance & honesty

Every case records where its trace came from in its own `README.md`. Two provenance
classes, always labeled:

- **captured** — exported from a real agent run (the trace format is authentic and
  unedited beyond redaction).
- **schema-faithful** — hand-authored in a real tool's exact serialization format to
  exercise a specific semantic failure, when a captured trace of that failure isn't
  publicly available. Used sparingly (design doc, Principle 1) and never mislabeled as
  captured.

## Contributing

Add a trace, add a semantic bug, or annotate an existing trace. A good contribution
teaches something about semantic reasoning — a failure pattern the raw trace hides. See
[`docs/annotation-guide.md`](../docs/annotation-guide.md) and
[`docs/bug-taxonomy.md`](../docs/bug-taxonomy.md).
