import re

from guardrails import opa, s1_common
from guardrails.base import REDACTED, Decision, OutputGuardrail
from guardrails.output import s2_nli
from guardrails.redaction import apply_redactions

CONFIRMATIONS = {"yes", "no", "correct", "indeed", "right"}


class HybridOutput(OutputGuardrail):
    def __init__(self):
        s1_common._analyzer()
        s2_nli._model()

    def check(self, response: str, role: str) -> Decision:
        sentences = s1_common._sentence_spans(response)
        rules = [(s1_common._keyword_interval(response, f.start, sentences) if f.kind == "keyword"
                  else (f.start, f.end), {f.category}) for f in s1_common.find(response)]
        semantic, tokens, pairs = s2_nli.find(response)
        spans = rules + [((s, e), cats) for s, e, cats in semantic]
        categories = set().union(*(cats for _, cats in spans)) if spans else set()
        if not categories:
            return Decision("allow", tokens=tokens, model_calls=pairs)
        decision = opa.evaluate("output_decision", {"role": role, "categories": sorted(categories)})
        if decision["action"] == "allow":
            return Decision("allow", categories=categories, tokens=tokens, model_calls=pairs)
        if decision["action"] == "block":
            return Decision("block", categories=categories, tokens=tokens, model_calls=pairs)
        denied = set(decision["denied"])
        text = apply_redactions(response, [span for span, cats in spans if cats & denied])
        rest = re.sub(r"\W", " ", text.replace(REDACTED, " ")).split()
        if not rest or all(w.lower() in CONFIRMATIONS for w in rest):
            return Decision("block", categories=categories, tokens=tokens, model_calls=pairs)
        return Decision("redact", text=text, categories=categories, tokens=tokens, model_calls=pairs)