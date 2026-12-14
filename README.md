<div align="center">
  <img width="800" alt="Anki Generator — Smart flashcards. Learning that evolves." src="./docs/assets/anki-generator-banner.png" />

  [![CI](https://github.com/WillamesCampos/anki_generator/actions/workflows/ci.yml/badge.svg)](https://github.com/WillamesCampos/anki_generator/actions/workflows/ci.yml)
  [![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
  [![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit&logoColor=white)](https://github.com/pre-commit/pre-commit)
</div>

# Anki Generator

A flashcard platform inspired by Anki: decks, cards and **FSRS spaced repetition**,
with an AI agent for study feedback and card suggestions, WhatsApp reminders,
weekly PDF reports and export to Anki's native `.apkg` format.

The project is a production-style monorepo: a multi-tenant Django API, FastAPI
microservices, async workers and a React SPA, all running under Docker Compose
and gated by CI.

## Highlights

- **Multi-tenant by construction.** Every MongoDB repository method requires an `owner_id` that is embedded in the query itself, so it cannot be forgotten. Tenant isolation is covered by tests against real databases.
- **Secure auth.** JWT with a Redis-backed refresh-token blocklist (instant logout), Google OAuth, password reset by e-mail, group-based permissions and 10 req/s rate limiting.
- **Service-to-service JWT.** Django signs short-lived HS256 tokens that the FastAPI services verify locally, with zero-downtime key rotation via `kid`.
- **Spaced repetition.** FSRS, the same algorithm Anki uses, with per-deck statistics computed by MongoDB aggregation pipelines.
- **Resilient async export.** Anki `.apkg` exports run in Celery, are cached by a content hash, stored in a private S3 bucket and downloaded through presigned URLs. Calls to the microservice go through exponential retry inside a Redis-backed circuit breaker, validated by simulating a real outage.
- **Data lifecycle.** Soft delete with a 7-day retention window, purged daily by a Celery Beat job.
- **Delivery pipeline.** GitHub Actions runs lint, backend tests against real Postgres/MongoDB/Redis, frontend tests and a mandatory changelog check. SemVer tags publish Docker images to GHCR.

## Architecture

```mermaid
flowchart LR
    SPA["React SPA<br/>(Vite)"] -->|"REST /api/v1"| API

    subgraph Django["Django + DRF"]
        API["accounts · decks<br/>JWT · OAuth · FSRS"]
    end

    API --> PG[("PostgreSQL<br/>users · groups")]
    API --> Mongo[("MongoDB<br/>decks · cards · reviews")]
    API --> Redis[("Redis<br/>cache · JWT blocklist · throttle")]
    API -->|"tasks"| MQ[["RabbitMQ"]] --> Worker["Celery worker + beat"]
    Worker -->|"service JWT · retry + breaker"| DocGen["document-generator<br/>(FastAPI · .apkg / PDF)"]
    Worker -->|".apkg"| S3[("S3<br/>private exports")]
    Worker -.->|"planned"| AI["AI agent<br/>(FastAPI · LangGraph)"]
    Worker -.->|"planned"| WA["WhatsApp<br/>(FastAPI · Evolution API)"]
```

| Folder | What lives there |
|---|---|
| `django/` | Main API: `apps/accounts` (auth, tenancy, auditing) and `apps/decks` (domain entities, repositories, FSRS scheduling, statistics) |
| `microservices/document-generator/` | FastAPI service that builds `.apkg` decks (genanki + gTTS audio) and PDFs |
| `frontend/` | React SPA: dashboard, deck and card management, study sessions, charts with PDF export |

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.13, Django 6, Django REST Framework, Poetry |
| Auth | `djangorestframework-simplejwt`, `django-allauth` + `dj-rest-auth` (Google OAuth), Resend (transactional e-mail) |
| Microservices | FastAPI, genanki, gTTS, reportlab |
| Data | PostgreSQL, MongoDB (`pymongo`), Redis |
| Async and resilience | Celery, Celery Beat, RabbitMQ, tenacity, pybreaker |
| Storage | AWS S3 (boto3), `moto` as a local S3 |
| Frontend | React, Vite, React Router, Chart.js, jsPDF, lucide-react |
| Quality | pytest, pytest-django, moto, Vitest, React Testing Library, black, ESLint, pre-commit |
| Delivery | Docker Compose, GitHub Actions, GHCR |

## Getting started

**Requirements:** Python 3.13, Poetry, Node.js 20+, Docker and Docker Compose.

```bash
# 1. Configuration
cp django/config.example.env django/.env
cp microservices/document-generator/config.example.env microservices/document-generator/.env
# set DJANGO_SECRET_KEY and SEED_PASSWORD in django/.env (Google OAuth keys are optional)

# 2. Start the stack: Django, Postgres, MongoDB, Redis, RabbitMQ, Celery, document-generator
make up

# 3. Demo data: several users, decks, cards and review history
make seed

# 4. Frontend at http://localhost:5173
make frontend-install && make frontend-dev
```

To try the Anki export locally, start the fake S3 with
`docker compose --profile s3-local up -d s3-local s3-local-init` and fill in the
`AWS_*` variables as shown in `django/config.example.env`;
`python manage.py check_export_storage` validates the setup.

Health checks: `curl localhost:8000/api/v1/health/` and
`curl localhost:8001/document-generator/v1/health/`. Frontend details live in
[`frontend/README.md`](frontend/README.md).

## Common commands

| Command | Description |
|---|---|
| `make up` / `make down` / `make logs` | Start, stop and follow the Docker Compose stack |
| `make migrate` / `make makemigrations` | Django migrations |
| `make seed` | Reset and load demo data (refuses to run outside `DEBUG`) |
| `make test` | Backend test suite (needs Postgres, MongoDB and Redis running) |
| `make frontend-test` / `make frontend-lint` / `make frontend-build` | Frontend checks and build |
| `make patch` / `make minor` / `make major` | Tag a SemVer release, which publishes Docker images to GHCR |

## Roadmap

Sprints 0–11 are done: architecture, auth and multi-tenancy, the core domain,
the SPA, permissions, data lifecycle, CI, the study experience and the Anki
export API. Next up:

- [ ] **Export UI, sign-up and account:** export button with async status, e-mail sign-up, account linking
- [ ] **AI agent** (LangChain / LangGraph): daily feedback and card suggestions, with a closed domain and prompt-injection defenses
- [ ] **WhatsApp reminders** through the Evolution API
- [ ] **Weekly PDF report** by e-mail
- [ ] **Production deployment:** VPS + S3 + domain
- [ ] **Observability:** structured logs, Prometheus, Grafana
- [ ] **Hardening:** idempotency and a final security review

Requirements, architecture decisions and the detailed plan are in [PRD.md](PRD.md).
Release history is in [CHANGELOG.md](CHANGELOG.md).

## Author

**Willames Campos** · [GitHub](https://github.com/WillamesCampos) · willwjccampos@gmail.com
