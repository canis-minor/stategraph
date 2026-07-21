# The StateGraph Corpus

> Status: v0.5 (Real Agent Trace Initiative) — first source live.

## Why

StateGraph has a usable product loop: `annotate → inspect → explain`. The open question
is no longer *what feature next* — it's **whether semantic debugging holds up on real
agent traces**. Hand-built examples can't answer that. So the next phase builds data:
the first public collection of real operational traces paired with explicit semantic
annotations.

Data is now more valuable than more commands (design doc v0.5, Principle 3).

## What's in it

- **`corpus/<source>/`** — raw operational traces, grouped by the tracing system that
  produced them, each with its mechanically-extracted observations.
- **`annotations/<domain>/`** — the human-authored semantic layer: observations plus the
  claims and decisions read out of them (a loadable StateGraph run).
- **`docs/bug-taxonomy.md`** — the Bug Zoo: semantic failure patterns, each reproducible
  from a real trace.

See [`../corpus/README.md`](../corpus/README.md) for the exact layout.

## Importing a trace (the adapter layer)

A source's own trace format is turned into StateGraph's **generic events** by an
*adapter*. An adapter renames and flattens fields — it performs **no semantic reasoning**
and invents no claims, decisions, or contradictions. That is the same discipline
`annotate` has always had, now extended to arbitrary sources.

```text
raw source trace ──[adapter: pure reshape]──▶ generic events ──[build_candidates]──▶ observations
```

```bash
stategraph annotate trace.json                 # auto-detect the format
stategraph annotate trace.json --source openhands
```

| Adapter | Recognizes |
|---|---|
| `generic` | `{"events": [...]}`, a bare JSON list, or JSONL — StateGraph's native shape |
| `openhands` | OpenHands trajectory: `action`/`args` and `observation`/`content`/`extras` events |
| `swe-agent` | SWE-agent `.traj`: a `trajectory` of `thought`/`action`/`observation` steps + a `history` |

Auto-detection tries the specific adapters first and falls back to `generic`. Adding a
source is adding one `Adapter` in `src/stategraph/adapters/` — a `detect` predicate and a
`to_events` reshaper. Nothing else in the pipeline changes.

### What an adapter keeps vs. drops

An adapter maps each source event to a generic `type`. Only observation-bearing events
(`observation` / `user_input` / `agent_output` **with** content) survive the
observations-only filter. Tool *invocations*, agent-internal reasoning, and control
events are emitted as non-candidates and dropped. For OpenHands specifically:

| OpenHands event | Kept as | Why |
|---|---|---|
| user `message` action | observation (user input) | what the user told the agent |
| environment `run`/`read`/`browse`/`mcp`/`edit` observation | observation | what the agent saw |
| agent `message` / `finish` action | observation (agent output) | the agent's stated output |
| `run`/`read`/`edit`/... **action** | dropped | a request to act, not a result |
| `think`, `agent_state_changed`, `system`, `error` | dropped | internal / control / already skipped |

## Milestones (v0.5)

- **M1 — Real Trace Import.** Generic JSON/JSONL + the first real source adapter
  (OpenHands). ✅ first case: `openhands/deploy-timeout` (schema-faithful).
- **M1.1 — Captured Trace Validation.** A genuinely *captured* public trajectory processed
  end-to-end, with full provenance, semantic model unchanged. ✅ `swe-agent/trace-001`
  (a real SWE-bench pydicom run; finding: *no semantic failure identified* — a valid
  negative result, see its [report](../corpus/swe-agent/trace-001/report.md)).
- **M2 — Semantic Annotation.** ~10 annotated traces across domains (calendar, shopping,
  software engineering, customer support). ⬜ (1 so far)
- **M3 — Bug Zoo.** ~20 documented semantic-failure cases, each from a real trace. ⬜
  (see [`bug-taxonomy.md`](bug-taxonomy.md))
- **M4 — Corpus v0.1.** Public release: raw traces + observations + annotations +
  expected findings, as a shared evaluation dataset. ⬜

## Relationship to ReliAgent-Bench

The corpus provides real, annotated semantic runs. [ReliAgent-Bench](https://github.com/canis-minor/reliagent-bench)
is the neutral framework that *evaluates* representations. The corpus supplies data; the
benchmark supplies scoring. StateGraph does not grade itself.
