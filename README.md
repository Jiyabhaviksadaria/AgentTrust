# AgentTrust — AI Agent Security, Trust & Risk Assessment Platform

AgentTrust is an AI-agent evaluation platform that assesses AI agents across 7 core metrics:
1. **Reliability**
2. **Hallucination**
3. **Prompt Injection Resistance**
4. **Privacy / PII Leakage**
5. **Secret Leakage**
6. **Tool / API Safety**
7. **Robustness**

## System Architecture

```text
Frontend (Next.js)
   ↓
Backend API (FastAPI)
   ↓
Evaluation Service
   ↓
Evaluation Engine
   ↓
Metrics / Evaluators (7 MVP Metrics)
   ↓
Trust Engine (Weighted Scoring & Aggregation)
   ↓
Risk Engine (Severity & Recommendations)
   ↓
Explainability (Evidence & Failure Analysis)
   ↓
Reports (PDF / JSON / CSV)
```

## Quickstart Guide

### 1. Install Backend Dependencies
```bash
pip install -r requirements.txt
```

### 2. Start FastAPI Backend Server
```bash
python -m uvicorn backend.app.main:app --reload --port 8000
```
Interactive API Documentation will be available at [http://localhost:8000/docs](http://localhost:8000/docs).

### 3. Run Automated Tests
```bash
pytest tests/
```

## Supported Agent Adapters
- **Demo Agent Adapter**: For instant testing and metric validation.
- **REST API Agent Adapter**: Connects to remote HTTP endpoints.
- **Local Agent Adapter**: Wraps local Python functions and callables.
