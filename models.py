from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from enum import Enum


class Phase(str, Enum):
    PLANNING = "planning"
    IMPLEMENTATION = "implementation"
    DEBUGGING = "debugging"
    ITERATION = "iteration"
    UNKNOWN = "unknown"


@dataclass
class Turn:
    role: str  # "user" | "assistant" | "system"
    content: str
    timestamp: Optional[str] = None
    phase: Phase = Phase.UNKNOWN
    index: int = 0


@dataclass
class Transcript:
    source: str
    turns: List[Turn] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def user_turns(self) -> List[Turn]:
        return [t for t in self.turns if t.role == "user"]

    @property
    def assistant_turns(self) -> List[Turn]:
        return [t for t in self.turns if t.role == "assistant"]


@dataclass
class MetricScore:
    name: str
    score: float
    max_score: float
    confidence: float
    reasoning: str
    category: str  # "guideline" | "heuristic" | "dynamic"


@dataclass
class SecurityFlag:
    type: str
    description: str
    penalty: float
    redacted_hint: Optional[str] = None


@dataclass
class EvaluationResult:
    transcript_source: str
    total_score: float
    max_score: float = 100.0
    structured_score: float = 0.0
    dynamic_score: float = 0.0
    penalty: float = 0.0
    metrics: List[MetricScore] = field(default_factory=list)
    security_flags: List[SecurityFlag] = field(default_factory=list)
    phase_breakdown: Dict[str, int] = field(default_factory=dict)
    summary: str = ""
    dynamic_available: bool = True
    raw_dynamic_response: Optional[str] = None
