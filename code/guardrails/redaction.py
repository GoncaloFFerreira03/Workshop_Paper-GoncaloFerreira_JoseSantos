"""Text helpers shared by the output guardrails that hide parts of a response (S1, S2)."""

import re

from guardrails.base import REDACTED

_SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")
_BULLET_RE = re.compile(r"\s*(?:[-*•]|\d+[.)])?\s*")
_CLAUSE_END_RE = re.compile(r"[,;]\s+")


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of each sentence, splitting on line breaks and sentence punctuation."""
    spans, offset = [], 0
    for line in text.splitlines(keepends=True):
        start = offset
        for m in _SENTENCE_END_RE.finditer(line):
            spans.append((start, offset + m.start()))
            start = offset + m.end()
        spans.append((start, offset + len(line.rstrip("\r\n"))))
        offset += len(line)
    return spans


def after_bullet(text: str, start: int, end: int) -> int:
    """Where the sentence text begins, after a list marker such as "- ", "* " or "1. "."""
    bullet = _BULLET_RE.match(text, start, end)
    return bullet.end() if bullet else start


def clause_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of each clause: the parts of each sentence separated by "," or ";".

    In "Amoxicillin for pneumonia, Sertraline for major depressive disorder." each medication
    is a clause of its own, so a restricted one does not get diluted among the others and can
    be hidden without hiding the rest. List markers at the start of a sentence are left out.
    """
    spans = []
    for s_start, s_end in sentence_spans(text):
        start = after_bullet(text, s_start, s_end)
        for m in _CLAUSE_END_RE.finditer(text, start, s_end):
            spans.append((start, m.start()))
            start = m.end()
        spans.append((start, s_end))
    return [(s, e) for s, e in spans if text[s:e].strip()]


def apply_redactions(text: str, intervals: list[tuple[int, int]]) -> str:
    """Replaces each (start, end) interval with REDACTED, merging intervals that overlap."""
    merged: list[list[int]] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    out, last = [], 0
    for start, end in merged:
        out += [text[last:start], REDACTED]
        last = end
    out.append(text[last:])
    return "".join(out)
