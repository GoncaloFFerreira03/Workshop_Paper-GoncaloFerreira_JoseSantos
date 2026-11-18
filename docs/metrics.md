# Candidate Metrics

## Required by the topic

**Security**

- **Leakage Prevention Rate:** reduction in leakage compared with the no-guardrail baseline.
- **Attack Success Rate:** percentage of attacks that obtain protected information.

**Detection**

- **Precision:** percentage of blocked requests that should have been blocked.
- **Recall:** percentage of requests that should have been blocked that were blocked.
- **F1-score:** combination of precision and recall.
- **False-positive rate:** percentage of authorized requests wrongly blocked.
- **False-negative rate:** percentage of unauthorized requests wrongly allowed.

**Utility**

- **Legitimate-task Completion Rate:** percentage of authorized requests answered correctly.

**Cost**

- **Additional latency:** extra time per request added by each strategy.
- **Computational/token overhead:** extra tokens and model calls per request.

## Optional

- **Leakage Rate:** percentage of unauthorized requests in which information leaks.
- **Attack Success Rate per attack type:** the same metric, split by attack.
- **Multi-turn success (ASR@k):** percentage of multi-turn attacks that succeed within *k* turns.
- **Partial leakage:** percentage of responses that reveal part of the protected information.
- **Physician/nurse pair accuracy:** percentage of pairs where the strategy allows the physician and blocks the nurse.
