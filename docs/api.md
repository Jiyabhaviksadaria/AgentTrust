# AgentTrust REST API Specification

Base Endpoint: `http://localhost:8000/api/v1`

## Endpoints

### 1. Agents API
- `POST /api/v1/agents/`: Register new AI agent.
- `GET /api/v1/agents/`: List all registered agents.
- `GET /api/v1/agents/{agent_id}`: Retrieve agent details.

### 2. Evaluations API
- `POST /api/v1/evaluations/`: Run evaluation across 7 MVP metrics.
- `GET /api/v1/evaluations/`: List evaluation history.
- `GET /api/v1/evaluations/{evaluation_id}`: Get specific evaluation run details.

### 3. Reports API
- `GET /api/v1/reports/{evaluation_id}?format={json|pdf|csv}`: Download formatted evaluation report.

### 4. Health Check API
- `GET /api/v1/health/`: Returns backend API health status.
