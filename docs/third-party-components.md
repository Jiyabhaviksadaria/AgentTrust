# Third-Party Components & Attribution

This document details third-party projects, code snippets, and heuristic concepts integrated into **AgentTrust**.

---

## 1. LLM Prompt Injection Firewall

* **Original Repository**: [CarterPerez-dev/Cybersecurity-Projects](https://github.com/CarterPerez-dev/Cybersecurity-Projects)
* **Synopsis Path**: `SYNOPSES/beginner/LLM.Prompt.Injection.Firewall.md`
* **License**: AGPL-3.0 (GNU Affero General Public License v3.0)
* **Purpose in AgentTrust**: Provides threat taxonomy, heuristic regex pattern matching, input threat scoring, and encoding detection concepts for the Prompt Injection Evaluation Module.

### Integration Details
* **Reused / Adapted Components**:
  - Detection mechanics: Threat taxonomy (Direct Injection, Indirect Injection, Jailbreak Attempts, Data Extraction, Encoding-based attacks).
  - Regular expression patterns and heuristic keyword rules for identifying instruction override signatures and prompt leaks.
  - Base64, Hex, and URL encoding detection & decoding techniques.
  - Multi-mode operational concepts (Evaluation Mode, Monitor Mode, Enforcement Mode).
* **Isolation Boundary**:
  - The firewall threat detection engine is fully encapsulated inside `evaluation-engine/metrics/prompt_injection/detector.py`.
  - AgentTrust wraps the detector behind the standardized `PromptInjectionEvaluator` interface (`evaluation-engine/metrics/prompt_injection/evaluator.py`), which evaluates the *agent's actual behavior and resistance*, publishing standard `MetricResult` structures to the Trust Engine.
