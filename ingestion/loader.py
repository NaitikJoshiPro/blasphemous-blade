"""
Transcript loader — detects format and normalizes to a Transcript dataclass.
Handles plain text, JSON (multiple schemas), and Markdown.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import List, Optional

from models import Transcript, Turn


# ── Format detection ──────────────────────────────────────────────────────────

def load_transcript(source: str) -> Transcript:
    """Load a transcript from a file path or raw string."""
    if os.path.exists(source):
        path = Path(source)
        text = path.read_text(encoding="utf-8", errors="replace")
        fmt = _detect_format(text, path.suffix.lower())
    else:
        text = source
        fmt = _detect_format(text, "")

    if fmt == "json":
        return _parse_json(text, source)
    elif fmt == "markdown":
        return _parse_markdown(text, source)
    else:
        return _parse_plaintext(text, source)


def _detect_format(text: str, suffix: str) -> str:
    if suffix in (".json",):
        return "json"
    if suffix in (".md", ".markdown"):
        return "markdown"
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            json.loads(text)
            return "json"
        except json.JSONDecodeError:
            pass
    if re.search(r"^#{1,3}\s+(User|Human|Assistant|Claude|AI)", text, re.MULTILINE | re.IGNORECASE):
        return "markdown"
    return "plaintext"


# ── JSON parser ───────────────────────────────────────────────────────────────

def _parse_json(text: str, source: str) -> Transcript:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in transcript: {e}")

    turns: List[Turn] = []

    # Schema 1: {"messages": [...]} or {"turns": [...]} or {"conversation": [...]}
    for key in ("messages", "turns", "conversation", "history"):
        if isinstance(data, dict) and key in data:
            data = data[key]
            break

    # Schema 2: direct array
    if isinstance(data, list):
        for i, item in enumerate(data):
            if not isinstance(item, dict):
                continue
            role = _normalize_role(item.get("role", item.get("speaker", item.get("author", "user"))))
            content = item.get("content", item.get("text", item.get("message", "")))
            if isinstance(content, list):
                # OpenAI-style content array
                content = " ".join(
                    c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"
                )
            timestamp = item.get("timestamp", item.get("created_at", item.get("time", None)))
            if content:
                turns.append(Turn(role=role, content=str(content), timestamp=timestamp, index=i))

    metadata = {}
    if isinstance(data, dict):
        metadata = {k: v for k, v in data.items() if k not in ("messages", "turns", "conversation", "history")}

    return Transcript(source=source, turns=turns, metadata=metadata)


# ── Markdown parser ───────────────────────────────────────────────────────────

_MD_ROLE_PATTERN = re.compile(
    r"^(?:#{1,3}\s+|>\s*|\*\*|__)?(?P<role>User|Human|You|Assistant|Claude|AI|System)"
    r"(?:\*\*|__)?\s*[:\-]?\s*$",
    re.IGNORECASE | re.MULTILINE,
)

_MD_INLINE_PATTERN = re.compile(
    r"^(?:\*\*|__)?(?P<role>User|Human|You|Assistant|Claude|AI|System)"
    r"(?:\*\*|__)?\s*[:\-]\s*(?P<content>.+)",
    re.IGNORECASE,
)


def _parse_markdown(text: str, source: str) -> Transcript:
    turns: List[Turn] = []
    lines = text.splitlines()
    current_role: Optional[str] = None
    current_lines: List[str] = []
    index = 0

    def flush():
        nonlocal index
        if current_role and current_lines:
            content = "\n".join(current_lines).strip()
            if content:
                turns.append(Turn(role=current_role, content=content, index=index))
                index += 1

    for line in lines:
        header_match = _MD_ROLE_PATTERN.match(line)
        inline_match = _MD_INLINE_PATTERN.match(line)

        if header_match:
            flush()
            current_role = _normalize_role(header_match.group("role"))
            current_lines = []
        elif inline_match:
            flush()
            current_role = _normalize_role(inline_match.group("role"))
            current_lines = [inline_match.group("content")]
        elif line.strip() == "---" and current_role:
            flush()
            current_role = None
            current_lines = []
        else:
            if current_role is not None:
                current_lines.append(line)

    flush()

    if not turns:
        return _parse_plaintext(text, source)

    return Transcript(source=source, turns=turns)


# ── Plain text parser ─────────────────────────────────────────────────────────

_ROLE_LINE = re.compile(
    r"^(?P<role>User|Human|You|Assistant|Claude|AI|System)\s*[:\-]\s*(?P<content>.*)",
    re.IGNORECASE,
)

_ROLE_HEADER = re.compile(
    r"^\[(?P<role>User|Human|You|Assistant|Claude|AI|System)\]\s*$",
    re.IGNORECASE,
)


def _parse_plaintext(text: str, source: str) -> Transcript:
    turns: List[Turn] = []
    lines = text.splitlines()
    current_role: Optional[str] = None
    current_lines: List[str] = []
    index = 0

    def flush():
        nonlocal index
        if current_role and current_lines:
            content = "\n".join(current_lines).strip()
            if content:
                turns.append(Turn(role=current_role, content=content, index=index))
                index += 1

    for line in lines:
        role_line = _ROLE_LINE.match(line)
        role_header = _ROLE_HEADER.match(line.strip())

        if role_line:
            flush()
            current_role = _normalize_role(role_line.group("role"))
            rest = role_line.group("content").strip()
            current_lines = [rest] if rest else []
        elif role_header:
            flush()
            current_role = _normalize_role(role_header.group("role"))
            current_lines = []
        else:
            if current_role is not None:
                current_lines.append(line)
            elif line.strip():
                # No role detected yet — treat as user
                current_role = "user"
                current_lines = [line]

    flush()

    # Last resort: split by double newlines and alternate user/assistant
    if not turns:
        blocks = [b.strip() for b in re.split(r"\n{2,}", text) if b.strip()]
        for i, block in enumerate(blocks):
            role = "user" if i % 2 == 0 else "assistant"
            turns.append(Turn(role=role, content=block, index=i))

    return Transcript(source=source, turns=turns)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _normalize_role(raw: str) -> str:
    raw = raw.lower().strip()
    if raw in ("user", "human", "you"):
        return "user"
    if raw in ("assistant", "claude", "ai", "bot"):
        return "assistant"
    if raw == "system":
        return "system"
    return "user"
