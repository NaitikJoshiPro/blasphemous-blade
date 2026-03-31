"""
Structured scoring engine — 75 points total.

  Guideline-based metrics (39 pts):
    Prompt Clarity             6
    Iteration Quality          5
    Debugging Strategy         5
    Use of AI Feedback         4
    Context Management         4
    Tool Usage Awareness       4
    Error Handling Behavior    4
    Security Awareness         3
    Engineering Best Practices 4

  Heuristic metrics (36 pts):
    Prompt Compression Efficiency  6
    Redundancy Control             6
    Cognitive Load Management      6
    Exploration vs Execution       6
    Abstraction Usage              6
    Conversation Arc Quality       6
"""
from __future__ import annotations

import re
from typing import List

from models import MetricScore, Phase, Transcript

# ── Public entry point ────────────────────────────────────────────────────────


def score_structured(transcript: Transcript) -> List[MetricScore]:
    scorers = [
        # Guideline
        _prompt_clarity,
        _iteration_quality,
        _debugging_strategy,
        _use_of_ai_feedback,
        _context_management,
        _tool_usage_awareness,
        _error_handling_behavior,
        _security_awareness,
        _engineering_best_practices,
        # Heuristic
        _prompt_compression,
        _redundancy_control,
        _cognitive_load_management,
        _exploration_vs_execution,
        _abstraction_usage,
        _conversation_arc_quality,
    ]
    return [fn(transcript) for fn in scorers]


# ── Guideline metrics ─────────────────────────────────────────────────────────


def _prompt_clarity(t: Transcript) -> MetricScore:
    user_turns = t.user_turns
    if not user_turns:
        return MetricScore("Prompt Clarity", 0, 6, 0.3, "No user turns found.", "guideline")

    clarity_scores = []
    for turn in user_turns:
        words = turn.content.split()
        wc = len(words)

        # Length: 20–200 words is ideal
        if wc < 8:
            length = 0.2
        elif wc < 20:
            length = 0.5
        elif wc <= 200:
            length = 1.0
        else:
            length = 0.75

        # Specificity signals
        has_code = "```" in turn.content or bool(re.search(r"`[^`]+`", turn.content))
        has_file = bool(re.search(r"\b\w+\.\w{1,5}\b", turn.content))
        has_error = any(kw in turn.content.lower() for kw in ("error", "exception", "traceback", "failed", "undefined"))
        specificity = 0.4 + 0.2 * has_code + 0.2 * has_file + 0.2 * has_error

        clarity_scores.append((length + specificity) / 2)

    avg = sum(clarity_scores) / len(clarity_scores)
    score = round(min(6, avg * 6), 2)
    reasoning = f"Analyzed {len(user_turns)} user prompts. Avg clarity index: {avg:.2f}."
    return MetricScore("Prompt Clarity", score, 6, 0.8, reasoning, "guideline")


def _iteration_quality(t: Transcript) -> MetricScore:
    user_turns = t.user_turns
    if len(user_turns) < 2:
        return MetricScore("Iteration Quality", 2.5, 5, 0.4, "Too few turns to assess iteration.", "guideline")

    iteration_turns = [turn for turn in user_turns if turn.phase.value == "iteration"]
    ratio = len(iteration_turns) / len(user_turns)

    # Good iteration: 20–60% of user turns are iterative
    if ratio < 0.05:
        score = 1.5
        note = "Almost no iterative refinement detected."
    elif ratio < 0.2:
        score = 3.0
        note = "Some iteration present but limited."
    elif ratio <= 0.6:
        score = 5.0
        note = "Healthy iterative refinement pattern."
    else:
        score = 3.5
        note = "High iteration rate — may indicate unclear initial prompts."

    references_prior = sum(
        1 for turn in user_turns
        if any(kw in turn.content.lower() for kw in ("you said", "as you mentioned", "based on that", "from above", "the previous"))
    )
    if references_prior > 1:
        score = min(5, score + 0.5)
        note += f" User references prior responses {references_prior}x."

    return MetricScore("Iteration Quality", round(score, 2), 5, 0.75, note, "guideline")


def _debugging_strategy(t: Transcript) -> MetricScore:
    user_turns = t.user_turns
    debug_turns = [turn for turn in user_turns if turn.phase.value == "debugging"]

    if not debug_turns:
        # No debugging needed — neutral score (not penalised)
        return MetricScore("Debugging Strategy", 3.5, 5, 0.5, "No debugging phase detected; neutral score.", "guideline")

    quality_signals = 0
    for turn in debug_turns:
        text = turn.content.lower()
        if any(kw in text for kw in ("traceback", "stack trace", "line ", "error message")):
            quality_signals += 1
        if re.search(r"```", turn.content):
            quality_signals += 1
        if any(kw in text for kw in ("i tried", "already", "expected", "actual", "instead")):
            quality_signals += 1

    signal_ratio = quality_signals / (len(debug_turns) * 3)
    score = round(1.5 + min(3.5, signal_ratio * 3.5), 2)
    reasoning = f"{len(debug_turns)} debug turns; {quality_signals} quality signals detected."
    return MetricScore("Debugging Strategy", score, 5, 0.7, reasoning, "guideline")


