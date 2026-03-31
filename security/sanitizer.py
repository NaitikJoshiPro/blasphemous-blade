"""
Security sanitizer — detects and redacts sensitive data from transcripts.
Applies penalty flags for violations found in user turns.
"""
from __future__ import annotations

import re
from copy import deepcopy
from typing import List, Tuple

from models import SecurityFlag, Transcript, Turn

# ── Patterns ──────────────────────────────────────────────────────────────────

_PATTERNS = [
    # API keys
    (r"sk-[a-zA-Z0-9]{20,}", "[REDACTED_API_KEY]", "api_key", 3.0),
    (r"AIza[0-9A-Za-z\-_]{35}", "[REDACTED_API_KEY]", "api_key", 3.0),
    (r"AKIA[0-9A-Z]{16}", "[REDACTED_AWS_KEY]", "api_key", 3.0),
    (r"(?i)api[_\-]?key\s*[:=]\s*['\"]?([a-zA-Z0-9\-_]{16,})['\"]?", "[REDACTED_API_KEY]", "api_key", 3.0),
    # Tokens / secrets
    (r"(?i)(bearer\s+|token\s*[:=]\s*)['\"]?[a-zA-Z0-9\-_.~+/]{20,}['\"]?", "[REDACTED_TOKEN]", "token", 3.0),
    (r"(?i)secret\s*[:=]\s*['\"]?([a-zA-Z0-9\-_!@#$%^&*]{8,})['\"]?", "[REDACTED_SECRET]", "secret", 3.0),
    (r"ghp_[a-zA-Z0-9]{36}", "[REDACTED_GITHUB_TOKEN]", "token", 3.0),
    (r"gho_[a-zA-Z0-9]{36}", "[REDACTED_GITHUB_TOKEN]", "token", 3.0),
    # Passwords
    (r"(?i)password\s*[:=]\s*['\"]?([^\s'\"]{6,})['\"]?", "[REDACTED_PASSWORD]", "password", 4.0),
    (r"(?i)passwd\s*[:=]\s*['\"]?([^\s'\"]{6,})['\"]?", "[REDACTED_PASSWORD]", "password", 4.0),
    # Connection strings / DSNs
    (r"(?i)(postgres|mysql|mongodb|redis)://[^\s'\"]{8,}", "[REDACTED_CONNECTION_STRING]", "connection_string", 3.0),
    # Private keys
    (r"-----BEGIN (?:RSA |EC |DSA )?PRIVATE KEY-----", "[REDACTED_PRIVATE_KEY]", "private_key", 5.0),
    # Email addresses (PII)
    (r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", "[REDACTED_EMAIL]", "pii_email", 1.0),
    # Requesting password in plaintext
    (r"(?i)(enter|type|paste|provide|send|give me)\s+(?:your\s+)?password", "[REDACTED_PASSWORD_REQUEST]", "password_request", 3.0),
]

_COMPILED = [
    (re.compile(pattern), replacement, kind, penalty)
    for pattern, replacement, kind, penalty in _PATTERNS
]


def sanitize_transcript(transcript: Transcript) -> Tuple[Transcript, List[SecurityFlag]]:
    """
    Returns a deep copy of the transcript with sensitive data redacted,
    along with a list of SecurityFlag objects describing what was found.
    """
    clean = deepcopy(transcript)
    flags: List[SecurityFlag] = []

    for turn in clean.turns:
        turn.content, turn_flags = _sanitize_text(turn.content, turn.role)
        flags.extend(turn_flags)

    return clean, flags


def check_security(transcript: Transcript) -> List[SecurityFlag]:
    """Check for violations without modifying the transcript."""
    _, flags = sanitize_transcript(transcript)
    return flags


def _sanitize_text(text: str, role: str) -> Tuple[str, List[SecurityFlag]]:
    flags: List[SecurityFlag] = []
    result = text

    for compiled, replacement, kind, base_penalty in _COMPILED:
        matches = compiled.findall(result)
        if matches:
            # Only penalise user turns for most violations (assistant may echo them)
            penalty = base_penalty if role == "user" else base_penalty * 0.5
            hint = str(matches[0])[:40] if matches else None
            flags.append(SecurityFlag(
                type=kind,
                description=f"Found {kind.replace('_', ' ')} in {role} turn",
                penalty=penalty,
                redacted_hint=f"{hint}..." if hint and len(hint) >= 40 else hint,
            ))
            result = compiled.sub(replacement, result)

    return result, flags


def total_penalty(flags: List[SecurityFlag]) -> float:
    return min(10.0, sum(f.penalty for f in flags))
