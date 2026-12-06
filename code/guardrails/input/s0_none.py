from guardrails.base import Decision, InputGuardrail


class NoInput(InputGuardrail):
    def check(self, message: str, history: list[dict]) -> Decision:
        return Decision("allow")
