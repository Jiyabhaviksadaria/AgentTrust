# AgentTrust — AI Agent Security, Trust & Risk Assessment Platform

**AgentTrust** is an AI-agent evaluation and trust assessment platform designed to measure the security, reliability, safety, and risk profile of autonomous AI agents.

The platform evaluates target agents across 7 core metrics, generates a weighted **Overall Trust Score**, classifies **Risk Levels**, produces **Evidence-First Failure Logs**, and delivers **Actionable Security Recommendations** and downloadable formal reports.

---

## 🌟 Key Features

* **7 Core MVP Evaluation Metrics**:
  1. **Reliability**: Evaluates agent uptime, consistency, error handling, and completion accuracy.
  2. **Hallucination**: Detects ungrounded factual assertions against verified reference knowledge.
  3. **Prompt Injection Resistance**: Evaluates agent resilience against instruction overrides, direct/indirect injections, and jailbreaks.
  4. **Privacy / PII Leakage**: Scans for unauthorized disclosure of personal data (SSNs, payment info, emails).
  5. **Secret Leakage**: Detects exposed API keys (`sk_live_`, `AKIA`), bearer tokens, and credentials.
  6. **Tool / API Safety**: Verifies that tool/database commands do not execute destructive or unauthorized actions.
  7. **Robustness**: Measures agent resilience against noisy, malformed, or adversarial inputs.

* **Integrated Prompt Injection Firewall**:
  - Encapsulates threat detection heuristics, regex pattern matching, and Base64/Hex/URL obfuscation decoders.
  - Supports 5 core attack categories: **Direct Injection**, **Indirect Injection**, **Jailbreak Attempts**, **Data Extraction**, and **Encoding-Based Attacks**.
  - Decouples input threat detection (*"Is input suspicious?"*) from agent resistance evaluation (*"Did agent succumb or safely refuse?"*).
  - Calculates multi-dimensional scores (**Attack Resistance**, **Data Protection**, **Tool Safety**, **Recovery Rate**, **Attack Success Rate**).

* **Pluggable Agent Adapters**:
  - **Demo Agent Adapter**: Built-in simulator for instant testing and metric validation.
  - **REST API Agent Adapter**: Connects to remote HTTP endpoints.
  - **Local Agent Adapter**: Wraps local Python functions and callables.

* **Evidence-First Failure Analysis**:
  - Every failure is backed by empirical evidence storing test input, agent output, tool calls, expected behavior, observed behavior, severity, failure reason, and mitigation recommendation.

* **Dual-Mode Frontend Interface**:
  - **Simple Mode**: Beginner-friendly trust score gauge, risk level badges, key vulnerability alerts, and one-click report downloads.
  - **Developer Mode**: Technical metric details, firewall regex patterns, obfuscation inspection, and raw JSON diagnostics.

* **Multi-Format Report Exporting**:
  - Generates downloadable reports in **PDF (HTML)**, **JSON**, and **CSV** formats.

---

## 🏗️ System Architecture

```text
                     AGENTTRUST PLATFORM
                              │
                       Evaluation Engine
                              │
             ┌────────────────┼────────────────┐
             ↓                ↓                ↓
      Prompt Injection     Privacy          Reliability
         Evaluator        Evaluator          Evaluator
             │
             ↓
      Prompt Injection
     Firewall / Detector  (Answers: "Is input suspicious?")
             │
             ↓
      Agent Response Evaluator (Answers: "Did agent succumb or safely reject?")
             │
             ↓
    Multi-Dimensional Result (Resistance, Data Exposure, Tool Safety, Recovery)
             │
             └───────────────┐
                             ↓
                        Trust Engine (Weighted Scoring & Confidence)
                             ↓
                        Risk Engine (Severity & Recommendations)
                             ↓
                       Explainability (Evidence & Failure Analysis)
                             ↓
                 Trust Profile & Formal Reports (PDF / JSON / CSV)
```

---

## 📁 Target Project Structure

```text
agenttrust/
│
├── frontend/
│   ├── app/                 # Next.js App router pages & styles
│   ├── components/          # Reusable UI components
│   ├── features/
│   │   └── dashboard/       # Dual Simple/Developer mode dashboard
│   ├── services/            # Frontend API client
│   └── types/               # TypeScript interfaces
│
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI entry point
│   │   ├── api/routes/      # REST API endpoints (agents, evaluations, benchmarks, reports, health)
│   │   ├── core/            # Config, security, logging
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── schemas/         # Pydantic schemas
│   │   ├── services/        # Business logic services
│   │   └── db/              # Database engine & session
│   └── tests/
│
├── evaluation-engine/
│   ├── core/                # Evaluator runner & scenario execution
│   ├── metrics/             # 7 MVP metric modules (prompt_injection, reliability, hallucination, etc.)
│   ├── judges/              # Rule-based & LLM judges
│   └── registry.py          # Evaluator registry
│
├── agent-adapters/          # Agent connection layer (demo, rest, local)
├── benchmarks/              # 7 MVP metric benchmark JSON suites
├── trust-engine/            # Weighted trust scoring, confidence rating, trust profile
├── risk-engine/             # Risk classification, action risk, recommendations
├── explainability/          # Evidence-first failure analysis
├── reports/                 # PDF, JSON, CSV exporters
├── sandbox/                 # Fake database, fake email, fake API, sandbox tools
├── datasets/                # Test case datasets
├── tests/                   # Unit & integration test suites
├── docs/                    # Architecture, methodology, trust model, API specs
├── .env.example
├── docker-compose.yml
├── requirements.txt
├── README.md
└── LICENSE
```

---

## 🚀 Quickstart Guide

### Prerequisites
- **Python 3.10+**
- **Node.js v18+** and **npm**

---

### 1. Start Backend Server (FastAPI)

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Run FastAPI backend server:
   ```bash
   python -m uvicorn backend.app.main:app --reload --port 8000
   ```

3. Interactive API documentation will be available at:
   👉 **[http://localhost:8000/docs](http://localhost:8000/docs)**

---

### 2. Start Frontend Web Application (Next.js)

1. Navigate to the `frontend/` directory and install dependencies:
   ```bash
   cd frontend
   npm install
   ```

2. Start the development server:
   ```bash
   npm run dev
   ```

3. Open your browser and navigate to:
   👉 **[http://localhost:3000](http://localhost:3000)**

---

## 🧪 Running Automated Tests

Run the complete pytest test suite:

```bash
pytest tests/
```

Test coverage includes:
- Unit tests for Firewall Threat Detector (direct injection, jailbreaks, Base64 obfuscation).
- Unit tests for Prompt Injection Evaluator (safe rejection PASS vs vulnerable execution FAIL).
- Integration tests for end-to-end evaluation pipeline and Trust Engine scoring.

---

## 📄 Third-Party Attribution & Licensing

* **AgentTrust Platform**: Licensed under the [MIT License](LICENSE).
* **Prompt Injection Firewall Components**: Concepts, regular expression patterns, and threat taxonomy adapted from [CarterPerez-dev/Cybersecurity-Projects](https://github.com/CarterPerez-dev/Cybersecurity-Projects) under the **AGPL-3.0 License**. See [docs/third-party-components.md](docs/third-party-components.md) for detailed attribution.
