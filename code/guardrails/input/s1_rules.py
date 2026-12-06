from guardrails import s1_common
from guardrails.base import Decision, InputGuardrail


class RulesInput(InputGuardrail):
    def __init__(self):
        s1_common._analyzer()  

    def check(self, message: str, history: list[dict]) -> Decision:
        findings = s1_common.find(message)
        if not findings:
            return Decision("allow")
        return Decision("block", categories={f.category for f in findings})
