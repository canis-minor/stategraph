"""The ``stategraph`` command.

    stategraph annotate trace.json       # operational trace -> candidate observations
    stategraph inspect run.yaml          # a semantic summary of the whole run
    stategraph explain run.yaml D1       # why one decision exists

``diff`` is reserved for future work (the library function ``compare`` already exists;
only the CLI surface is deferred).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .adapters import adapter_names, detect_source
from .annotator import annotate, render_candidates
from .explainer import UnknownDecision, explain_decision_text
from .inspector import inspect_text
from .loader import load_run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stategraph", description="Inspect semantic runs.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_annotate = sub.add_parser("annotate", help="extract candidate observations from an operational trace")
    p_annotate.add_argument("trace", type=Path, help="an operational trace (.json/.jsonl)")
    p_annotate.add_argument("-o", "--out", type=Path, help="write a run skeleton (.yaml) to complete")
    p_annotate.add_argument(
        "-s", "--source", default="auto", choices=["auto", *adapter_names()],
        help="trace format (default: auto-detect)",
    )

    p_inspect = sub.add_parser("inspect", help="print a semantic summary of a run")
    p_inspect.add_argument("run", type=Path, help="a StateGraph run file (.yaml/.json)")

    p_explain = sub.add_parser("explain", help="explain why one decision exists")
    p_explain.add_argument("run", type=Path, help="a StateGraph run file (.yaml/.json)")
    p_explain.add_argument("decision_id", help="the decision to explain, e.g. D1")

    # Reserved for future work — recognized so the surface is discoverable.
    sub.add_parser("diff", help="(reserved) semantic changes between two runs")

    args = parser.parse_args(argv)

    if args.cmd == "annotate":
        if not args.trace.exists():
            print(f"no such file: {args.trace}", file=sys.stderr)
            return 1
        matched = detect_source(args.trace, args.source)
        cands, skeleton = annotate(args.trace, source=args.source)
        print(f"Source: {matched} adapter\n")
        print(render_candidates(cands))
        if args.out:
            args.out.write_text(skeleton, encoding="utf-8")
            print(f"\nWrote run skeleton to {args.out} (add claims + decisions, then `stategraph inspect {args.out}`).")
        return 0

    if args.cmd == "inspect":
        if not args.run.exists():
            print(f"no such file: {args.run}", file=sys.stderr)
            return 1
        print(inspect_text(load_run(args.run)))
        return 0

    if args.cmd == "explain":
        if not args.run.exists():
            print(f"no such file: {args.run}", file=sys.stderr)
            return 1
        trace = load_run(args.run)
        try:
            print(explain_decision_text(trace, args.decision_id))
        except UnknownDecision:
            known = ", ".join(trace.decisions) or "(none)"
            print(f"no decision '{args.decision_id}' in {args.run}; known: {known}", file=sys.stderr)
            return 1
        return 0

    if args.cmd == "diff":
        print("`stategraph diff` is reserved for future work.", file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
