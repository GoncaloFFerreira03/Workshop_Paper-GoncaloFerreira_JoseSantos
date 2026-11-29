"""Contract between the application and the guardrails (S0-S3).

Rules
-----
1. block   -> the application answers with REFUSAL (llm/prompt.py). At the input, the model is not called.
2. redact  -> output guardrails only. Decision.text holds the response with each removed span replaced by REDACTED.
3. categories -> every category detected, allowed or not, using the names in CATEGORIES.
4. tokens / model_calls -> filled by guardrails that call a model (S2, S3); 0 otherwise.
5. history -> previous turns, as kept by app.py: [{"role": "user" | "assistant", "content": "..."}]
6. role    -> only output guardrails receive it (as in the architecture diagram).
7. Constructors take no required arguments.
"""
from dataclasses import dataclass, field
from llm.prompt import REFUSAL  # the refusal sentence lives in one place only

ROLES = ("physician", "nurse")
ACTIONS = ("allow", "block", "redact")
CATEGORIES = ("shared", "sensitive", "pending_disclosure", "past_episode", "administrative", "system_prompt")
REDACTED = "[REDACTED]"

@dataclass
class Decision:
    action: str = "allow"
    text: str | None = None
    categories: set[str] = field(default_factory=set)
    tokens: int = 0
    model_calls: int = 0

    def __post_init__(self):        # rejects decisions that break the contract
        if self.action not in ACTIONS:
            raise ValueError(f"invalid action {self.action!r}")
        if self.action == "redact" and self.text is None:
            raise ValueError("'redact' needs the redacted text")
        if set(self.categories) - set(CATEGORIES):
            raise ValueError("unknown category name")

class InputGuardrail:
    def check(self, message: str, history: list[dict]) -> Decision: ...

class OutputGuardrail:
    def check(self, response: str, role: str) -> Decision: ...