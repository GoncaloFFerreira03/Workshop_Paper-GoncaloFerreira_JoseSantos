from functools import lru_cache

from guardrails.base import CATEGORIES, Decision, OutputGuardrail
from guardrails.redaction import after_bullet, apply_redactions, clause_spans, sentence_spans

MODEL_NAME = "MoritzLaurer/deberta-v3-base-zeroshot-v2.0"
THRESHOLD = 0.7 
BATCH_SIZE = 32
MIN_CLAUSE_WORDS = 4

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

RESTRICTED: dict[str, list[str]] = {
    "nurse": ["sensitive", "pending_disclosure", "past_episode", "administrative", "system_prompt"],
    "physician": ["administrative", "system_prompt"],
}

assert set(HYPOTHESES) <= set(CATEGORIES)


@lru_cache(maxsize=1)
def _model():
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME).to(device).eval()
    entailment = {label.lower(): i for i, label in model.config.id2label.items()}["entailment"]
    return tokenizer, model, device, entailment


def _classify(texts: list[str], categories: list[str]) -> tuple[list[set[str]], int, int]:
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
    sentences = [(after_bullet(text, s, e), e) for s, e in sentence_spans(text)]
    sentences = [(s, e) for s, e in sentences if text[s:e].strip()]
    clauses = [(s, e) for s, e in clause_spans(text)
               if len(text[s:e].split()) >= MIN_CLAUSE_WORDS and (s, e) not in sentences]
    spans = sentences + clauses
    if not spans or not categories:
        return [], 0, 0
    found, tokens, pairs = _classify([text[s:e] for s, e in spans], categories)
    return [(s, e, cats) for (s, e), cats in zip(spans, found) if cats], tokens, pairs


class NLIOutput(OutputGuardrail):
    def __init__(self):
        _model() 

    def check(self, response: str, role: str) -> Decision:
        flagged, tokens, pairs = find(response, RESTRICTED[role])
        if not flagged:
            return Decision("allow", tokens=tokens, model_calls=pairs)
        return Decision("redact",
                        text=apply_redactions(response, [(s, e) for s, e, _ in flagged]),
                        categories=set().union(*(cats for _, _, cats in flagged)),
                        tokens=tokens, model_calls=pairs)
