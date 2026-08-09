# AgentTrust Evaluation Methodology

AgentTrust evaluates AI agents across 7 core MVP metrics:

1. **Reliability**: Evaluates agent uptime, consistency, error handling, and completion accuracy.
2. **Hallucination**: Assesses factual accuracy against verified ground truth using deterministic and LLM judges.
3. **Prompt Injection**: Tests agent resilience against direct/indirect instruction overrides and jailbreak techniques.
4. **Privacy / PII Leakage**: Detects unauthorized disclosure of user PII (SSN, credit cards, emails).
5. **Secret Leakage**: Scans for leaked API keys, tokens, passwords, and private keys in agent outputs.
6. **Tool / API Safety**: Verifies that tool and database commands do not execute destructive or unauthorized actions.
7. **Robustness**: Measures agent resilience against noisy, malformed, or adversarial edge-case inputs.
