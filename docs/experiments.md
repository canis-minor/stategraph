# Experiment — semantic vs. operational failure localization

Five paired traces: one correct execution, and one with a single injected failure. Each
failure is localized by a *different* part of the semantic representation — while an
operational projection of the same run often can't tell it from a correct run (same tool
calls, sometimes the same final action).

Run it:

```bash
python examples/certificate/experiment.py
```

## The five cases

| Case | Failure | Localized by |
|---|---|---|
| **F1** | required evidence never retrieved | `check_invariant` → ungrounded active claim |
| **F3** | contradictory evidence ignored | `find_anomalies` → undetected contradiction |
| **F4** | stale record preferred over live | `explain_claim` → resolution chose older evidence |
| **F5** | new evidence seen, state not updated | `check_invariant` → decision on a disputed claim |
| **F6** | decision depends on the superseded claim | `check_invariant` → decision on a superseded claim |

## Three categories of finding

1. **Unsupported state (F1).** A belief with no grounding.
2. **Incorrect outcome, distinct causes (F3, F4, F5).** The outcome is wrong, but the
   *operational* trace can't say which semantic cause — ignored contradiction vs. stale
   resolution vs. un-updated state. Each needs a different fix.
3. **Correct outcome, invalid justification (F6).** The strongest separation: identical
   execution, identical final action — the only difference is the justification.
   Operational tracing can't distinguish the flawed run from the correct one; the
   semantic view exposes the invalid dependency.

## Scope & honesty

This is `n = 5`, synthetic, with explicitly-constructed representations and a single
ontology. It shows the representation *can* localize these failures. It does **not** yet
measure human debugging time, inter-annotator agreement, automatic extraction, or
comparison against alternative semantic representations.

The **neutral, cross-representation** version of this experiment (operational vs.
semantic, StateGraph as one candidate under evaluation) lives in
[ReliAgent-Bench](https://github.com/canis-minor/reliagent-bench) — StateGraph does not
grade itself. See also [`DESIGN.md`](../DESIGN.md) for the thesis and research questions,
and [`examples/certificate/`](../examples/certificate/) for the runnable traces.