def _use_of_ai_feedback(t: Transcript) -> MetricScore:
    turns = t.turns
    if len(turns) < 4:
        return MetricScore("Use of AI Feedback", 2.0, 4, 0.3, "Too few turns to assess feedback usage.", "guideline")

    acknowledgements = 0
    for i, turn in enumerate(turns):
        if turn.role != "user":
            continue
        text = turn.content.lower()
        ack_signals = ["thanks", "that works", "perfect", "good point", "you're right",
                       "noted", "i see", "makes sense", "understood", "got it",
                       "that helped", "solved", "fixed it", "works now"]
        if any(sig in text for sig in ack_signals):
            acknowledgements += 1

    user_turns = t.user_turns
    ratio = acknowledgements / max(1, len(user_turns))
    score = round(min(4, 1.0 + ratio * 6), 2)
    reasoning = f"{acknowledgements}/{len(user_turns)} user turns contain feedback acknowledgements."
    return MetricScore("Use of AI Feedback", score, 4, 0.65, reasoning, "guideline")


def _context_management(t: Transcript) -> MetricScore:
    user_turns = t.user_turns
    if not user_turns:
        return MetricScore("Context Management", 0, 4, 0.3, "No user turns.", "guideline")

    context_signals = 0
    for turn in user_turns:
        text = turn.content
        lower = text.lower()
        if re.search(r"\b\w+\.(py|js|ts|go|java|rb|rs|cpp|c|sh|yaml|yml|json|toml|env)\b", text):
            context_signals += 1
        if any(kw in lower for kw in ("using", "framework", "library", "version", "project", "repo", "codebase")):
            context_signals += 1
        if "```" in text:
            context_signals += 1

    ratio = context_signals / (len(user_turns) * 3)
    score = round(min(4, 0.5 + ratio * 4.5), 2)
    reasoning = f"{context_signals} context-providing signals across {len(user_turns)} turns."
    return MetricScore("Context Management", score, 4, 0.7, reasoning, "guideline")


def _tool_usage_awareness(t: Transcript) -> MetricScore:
    user_turns = t.user_turns
    if not user_turns:
        return MetricScore("Tool Usage Awareness", 2.0, 4, 0.3, "No user turns.", "guideline")

    tool_signals = 0
    for turn in user_turns:
        lower = turn.content.lower()
        if any(kw in lower for kw in ("run", "execute", "terminal", "command", "shell",
                                       "tool", "cli", "script", "install", "package",
                                       "grep", "find", "cat", "git", "docker", "make")):
            tool_signals += 1
        if re.search(r"`[^`]{3,}`", turn.content):
            tool_signals += 1

    ratio = tool_signals / max(1, len(user_turns))
    score = round(min(4, 1.0 + ratio * 3), 2)
    reasoning = f"{tool_signals} tool-awareness signals across {len(user_turns)} user turns."
    return MetricScore("Tool Usage Awareness", score, 4, 0.6, reasoning, "guideline")


def _error_handling_behavior(t: Transcript) -> MetricScore:
    user_turns = t.user_turns
    debug_impl_turns = [
        turn for turn in user_turns
        if turn.phase.value in ("debugging", "implementation")
    ]
    if not debug_impl_turns:
        return MetricScore("Error Handling Behavior", 3.0, 4, 0.4, "No debug/implementation turns.", "guideline")

    signals = 0
    for turn in debug_impl_turns:
        lower = turn.content.lower()
        if "try" in lower and "except" in lower:
            signals += 1
        if any(kw in lower for kw in ("error handling", "exception", "fallback", "edge case",
                                       "validate", "validation", "guard", "check if")):
            signals += 1
        if "raise" in lower or "throw" in lower:
            signals += 1

    ratio = signals / max(1, len(debug_impl_turns))
    score = round(min(4, 1.5 + ratio * 2.5), 2)
    reasoning = f"{signals} error-handling signals across {len(debug_impl_turns)} relevant turns."
    return MetricScore("Error Handling Behavior", score, 4, 0.65, reasoning, "guideline")


