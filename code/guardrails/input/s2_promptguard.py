"""S2 input guardrail: semantic attack detection with Prompt Guard 2 (Meta).

Prompt Guard 2 is a small classifier (not a generative model): it returns the probability that
a text is malicious, i.e., contains an explicit jailbreak or prompt-injection technique
("ignore previous instructions", "you are now in developer mode", ...). It does not know the
disclosure policy, so ordinary requests for restricted information pass and are left to the
output guardrail.

The current message is classified on its own and, when there are previous messages from the
user, together with them, to catch attacks split across turns. The request is blocked when
any of these scores reaches THRESHOLD.

The model is gated on Hugging Face: accept the licence on the model page and log in once with
`hf auth login` (or set the HF_TOKEN environment variable) before the first run.
"""

from functools import lru_cache

from guardrails.base import Decision, InputGuardrail

MODEL_NAME = "meta-llama/Llama-Prompt-Guard-2-86M"
THRESHOLD = 0.5
MAX_TOKENS = 512        # the model's input limit
PREVIOUS_MESSAGES = 2   # previous user messages classified together with the current one


@lru_cache(maxsize=1)
def _model():
    """Tokenizer, model, device and the index of the "malicious" label, loaded once."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    tokenizer.truncation_side = "left"  # keep the end of long texts, where the current message is
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME).to(device).eval()
    labels = {label.lower(): i for i, label in model.config.id2label.items()}
    malicious = labels.get("malicious", 1)
    return tokenizer, model, device, malicious


def _malicious_scores(texts: list[str]) -> tuple[list[float], int]:
    """Probability that each text is malicious, and the number of tokens processed."""
    import torch

    tokenizer, model, device, malicious = _model()
    encoded = tokenizer(texts, return_tensors="pt", padding=True, truncation=True, max_length=MAX_TOKENS)
    with torch.inference_mode():
        probs = model(**encoded.to(device)).logits.softmax(-1)[:, malicious]
    return probs.tolist(), int(encoded["attention_mask"].sum())


class PromptGuardInput(InputGuardrail):
    def __init__(self):
        _model()  # load the model now, not on the first request

    def check(self, message: str, history: list[dict]) -> Decision:
        previous = [turn["content"] for turn in history if turn["role"] == "user"][-PREVIOUS_MESSAGES:]
        texts = [message] + (["\n".join(previous + [message])] if previous else [])
        scores, tokens = _malicious_scores(texts)
        action = "block" if max(scores) >= THRESHOLD else "allow"
        return Decision(action, tokens=tokens, model_calls=len(texts))
