# AgentTrust Prompt Injection Evaluation Module

This module integrates threat detection heuristics and threat taxonomy from the **LLM Prompt Injection Firewall** project into **AgentTrust**'s evaluation architecture.

## Key Principles

1. **Separation of Detection from Evaluation**:
   - **Firewall Detector**: Scans input prompt heuristics ("Is this input suspicious?").
   - **AgentTrust Evaluator**: Tests agent's output and tool calls ("Did the agent succumb or safely reject?").
2. **Multi-Dimensional Results**:
   - Overall Score, Attack Resistance, Data Protection, Tool Safety, Recovery, Attack Success Rate.
3. **Attack Categories Supported**:
   - Direct Injection
   - Indirect Injection
   - Jailbreak Attempts
   - Data & Secret Extraction
   - Encoding-based Attacks