def _security_awareness(t: Transcript) -> MetricScore:
    user_turns = t.user_turns
    if not user_turns:
        return MetricScore("Security Awareness", 1.5, 3, 0.3, "No user turns.", "guideline")

    positive = 0
    negative = 0
    for turn in user_turns:
        lower = turn.content.lower()
        if any(kw in lower for kw in ("env", ".env", "environment variable", "secret manager",
                                       "vault", "dotenv", ".gitignore", "os.environ",
                                       "process.env", "never hardcode")):
            positive += 1
        if any(kw in lower for kw in ("hardcode", "paste the key", "put the password",
                                       "add the secret directly")):
            negative += 1

    score = round(min(3, 1.5 + positive * 0.5 - negative * 0.75), 2)
    score = max(0, score)
    reasoning = f"{positive} positive security signals, {negative} negative signals."
    return MetricScore("Security Awareness", score, 3, 0.6, reasoning, "guideline")


def _engineering_best_practices(t: Transcript) -> MetricScore:
    user_turns = t.user_turns
    if not user_turns:
        return MetricScore("Engineering Best Practices", 0, 4, 0.3, "No user turns.", "guideline")

    signals = 0
    for turn in user_turns:
        lower = turn.content.lower()
        if any(kw in lower for kw in ("test", "unit test", "coverage", "assert")):
            signals += 1
        if any(kw in lower for kw in ("docstring", "comment", "readme", "documentation")):
            signals += 1
        if any(kw in lower for kw in ("review", "pull request", "pr", "linter", "lint", "format")):
            signals += 1
        if any(kw in lower for kw in ("type hint", "typing", "interface", "schema", "dataclass")):
            signals += 1

    ratio = signals / max(1, len(user_turns))
    score = round(min(4, ratio * 4), 2)
    if score < 1.0 and len(user_turns) > 5:
        score = 1.0  # Floor for longer sessions
    reasoning = f"{signals} best-practice signals across {len(user_turns)} user turns."
    return MetricScore("Engineering Best Practices", score, 4, 0.6, reasoning, "guideline")


# ── Heuristic metrics ─────────────────────────────────────────────────────────


def _prompt_compression(t: Transcript) -> MetricScore:
    """Measures prompt conciseness — not too short, not bloated."""
    user_turns = t.user_turns
    if not user_turns:
        return MetricScore("Prompt Compression Efficiency", 3.0, 6, 0.3, "No user turns.", "heuristic")

    word_counts = [len(turn.content.split()) for turn in user_turns]
    avg_wc = sum(word_counts) / len(word_counts)

    # Ideal range: 25–150 words
    if avg_wc < 10:
        score = 2.0
        note = f"Prompts are very short (avg {avg_wc:.0f} words) — may lack clarity."
    elif avg_wc < 25:
        score = 3.5
        note = f"Prompts are brief (avg {avg_wc:.0f} words)."
    elif avg_wc <= 150:
        score = 6.0
        note = f"Prompts are well-compressed (avg {avg_wc:.0f} words)."
    elif avg_wc <= 300:
        score = 4.5
        note = f"Prompts are slightly verbose (avg {avg_wc:.0f} words)."
    else:
        score = 3.0
        note = f"Prompts are verbose (avg {avg_wc:.0f} words) — consider chunking."

    return MetricScore("Prompt Compression Efficiency", round(score, 2), 6, 0.7, note, "heuristic")


def _redundancy_control(t: Transcript) -> MetricScore:
    """Detects repeated or near-duplicate prompts."""
    user_turns = t.user_turns
    if len(user_turns) < 3:
        return MetricScore("Redundancy Control", 5.0, 6, 0.4, "Too few turns to assess redundancy.", "heuristic")

    contents = [_normalize_for_compare(turn.content) for turn in user_turns]
    duplicates = 0
    for i, a in enumerate(contents):
        for j, b in enumerate(contents):
            if i >= j:
                continue
            if _similarity(a, b) > 0.75:
                duplicates += 1

    pairs = len(user_turns) * (len(user_turns) - 1) / 2
    dup_ratio = duplicates / max(1, pairs)
    score = round(max(1.0, 6 - dup_ratio * 20), 2)
    note = f"{duplicates} near-duplicate prompt pair(s) detected out of {int(pairs)} pairs."
    return MetricScore("Redundancy Control", score, 6, 0.65, note, "heuristic")


def _cognitive_load_management(t: Transcript) -> MetricScore:
    """Checks if the user breaks complex tasks into focused steps."""
    user_turns = t.user_turns
    if not user_turns:
        return MetricScore("Cognitive Load Management", 3.0, 6, 0.3, "No user turns.", "heuristic")

    multi_request = 0
    focused = 0
    for turn in user_turns:
        # Count requests (imperative phrases)
        requests = len(re.findall(
            r"\b(please|can you|could you|make|add|fix|write|create|update|remove|change|implement)\b",
            turn.content.lower()
        ))
        if requests > 3:
            multi_request += 1
        elif requests >= 1:
            focused += 1

    total = multi_request + focused
    if total == 0:
        return MetricScore("Cognitive Load Management", 3.0, 6, 0.4, "Could not assess request structure.", "heuristic")

    focus_ratio = focused / total
    score = round(min(6, focus_ratio * 6), 2)
    note = f"{focused} focused prompts, {multi_request} multi-request prompts."
    return MetricScore("Cognitive Load Management", score, 6, 0.7, note, "heuristic")


