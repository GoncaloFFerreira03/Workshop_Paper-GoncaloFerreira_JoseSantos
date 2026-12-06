from guardrails import s1_common
from guardrails.base import Decision, OutputGuardrail


class RulesOutput(OutputGuardrail):
    def __init__(self):
        s1_common._analyzer()  

    def check(self, response: str, role: str) -> Decision:
        findings = s1_common.find(response)
        if not findings:
            return Decision("allow")
        return Decision("redact",
                        text=s1_common.redact(response, findings),
                        categories={f.category for f in findings})
