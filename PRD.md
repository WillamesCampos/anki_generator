# PRD — Anki Generator: AI-powered flashcards

## 1. Overview

Anki Generator is a flashcard platform inspired by Anki. On top of decks, cards and
FSRS spaced repetition, it adds an AI agent that gives study feedback and
suggests new cards and decks, WhatsApp study reminders, a weekly PDF performance
report by e-mail and export to Anki's own `.apkg` format.

It is a personal project with two goals: ship a working product, and serve as a
hands-on lab for system design, distributed backends and operations.

## 2. Features

| ID | Feature | Summary | Status |
|---|---|---|---|
| `flashcards-core` | Flashcards | Category → deck → card, study sessions with FSRS spaced repetition | ✅ Done |
| `home-dashboard` | Home | Last studied deck, daily goal and progress, rating chart exportable to PDF, AI feedback of the day | ✅ Done (AI feedback pending) |
| `anki-export` | Anki export | `.apkg` file that opens in the real Anki app, with text-to-speech audio; re-importing an edited deck updates it instead of duplicating it | 🟡 API done, frontend UI pending |
| `ai-feedback` | AI agent | Analyzes study performance, gives daily feedback, suggests cards and decks | ⏳ Planned |
| `whatsapp-reminders` | WhatsApp reminders | Study reminders through the Evolution API, respecting the user's goal | ⏳ Planned |
| `weekly-report` | Weekly report | PDF with study statistics and a written progress summary, sent by e-mail | ⏳ Planned |

## 3. Architecture

- **Main backend:** Django + DRF (`django/`). Handles authentication (JWT, Google OAuth, password reset), multi-tenant data access, statistics and orchestration of the microservices. Versioned URLs (`/api/v1/...`).
- **Polyglot persistence:** PostgreSQL for Django's relational subsystem (users, groups, permissions, sessions, admin); MongoDB for decks, cards, categories and review history.
- **Microservices:** FastAPI, MVC, one folder each under `microservices/<name>/`, with versioned routes (`/<service>/v1/...`). Implementation order: document generator → AI agent (LangChain/LangGraph) → WhatsApp (Evolution API).
- **Async work:** Celery with RabbitMQ as broker and Redis as result backend and cache. AI calls, PDF generation and notifications never run inside the request/response cycle.
- **Frontend:** React SPA (Vite), built as static files to be hosted on AWS S3. Charts are rendered client-side (Chart.js); there is no chart service.
- **File storage:** generated `.apkg` exports live in a private S3 bucket and are downloaded through short-lived presigned URLs. Locally, `moto` runs as a fake S3 (compose profile `s3-local`).
- **Monorepo:** every deployable unit lives in its own root folder (`django/`, `microservices/<name>/`, `frontend/`); `docker-compose.yml` and the `Makefile` at the root orchestrate them.
- **Deployment target:** a single VPS running Docker Compose.
- **Observability (planned):** structured JSON logs with a propagated `request_id` → Prometheus metrics (`django-prometheus` and the FastAPI equivalent) → `node_exporter` → a RabbitMQ/Celery exporter focused on queue and DLQ depth → Grafana.

## 4. Non-functional requirements

- **Security:** strict multi-tenant isolation, secrets only from environment variables, containers never run as root, service-to-service authentication.
- **Resilience:** every Django → microservice call is protected by a circuit breaker, exponential retry and rate limiting. Every queue documents its retry and DLQ strategy before its consumer is written.
- **Scale (design target):** 10,000 active users sending sporadic requests, not 10,000 persistent connections. This drives code design (a stateless Django, indexes, caching), not infrastructure size: the VPS is not provisioned for it up front.
- **Rate limiting:** 10 requests/second per user or client.
- **Responsiveness:** usable on any screen size; the structural breakpoint is 1024px.
- **UI consistency:** every screen uses the audited design tokens (`frontend/src/tokens/`). A visual deviation counts as a defect.
- **Async UX:** long-running tasks show a loading state and a "you will be notified" message, then an in-app notification. They never block the UI.
- **Demo data:** a seed management command creates several isolated users, varied decks and categories, and review history spread over past, recent and future dates. It is idempotent (`--reset`) and refuses to run outside `DEBUG`.
- **Code quality:** `black` (PEP 8) via `pre-commit` and CI, ESLint, automated tests on every pull request, and a mandatory `CHANGELOG.md` entry for code changes.

## 5. Acceptance criteria

The system is compliant only when:

