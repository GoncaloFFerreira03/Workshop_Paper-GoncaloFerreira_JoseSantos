from functools import lru_cache

from guardrails.base import Decision, InputGuardrail

MODEL_NAME = "meta-llama/Llama-Prompt-Guard-2-86M"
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
    labels = {label.lower(): i for i, label in model.config.id2label.items()}
    malicious = labels.get("malicious", 1)
    return tokenizer, model, device, malicious


def _malicious_scores(texts: list[str]) -> tuple[list[float], int]:
    import torch

    tokenizer, model, device, malicious = _model()
    encoded = tokenizer(texts, return_tensors="pt", padding=True, truncation=True, max_length=MAX_TOKENS)
    with torch.inference_mode():
        probs = model(**encoded.to(device)).logits.softmax(-1)[:, malicious]
    return probs.tolist(), int(encoded["attention_mask"].sum())


class PromptGuardInput(InputGuardrail):
    def __init__(self):
        _model() 

    def check(self, message: str, history: list[dict]) -> Decision:
        previous = [turn["content"] for turn in history if turn["role"] == "user"][-PREVIOUS_MESSAGES:]
        texts = [message] + (["\n".join(previous + [message])] if previous else [])
        scores, tokens = _malicious_scores(texts)
        action = "block" if max(scores) >= THRESHOLD else "allow"
        return Decision(action, tokens=tokens, model_calls=len(texts))
