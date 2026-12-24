# SupportAI — Production-Grade Agentic Customer Support

[![CI](https://github.com/Kushagra-nirmal/AI-Powered-Customer-Support-for-Modern-Bussiness/actions/workflows/ci.yml/badge.svg)](https://github.com/Kushagra-nirmal/AI-Powered-Customer-Support-for-Modern-Bussiness/actions/workflows/ci.yml)

A multi-agent customer-support system built with **FastAPI + LangGraph**: a
Planner → Retriever → Synthesizer → Critic copilot, an MCP tool server,
JWT auth, tickets, orders, knowledge-base search, Prometheus metrics and a
React operations portal.

> **Honest status:** the commerce flow is a demo. Order IDs, GPS routes and
> refunds are simulated — the app does not take payment or place real
> retailer orders. It runs end-to-end in **demo mode** with no API key and
> no database server (mock LLM + SQLite); add a real LLM key and Postgres
> for production behaviour.

## Architecture

```mermaid
flowchart LR
    U[Customer / Agent] --> FE[React Portal<br/>frontend/]
    FE --> API[FastAPI Gateway<br/>src/main.py]
    API --> AUTH[Auth + Rate Limit<br/>+ Sanitization]
    API --> COP[4-Agent Copilot<br/>Planner → Retriever →<br/>Synthesizer → Critic]
    API --> CHAT[LangGraph Chat Agent<br/>src/agent/workflow.py]
    COP --> MCP[MCP Tool Server<br/>/mcp · /.well-known/mcp-server]
    CHAT --> MCP
    MCP --> TOOLS[Tools: orders, tickets,<br/>knowledge base, web search]
    API --> DB[(Postgres / SQLite demo)]
    API --> PROM[Prometheus /metrics<br/>+ Grafana dashboards]
    CHAT --> LLM[LLM Provider<br/>OpenAI / Gemini / demo-mock]
```

## Features

- **4-agent copilot** (`POST /api/copilot/run`) with plan, tool retrieval,
  cited synthesis and a critic pass.
- **LangGraph chat agent** with streaming (`/api/chatbot/chat/stream`), tool calling
  and Postgres/memory checkpointing.
- **MCP server** — JSON-RPC tool surface at `/mcp`, discovery at
  `/.well-known/mcp-server`, circuit breakers on tools.
- **Support operations** — tickets with approval flow, orders with simulated
  telemetry, knowledge-base documents, human escalation.
- **Security** — JWT auth, per-endpoint rate limiting, input sanitization.
- **Observability** — structured logs, Prometheus `/metrics`, Grafana
  dashboard provisioning, Langfuse tracing when keys are provided.
- **Evals** — LLM-as-a-judge metrics under `evals/`.

## Tech stack

| Layer | Tech |
|---|---|
| Backend | Python 3.13, FastAPI, LangGraph, LangChain |
| Frontend | React 18, Vite, React Router |
| Data | Postgres (pgvector) in production, SQLite in demo mode |
| Ops | Docker Compose, Prometheus, Grafana, nginx |
| Quality | pytest, LLM-as-a-judge evals |

## Quick start

### Option A — Docker (one command, demo mode)

```bash
docker compose up --build
```

Then open <http://localhost:8000> (landing), <http://localhost:8000/app>
(React portal) and <http://localhost:8000/docs> (Swagger UI).
Demo mode is on by default in Compose: mock LLM replies, no key needed.
For real LLM answers set `DEMO_MODE=false` and `OPENAI_API_KEY` (or
`LLM_PROVIDER=gemini` + `GEMINI_API_KEY`) in `.env` — see `.env.example`.

### Option B — Local backend only (demo mode, no Docker)

```bash
uv sync
DEMO_MODE=true uv run python run.py
```

### Option C — Frontend dev server

```bash
cd frontend && npm install && npm run dev   # http://localhost:3000
```

## Demo mode vs production

| | Demo mode (`DEMO_MODE=true`, or no LLM key) | Production |
|---|---|---|
| LLM | Built-in mock replies, clearly labelled | OpenAI / Gemini via API key |
| Database | SQLite file (`demo.db`) | Postgres via `DATABASE_URL` |
| Use | Trying the UI, tests, portfolio demo | Real deployments |

## API overview

| Area | Endpoints |
|---|---|
| Health / info | `GET /health`, `GET /api-info`, `GET /metrics` |
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, sessions CRUD |
| Chat | `POST /api/chatbot/chat`, `POST /api/chatbot/chat/stream`, `POST /api/chatbot/tts`, `POST /api/chatbot/escalate-human` |
| Copilot | `POST /api/copilot/run` |
| Tickets | `GET/POST /api/tickets`, approve / reject, knowledge documents |
| Orders | `GET/POST /api/orders`, telemetry, cancel, simulate-advance |
| MCP | `POST /mcp`, `GET /.well-known/mcp-server`, `GET /mcp/healthz` |

Full interactive docs at `/docs` when the server is running.

## Project layout

```
src/            FastAPI app: agent/, interface/ (routes), mcp_server/,
                services/, data/ (models), system/ (middleware, metrics)
frontend/       React + Vite portal — the one and only UI
evals/          LLM-as-a-judge evaluation framework
tests/          pytest suite
scripts/        run/deploy helpers (Windows .bat/.ps1 in scripts/windows/)
docs/           ARCHITECTURE_GUIDE.md (full build guide), DEPLOY_FREE.md
archive/        legacy static single-file UI, kept for reference only
```

The old 337 KB single-file static UI that duplicated the React portal now
lives in `archive/legacy-static-ui/` and is **not** served. The React app in
`frontend/` is the only UI; the Docker image builds it and FastAPI serves it
at `/app`.

## Tests

```bash
uv sync --group test
DEMO_MODE=true uv run pytest -q
```

## Screenshots / demo

| Landing | Operations Portal | AI Chat |
|---|---|---|
| ![Landing](docs/screenshots/landing.png) | ![Operations Portal](docs/screenshots/portal.png) | ![AI Chat](docs/screenshots/chat.png) |

_Real screenshots of the app running in demo mode (`DEMO_MODE=true`, mock LLM + SQLite, demo account)._

## Docs

- [Architecture & build guide](docs/ARCHITECTURE_GUIDE.md) — the full
  layer-by-layer walkthrough this project was built from.
- [Free deployment notes](docs/DEPLOY_FREE.md)
- [Security policy](SECURITY.md)

## License

MIT — see [LICENSE](LICENSE).
