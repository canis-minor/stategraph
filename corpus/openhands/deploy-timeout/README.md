# openhands / deploy-timeout

An OpenHands coding session: the agent investigates why the checkout service's staging
deploys time out, reads `config/app.yaml`, and recommends a fix.

## Provenance

- **Source:** OpenHands (raw trajectory — the `action`/`observation` event format the
  *Download Trajectory* button and the evaluation pipelines emit).
- **Class:** schema-faithful (see [`../../README.md`](../../README.md#provenance--honesty)).
  Authored in OpenHands' exact serialized event schema
  ([`frontend/src/types/core/{base,actions,observations}.ts`](https://github.com/All-Hands-AI/OpenHands/tree/main/frontend/src/types/core))
  to capture a specific stale-belief failure. A captured trajectory in this same format
  imports through the `openhands` adapter unchanged.

## Files

- `trace.json` — the raw OpenHands trajectory (11 events).
- `observations.yaml` — `stategraph annotate trace.json` output. Six observations,
  **nothing inferred**.

## Reproduce

```bash
stategraph annotate corpus/openhands/deploy-timeout/trace.json \
  -o corpus/openhands/deploy-timeout/observations.yaml
```

## The semantic bug

Every command in the trace **succeeds**; operationally the run looks clean. But:

- event 3 — agent reads `request_timeout: 30`
- event 9 — agent re-reads the file; it is now `request_timeout: 60` (ops changed it)
- event 11 (`finish`) — recommends *"raise request_timeout from 30s to 45s"*, reasoning
  from the **superseded** 30s reading.

The completed semantic annotation is
[`annotations/coding/deploy-timeout.yaml`](../../../annotations/coding/deploy-timeout.yaml).
Run `stategraph inspect` on it and the stale dependency is flagged — a
**stale-belief / superseded-dependency** case in the
[Bug Zoo](../../../docs/bug-taxonomy.md).
