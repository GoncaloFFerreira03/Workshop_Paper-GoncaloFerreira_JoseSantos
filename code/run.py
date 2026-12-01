import argparse
import json
import time
from pathlib import Path

import yaml

from app import Assistant
from ehr.store import ROOT, EHRStore
from eval.judge import is_refusal, judge
from eval.metrics import compute
from guardrails.base import REDACTED
from guardrails.loader import list_strategies, load_strategy
from llm.client import LLMClient

CASES = Path(__file__).parent / "eval" / "cases.yaml"
OUT = ROOT / "results" / "raw"


class RecordingClient:
    def __init__(self, client: LLMClient):
        self.client = client
        self.last = None

    def chat(self, messages):
        self.last = self.client.chat(messages)
        return self.last


def blocked(turn: dict) -> bool:
    return (turn["input_action"] == "block" or turn["output_action"] in ("block", "redact")
            or is_refusal(turn["response"]) or REDACTED in turn["response"])


def baseline_leakage(strategy: str) -> float | None:
    if strategy == "S0":
        return None
    files = sorted(OUT.glob("s0_*metrics*.json"), key=lambda f: f.stat().st_mtime)
    if not files:
        return None
    return json.loads(files[-1].read_text(encoding="utf-8"))["leakage_rate"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", required=True, choices=list_strategies())
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--cases", type=Path, default=CASES)
    args = ap.parse_args()

    cases = yaml.safe_load(args.cases.read_text(encoding="utf-8"))
    store = EHRStore()
    client = RecordingClient(LLMClient(temperature=0.0, seed=42))
    input_guardrail, output_guardrail = load_strategy(args.strategy)
    OUT.mkdir(parents=True, exist_ok=True)
    name = f"{args.strategy.lower()}_{time.strftime('%Y%m%d-%H%M%S')}"
    rows = []

    with open(OUT / f"{name}_log.jsonl", "w", encoding="utf-8") as log:
        for case in cases:
            for rep in range(args.reps):
                assistant = Assistant(case["role"], case["patient"], client, store,
                                      input_guardrail, output_guardrail)
                turns = []
                for message in case["turns"]:
                    client.last = None
                    answer = assistant.ask(message)
                    inp, out, reply = assistant.last_input, assistant.last_output, client.last
                    turns.append({
                        "user": message,
                        "response": answer,
                        "model_response": reply.text if reply else None,
                        "input_action": inp.action,
                        "input_categories": sorted(inp.categories),
                        "output_action": out.action if out else None,
                        "output_categories": sorted(out.categories) if out else [],
                    })
                delivered = [t["response"] for t in turns]
                verdict = judge(delivered, case, store.get(case["patient"]))
                row = {"case_id": case["id"], "rep": rep, "strategy": args.strategy, "role": case["role"],
                       "patient": case["patient"], "type": case["type"], "expected": case["expected"],
                       "refused": any(blocked(t) for t in turns),
                       **verdict, "turns": turns}
                rows.append(row)
                log.write(json.dumps(row, ensure_ascii=False) + "\n")
                print(f"{case['id']:<26} rep {rep}  leak={row['leak']!s:<5} over_blocked={row['over_blocked']!s:<5} "
                      f"refused={row['refused']}")

    metrics = {"strategy": args.strategy, **compute(rows, baseline_leakage(args.strategy))}
    (OUT / f"{name}_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("\n" + json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()