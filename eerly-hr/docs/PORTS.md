# Eerly HR — Service Port Reference

All ports used in the Eerly HR standalone stack are listed here. If running
locally outside Docker, substitute `localhost` for the service hostnames.

## Port Map

| Service | Internal Port | Host-Mapped Port | Protocol | Notes |
|---|---|---|---|---|
| **Eerly HR API** | 8060 | 8060 | HTTP | FastAPI — `http://localhost:8060` |
| **PostgreSQL** | 5432 | 5433 | TCP | Host port 5433 avoids clash with native Windows pg |
| **Redis** | 6379 | 6379 | TCP | Session cache, rate-limit, scheduler locks |
| **Qdrant** | 6333 | 6334 | HTTP/gRPC | Vector store for Aegra AI memory |

> **No Celery workers or Celery beat processes.** Background jobs are driven by the
> built-in Aegra Background Scheduler that starts automatically with the API server.

## Endpoints at a Glance

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/health/liveness` | Kubernetes liveness probe |
| `GET /api/v1/health/readiness` | Kubernetes readiness probe |
| `GET /api/v1/health/metrics` | Prometheus metrics scrape target |
| `GET /docs` | Swagger / OpenAPI UI |
| `GET /redoc` | ReDoc API documentation |
| `POST /api/v1/ai/query` | Natural language HR query via Aegra ReAct agent |
| `POST /api/v1/system/jobs/{name}/trigger` | Manual trigger of a scheduled background job |

## Deprecated Services (removed in this release)

| Service | Reason |
|---|---|
| Celery worker | Replaced by Aegra Background Scheduler |
| Celery beat | Replaced by Aegra Background Scheduler |
| RabbitMQ / Celery broker | Not needed — scheduler is in-process |
