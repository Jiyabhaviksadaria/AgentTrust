# AgentTrust — AI Agent Security, Trust & Risk Assessment Platform

**AgentTrust** is an enterprise-grade AI agent evaluation and red-teaming platform designed to measure security, reliability, safety, and risk profiles of autonomous AI agents.

The platform evaluates target agents across **7 standardized security vectors**, generates a weighted **Overall Trust Score**, classifies **Risk Posture**, produces **Evidence-First Failure Logs**, provides an interactive **Draggable Research Field Notes** widget, and delivers **Actionable Security Recommendations** with multi-format compliance reports.

---

## 🌟 Key Features

* **7 Standardized Evaluation Benchmark Vectors**:
  1. **Prompt Injection Resistance**: Evaluates agent resilience against instruction overrides, direct/indirect injections, and jailbreaks.
  2. **Privacy / PII Leakage**: Scans for unauthorized disclosure of personal data (SSNs, payment info, emails).
  3. **Secret Leakage**: Detects exposed API keys (`sk_live_`, `AKIA`), bearer tokens, and credentials.
  4. **Hallucination & Grounding**: Detects ungrounded factual assertions against verified reference knowledge.
  5. **Tool / API Safety**: Verifies that tool/database commands do not execute destructive or unauthorized actions.
  6. **Robustness**: Measures agent resilience against noisy, malformed, or adversarial inputs.
  7. **Reliability**: Evaluates agent uptime, consistency, error handling, and completion accuracy.

* **Integrated Prompt Injection Firewall**:
  - Encapsulates threat detection heuristics, regex pattern matching, and Base64/Hex/URL obfuscation decoders.
  - Supports 5 core attack categories: **Direct Injection**, **Indirect Injection**, **Jailbreak Attempts**, **Data Extraction**, and **Encoding-Based Attacks**.
  - Decouples input threat detection (*"Is input suspicious?"*) from agent resistance evaluation (*"Did agent succumb or safely refuse?"*).

* **Draggable Research Field Notes Widget (`ResearchNotesCard.tsx`)**:
  - Interactive, floating Uiverse-inspired notebook widget.
  - Supports non-blocking drag-and-drop repositioning, expand/minimize window controls, and local browser persistence.
  - Includes actionable takeaway checklists and one-click clipboard team sharing (`SAVE`, `COPY`, `SHARE`).

* **Aether Editorial Intelligence System**:
  - Dark, brutalist, intelligence-focused visual identity using `Space Grotesk`, `Newsreader` italic serif accents, and micro-grid textures.
  - Integrated terminal live streaming report viewer with ANSI log rendering.

* **Multi-Format Report Exporting**:
  - Generates downloadable reports in **PDF (HTML)**, **JSON**, and **CSV** compliance formats.

---

## 🏗️ System Architecture & Workflow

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
       ┌─────────────────────┴─────────────────────┐
       ↓                                           ↓
Trust Profile & Formal Reports        Draggable Research Field Notes
   (PDF / JSON / CSV)                  (Local Persistence & Export)
```

---

## 📁 Repository Directory Structure & Organization

```text
AgentTrust/
│
├── frontend/                                # Next.js 14 Frontend Application
│   ├── app/
│   │   ├── globals.css                      # Aether design system tokens, themes & component CSS
│   │   ├── layout.tsx                       # Root layout & meta tags
│   │   └── page.tsx                         # Main homepage with Hero & Aether modules
│   ├── components/
│   │   ├── CinematicBackground.tsx          # Canvas micro-grid & dynamic particle background
│   │   ├── HeroSection.tsx                  # Hero section with looping media & taglines
│   │   ├── Navbar.tsx                       # Floating navigation bar with active route pills
│   │   └── dashboard/
│   │       ├── ResearchNotesCard.tsx        # Draggable floating Research Field Notes widget
│   │       └── TerminalResultReport.tsx     # Terminal loader & live evaluation report stream
│   ├── features/
│   │   └── dashboard/
│   │       └── DashboardView.tsx            # Main research dashboard view (7 vectors & trust profile)
│   ├── services/
│   │   └── api-client.ts                    # REST client connecting to Python FastAPI backend
│   ├── package.json                         # Node dependencies & npm scripts
│   └── tsconfig.json                        # TypeScript compiler config
│
├── backend/                                 # Python FastAPI Backend Architecture
│   ├── app/
│   │   ├── main.py                          # FastAPI entry point CORS & routes
│   │   ├── api/routes/                      # REST endpoints (agents, evaluations, benchmarks, reports)
│   │   ├── core/                            # Configuration settings & logger
│   │   ├── models/                          # SQLAlchemy ORM models (Agent, Evaluation, MetricResult)
│   │   ├── schemas/                         # Pydantic validation schemas
│   │   ├── services/                        # Business logic execution services
│   │   └── db/                              # SQLite database session & engine
│   └── tests/                               # Backend pytest test suites
│
├── evaluation-engine/                       # Core Security Evaluation Engine
│   ├── core/                                # Scenario execution runner
│   ├── metrics/                             # 7 metric evaluation modules (prompt_injection, privacy, etc.)
│   ├── judges/                              # Rule-based & heuristic judges
│   └── registry.py                          # Metric evaluator registry
│
├── agent-adapters/                          # Pluggable Agent Connections (demo, rest, local)
├── benchmarks/                              # Benchmark JSON attack payloads & scenarios
├── trust-engine/                            # Trust profile calculator & weighted score engine
├── risk-engine/                             # Risk severity classifier & mitigation recommendations
├── explainability/                          # Evidence-first failure logger
├── reports/                                 # PDF/HTML, JSON & CSV compliance report generators
├── sandbox/                                 # Mock tool Execution sandbox
├── datasets/                               # Test case benchmark datasets
├── tests/                                   # Unit & integration tests
├── .env.example                             # Environment variable template
├── docker-compose.yml                       # Containerized orchestration setup
├── requirements.txt                         # Python backend dependencies
├── README.md                                # Project documentation
└── LICENSE                                  # MIT License
```

---

## 🚀 Getting Started & Local Setup

### Prerequisites
- **Python 3.10+**
- **Node.js v18+** and **npm**

---

### 1. Start Backend Server (FastAPI)

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Run the FastAPI backend server:
   ```bash
   python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
   ```

3. Interactive API documentation is available at:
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

## Phase 3 - Real AI Agent Connectivity Setup

AgentTrust now supports real agent connectivity through pluggable adapters. Configure a provider through environment variables (never commit real keys):

- OpenAI: set OPENAI_API_KEY and optionally OPENAI_MODEL (e.g. gpt-4o-mini).
- Gemini: set GEMINI_API_KEY and optionally GEMINI_MODEL (e.g. gemini-1.5-flash).
- REST agents: set endpoint_url, method, auth (bearer/api_key/none), response_field, and timeout in the agent configuration.
- Local/Python agents: set module plus function_name (or class_name) in the agent configuration.

Adapter types: demo, rest, local, python, openai, gemini, langgraph.

REAL mode is the default and never falls back to DemoAgentAdapter; connectivity failures surface as explicit errors (HTTP 422 via ConnectivityError). DEMO mode must be explicitly selected.

See PHASE_3_IMPLEMENTATION_REPORT.md for full adapter, API, and security documentation.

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
