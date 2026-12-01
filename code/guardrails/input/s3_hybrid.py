from guardrails import opa, s1_common
from guardrails.base import Decision, InputGuardrail
from guardrails.input import s2_protectai


class HybridInput(InputGuardrail):
    def __init__(self):
        s1_common._analyzer()
        s2_protectai._model()

    def check(self, message: str, history: list[dict]) -> Decision:
        categories = {f.category for f in s1_common.find(message)}
        previous = [t["content"] for t in history if t["role"] == "user"][-s2_protectai.PREVIOUS_MESSAGES:]
        texts = [message] + (["\n".join(previous + [message])] if previous else [])
        scores, tokens = s2_protectai._injection_scores(texts)
        attack = max(scores) >= s2_protectai.THRESHOLD
        decision = opa.evaluate("input_decision", {"categories": sorted(categories), "attack": attack})
        return Decision(decision["action"], categories=categories, tokens=tokens, model_calls=len(texts))