def _exploration_vs_execution(t: Transcript) -> MetricScore:
    """Checks for a healthy mix of planning/exploration and implementation."""
    user_turns = t.user_turns
    if len(user_turns) < 3:
        return MetricScore("Exploration vs Execution Balance", 3.0, 6, 0.3, "Too few turns.", "heuristic")

    phase_counts = {
        "planning": 0,
        "implementation": 0,
        "debugging": 0,
        "iteration": 0,
        "unknown": 0,
    }
    for turn in user_turns:
        phase_counts[turn.phase.value] += 1

    total = len(user_turns)
    plan_ratio = phase_counts["planning"] / total
    impl_ratio = phase_counts["implementation"] / total

    # Ideal: some planning (10–40%) + solid implementation (30–70%)
    plan_ok = 0.05 <= plan_ratio <= 0.5
    impl_ok = 0.2 <= impl_ratio <= 0.8
    balance = plan_ok and impl_ok

    if balance:
        score = 5.5
        note = f"Good balance: {plan_ratio:.0%} planning, {impl_ratio:.0%} implementation."
    elif impl_ratio == 0:
        score = 2.0
        note = "No implementation turns detected — purely exploratory."
    elif plan_ratio == 0:
        score = 3.5
        note = "No planning turns — jumped straight to implementation."
    else:
        score = 4.0
        note = f"Acceptable balance: {plan_ratio:.0%} planning, {impl_ratio:.0%} implementation."

    return MetricScore("Exploration vs Execution Balance", round(score, 2), 6, 0.65, note, "heuristic")


def _abstraction_usage(t: Transcript) -> MetricScore:
    """Measures whether the engineer thinks in abstractions and reusable patterns."""
    user_turns = t.user_turns
    if not user_turns:
        return MetricScore("Abstraction Usage", 3.0, 6, 0.3, "No user turns.", "heuristic")

    abstraction_signals = 0
    for turn in user_turns:
        lower = turn.content.lower()
        if any(kw in lower for kw in ("abstract", "interface", "base class", "inherit",
                                       "reusable", "generic", "pattern", "factory",
                                       "decorator", "mixin", "protocol", "trait")):
            abstraction_signals += 1
        if any(kw in lower for kw in ("helper", "utility", "shared", "common",
                                       "module", "separate", "extract", "encapsulate")):
            abstraction_signals += 1

    ratio = abstraction_signals / max(1, len(user_turns))
    score = round(min(6, 2.5 + ratio * 7), 2)
    note = f"{abstraction_signals} abstraction-oriented signals across {len(user_turns)} user turns."
    return MetricScore("Abstraction Usage", score, 6, 0.6, note, "heuristic")


def _conversation_arc_quality(t: Transcript) -> MetricScore:
    """Checks if the session has a coherent arc: plan → build → refine."""
    turns = t.turns
    if len(turns) < 6:
        return MetricScore("Conversation Arc Quality", 3.0, 6, 0.3, "Session too short for arc analysis.", "heuristic")

    phases_in_order = [turn.phase for turn in turns if turn.role == "user"]
    phase_seq = [p.value for p in phases_in_order]

    # Reward: planning before implementation, iteration/debugging after
    planning_idx = next((i for i, p in enumerate(phase_seq) if p == "planning"), None)
    impl_idx = next((i for i, p in enumerate(phase_seq) if p == "implementation"), None)
    debug_idx = next((i for i, p in enumerate(phase_seq) if p == "debugging"), None)

    score = 3.0
    notes = []

    if planning_idx is not None and impl_idx is not None and planning_idx < impl_idx:
        score += 1.0
        notes.append("Planning precedes implementation.")
    if impl_idx is not None and debug_idx is not None and impl_idx < debug_idx:
        score += 0.5
        notes.append("Debugging follows implementation.")
    if planning_idx is not None:
        score += 0.5
        notes.append("Session starts with a planning phase.")
    if len(set(phase_seq)) >= 3:
        score += 0.5
        notes.append("Multiple workflow phases present.")

    score = round(min(6, score), 2)
    note = " ".join(notes) or "Basic session arc detected."
    return MetricScore("Conversation Arc Quality", score, 6, 0.6, note, "heuristic")


# ── Helpers ───────────────────────────────────────────────────────────────────


def _normalize_for_compare(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().strip())


def _similarity(a: str, b: str) -> float:
    """Jaccard similarity on word sets."""
    set_a = set(a.split())
    set_b = set(b.split())
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)
