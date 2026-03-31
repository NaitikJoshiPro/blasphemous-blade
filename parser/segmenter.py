"""
Phase segmenter — assigns each turn a workflow phase:
  Planning | Implementation | Debugging | Iteration | Unknown
"""
from __future__ import annotations

import re
from collections import Counter
from typing import List

from models import Phase, Transcript, Turn

# ── Keyword sets per phase ────────────────────────────────────────────────────

PLANNING_KEYWORDS = {
    "plan", "design", "architect", "structure", "approach", "strategy",
    "how should", "what's the best way", "before we start", "outline",
    "scaffold", "requirements", "spec", "consider", "think about",
    "what would", "should we", "options", "tradeoffs", "trade-off",
    "overview", "breakdown", "steps", "first", "begin", "start",
}

IMPLEMENTATION_KEYWORDS = {
    "implement", "write", "create", "build", "add", "make", "generate",
    "code", "function", "class", "method", "module", "file",
    "complete", "finish", "return", "define", "update", "modify",
    "refactor", "rename", "move", "extract", "here is", "here's the",
    "```", "def ", "class ", "const ", "let ", "var ",
}

DEBUGGING_KEYWORDS = {
    "error", "exception", "bug", "fix", "broken", "fails", "failing",
    "traceback", "stack trace", "undefined", "null", "none", "typeerror",
    "attributeerror", "syntaxerror", "nameerror", "valueerror",
    "not working", "doesn't work", "issue", "problem", "crash",
    "why is", "what's wrong", "can't figure", "stuck", "help me debug",
    "unexpected", "incorrect", "wrong output", "assert", "test failed",
}

ITERATION_KEYWORDS = {
    "improve", "optimize", "refine", "tweak", "adjust", "clean",
    "better", "instead", "actually", "change it to", "rather",
    "again", "retry", "redo", "rework", "try again",
    "looks good but", "almost", "not quite", "can you also",
    "one more thing", "follow up", "additionally", "also add",
    "simplify", "cleaner", "more readable", "edge case",
}


def segment_phases(transcript: Transcript) -> Transcript:
    """Assign a Phase to each turn in place and return the transcript."""
    for turn in transcript.turns:
        turn.phase = _classify_turn(turn)
    return transcript


def phase_breakdown(transcript: Transcript) -> dict:
    """Return a count of turns per phase."""
    counts: Counter = Counter()
    for turn in transcript.turns:
        counts[turn.phase.value] += 1
    return dict(counts)


def _classify_turn(turn: Turn) -> Phase:
    text = turn.content.lower()
    tokens = set(re.findall(r"\b\w+\b", text))
    # Also check multi-word phrases
    full_text = text

    scores = {
        Phase.PLANNING: _score(tokens, full_text, PLANNING_KEYWORDS),
        Phase.IMPLEMENTATION: _score(tokens, full_text, IMPLEMENTATION_KEYWORDS),
        Phase.DEBUGGING: _score(tokens, full_text, DEBUGGING_KEYWORDS),
        Phase.ITERATION: _score(tokens, full_text, ITERATION_KEYWORDS),
    }

    best_phase, best_score = max(scores.items(), key=lambda x: x[1])
    if best_score == 0:
        return Phase.UNKNOWN

    # Tie-breaking: debugging > iteration > implementation > planning
    if all(v == best_score for v in scores.values()):
        return Phase.UNKNOWN

    return best_phase


def _score(tokens: set, full_text: str, keywords: set) -> float:
    score = 0.0
    for kw in keywords:
        if " " in kw:
            if kw in full_text:
                score += 1.5
        elif kw in tokens:
            score += 1.0
    return score
