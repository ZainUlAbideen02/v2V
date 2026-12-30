"""Conservative candidate selection for local English↔Urdu translation.

This module is deliberately model-agnostic. Recognizers and MT engines provide
their candidates; this layer decides whether a candidate is safe to show or
whether the request should remain editable/flagged. It never silently rewrites
user text.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata

from .conversation import generation_loop
from .fidelity import conflict


@dataclass(frozen=True)
class Candidate:
    engine: str
    text: str
    confidence: float | None = None


@dataclass(frozen=True)
class Decision:
    text: str
    engine: str
    score: float
    safe: bool
    reasons: tuple[str, ...]


def normalize_for_voice(text: str, lang: str) -> str:
    """Normalize punctuation/spacing without translating or changing digits."""
    if not isinstance(text, str) or not text.strip():
        return ""
    text = unicodedata.normalize("NFKC", text).replace("\u200c", "")
    text = re.sub(r"\s+", " ", text).strip()
    if lang == "ur":
        text = text.replace("،", "، ").replace("؟", "؟ ")
        text = re.sub(r" +([،؟۔])", r"\1", text)
    return re.sub(r" {2,}", " ", text).strip()


def _glossary_bonus(text: str, glossary: dict[str, str]) -> float:
    if not glossary:
        return 0.0
    lower = text.casefold()
    hits = sum(1 for source, target in glossary.items()
               if source.casefold() in lower and target.casefold() in lower)
    return min(0.25, hits * 0.05)


def select_candidate(source: str, src: str, dst: str, candidates: list[Candidate],
                     glossary: dict[str, str] | None = None) -> Decision:
    """Select the safest candidate; critical conflicts always win over fluency."""
    if not candidates:
        return Decision("", "", 0.0, False, ("no_candidates",))
    glossary = glossary or {}
    ranked: list[Decision] = []
    for candidate in candidates:
        text = normalize_for_voice(candidate.text, dst)
        reasons: list[str] = []
        if not text:
            reasons.append("empty")
        if generation_loop(text):
            reasons.append("repeated_generation")
        cue = conflict(source, text, src, dst) if text else "empty"
        if cue:
            reasons.append(cue)
        confidence = candidate.confidence if candidate.confidence is not None else 0.5
        confidence = min(1.0, max(0.0, confidence))
        score = confidence + _glossary_bonus(text, glossary) - 0.75 * len(reasons)
        ranked.append(Decision(text, candidate.engine, score, not reasons, tuple(reasons)))
    safe = [item for item in ranked if item.safe]
    # A safe candidate is always preferred over a higher-scoring risky one.
    return max(safe or ranked, key=lambda item: item.score)


class QualityPipeline:
    """Small orchestration shell for ASR/MT adapters supplied by the app."""
    def __init__(self, *, glossary: dict[str, str] | None = None):
        self.glossary = dict(glossary or {})

    def translate(self, source: str, src: str, dst: str, candidates: list[Candidate]) -> Decision:
        return select_candidate(source, src, dst, candidates, self.glossary)
