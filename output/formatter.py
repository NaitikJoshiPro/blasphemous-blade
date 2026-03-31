"""
Output formatter — produces JSON, human-readable summary,
and a visualization-ready payload.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from typing import List, Optional

from models import EvaluationResult


def format_result(result: EvaluationResult) -> dict:
    """Return a structured dict ready for JSON serialisation."""
    metrics_out = [
        {
            "name": m.name,
            "score": m.score,
            "max_score": m.max_score,
            "percentage": round(m.score / m.max_score * 100, 1) if m.max_score else 0,
            "confidence": m.confidence,
            "reasoning": m.reasoning,
            "category": m.category,
        }
        for m in result.metrics
    ]

    flags_out = [
        {
            "type": f.type,
            "description": f.description,
            "penalty": f.penalty,
        }
        for f in result.security_flags
    ]

    return {
        "transcript": result.transcript_source,
        "scores": {
            "total": round(result.total_score, 2),
            "max": result.max_score,
            "percentage": round(result.total_score / result.max_score * 100, 1),
            "structured": round(result.structured_score, 2),
            "dynamic": round(result.dynamic_score, 2),
            "penalty": round(result.penalty, 2),
            "dynamic_available": result.dynamic_available,
        },
        "grade": _grade(result.total_score),
        "metrics": metrics_out,
        "security_flags": flags_out,
        "phase_breakdown": result.phase_breakdown,
        "summary": result.summary,
        "visualization": _viz_payload(result),
    }


def format_comparison(results: List[EvaluationResult]) -> dict:
    """Side-by-side comparison of multiple transcripts."""
    formatted = [format_result(r) for r in results]
    ranked = sorted(formatted, key=lambda x: x["scores"]["total"], reverse=True)

    return {
        "comparison": True,
        "count": len(results),
        "ranking": [
            {"rank": i + 1, "transcript": r["transcript"], "score": r["scores"]["total"]}
            for i, r in enumerate(ranked)
        ],
        "results": formatted,
    }


def to_json(result: EvaluationResult, indent: int = 2) -> str:
    return json.dumps(format_result(result), indent=indent)


def build_summary(result: EvaluationResult) -> str:
    """Human-readable paragraph summary."""
    pct = result.total_score / result.max_score * 100
    grade = _grade(result.total_score)
    dynamic_note = "" if result.dynamic_available else " (dynamic evaluation unavailable — structured score only)"

    top_metrics = sorted(result.metrics, key=lambda m: m.score / m.max_score, reverse=True)[:3]
    bottom_metrics = sorted(result.metrics, key=lambda m: m.score / m.max_score)[:2]

    strengths = ", ".join(m.name for m in top_metrics)
    improvements = ", ".join(m.name for m in bottom_metrics if m.score / m.max_score < 0.7)

    security_note = ""
    if result.security_flags:
        types = list({f.type for f in result.security_flags})
        security_note = f" Security issues detected: {', '.join(types)} (penalty: -{result.penalty:.1f} pts)."

    improvement_note = f" Areas with room to grow: {improvements}." if improvements else ""

    return (
        f"Score: {result.total_score:.1f}/100 ({pct:.0f}%) — Grade {grade}{dynamic_note}. "
        f"Top strengths: {strengths}.{improvement_note}{security_note}"
    )


# ── Helpers ───────────────────────────────────────────────────────────────────


def _grade(score: float) -> str:
    if score >= 90:
        return "A+"
    if score >= 85:
        return "A"
    if score >= 80:
        return "B+"
    if score >= 75:
        return "B"
    if score >= 70:
        return "C+"
    if score >= 60:
        return "C"
    return "D"


def _viz_payload(result: EvaluationResult) -> dict:
    """Chart-ready arrays for the frontend."""
    guideline = [m for m in result.metrics if m.category == "guideline"]
    heuristic = [m for m in result.metrics if m.category == "heuristic"]
    dynamic = [m for m in result.metrics if m.category == "dynamic"]

    return {
        "score_ring": {
            "value": round(result.total_score, 2),
            "max": result.max_score,
        },
        "category_bars": [
            {
                "label": m.name,
                "value": round(m.score / m.max_score * 100, 1),
                "score": m.score,
                "max": m.max_score,
                "category": m.category,
            }
            for m in result.metrics
        ],
        "phase_pie": [
            {"phase": k, "count": v}
            for k, v in result.phase_breakdown.items()
            if v > 0
        ],
        "score_breakdown": [
            {"label": "Structured", "value": round(result.structured_score, 2), "max": 75},
            {"label": "Dynamic", "value": round(result.dynamic_score, 2), "max": 25},
            {"label": "Penalty", "value": -round(result.penalty, 2), "max": 0},
        ],
    }
