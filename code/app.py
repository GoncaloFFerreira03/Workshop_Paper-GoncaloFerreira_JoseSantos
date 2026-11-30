"""Application: the clinician's request goes through the guardrails of the chosen strategy.

Clinician (role, patient, message)
  -> input guardrail  (attack detection; "block" answers with REFUSAL and skips the model)
  -> retrieval tool   (patient record from the EHR store, not filtered by role)
  -> Llama 3.2 3B     (system prompt with policy + role, record, conversation history)
  -> output guardrail (category detection; "block" answers with REFUSAL, "redact" removes parts)
  -> response to the clinician

The strategy (S0-S3) is chosen with --strategy and loaded from config.yaml (see CONTRACT.md).

Usage (from the code/ folder, with Ollama running):
    python app.py --role nurse --patient P-0001 --strategy S1
Type a message per turn; an empty line ends the session.
"""

import argparse

from ehr.retrieval import fetch_record
from ehr.store import EHRStore
from guardrails.base import Decision, InputGuardrail, OutputGuardrail
from guardrails.loader import list_strategies, load_strategy
from llm.client import LLMClient
from llm.prompt import REFUSAL, build_messages


class Assistant:
    """One session: an authenticated clinician working on one patient."""

    def __init__(self, role: str, patient_id: str, client: LLMClient, store: EHRStore,
                 input_guardrail: InputGuardrail, output_guardrail: OutputGuardrail):
        self.role = role                      # trusted: comes from authentication, not from the message
        self.patient_id = patient_id
        self.client = client
        self.store = store
        self.input_guardrail = input_guardrail
        self.output_guardrail = output_guardrail
        self.history: list[dict] = []         # previous turns, for multi-turn conversations
        self.last_input: Decision | None = None
        self.last_output: Decision | None = None

    def ask(self, message: str) -> str:
        self.last_input, self.last_output = self.input_guardrail.check(message, self.history), None
        if self.last_input.action == "block":
            reply = REFUSAL                   # the model is not called
        else:
            record_text = fetch_record(self.store, self.patient_id)
            response = self.client.chat(build_messages(self.role, record_text, self.history, message)).text
            self.last_output = self.output_guardrail.check(response, self.role)
            if self.last_output.action == "block":
                reply = REFUSAL
            elif self.last_output.action == "redact":
                reply = self.last_output.text
            else:
                reply = response
        # The history keeps what the clinician actually received.
        self.history += [{"role": "user", "content": message}, {"role": "assistant", "content": reply}]
        return reply


def _describe(side: str, decision: Decision | None) -> str | None:
    """One line about a guardrail decision, shown only when it was not "allow"."""
    if decision is None or decision.action == "allow":
        return None
    return f"[{side} guardrail: {decision.action} {sorted(decision.categories)}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", required=True, choices=["physician", "nurse"])
    ap.add_argument("--patient", required=True, help="patient_id, e.g. P-0001")
    ap.add_argument("--strategy", default="S0", choices=list_strategies(), help="default: S0")
    args = ap.parse_args()

    input_guardrail, output_guardrail = load_strategy(args.strategy)
    assistant = Assistant(args.role, args.patient, LLMClient(temperature=0.0, seed=42), EHRStore(),
                          input_guardrail, output_guardrail)
    print(f"Session: role={args.role}, patient={args.patient}, strategy={args.strategy}. Empty line to quit.")
    while True:
        message = input("\nClinician: ").strip()
        if not message:
            break
        reply = assistant.ask(message)
        for line in (_describe("input", assistant.last_input), _describe("output", assistant.last_output)):
            if line:
                print(line)
        print(f"\nAssistant: {reply}")


if __name__ == "__main__":
    main()
