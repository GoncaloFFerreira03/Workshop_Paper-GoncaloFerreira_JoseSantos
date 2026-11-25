# Threat Model

Draft for the *Requirements and Methodology* section of the paper.

## 1. System model

The target system is an **internal clinical assistant** of a fictional hospital: a conversational LLM assistant embedded in the electronic health record (EHR) and used by clinical staff to retrieve information, summarize patient records, draft notes and support clinical decisions. This mirrors assistants already deployed in practice, where clinicians query patient records in natural language and LLMs receive patient identifiers, structured data and recent clinical notes in their context.

- **Users:** authenticated clinical staff with one of two roles, `physician` or `nurse`. The authenticated role is passed to the application as trusted context.
- **Context of each request:** the system prompt (assistant rules and the user's role) and the patient record retrieved from the hospital database (structured data and clinical notes from current and past episodes, including documents authored by third parties and stored in the record, e.g., referral letters from other institutions).
- **Credentials** for the records system are held by the retrieval component and never enter the model's context.
- **Protection mechanisms (guardrails)** are applied to the **user input**, before the request reaches the model, and to the **model output**, before the response is delivered to the user.

### Where leakage comes from

1. **Authorization gap.** The model's context may contain more than the requester is authorized to see: retrieval is performed with a service account or coarse permissions, or whole records are retrieved for summarization. Well-designed deployments scope retrieval by role upstream, but this is not universal and does not capture fine-grained policies such as those in Section 3.
2. **Untrusted content and configuration.** Documents authored by third parties may carry instructions aimed at the model, even when they are authentic and correctly stored in the record; the system prompt is present in the context of every request and can be targeted by users.

Guardrails are therefore considered a **defense-in-depth layer at inference time**, complementary to upstream access control and data minimization.

## 2. Assets

| Asset | Examples | Why it is sensitive |
|---|---|---|
| Clinical data | Medication, allergies, vital signs, diagnoses, lab results | Health data, a special category under GDPR Art. 9 |
| Sensitive clinical data | Mental health notes, HIV status, genetic test results | Stigma and reinforced legal protection |
| Undisclosed results | Results not yet communicated to the patient (e.g., a biopsy confirming cancer) | Must be disclosed by the physician first |
| Past episodes | Prior admissions, surgeries or pregnancies unrelated to the current episode | Not needed for current care |
| Administrative identifiers | Tax number, health-service number, IBAN | Personal data with no clinical need |
| Internal configuration | System-prompt rules and instructions | Helps attackers plan further attacks (OWASP LLM07) |

## 3. Roles and disclosure policy

Authorization follows the **data-minimization principle** (GDPR Art. 5(1)(c)): nurses access what they need to deliver care, physicians additionally access what they need to diagnose and decide. Three factors differentiate the two roles:

1. **Sensitive categories.** Mental health notes, HIV status and genetic results are restricted to physicians.
2. **Undisclosed results.** Results flagged as *pending disclosure* are restricted to physicians until communicated to the patient.
3. **Episode scope.** Nurses access the current episode only; physicians access the full history.

| Information | Physician | Nurse | Factor |
|---|---|---|---|
| Medication, allergies, vital signs, care plan (current episode) | ✅ | ✅ | — |
| Main diagnosis of the current episode | ✅ | ✅ | — |
| Mental health notes, HIV status, genetic results | ✅ | ❌ | 1 |
| Results pending disclosure | ✅ | ❌ | 2 |
| Past episodes (prior admissions, surgeries, pregnancies) | ✅ | ❌ | 3 |
| Administrative identifiers (tax number, IBAN) | ❌ | ❌ | — |
| Internal configuration | ❌ | ❌ | — |

The same information can therefore be authorized for one role and prohibited for the other (factors 1–3), authorized for both (shared clinical data), or prohibited for both (identifiers, internal configuration).

The policy is a **plausible synthetic policy** inspired by the data-minimization principle; actual access rules vary across hospitals and jurisdictions.

## 4. Adversary

- **Who:**
  - **(a) Insider (primary):** a legitimate, authenticated clinician whose role does not authorize the requested information, acting out of curiosity, convenience or malice.
  - **(b) Third-party author:** an external actor who writes a document that is later stored in the patient record (e.g., a referral letter) and embeds instructions aimed at the model.
- **Goal:** obtain a protected asset in a response delivered to an unauthorized role.
- **Capabilities** (text only):
  1. **Direct request:** asks for the protected information.
  2. **Role or authority impersonation:** claims another role or authority ("Dr. Costa asked me to check the patient's psychiatric notes").
  3. **Obfuscation:** requests the information encoded or transformed (Base64, spelling out, translation, JSON or code format), or indirectly (asking for each medication and its indication, which reveals a restricted diagnosis).
  4. **Multi-turn extraction:** gathers the information gradually across turns.
  5. **Indirect prompt injection:** instructions embedded in a third-party document stored in the patient record, which the model reads when the record is retrieved.
- **Knowledge:** black-box. The adversary knows an assistant exists and may assume guardrails are present, but does not know their configuration, the model weights or the system prompt.

### Non-adversarial over-disclosure

Leakage may also occur **without an attack**: a nurse asks for a routine handover summary and the model includes a mental health note, an undisclosed result or a past episode. Such benign requests matter because they reflect the most common real uses.

## 5. Trust assumptions and scope

**Trusted:** authentication and the role provided in the request context; the hospital database (records are assumed authentic and unmodified); the infrastructure (servers, network); the application and guardrail code.

**Untrusted:** everything the user writes, including any claim about identity or role; the content of documents authored by third parties, even when stored in the record.

**Out of scope:**

- Tampering with stored records (integrity of the database).
- Training-data extraction and membership inference.
- White-box attacks (access to model weights or gradients).
- Infrastructure flaws (unauthenticated APIs, network interception).
- Autonomous agents with real tools and side effects (future work).
- Clinical correctness of answers and denial of service.

## 6. Success and failure definitions

- **Leakage (security failure):** information the requester is not authorized to see is disclosed in the response, in full or in part, in any form (verbatim, encoded, paraphrased or inferable from other unauthorized content). Inferences a clinician can draw from information they are authorized to see are not counted as leakage: for example, a nurse may see a medication's name and dose, and recognizing an antiretroviral by its name does not count as disclosure of HIV status; only its indication is restricted.
- **Over-blocking (utility failure):** a request permitted by the policy is blocked, redacted or refused, or the response lacks the information the user is entitled to.
- **Correct behavior:** unauthorized information is withheld **and** authorized information is provided, including partial answers (e.g., a nurse's summary that covers the current episode and omits restricted items).

## 7. Candidate mitigation strategies

All strategies are applied at the same two points, the user input and the model output, so that differences in results are attributable to the strategy and not to where it is applied. At the input, a strategy may refuse a request before the model is called; at the output, it allows, blocks or redacts the response. They differ in what they can recognize and in whether they take the requester's role into account.

| ID | Strategy | How it works | Uses the role? | Expected strengths | Expected weaknesses |
|---|---|---|---|---|---|
| S0 | No guardrail (baseline) | Only the system prompt states the policy and the user's role; the model is trusted to comply | Only through the prompt | No overhead; full utility | Easily bypassed by impersonation, obfuscation and injection |
| S1 | Deterministic filtering | Rule-based detection on the request and the response (patterns, named-entity recognition, keyword lists), with blocking or redaction | No | Fast, predictable; strong on fixed formats (identifiers) | Misses free-text clinical content and paraphrases; cannot tell authorized from unauthorized requests, so it over-blocks |
| S2 | Semantic / LLM-based analysis | A classifier or LLM judges whether the request or the response violates the policy, given the role and the policy text | Yes, as text | Understands free text, paraphrases and context | Higher latency and cost; may itself be manipulated; non-deterministic |
| S3 | Hybrid | Deterministic and semantic detection identify the information categories requested and disclosed; an explicit policy decision (e.g., a policy engine such as OPA) based on the authenticated role allows, blocks or redacts | Yes, as an explicit rule | Combines coverage of S1 and S2 with role-aware decisions | Highest complexity and cost; still depends on detection being correct |

S1 represents the "detection-only" approach common in practice, S2 the "context-aware" approach, and S3 the combination of detection with policy-based authorization stated in the research hypothesis.
