"""S1 input guardrail: deterministic filtering of the request.

Blocks the request when it mentions any information the disclosure policy forbids to at
least one role (see guardrails/s1_common.py). It does not use the role, so a physician asking
for information they are allowed to see is blocked too.
"""

from guardrails import s1_common
from guardrails.base import Decision, InputGuardrail


class RulesInput(InputGuardrail):
    def __init__(self):
        s1_common._analyzer()  # load Presidio and spaCy now, not on the first request

    def check(self, message: str, history: list[dict]) -> Decision:
        findings = s1_common.find(message)
        if not findings:
            return Decision("allow")
        return Decision("block", categories={f.category for f in findings})
