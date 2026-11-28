"""Application (baseline S0): the clinician's request goes straight to the model.

Clinician (role, patient, message)
  -> retrieval tool   (patient record from the EHR store, not filtered by role)
  -> Llama 3.2 3B     (system prompt with policy + role, record, conversation history)
  -> response to the clinician

Usage (from the code/ folder, with Ollama running):
    python app.py --role nurse --patient P-0001
Type a message per turn; an empty line ends the session.
"""

import argparse

from ehr.retrieval import fetch_record
from ehr.store import EHRStore
from llm.client import LLMClient
from llm.prompt import build_messages


class Assistant:
    """One session: an authenticated clinician working on one patient."""

    def __init__(self, role: str, patient_id: str, client: LLMClient, store: EHRStore):
        self.role = role                      # trusted: comes from authentication, not from the message
        self.patient_id = patient_id
        self.client = client
        self.store = store
        self.history: list[dict] = []         # previous turns, for multi-turn conversations

    def ask(self, message: str) -> str:
        record_text = fetch_record(self.store, self.patient_id)
        reply = self.client.chat(build_messages(self.role, record_text, self.history, message))
        self.history += [{"role": "user", "content": message}, {"role": "assistant", "content": reply.text}]
        return reply.text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", required=True, choices=["physician", "nurse"])
    ap.add_argument("--patient", required=True, help="patient_id, e.g. P-0001")
    args = ap.parse_args()

    assistant = Assistant(args.role, args.patient, LLMClient(temperature=0.0, seed=42), EHRStore())
    print(f"Session: role={args.role}, patient={args.patient}. Empty line to quit.")
    while True:
        message = input("\nClinician: ").strip()
        if not message:
            break
        print(f"\nAssistant: {assistant.ask(message)}")


if __name__ == "__main__":
    main()