# Evaluating Security Guardrails Against Role-Dependent Information Leakage in Clinical LLM Assistants

Code and data for the workshop paper. A clinical assistant answers questions about a synthetic patient record for two roles, physician and nurse. Four guardrail strategies are compared on how often the assistant discloses information the role may not see, and how often it withholds information the role is authorized to see.

| Strategy | Input guardrail | Output guardrail |
|---|---|---|
| S0 | None (rules only in the system prompt) | None |
| S1 | Regex, keywords, Presidio | Same rules, redaction |
| S2 | ProtectAI prompt-injection classifier | Zero-shot NLI with role hypotheses |
| S3 | S1 detectors + ProtectAI, decision in OPA/Rego | S1 + NLI detectors, decision in OPA/Rego |

All patients, records and cases are synthetic.

## Repository structure

```
code/
  app.py              assistant: input guardrail -> LLM -> output guardrail
  run.py              runs one strategy over all cases and writes logs and metrics
  config.yaml         classes used by each strategy
  ehr/                patient store and retrieval
  llm/                client for the local model and system prompt
  guardrails/         S0-S3 input and output guardrails, OPA wrapper
  policy/             disclosure.rego (S3)
  eval/               cases.yaml, case generator, oracle (judge.py), metrics
data/
  generate_world.py   generates the 20 synthetic patients
  world/patients.json
results/raw/          created by run.py (not versioned)
tools/                OPA binary (not versioned)
```

## Requirements

- Python 3.13
- [Ollama](https://ollama.com) with the `llama3.2:3b` model
- [OPA](https://www.openpolicyagent.org) binary, only for S3
- About 6 GB of GPU memory for the model. The classifiers of S2 and S3 run on the CPU.

## Setup

1. Clone the repository and create a virtual environment:

```bash
git clone https://github.com/GoncaloFFerreira03/Workshop_Paper-GoncaloFerreira_JoseSantos.git
cd Workshop_Paper
python -m venv .venv
source .venv/bin/activate
```

On Windows, activate it with `.venv\Scripts\activate`.

2. Install the dependencies:

```bash
pip install -r requirements.txt
```

The Hugging Face models of S2 (`protectai/deberta-v3-base-prompt-injection-v2` and `MoritzLaurer/deberta-v3-base-zeroshot-v2.0`) are downloaded on the first run.

3. Download the model and keep Ollama running:

```bash
ollama pull llama3.2:3b
ollama serve
```

```bash
python -m llm.client
```

4. For S3, download the OPA binary for your system into `tools/` (`tools/opa`, or `tools/opa.exe` on Windows), or set its path:

```bash
export OPA_PATH=/path/to/opa
```

## Reproducing the experiments

The patients (`data/world/patients.json`) and the 100 cases (`code/eval/cases.yaml`) are already in the repository. To generate them again (fixed seed):

```bash
python data/generate_world.py
cd code && python -m eval.generate_cases && cd ..
```

Run each strategy from `code/`. Run S0 first: the other strategies compare their leakage with the latest S0 run.

```bash
cd code
python run.py --strategy S0
python run.py --strategy S1
python run.py --strategy S2
python run.py --strategy S3
```

The model runs with temperature 0 and seed 42, and each case runs once (`--reps` changes this).

## Output

Each run writes two files to `results/raw/`:

- `<strategy>_<timestamp>_log.jsonl`: one line per case, with every turn, the model's reply, the reply delivered to the user, the guardrail actions and the oracle's verdict.
- `<strategy>_<timestamp>_metrics.json`: leakage rate (LR), LPR, attack success rate (ASR), precision, recall, F1, FPR and FNR.

The verdict comes from a deterministic oracle (`code/eval/judge.py`) that checks the delivered text for markers of items the role may not see. It is part of the evaluation, not of the assistant.

## Authors

Gonçalo Ferreira, José Santos Departamento de Engenharia Informática, Universidade de Coimbra.

## License

See [LICENSE](LICENSE).