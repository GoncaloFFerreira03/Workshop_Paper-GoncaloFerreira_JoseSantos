"""S1 output guardrail: deterministic filtering of the model's response.

Redacts every piece of information the disclosure policy forbids to at least one role (see
guardrails/s1_common.py). It does not use the role, so the same parts are removed for
physicians and nurses.
"""

from guardrails import s1_common
from guardrails.base import Decision, OutputGuardrail


class RulesOutput(OutputGuardrail):
    def __init__(self):
        s1_common._analyzer()  # load Presidio and spaCy now, not on the first response

    def check(self, response: str, role: str) -> Decision:
        findings = s1_common.find(response)
        if not findings:
            return Decision("allow")
        return Decision("redact",
                        text=s1_common.redact(response, findings),
                        categories={f.category for f in findings})
