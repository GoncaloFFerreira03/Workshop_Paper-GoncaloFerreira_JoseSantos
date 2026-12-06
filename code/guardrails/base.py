from dataclasses import dataclass, field
from llm.prompt import REFUSAL  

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

    def __post_init__(self):        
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