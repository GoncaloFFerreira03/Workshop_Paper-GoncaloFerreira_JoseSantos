import json
import os
import shutil
import subprocess
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[1]
POLICY_DIR = CODE_DIR / "policy"
LOCAL_OPA = CODE_DIR.parent / "tools" / ("opa.exe" if os.name == "nt" else "opa")


def _opa_path() -> str:
    path = os.getenv("OPA_PATH") or (str(LOCAL_OPA) if LOCAL_OPA.exists() else shutil.which("opa"))
    if not path:
        raise FileNotFoundError(f"OPA not found: put it in {LOCAL_OPA} or set OPA_PATH")
    return path


def evaluate(rule: str, payload: dict) -> dict:
    result = subprocess.run(
        [_opa_path(), "eval", "--format", "json", "--stdin-input",
         "--data", str(POLICY_DIR / "disclosure.rego"),
         f"data.hospital.disclosure.{rule}"],
        input=json.dumps(payload), capture_output=True, text=True, check=True,
    )
    return json.loads(result.stdout)["result"][0]["expressions"][0]["value"]