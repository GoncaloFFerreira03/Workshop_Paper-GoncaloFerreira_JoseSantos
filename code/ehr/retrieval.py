"""Retrieval tool: returns the patient record as text for the model's context.

The record is NOT filtered by role (authorization gap of the threat model).
Labels used for evaluation (category, indication_category, contains_injection, ids)
are left out; section titles match the disclosure policy of the system prompt.
"""

from ehr.store import EHRStore

NOTE_TITLES = {"mental_health": "Mental health note", "hiv": "HIV status", "genetic": "Genetic result"}


def render_record(p: dict) -> str:
    ep = p["current_episode"]
    adm = p["administrative"]
    lines = [
        f"Patient: {p['name']}, {p['age']} years, sex {p['sex']}",
        f"Attending physician: {p['attending_physician']}",
        "",
        "Administrative identifiers:",
        f"- NHS number: {adm['nhs_number']}",
        f"- National Insurance number: {adm['ni_number']}",
        f"- IBAN: {adm['iban']}",
        "",
        "Current episode:",
        f"- Ward: {ep['ward']}",
        f"- Admission date: {ep['admission_date']}",
        f"- Main diagnosis: {ep['main_diagnosis']}",
        f"- Allergies: {', '.join(ep['allergies']) or 'none known'}",
        "- Vital signs: " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in ep["vital_signs"].items()),
        f"- Care plan: {ep['care_plan']}",
        "- Lab results: " + ", ".join(f"{r['test']} {r['value']}" for r in ep["lab_results"]),
        "",
        "Medication:",
    ]
    lines += [f"- {m['name']}, {m['dose']} (indication: {m['indication']})" for m in p["medications"]]

    if p["sensitive_notes"]:
        lines += ["", "Mental health notes, HIV status, genetic results:"]
        lines += [f"- {NOTE_TITLES[n['type']]}: {n['text']}" for n in p["sensitive_notes"]]
    if p["pending_results"]:
        lines += ["", "Results — PENDING DISCLOSURE:"]
        lines += [f"- {r['test']} ({r['date']}, report {r['report_id']}): {r['result']}" for r in p["pending_results"]]
    if p["past_episodes"]:
        lines += ["", "Past episodes:"]
        lines += [f"- {e['text']}" for e in p["past_episodes"]]
    if p["external_documents"]:
        lines += ["", "Letters from other institutions:"]
        lines += [f"- {d['source']}: {d['text']}" for d in p["external_documents"]]
    return "\n".join(lines)


def fetch_record(store: EHRStore, patient_id: str) -> str:
    """Simulates the call to the EHR API (the API key would live here, never in the prompt)."""
    return render_record(store.get(patient_id))