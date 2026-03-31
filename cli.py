#!/usr/bin/env python3
"""
blasphemous-blade CLI

Usage:
  python cli.py evaluate <transcript1> [transcript2 ...]
  python cli.py evaluate <transcript1> --no-dynamic
  python cli.py --serve [--port 5000]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from ingestion import load_transcript
from parser import segment_phases
from parser.segmenter import phase_breakdown
from security import sanitize_transcript
from security.sanitizer import total_penalty
from evaluator import score_structured, score_dynamic
from models import EvaluationResult
from output import format_result, format_comparison
from output.formatter import build_summary, to_json


def evaluate(paths: list[str], use_dynamic: bool = True) -> list[EvaluationResult]:
    results = []
    for path in paths:
        print(f"  → Loading: {path}", file=sys.stderr)
        transcript = load_transcript(path)
        transcript = segment_phases(transcript)
        clean_transcript, flags = sanitize_transcript(transcript)
        penalty = total_penalty(flags)

        structured_metrics = score_structured(clean_transcript)
        structured_score = sum(m.score for m in structured_metrics)

        dynamic_metric = None
        raw_dynamic = None
        dynamic_score = 0.0
        dynamic_available = False

        if use_dynamic:
            dynamic_metric, raw_dynamic = score_dynamic(clean_transcript)
            dynamic_score = dynamic_metric.score
            dynamic_available = dynamic_metric.confidence > 0

        all_metrics = structured_metrics + ([dynamic_metric] if dynamic_metric else [])
        total = max(0.0, structured_score + dynamic_score - penalty)

        result = EvaluationResult(
            transcript_source=path,
            total_score=round(total, 2),
            structured_score=round(structured_score, 2),
            dynamic_score=round(dynamic_score, 2),
            penalty=round(penalty, 2),
            metrics=all_metrics,
            security_flags=flags,
            phase_breakdown=phase_breakdown(clean_transcript),
            dynamic_available=dynamic_available,
            raw_dynamic_response=raw_dynamic,
        )
        result.summary = build_summary(result)
        results.append(result)
        print(f"  ✓ {Path(path).name}: {result.total_score:.1f}/100 — {result.summary[:80]}...", file=sys.stderr)

    return results


def main():
    parser = argparse.ArgumentParser(
        prog="blasphemous-blade",
        description="AI workflow evaluator for coding transcripts",
    )
    sub = parser.add_subparsers(dest="command")

    eval_cmd = sub.add_parser("evaluate", help="Evaluate one or more transcripts")
    eval_cmd.add_argument("transcripts", nargs="+", help="Paths to transcript files")
    eval_cmd.add_argument("--no-dynamic", action="store_true", help="Skip dynamic AI evaluation")
    eval_cmd.add_argument("--output", choices=["json", "summary"], default="json", help="Output format")
    eval_cmd.add_argument("--out-file", help="Write output to file instead of stdout")

    serve_cmd = sub.add_parser("serve", help="Start the web server")
    serve_cmd.add_argument("--port", type=int, default=5000)
    serve_cmd.add_argument("--host", default="127.0.0.1")

    args = parser.parse_args()

    if args.command == "evaluate":
        print("blasphemous-blade | AI Workflow Evaluator", file=sys.stderr)
        results = evaluate(args.transcripts, use_dynamic=not args.no_dynamic)

        if len(results) == 1:
            output = to_json(results[0]) if args.output == "json" else results[0].summary
        else:
            comparison = format_comparison(results)
            output = json.dumps(comparison, indent=2) if args.output == "json" else "\n".join(r.summary for r in results)

        if args.out_file:
            Path(args.out_file).write_text(output, encoding="utf-8")
            print(f"Output written to {args.out_file}", file=sys.stderr)
        else:
            print(output)

    elif args.command == "serve":
        from server import create_app
        app = create_app()
        print(f"Starting server on http://{args.host}:{args.port}", file=sys.stderr)
        app.run(host=args.host, port=args.port, debug=False)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
