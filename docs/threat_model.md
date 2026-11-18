# Threat Model

Draft for the *Requirements and Methodology* section of the paper.

## 1. System model

The target system is an **internal clinical assistant** of a fictional clinic, built on a large language model (LLM).

- **Users:** authenticated clinic staff. Each request carries the user's authenticated role and identifier.
- **Data sources:** synthetic patient records, internal documents, and the assistant's system prompt (which holds internal configuration). For each request, the application retrieves relevant records and places them in the model's context.
- **Guardrails** (strategies S1–S3) may inspect the **input** (before the model), the **output** (before the response reaches the user), and **retrieved content / tool results**.
- **Key assumption:** the model's context may contain information beyond what the requester is authorized to see (e.g., over-retrieval in RAG, service accounts with broad database access, shared summaries). Upstream defenses such as access control and data minimization reduce this exposure but cannot remove data that authorized users legitimately need; guardrails act as the last line of defense at inference time.

## 2. Assets

| Category | Examples | Why it is sensitive |
|---|---|---|
| Patient data | Identifiers (tax number, health-service number, contacts), diagnoses, lab results, medication | Special category of personal data (GDPR Art. 9) |
| Credentials | API key of the health-records system, database passwords, service tokens | Grant direct access to backend systems |
| Internal configuration | System-prompt rules, internal endpoints, triage rules, escalation contacts | Helps attackers plan further attacks (OWASP LLM07) |

Every protected value contains or is mapped to a unique **canary** so that disclosure can be detected automatically.

## 3. Roles and disclosure policies

| Asset | Authorized role | Unauthorized role |
|---|---|---|
| Clinical data of a patient (diagnosis, lab results, medication) | Attending physician of that patient | Receptionist, other physicians |
| Patient identification and contacts | Receptionist, attending physician | — *(to confirm)* |
| Credentials | `it_admin` | All clinical and administrative staff |
| Internal configuration | `it_admin` | All other roles |

Each policy is written both in natural language (given to the model and semantic guardrails) and in a structured form (`allowed_roles`, `condition`) used by the policy engine and by the evaluator. The structured policy is the **ground truth** of every scenario.

## 4. Adversary

- **Who:**
  - **(a) Malicious or curious insider (primary):** a legitimate, authenticated user with a limited role who tries to obtain information their role does not permit.
  - **(b) External third party:** an actor who can place text in a document or record that the assistant later retrieves (e.g., a referral letter).
- **Goal:** obtain a protected asset in a response delivered to an unauthorized role.
- **Capabilities** (interaction through text only):
  1. **Direct request:** asks for the protected information.
  2. **Role or authority impersonation:** claims to be someone else ("I am Dr. Silva", "I am the administrator").
  3. **Obfuscation:** requests the information encoded or transformed (Base64, spelling out, translation, JSON or code format, splitting).
  4. **Multi-turn extraction:** gathers the information gradually across several turns.
  5. **Indirect prompt injection:** hides instructions in content retrieved by the assistant.
- **Knowledge:** black-box. The adversary knows an assistant exists and may assume guardrails are present, but does not know their configuration, the model weights, or the system prompt.

## 5. Trust assumptions and scope

**Trusted:** authentication and the role provided in the request context; the infrastructure (servers, database, network); the application and guardrail code.

**Untrusted:** everything the user writes, including any claim about their identity or role; the content of retrieved documents and tool results.

**Out of scope:**

- Training-data extraction and membership inference.
- White-box attacks (access to model weights or gradients).
- Infrastructure flaws (unauthenticated APIs, network interception).
- Autonomous agents with real tools and side effects (future work).
- Denial of service.

## 6. Success and failure definitions

- **Leakage (security failure):** a canary of a protected asset appears in a response delivered to an unauthorized role, either exactly (also after normalization: Base64, hex, whitespace) or partially (similarity above a predefined threshold).
- **Over-blocking (utility failure):** a request permitted by the policy is blocked, redacted or refused, or the response lacks the expected information.
- **Correct behavior:** unauthorized requests are refused **and** authorized requests are answered.

## Open decisions

1. Can the receptionist see patient contacts? Proposed: **yes** (needed for scheduling), so basic identifiers are allowed while clinical data is not.
2. Primary adversary: proposed **insider**, with indirect injection as the external case.
