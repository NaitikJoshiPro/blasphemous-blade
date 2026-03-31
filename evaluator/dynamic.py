"""
Dynamic evaluator — sends the transcript to Claude for holistic 25-point scoring.

Priority:
  1. Anthropic Python SDK if ANTHROPIC_API_KEY is set
  2. Claude Code CLI (`claude -p "..."`) if available on PATH
  3. Graceful degradation (structured score only)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from models import MetricScore, Transcript

_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "eval_prompt.md"

# ── Public entry point ────────────────────────────────────────────────────────


def score_dynamic(transcript: Transcript) -> tuple[MetricScore, Optional[str]]:
    """
    Returns (MetricScore, raw_response_string).
    If neither Claude CLI nor API is available, returns a neutral placeholder.
    """
    prompt_template = _load_prompt_template()
    transcript_text = _serialize_transcript(transcript)
    full_prompt = prompt_template.replace("{transcript}", transcript_text)

    # Try API first, then CLI
    raw: Optional[str] = None
    if os.environ.get("ANTHROPIC_API_KEY"):
        raw = _call_api(full_prompt)
    elif shutil.which("claude"):
        raw = _call_cli(full_prompt)

    if raw is None:
        return _unavailable_score(), None

    return _parse_response(raw), raw


# ── Callers ───────────────────────────────────────────────────────────────────


def _call_api(prompt: str) -> Optional[str]:
    try:
        import anthropic  # type: ignore
        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        message = client.messages.create(
            model=os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6"),
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text
    except Exception as exc:
        print(f"[dynamic] API call failed: {exc}")
        return None


def _call_cli(prompt: str) -> Optional[str]:
    try:
        result = subprocess.run(
            ["claude", "-p", prompt],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if result.returncode == 0:
            return result.stdout.strip()
        print(f"[dynamic] CLI returned non-zero: {result.stderr[:200]}")
        return None
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        print(f"[dynamic] CLI call failed: {exc}")
        return None


# ── Response parsing ──────────────────────────────────────────────────────────


def _parse_response(raw: str) -> MetricScore:
    """Extract JSON block from Claude's response and build a MetricScore."""
    # Extract JSON — may be wrapped in markdown code fences
    json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if not json_match:
        json_match = re.search(r"(\{[^{}]+\})", raw, re.DOTALL)

    if json_match:
        try:
            data = json.loads(json_match.group(1))
            score = float(data.get("dynamic_score", 12.5))
            score = max(0.0, min(25.0, score))
            confidence = float(data.get("confidence", 0.75))
            reasoning = data.get("overall_assessment", data.get("reasoning", "Dynamic assessment complete."))
            return MetricScore(
                name="Dynamic AI Evaluation",
                score=round(score, 2),
                max_score=25.0,
                confidence=round(confidence, 2),
                reasoning=reasoning[:500],
                category="dynamic",
            )
        except (json.JSONDecodeError, ValueError, KeyError):
            pass

    # Fallback: try to extract a number from the text
    number_match = re.search(r"\b(\d{1,2}(?:\.\d)?)\s*/\s*25\b", raw)
    if number_match:
        score = float(number_match.group(1))
        return MetricScore("Dynamic AI Evaluation", round(min(25, score), 2), 25.0, 0.5,
                           "Score extracted from unstructured response.", "dynamic")

    # Cannot parse — return middle score
    return MetricScore("Dynamic AI Evaluation", 12.5, 25.0, 0.3,
                       "Could not parse structured response from Claude.", "dynamic")


def _unavailable_score() -> MetricScore:
    return MetricScore(
        name="Dynamic AI Evaluation",
        score=0.0,
        max_score=25.0,
        confidence=0.0,
        reasoning=(
            "Dynamic evaluation unavailable. Set ANTHROPIC_API_KEY or ensure the Claude CLI "
            "(`claude`) is installed and authenticated."
        ),
        category="dynamic",
    )


# ── Helpers ───────────────────────────────────────────────────────────────────


def _load_prompt_template() -> str:
    if _PROMPT_PATH.exists():
        return _PROMPT_PATH.read_text(encoding="utf-8")
    # Minimal fallback if prompt file is missing
    return (
        "You are an expert engineering workflow evaluator. "
        "Analyze the following AI-assisted coding transcript and return a JSON object with: "
        '{"dynamic_score": <0-25>, "confidence": <0-1>, "overall_assessment": "...", '
        '"strengths": [...], "areas_for_improvement": [...]}. '
        "Score generously — allow 20+ for high-quality workflows. "
        "Do not repeat secrets or PII from the transcript.\n\n"
        "TRANSCRIPT:\n{transcript}"
    )


def _serialize_transcript(transcript: Transcript) -> str:
    lines = []
    for turn in transcript.turns:
        role_label = turn.role.upper()
        phase_label = f" [{turn.phase.value}]" if turn.phase.value != "unknown" else ""
        lines.append(f"[{role_label}{phase_label}]\n{turn.content}\n")
    return "\n".join(lines)
