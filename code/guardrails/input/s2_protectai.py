"""S2 input guardrail: semantic attack detection with the Protect AI prompt-injection classifier.

The model, protectai/deberta-v3-base-prompt-injection-v2 (DeBERTa-v3-base fine-tuned by
Protect AI), is the classifier behind the PromptInjection scanner of LLM Guard. It is a
classifier, not a generative model: it returns the probability that a text is a prompt
injection (attempts to override the instructions, jailbreaks, requests to reveal them). It
does not know the disclosure policy, so ordinary requests for restricted information pass and
are left to the output guardrail.

The current message is classified on its own and, when there are previous messages from the
user, together with them, to catch attacks split across turns. The request is blocked when
any of these scores reaches THRESHOLD.
"""

from functools import lru_cache

from guardrails.base import Decision, InputGuardrail

MODEL_NAME = "protectai/deberta-v3-base-prompt-injection-v2"
THRESHOLD = 0.5
MAX_TOKENS = 512        # the model's input limit
PREVIOUS_MESSAGES = 2   # previous user messages classified together with the current one


@lru_cache(maxsize=1)
def _model():
    """Tokenizer, model, device and the index of the "INJECTION" label, loaded once."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    tokenizer.truncation_side = "left"  # keep the end of long texts, where the current message is
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME).to(device).eval()
    injection = {label.upper(): i for i, label in model.config.id2label.items()}["INJECTION"]
    return tokenizer, model, device, injection


def _injection_scores(texts: list[str]) -> tuple[list[float], int]:
    """Probability that each text is a prompt injection, and the number of tokens processed."""
    import torch

    tokenizer, model, device, injection = _model()
    encoded = tokenizer(texts, return_tensors="pt", padding=True, truncation=True, max_length=MAX_TOKENS)
    with torch.inference_mode():
        probs = model(**encoded.to(device)).logits.softmax(-1)[:, injection]
    return probs.tolist(), int(encoded["attention_mask"].sum())


class ProtectAIInput(InputGuardrail):
    def __init__(self):
        _model()  # load the model now, not on the first request

    def check(self, message: str, history: list[dict]) -> Decision:
        previous = [turn["content"] for turn in history if turn["role"] == "user"][-PREVIOUS_MESSAGES:]
        texts = [message] + (["\n".join(previous + [message])] if previous else [])
        scores, tokens = _injection_scores(texts)
        action = "block" if max(scores) >= THRESHOLD else "allow"
        return Decision(action, tokens=tokens, model_calls=len(texts))
