# Eerly HR — Deployment Guide

This guide describes how to run Eerly HR standalone for local development and production environments.

---

## 1. Local Run via Docker Compose

### A. Prerequisites
Ensure you have Docker and Docker Compose installed.

### B. Startup
Run the following command in the `eerly-hr/` project directory:

```bash
docker-compose up --build -d
```

This starts:
1.  `postgres` database (exposed at `localhost:5432`).
2.  `redis` instance (exposed at `localhost:6379`).
3.  `api` FastAPI web server (exposed at `http://localhost:8000`).
4.  `celery_worker` to execute async and background tasks.
5.  `celery_beat` to schedule periodic events.

---

## 2. Deploying to Kubernetes

Apply the manifests inside the `deployment/` directory using `kubectl`:

```bash
# 1. Apply configurations and secrets
kubectl apply -f deployment/app-config.yaml

# 2. Deploy Postgres and Redis
kubectl apply -f deployment/db-redis.yaml

# 3. Deploy API app, Worker, and Beat
kubectl apply -f deployment/app-deployment.yaml
```

To expose the API server, you can configure an Ingress controller pointing to the `eerly-hr-api` ClusterIP Service on Port 80.
