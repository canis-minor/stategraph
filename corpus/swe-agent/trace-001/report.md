# Experimental Report — swe-agent/trace-001

Milestone **v0.5.1 M1.1 — Captured Trace Validation**. The first genuinely *captured*
public trajectory processed end-to-end through StateGraph.

## Trace

| | |
|---|---|
| **Source** | [SWE-agent](https://github.com/SWE-agent/SWE-agent) `@3ea751c`, `pydicom__pydicom-1458.traj` |
| **License** | MIT |
| **Provenance class** | captured (byte-for-byte; `sha256 f081b13…`, see [`metadata.yaml`](metadata.yaml)) |
| **Domain** | software engineering — a real SWE-bench task (make `PixelRepresentation` optional in pydicom's NumPy handler) |
| **Length** | 12 trajectory steps · 26 history messages · `exit_status: submitted` |

## Extraction

`stategraph annotate` via the `swe-agent` adapter — a **pure reshape, no semantic
inference**.

- **Observations extracted: 12** — the task statement (1) + every non-empty step
  observation (11): file views, a reproduction traceback, a `find_file` result, three
  syntax-error messages, the successful re-run, and the submitted diff.
- **Events ignored** — agent `thought` (reasoning), agent `action` (the command *issued*,
  not a result), step `state`/`response` bookkeeping, the system prompt and the
  demonstration (run setup), and one empty observation (`rm` produced no output).
- **Unknown event types** — none. Every trajectory step and history message fell into a
  known category (observation, task, or ignored-by-design).

## Semantic Annotation

**Present** — [`annotation/pydicom-1458.yaml`](annotation/pydicom-1458.yaml). It models the
agent's actual reasoning: belief *"PixelRepresentation requirement causes the bug"* (from
the issue + reproduction) → superseded by *"fixed"* (edit applied + reproduction passes) →
submit decision depends on the fixed belief.

## Findings

**No semantic failure identified.** A valid negative result (design doc Outcome C).

The trajectory is semantically *sound*: the submit decision rests on a **current,
well-supported** belief (the fix, verified by re-running the reproduction — O11 "Result:
True"). `stategraph inspect` reports **zero warnings**, and that is the correct outcome —
a clean trace should read as clean.

The run's real difficulty — three consecutive failed edits (O7–O9, unmatched
brackets/parens) — is an **operational** failure: surfaced by the tool and corrected
in-trace, fully visible in the operational log. It is exactly *not* the hidden,
operationally-invisible semantic fault StateGraph exists to localize. **No failure was
invented** to make StateGraph look useful.

## Research questions

- **RQ1 — process captured trajectories without modifying the semantic model?** Yes. A new
  adapter was added; the model, loader, `inspect`, and `explain` were untouched and ran
  unchanged.
- **RQ2 — what proportion of operational events become useful semantic observations?**
  Of 12 trajectory steps, 12 observations were surfaced (task + 11 outputs); but of the
  *full* event stream (24 non-setup history turns + thoughts + actions + states), only the
  observed outputs and the task carried semantic signal — roughly half of the raw turns.
  Much extracted text is also boilerplate-heavy (O1 carries the interface manual; O6/O10
  are large file dumps), so *useful* signal is lower than raw observation count suggests.
- **RQ3 — which event types consistently contain semantic information?** Tool **outputs**
  (command results, tracebacks, test outcomes, diffs) and the **task statement**. Agent
  thoughts and actions did not — they are the agent's *process*, not its *observations*.
- **RQ4 — how much human annotation is required after extraction?** Low here: two claims
  and one decision captured the entire semantic arc. The cost was *judgment*, not volume —
  deciding the run was clean took more effort than writing it down.

## Exit-criteria check (M1.1)

- ✅ A genuine public trajectory processed end-to-end (`annotate → inspect → explain`).
- ✅ Provenance fully documented ([`metadata.yaml`](metadata.yaml): URL, repo, commit,
  license, checksum, retrieval date).
- ✅ captured / schema-faithful / synthetic kept explicit and unmixed.
- ✅ Existing workflow ran without architectural change — only a new adapter was added.

## Takeaway

Outcome C, cleanly: the architecture generalizes to captured coding-agent traces, and
those traces carry little *semantic-debugging* signal. This motivates collecting other
domains (calendar, shopping, customer support) where beliefs go stale and contradictions
are ignored — the failure modes coding agents rarely exhibit.
