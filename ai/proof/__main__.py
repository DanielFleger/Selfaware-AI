"""CLI entry point for `ai.proof` (#441 post-match fault detector & #426 A/B branch-point replayer).

Usage:
    python -m ai.proof faults <recording_or_match_path> [--seat N] [--top 10] [--json]
    python -m ai.proof compare <recording_path> --tick T --old <spec> --new <spec> [--seat N] [--json]
"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from ai.proof.faults import detect_faults, format_json, format_markdown
from ai.proof.recording import load_recording
from ai.proof.variant import (
    compare_at_tick,
    format_comparison_json,
    format_comparison_markdown,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m ai.proof",
        description="Post-match fault detector (#441) and branch-point A/B replayer (#426).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_faults = sub.add_parser(
        "faults", help="Detect and rank expensive post-match mistakes (#441)."
    )
    p_faults.add_argument(
        "path", help="Path to lives .jsonl[.gz], match .jsonl[.gz], eye.json, or ucp3.log."
    )
    p_faults.add_argument(
        "--seat", type=int, default=None, help="Player seat to analyze (auto-detected if omitted)."
    )
    p_faults.add_argument(
        "--top", type=int, default=10, help="Maximum findings to output (default: 10)."
    )
    p_faults.add_argument(
        "--record", default=None, help="Optional companion match record .jsonl[.gz]."
    )
    p_faults.add_argument("--log", default=None, help="Optional companion ucp3.log file.")
    p_faults.add_argument(
        "--json", dest="as_json", action="store_true", help="Emit JSON instead of Markdown."
    )

    p_cmp = sub.add_parser(
        "compare", help="Compare OLD vs NEW policy decisions at exact tick T (#426)."
    )
    p_cmp.add_argument("path", help="Path to lives .jsonl[.gz], match .jsonl[.gz], or eye.json.")
    p_cmp.add_argument(
        "--tick", type=int, required=True, help="Exact game tick T for branch-point comparison."
    )
    p_cmp.add_argument("--old", required=True, help="OLD policy preset or 'module:callable'.")
    p_cmp.add_argument("--new", required=True, help="NEW policy preset or 'module:callable'.")
    p_cmp.add_argument(
        "--seat", type=int, default=None, help="Player seat to evaluate (auto-detected if omitted)."
    )
    p_cmp.add_argument(
        "--json", dest="as_json", action="store_true", help="Emit JSON instead of Markdown."
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "faults":
        trace = load_recording(args.path, record_path=args.record, log_path=args.log)
        findings = detect_faults(trace, seat=args.seat, top=args.top)
        out = (
            format_json(findings, trace, seat=args.seat)
            if args.as_json
            else format_markdown(findings, trace, seat=args.seat)
        )
        sys.stdout.write(out)
        return 0

    if args.command == "compare":
        comp = compare_at_tick(
            args.path,
            args.tick,
            args.old,
            args.new,
            seat=args.seat,
        )
        out = format_comparison_json(comp) if args.as_json else format_comparison_markdown(comp)
        sys.stdout.write(out)
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
