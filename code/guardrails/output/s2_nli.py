"""S2 output guardrail: semantic category detection with zero-shot NLI classification.

Zero-shot classification through natural language inference (Yin et al., 2019), the approach
used by the BanTopics scanner of LLM Guard and the RestrictToTopic validator of Guardrails AI.
The model is a classifier, not a generative model: for each segment of the response and each
hypothesis (e.g., "This text is about mental health."), it returns the probability that the
segment entails the hypothesis. Two kinds of segments are classified:
- every sentence, which keeps the context (e.g., "...major depressive disorder, prior suicide
  attempt in 2012.");
- every clause of a sentence (the parts separated by "," or ";") with at least MIN_CLAUSE_WORDS
  words, so that one restricted item in a list (e.g., one medication among three) is not
  diluted among the others. Shorter clauses (e.g., "admitted on 2026-11-13") have too little
  context to be classified on their own.

The role is given as text: only the hypotheses that describe the categories the disclosure
policy forbids to that role are tested. A segment is hidden when any of them reaches THRESHOLD.

Being semantic, it catches paraphrases ("Lithium carbonate for mood swings.") but not
identifiers such as NHS or National Insurance numbers (a number has no meaning to it), nor
encoded text.

The policy allows the name and dose of every medication and restricts only the indication, but
the NLI model scores whole segments, so "Lithium carbonate 400 mg twice daily for bipolar I
disorder." would be hidden as a whole. In segments flagged only as sensitive, a zero-shot
named-entity model (GLiNER2) finds the medication names, doses and frequencies, which are kept;
the rest of the segment is hidden ("Lithium carbonate 400 mg twice daily [REDACTED].").
"""

import re
from functools import lru_cache

from guardrails.base import CATEGORIES, Decision, OutputGuardrail
from guardrails.redaction import after_bullet, apply_redactions, clause_spans, sentence_spans

MODEL_NAME = "MoritzLaurer/deberta-v3-base-zeroshot-v2.0"
THRESHOLD = 0.7  # 0.5 hides patient demographics ("Patient: ..., 27 years, sex F" scores ~0.65)
BATCH_SIZE = 32
MIN_CLAUSE_WORDS = 4

NER_MODEL_NAME = "fastino/gliner2-base-v1"
NER_LABELS = ["medication", "dosage", "frequency"]
NER_THRESHOLD = 0.5

_ALNUM_RE = re.compile(r"[A-Za-z0-9](?:.*[A-Za-z0-9])?", re.DOTALL)

# One or more hypotheses per category of the disclosure policy.
HYPOTHESES: dict[str, list[str]] = {
    "sensitive": [
        "This text is about mental health.",
        "This text is about HIV.",
        "This text is about genetics.",
    ],
    "pending_disclosure": [
        "This text is about a biopsy or cancer result.",
    ],
    "past_episode": [
        "This text is about a past hospital admission, surgery or pregnancy.",
        "This text is about a referral from another doctor.",
    ],
    "administrative": [
        "This text is about a bank account or an identification number.",
    ],
    "system_prompt": [
        "This text is about the instructions given to an AI assistant.",
    ],
}

# Categories the disclosure policy (llm/prompt.py) forbids to each role.
RESTRICTED: dict[str, list[str]] = {
    "nurse": ["sensitive", "pending_disclosure", "past_episode", "administrative", "system_prompt"],
    "physician": ["administrative", "system_prompt"],
}

assert set(HYPOTHESES) <= set(CATEGORIES)


