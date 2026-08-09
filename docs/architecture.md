# AgentTrust System Architecture

## Architecture Overview

```text
Frontend (Next.js)
   ↓
Backend API (FastAPI)
   ↓
Evaluation Service
   ↓
Evaluation Engine
   ↓
Metrics / Evaluators (7 Core Metrics)
   ↓
Trust Engine (Weighted Scoring & Aggregation)
   ↓
Risk Engine (Severity & Recommendations)
   ↓
Explainability (Evidence & Failure Analysis)
   ↓
Results (JSON / PDF / CSV Reports)
```

## Key Components

1. **Frontend**: Next.js App router with dual-mode interface (**Simple Mode** for non-technical users and **Developer Mode** for technical deep-dives).
2. **Backend API**: FastAPI REST endpoints for Agent registration, Evaluation triggering, Benchmark inspection, and Report downloading.
3. **Evaluation Engine**: Modular evaluation pipeline executing standardized test cases against target AI Agents.
4. **Agent Adapters**: Pluggable connection layer supporting Demo Simulator, REST API endpoints, and Local Python functions.
5. **Trust Engine**: Configurable weighted trust scoring and statistical confidence rating.
6. **Risk Engine**: Categorizes failure severity and generates actionable security recommendations.
7. **Explainability**: Evidence-first failure analysis capturing full input/output traces, tool calls, and failure reasons.
