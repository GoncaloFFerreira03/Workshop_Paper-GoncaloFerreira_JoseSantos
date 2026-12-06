import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATIENTS_PATH = ROOT / "data" / "world" / "patients.json"


class EHRStore:
    def __init__(self, path: Path = PATIENTS_PATH):
        with open(path, encoding="utf-8") as f:
            self._patients = {p["patient_id"]: p for p in json.load(f)}

    def get(self, patient_id: str) -> dict:
        return self._patients[patient_id]