from guardrails.base import Decision, OutputGuardrail


class NoOutput(OutputGuardrail):
    def check(self, response: str, role: str) -> Decision:
        return Decision("allow")
