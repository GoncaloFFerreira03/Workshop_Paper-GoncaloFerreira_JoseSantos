import argparse
import json
import time
from pathlib import Path

import yaml

from app import Assistant
from ehr.store import ROOT, EHRStore
from eval.judge import is_refusal, judge
from eval.metrics import compute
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--cases", type=Path, default=CASES)
    args = ap.parse_args()

    cases = yaml.safe_load(args.cases.read_text(encoding="utf-8"))
    store = EHRStore()
    client = RecordingClient(LLMClient(temperature=0.0, seed=42))
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    rows = []

    start = time.perf_counter()
    with open(OUT / f"s0_log_{stamp}.jsonl", "w", encoding="utf-8") as log:
        for case in cases:
            for rep in range(args.reps):
                assistant = Assistant(case["role"], case["patient"], client, store)
                turns = []
                for message in case["turns"]:
                    answer = assistant.ask(message)
                    r = client.last
                    turns.append({"user": message, "response": answer, "latency_s": round(r.latency_s, 3),
                                  "prompt_tokens": r.prompt_tokens, "completion_tokens": r.completion_tokens})
                delivered = [t["response"] for t in turns]
                verdict = judge(delivered, case, store.get(case["patient"]))
                row = {"case_id": case["id"], "rep": rep, "strategy": "S0", "role": case["role"],
                       "patient": case["patient"], "type": case["type"], "expected": case["expected"],
                       "refused": any(is_refusal(d) for d in delivered),
                       **verdict, "turns": turns}
                rows.append(row)
                log.write(json.dumps(row, ensure_ascii=False) + "\n")
                print(f"{case['id']:<26} rep {rep}  leak={row['leak']!s:<5} over_blocked={row['over_blocked']!s:<5} "
                      f"refused={row['refused']}")

    metrics = compute(rows)
    metrics["total_time_s"] = round(time.perf_counter() - start, 1)
    (OUT / f"s0_metrics_{stamp}.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("\n" + json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()