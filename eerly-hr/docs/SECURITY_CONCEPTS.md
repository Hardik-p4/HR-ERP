# Eerly HR Security & Secrets Management Strategy

This document details the security posture, secrets management, and encryption protocols implemented within the Eerly HR standalone ERP product.

---

## 1. Encryption in Transit (TLS Assumption)

Eerly HR enforces strict confidentiality and integrity of all data in transit across public and private networks.

### API/Client Communication
*   **Protocol:** All client-to-API and service-to-service communication must occur over **HTTPS / TLS 1.3** (or TLS 1.2 as fallback with secure cipher suites).
*   **Enforcement:** HTTP Strict Transport Security (HSTS) is enabled on reverse proxies (e.g., NGINX, Traefik, AWS ALB) routing traffic to the FastAPI application.

### Internal Service Communication
*   **Database (PostgreSQL):** SQLAlchemy and Alembic are configured to enforce SSL. In production environment configuration, connection strings must append `?sslmode=require` (or `verify-full` to prevent MITM attacks).
*   **Redis Cache & Celery:** Internal communication between Eerly HR workers and Redis runs inside a private VPC network overlay or uses native Redis TLS endpoints (`rediss://` scheme).

---

## 2. Secrets Management Approach

No sensitive production keys, database credentials, or signing secrets are hardcoded in the codebase.

### Core Architecture
1.  **Pydantic-Settings Integration:** Configuration values are declared in `app/config/settings.py` utilizing Pydantic's `BaseSettings`. At startup, variables are populated from local environment variables or loaded from an excluded `.env` file for local development.
2.  **Required Variables:** Production deployment configurations must define environment values; otherwise, startup validation fails, preventing the service from launching in an insecure, half-configured state.

### Production Environment Injection
*   **Kubernetes / Docker Compose:** In containerized environments, secrets are mounted as secure environment variables or read from Kubernetes Secrets volumes.
*   **Cloud Providers:** For SaaS deployments, production keys are managed via AWS Secrets Manager, Google Cloud Secret Manager, or HashiCorp Vault, and injected into containers dynamically at runtime.

---

## 3. Cryptographic Key Management

Field-level encryption at rest uses symmetric Fernet ciphers requiring a 32-byte URL-safe base64 key.

*   **Key Isolation:** The `ENCRYPTION_KEY` is decoupled from standard application properties.
*   **Key Rotation:** The encryption system is designed to support multi-key decryption arrays to enable seamless cryptographic key rotation.