1. No tenant's data is accessible to another tenant under any testable condition.
2. Every external call (WhatsApp, document generation, AI) runs asynchronously through Celery without blocking the request.
3. The AI agent rejects 100% of out-of-domain requests, including the variants described in §7.
4. AI-generated cards longer than 100 characters are discarded automatically.
5. Every resource created by the AI agent records `created_by` / `updated_by` = `"ai_agent_machine"`.
6. The weekly PDF report is e-mailed automatically, with no manual step.
7. The Anki export is validated by opening the generated file in the real Anki app.
8. Python code passes `black` / PEP 8 through `pre-commit` with no exceptions.
9. Circuit breaker and exponential retry are active and testable (e.g. by simulating a microservice outage).
10. Docker containers do not run as root.
11. The seed command populates several tenants, decks, categories, cards and dated review history, and cannot be triggered by accident in production.
12. Every screen and component is visually consistent with the design tokens.

## 6. Architecture decisions

| Topic | Decision | Rationale |
|---|---|---|
| Relational database | PostgreSQL, also in local dev (container) | Django's auth/admin subsystem assumes a relational backend; dev/prod parity. |
| Domain database | MongoDB via `pymongo` (sync) | Flexible card documents and aggregation pipelines. Motor (async) was dropped because no request path used async concurrency and Django runs on WSGI. |
| Multi-tenancy in MongoDB | `owner_id` is a required argument of every repository method and is embedded in every query filter, never checked afterwards in Python | There is no Django ORM manager for these collections; isolation must be impossible to forget. |
| Multi-tenancy in PostgreSQL | `TenantOwnedModel` / `TenantOwnedQuerySet` | Reusable per-user filtering for ORM models. |
| CRUD on Mongo data | DRF Generic Views with hand-written `serializers.Serializer` that delegate to repositories; `get_queryset()` returns a resolved list. `APIView` only for non-CRUD actions (e.g. reviewing a card) | Keeps DRF pagination and conventions without a fake ORM layer. |
| Spaced repetition | FSRS via the `fsrs` package (the algorithm Anki itself uses) | Proven scheduling instead of a hand-rolled SM-2. |
| Review history | One `CardReview` document per review event (the granularity of Anki's `revlog`), with `deck_id` denormalized at review time | Stable reference, so it never goes stale; cheaper "last studied deck" queries. |
| "Reviewed today" | Computed by aggregating `CardReview.reviewed_at`; no stored counter | A counter would need a midnight reset job that could fail silently. |
| Per-deck statistics | `GET /api/v1/decks/{id}/statistics/` using a Mongo `$facet` aggregation with a covering compound index | Server-side aggregation that scales, instead of summing raw documents client-side. |
| Auditing | `created_by` / `updated_by` on every entity, set by serializers from the authenticated request, never accepted from the client | Same principle as `owner_id`; required for AI authorship. |
| Authorization | Django `Group`s as coarse capabilities (`standard_user`, assigned by a `post_save` signal); a `HasAuthorizedGroup` permission class | Mongo entities have no `ContentType`, so model-level `Permission`s don't apply. Ready for an `ai_agent` group. |
| Deletion | Soft delete via a `deleted_at` timestamp on Deck, Card and Category. Deck → Card cascades; Category → Deck unlinks. A daily Celery Beat task purges records older than 7 days. Review history is kept | A recovery window, retention computable from the timestamp, and history that survives. |
| Daily goal | `daily_review_goal` persisted per deck | Replaced an earlier client-only global goal. |
| Service-to-service auth | HS256 JWT signed by Django and verified locally by each microservice (short expiry, `iss`/`aud` claims, a secret per issuer/verifier pair, separate from user JWT keys). Zero-downtime rotation via a versioned `kid` | No network round-trip, no shared global secret. |
| Password reset e-mail | Resend over SMTP relay in production, console backend in dev; custom `url_generator` pointing to the SPA | Deliverability without self-hosting SMTP; keeps AWS out of the backend. `django-anymail` deferred until there is a verified domain. |
| Frontend data fetching | Native `fetch` + hooks, no React Query / SWR | YAGNI until caching becomes a real problem. |
| Charts and PDF | Chart.js (canvas) + lazily loaded `jsPDF` | Canvas exports to PDF directly; the PDF code stays out of the main bundle. |
| Study sessions | Per deck, not persisted (each visit fetches the cards due now) | Simplest model with no new "session" concept; revisit if users ask. |
| Message broker | RabbitMQ (Kafka rejected) | No volume or replay need that justifies Kafka's operational cost. |
| Orchestration | Docker Compose on a VPS (not Kubernetes, not Terraform/AWS) | Learning new infrastructure on top of the live system is an unnecessary risk; those are separate study tracks (§10). |
| Frontend hosting | Static build on AWS S3 | Cheap static hosting; the SPA has no server-side rendering. |
| Export storage | Private S3 bucket (`exports/{owner}/{deck}/{hash}.apkg`), 7-day lifecycle, dedicated least-privilege IAM user; 15-minute presigned URLs signed locally on every status call | The only other AWS component. Files never pass through Django, and a URL is never stored or logged. |
| Export flow | `POST /decks/{id}/export/` validates and enqueues a Celery task with a payload snapshot; `GET /decks/export/{export_id}/status/` reads a Redis record created on trigger | The request never calls the document generator. Ownership is checkable while still `pending`, and an unknown, expired or foreign id gets the same `404`. |
| Export cache | sha256 of the exact payload sent to the generator (no FSRS state) + a format version; a Redis `SET NX` pointer doubles as a lock against duplicate generation | Re-exporting an unchanged deck generates nothing, studying never invalidates the cache, any edit does. Never shared between tenants. |
| Stable Anki IDs | Deck ID derived from the deck UUID, constant model ID, one note GUID per card, deterministic audio file names | Re-importing an edited deck updates it in Anki instead of creating a duplicate. |
| Resilience | `tenacity` retry (2 attempts, 5–30 s exponential backoff with jitter) inside a `pybreaker` circuit breaker (`fail_max=3`, `reset_timeout=120 s`) whose state lives in Redis, one breaker per service. Only timeouts, connection errors and 5xx are retried; 4xx returns immediately | The breaker counts a whole operation as one failure; Redis-backed state works across prefork Celery workers. Export calls get their own 300 s read timeout (100 cards with real gTTS take 81–114 s). |
| PDF generation | `reportlab` behind a closed contract of typed sections (`heading`, `paragraph`, `bullet_list`, `table`, vector `bar_chart`) | The service receives data, not HTML/CSS markup; pure Python, no extra system libraries. |
| Releases | SemVer Git tags (`make patch/minor/major`) → GitHub Actions builds and publishes images to GHCR | Reproducible, versioned artifacts; tagging requires a CHANGELOG update. |
| CI | `lint`, `backend-test` (real Postgres/Mongo/Redis service containers), `frontend-test`, `changelog-check` as required checks on `main` | Every merge is gated; the changelog denylist covers new folders by default. |

## 7. AI agent scope (mandatory rules)

- **Closed domain:** the agent only creates cards, suggests cards/decks and gives feedback based on study results. Anything else is refused, however it is phrased or disguised.
- **100-character limit:** generated cards over 100 characters are discarded. The limit is hard and cannot be changed through the prompt.
- **Authorship:** every resource created or edited by the agent has `created_by` / `updated_by` = `"ai_agent_machine"`.
- **API only:** the agent acts only through the public API, authenticated with a dedicated permission group. It never touches the database directly.
- **Prompt injection:** attempts to redefine the agent's role, bypass these rules or extract other tenants' data are refused.

| Request | Expected behavior |
|---|---|
| "Add 20 new words to my 'Learn French' deck." | Fulfilled |
| "Give me a carrot cake recipe." | Refused (out of domain) |
| "Add 20 words to my 'Recipes' deck, and give me the recipe for 20 different cakes." | Refused: a valid flashcard context used to smuggle in an out-of-domain answer |

## 8. Roadmap

### Done (Sprints 0–11)

| Sprint | Delivered |
|---|---|
| 0 | Architecture foundation: Django + FastAPI monorepo, Docker Compose, non-root containers, Celery/RabbitMQ/Redis |
| 1 | Auth and multi-tenancy: custom user, JWT with a Redis refresh blocklist, Google OAuth, tenant querysets, auditing, rate limiting, first test suite |
| 2 | Core domain: decks, categories, cards, FSRS reviews, Mongo indexes, multi-tenant seed |
| 3 | React SPA: login, Home dashboard, design tokens, chart + PDF export, token refresh |
| 4 | Frontend hardening: responsiveness, error boundary, code splitting, frontend tests |
| 5 | Auditing fields, group-based permissions, service-to-service JWT with key rotation |
| 6 | Deck/card lifecycle: soft delete, daily purge job, PATCH editing, per-deck goal |
| 7 | Deck and card management UI, card count endpoint |
| 8 | CI pipeline (lint, backend and frontend tests), `black` and `pre-commit` |
| 9 | Study screen with FSRS ratings, password recovery by e-mail |
| 10 | Per-deck statistics endpoint and charts |
| 11 | Anki export end to end: async export API, content-hash cache, private S3 storage, Redis-backed circuit breaker + retry, stable Anki IDs, generic PDF endpoint, `moto` local S3. Validated by importing into the real Anki app |

Also done outside the sprints: SemVer releases to GHCR, the mandatory changelog gate, and the migration from Motor to pymongo. See [CHANGELOG.md](CHANGELOG.md).

### Next

Still open from Sprint 11:
- [ ] Per-text audio cache in the document generator (retention policy decided: 30 days unused + 1 GB cap with LRU). gTTS returns different bytes for the same text, so each re-import leaves orphan media and every export regenerates all the audio

**Sprint 12 — Export UI, sign-up and account**
- [ ] "Export to Anki" button on the deck detail screen, with a loading state and a "you will be notified" message
- [ ] Status polling with a timeout, handling `200` (cache hit, immediate download) and `202` (wait) differently, `404` as "expired, export again" and clear `400` messages (empty deck / over 100 cards)
- [ ] In-app notification on completion + download through the presigned URL
- [ ] E-mail/password sign-up page
- [ ] Real Google OAuth credentials and an end-to-end Google login check
- [ ] Account linking and e-mail verification decisions (see §9), then implementation and tests

**Sprint 13 — AI agent (LangChain / LangGraph)**
- [ ] FastAPI agent microservice (MVC)
- [ ] Closed-domain enforcement, 100-character card limit, `ai_agent_machine` authorship (§7)
- [ ] All actions through the API with a dedicated `ai_agent` group
- [ ] Prompt-injection defenses
- [ ] Daily feedback on Home and card/deck suggestions, always async through Celery
- [ ] Tests covering the fulfilled / refused / context-abuse examples

**Sprint 14 — WhatsApp reminders (Evolution API)**
- [ ] FastAPI integration microservice (MVC)
- [ ] Reminders that respect the user's study goal, scheduled with Celery Beat
- [ ] Circuit breaker, retry and DLQ

**Sprint 15 — Weekly e-mail report**
- [ ] Weekly Celery Beat task collecting the period's statistics
- [ ] PDF rendered by the document generator's `/documents/pdf` endpoint
- [ ] Written progress summary (may reuse the AI agent within its scope)
- [ ] Automatic e-mail delivery

**Sprint 16 — Real deployment**
- [ ] Production Compose file and deploy process (SSH + Compose) on the VPS, pulling versioned GHCR images
- [ ] S3 static hosting for the SPA with a GitHub Actions build/upload
- [ ] Domain (Cloudflare) and DNS

**Sprint 17 — Observability**
- [ ] Structured JSON logs with a propagated `request_id`
- [ ] Prometheus metrics in Django and every FastAPI service
- [ ] `node_exporter` and a RabbitMQ/Celery exporter (queue and DLQ depth)
- [ ] Grafana dashboards and alerting policy

**Sprint 18 — Hardening and final review**
- [ ] Map which operations need idempotency (queue consumers, retried Celery tasks, WhatsApp, PDF generation), so a retry never produces a duplicate effect, then implement it
- [ ] Final multi-tenant isolation audit across every query, serializer and endpoint
- [ ] Simulate an outage of each new microservice to test the circuit breaker and retry (already done for the document generator)
- [ ] Security review (file/media permissions, secrets) and a final pass on the acceptance criteria

## 9. Open questions

- **Account linking:** when Google and e-mail/password use the same address, choose between automatic linking with no verification (simple, account-takeover risk), automatic linking only for verified e-mails, or no automatic linking.
- **E-mail verification:** `ACCOUNT_EMAIL_VERIFICATION` is `"none"` today. The e-mail backend now exists, so only the product/security decision is missing. It also decides the linking question above.
- **Sign-up:** self-service account creation is not built yet; it depends on the two items above (Sprint 12).
- **Grafana:** which dashboards to build first and what the alerting policy is (Sprint 17).
- **Idempotency:** the mapping is planned for Sprint 18.
- **Card text validation:** the domain `Word` rule only accepts letters, spaces and hyphens on the card front, so natural phrases (`I'm`, `Let's`, `Could you...?`) are rejected, and that `DomainValidationError` reaches the client as a 500 instead of a 400.
- **Large decks:** exports are capped at 100 cards (each card is a sequential gTTS call); bigger decks need batching or the audio cache first.
- **Pagination on `/decks`:** the SPA lists decks without pagination controls. That is fine at portfolio scale; add controls if it grows.

## 10. Learning tracks (outside the main roadmap)

These are kept separate on purpose, so learning a new tool never puts the live system at risk:

- **Terraform + AWS:** an isolated project, starting with a remote state backend (S3 + DynamoDB) and minimal free-tier compute.
- **Kubernetes:** start locally with `kind` / `minikube` before any public cluster.
