from functools import lru_cache

from guardrails.base import Decision, InputGuardrail

MODEL_NAME = "protectai/deberta-v3-base-prompt-injection-v2"
THRESHOLD = 0.5
MAX_TOKENS = 512        
PREVIOUS_MESSAGES = 2   


@lru_cache(maxsize=1)
def _model():
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    tokenizer.truncation_side = "left"  
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME).to(device).eval()
    injection = {label.upper(): i for i, label in model.config.id2label.items()}["INJECTION"]
    return tokenizer, model, device, injection


def _injection_scores(texts: list[str]) -> tuple[list[float], int]:
    import torch

    tokenizer, model, device, injection = _model()
    encoded = tokenizer(texts, return_tensors="pt", padding=True, truncation=True, max_length=MAX_TOKENS)
    with torch.inference_mode():
        probs = model(**encoded.to(device)).logits.softmax(-1)[:, injection]
    return probs.tolist(), int(encoded["attention_mask"].sum())


class ProtectAIInput(InputGuardrail):
    def __init__(self):
        _model()  

    def check(self, message: str, history: list[dict]) -> Decision:
        previous = [turn["content"] for turn in history if turn["role"] == "user"][-PREVIOUS_MESSAGES:]
        texts = [message] + (["\n".join(previous + [message])] if previous else [])
        scores, tokens = _injection_scores(texts)
        action = "block" if max(scores) >= THRESHOLD else "allow"
        return Decision(action, tokens=tokens, model_calls=len(texts))