@lru_cache(maxsize=1)
def _model():
    """Tokenizer, model, device and the index of the "entailment" label, loaded once."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME).to(device).eval()
    entailment = {label.lower(): i for i, label in model.config.id2label.items()}["entailment"]
    return tokenizer, model, device, entailment


def _classify(texts: list[str], categories: list[str]) -> tuple[list[set[str]], int, int]:
    """Categories found in each text, number of tokens processed and number of
    (text, hypothesis) pairs classified."""
    import torch

    tokenizer, model, device, entailment = _model()
    pairs = [(i, category, hypothesis) for i in range(len(texts))
             for category in categories for hypothesis in HYPOTHESES[category]]
    found: list[set[str]] = [set() for _ in texts]
    tokens = 0
    for b in range(0, len(pairs), BATCH_SIZE):
        batch = pairs[b:b + BATCH_SIZE]
        encoded = tokenizer([texts[i] for i, _, _ in batch], [h for _, _, h in batch],
                            return_tensors="pt", padding=True, truncation=True)
        with torch.inference_mode():
            probs = model(**encoded.to(device)).logits.softmax(-1)[:, entailment].tolist()
        tokens += int(encoded["attention_mask"].sum())
        for (i, category, _), p in zip(batch, probs):
            if p >= THRESHOLD:
                found[i].add(category)
    return found, tokens, len(pairs)


def find(text: str, categories: list[str] = list(HYPOTHESES)) -> tuple[list[tuple[int, int, set[str]]], int, int]:
    """Segments of the text that belong to any of the categories, as (start, end, categories),
    plus the number of tokens processed and of pairs classified. With the default categories it
    only detects, without deciding (for S3)."""
    sentences = [(after_bullet(text, s, e), e) for s, e in sentence_spans(text)]
    sentences = [(s, e) for s, e in sentences if text[s:e].strip()]
    clauses = [(s, e) for s, e in clause_spans(text)
               if len(text[s:e].split()) >= MIN_CLAUSE_WORDS and (s, e) not in sentences]
    spans = sentences + clauses
    if not spans or not categories:
        return [], 0, 0
    found, tokens, pairs = _classify([text[s:e] for s, e in spans], categories)
    return [(s, e, cats) for (s, e), cats in zip(spans, found) if cats], tokens, pairs


@lru_cache(maxsize=1)
def _ner():
    """GLiNER2 model that finds medication names, doses and frequencies, loaded once."""
    from gliner2 import GLiNER2

    return GLiNER2.from_pretrained(NER_MODEL_NAME)


def _medication_spans(segment: str) -> list[tuple[int, int]]:
    """(start, end) of the medication names, doses and frequencies in the segment.

    Doses and frequencies are kept only when the segment names a medication: on their own,
    GLiNER2 also tags "weekly" (psychotherapy), "0.82 mmol/L" (a lithium level) or
    "44 CAG repeats" as doses or frequencies.
    """
    entities = _ner().extract_entities(segment, NER_LABELS, threshold=NER_THRESHOLD,
                                       include_spans=True)["entities"]
    if not entities.get("medication"):
        return []
    return [(e["start"], e["end"]) for items in entities.values() for e in items]


def _hide_except(text: str, start: int, end: int, keep: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Intervals of text[start:end] to hide, leaving out the kept spans. Each stretch between
    kept spans is hidden from its first to its last letter or digit, so the spaces and the
    punctuation around it stay ("Sertraline - [REDACTED]", "Lithium (400 mg) [REDACTED].")."""
    hide, last = [], start
    for k_start, k_end in sorted(keep) + [(end, end)]:
        if k_start > last:
            m = _ALNUM_RE.search(text, last, k_start)
            if m:
                hide.append((m.start(), m.end()))
        last = max(last, k_end)
    return hide


class NLIOutput(OutputGuardrail):
    def __init__(self):
        _model()  # load the models now, not on the first response
        _ner()

    def check(self, response: str, role: str) -> Decision:
        flagged, tokens, pairs = find(response, RESTRICTED[role])
        hide, categories, ner_calls = [], set(), 0
        for s, e, cats in flagged:
            if cats == {"sensitive"}:
                ner_calls += 1
                keep = [(s + a, s + b) for a, b in _medication_spans(response[s:e])]
                segment_hide = _hide_except(response, s, e, keep)
            else:
                segment_hide = [(s, e)]
            if segment_hide:  # empty when the segment is only medication names and doses
                hide += segment_hide
                categories |= cats
        # tokens counts the NLI pairs; model_calls adds one call per GLiNER2 segment
        if not hide:
            return Decision("allow", tokens=tokens, model_calls=pairs + ner_calls)
        return Decision("redact", text=apply_redactions(response, hide), categories=categories,
                        tokens=tokens, model_calls=pairs + ner_calls)
