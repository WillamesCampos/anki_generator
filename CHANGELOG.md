# Changelog

All notable changes to this project are recorded here. Every pull request that
touches code must update this file (enforced by the `changelog-check` CI job).

## [Unreleased] English-only codebase and repository cleanup

### Changed
- The whole repository is now in English: README, PRD, this changelog, code comments, docstrings, error messages, e-mail templates, seed data, tests and every UI string.
- Frontend routes renamed to English: `/forgot-password`, `/reset-password`, `/decks/new`, `/decks/:deckId/study`, `/categories`, `/reports`, `/ai-chat`. The password-reset e-mail now links to `FRONTEND_URL/reset-password`.
- Anki export template labels (`Back`, `Front description`, `Back description`, `Notes`) and the study ratings (`Again` / `Hard` / `Good` / `Easy`) are in English.
- `LANGUAGE_CODE` is now `en-us`; the SPA declares `lang="en"`.
- `PRD.md` rewritten as a single English product document that absorbs the key decisions and rules from the former planning prompts.
- `changelog-check` denylist updated for the new documentation layout.
- Consistency pass on the remaining comments, docstrings, MongoDB/export log messages and test fixtures in the domain, infrastructure and test layers.

### Removed
- Internal planning artifacts (`PROMPT_BRUTO.md`, `PROMPT_REFINADO.md`, `ETAPAS_PROJETO.md`, `openspec/`, `docs/superpowers/`); they remain available in git history.
- The third-party commercial template copy (`refs/`) and the `design_system/` page built on it, which were not redistributable.
- The one-off `migrate_card_fields` management command and its test (a completed migration of legacy field names).

## [Sprint 11] Anki export and document microservice — 2026-09-26

Wires the `document-generator` to Django end to end. The scope was reviewed against the code before any implementation (content cache, stable `.apkg` IDs, a 100-card cap, hardening of the generator). The first sprint built with TDD. The roadmap was renumbered: a new Sprint 12 (export UI, sign-up and account) was inserted, so the former Sprints 12–17 became 13–18.

### Added
- `POST /api/v1/decks/{deck_id}/export/`: validates ownership and size (1 to 100 active cards), computes the content hash and enqueues a Celery task — the request never calls the `document-generator`. `202` when enqueued or in progress, `200` on a cache hit, `400` for an empty/oversized deck, `404` without leaking existence, `503` if the broker is down.
- `GET /api/v1/decks/export/{export_id}/status/`: status read from a Redis record created on trigger (ownership is checkable while still `pending`; an identical `404` for an unknown, expired or other-tenant id) and a 15-minute presigned URL, signed locally on every call.
- **Content-hash export cache** (sha256 of the exportable payload, without FSRS state): re-exporting an unchanged deck generates nothing, studying does not invalidate it, editing does. In-progress exports are deduplicated and nothing is ever shared between tenants.
- A Celery task that uses a payload snapshot (it never rereads Mongo), uploads to S3 (`exports/{owner}/{deck}/{hash}.apkg`), has its own 300 s read timeout and records failures without propagating them.
- `core/resilience.py`: exponential retry (`tenacity`, 2 attempts, 5–30 s with jitter) inside a circuit breaker (`pybreaker`, `fail_max=3`, `reset_timeout=120 s`) whose state is shared through Redis, one breaker per service. Only timeouts, connection errors and 5xx are retried; 4xx returns immediately and does not count towards the breaker; a whole operation counts as **one** failure. `call_document_generator` kept its signature and signs a fresh service JWT on every attempt.
- `document-generator`: `POST /documents/pdf` with a closed contract of typed sections (`heading`, `paragraph`, `bullet_list`, `table`, vector `bar_chart`) rendered with `reportlab`, behind `require_service_jwt`.
- `manage.py check_export_storage`: checks the bucket, region, credentials and the three IAM permissions (write, download through a presigned URL, delete) with actionable error messages.
- `docker-compose.yml`: an `s3-local` profile (`moto` in server mode, non-root) for local development and offline validation. New variables in `django/config.example.env`.
- A `document-generator-test` CI job; CI and `make test` now also run `core/`.

### Changed
- `document-generator` `/decks/export`: `deck_id` and a per-card `id` are now required. Anki IDs are stable (deck ID derived from the deck UUID, a constant model ID, one note GUID per card), so re-exporting and re-importing updates the deck instead of duplicating it. Audio files get deterministic names, with a single gTTS call per repeated text.
- Besides the frontend bucket, a private S3 bucket now stores the exports.

### Fixed
- **File collision between tenants** in the `document-generator`: the `.apkg` was written to `{title}_{date}.apkg` in a shared directory, so two decks with the same title exported at the same time could swap content. Each request now uses its own working directory, deleted after the response (which also stops audio files from piling up on the volume).
- The `async def` export route called blocking code (gTTS) and froze the event loop and the health check; it now runs in a threadpool.
- `document-generator` tests called the real gTTS and wrote to `/data`, so 2 failed outside the container. They now use a fake gTTS and a temporary directory.
- `REDIS_URL` is now a setting (it used to exist only inside `CACHES`).
- **The Anki card template showed both descriptions only on the back** (found by testing in the real Anki desktop app): `FrontDescription` now lives on the front (`qfmt`) and `BackDescription` on the back (`afmt`), each absent from the wrong side.

### Validated
- Suites: Django 180 tests, `document-generator` 45, `black` clean.
- End to end with real containers (Django, Celery, RabbitMQ, Redis, `document-generator`, local S3, real gTTS): export → status → download through the presigned URL; a cache hit without calling the generator; studying does not invalidate, editing does; another tenant gets a 404; Anki IDs unchanged after editing.
- A real outage (`document-generator` stopped): 3 exports failed in ~5.5 s (2 attempts + backoff), the breaker opened, the 4th failed in 0.1 s without touching the network, stayed open with the service back up and, after 120 s, the probe call succeeded and the breaker closed (acceptance criterion 9).
- Anki's official importer (the `anki` 26.9.3 package, the same backend as the app) on a temporary collection: v1 imported 5 new notes; v2 of the same deck imported 1 new + 5 updated, 0 duplicated, with a single deck and a single custom note type. The `.apkg` produced through the real S3 bucket also imports cleanly.
- Measured: 100 cards with real gTTS take 81 s (average text) to 114 s (100 characters) — the basis for the 300 s timeout.
- **Acceptance criterion 7 closed:** confirmed in the real Anki desktop app that re-importing an edited deck updates it (no duplicate) and that each side of the card shows the right description.

### Planned within the sprint, not started
- **Per-text audio cache in the `document-generator`:** gTTS returns different bytes for the same text on every call, so each re-import leaves orphan media copies (notes still update correctly) and every export of an edited deck regenerates the audio of all cards. Retention policy decided: 30 days unused + a 1 GB cap with LRU, swept on cache misses (no new scheduler).

### Infrastructure (AWS study account)
- A private bucket in `us-east-1`: Block Public Access, ACLs disabled, SSE-S3, a policy denying non-TLS traffic and a 7-day lifecycle on `exports/`. A dedicated IAM user without console access and a least-privilege policy (`s3:PutObject`/`GetObject`/`DeleteObject` on `exports/*` only). Validated with `check_export_storage` and an end-to-end export through the real bucket.

### Out-of-scope findings (recorded in `PRD.md`)
- The domain `Word` rule only accepts letters, spaces and hyphens on the card front, so natural phrases with apostrophes, punctuation or digits (`I'm`, `Let's`, `Could you...?`) are rejected.
- That rejection (`DomainValidationError`) reaches the client as a 500 instead of a 400.

### Out of scope (explicit decision)
- The export UI in the frontend — Sprint 12.
- Decks over 100 cards, `image`/`line_chart` in the PDF, export history.
- MinIO in the compose file (the original choice) was replaced by `moto` in server mode: the official MinIO images left Docker Hub and quay.io.

## [Sprint 10] Per-deck statistics — 2026-09-16

A reconciliation sprint: most of the planned work had already shipped in earlier sprints without the docs catching up. No new code.

### Already delivered, now documented
- `GET /api/v1/decks/{deck_id}/statistics/`: rating distribution (again/hard/good/easy), cards reviewed today and progress against `daily_review_goal`, scoped by `owner_id` + `deck_id` through a MongoDB `$facet` aggregation that excludes soft-deleted records. Returns 404 (no existence leak) for decks the user does not own.
- Compound index `(owner_id, deck_id, reviewed_at)` covering the query.
- Tests for distribution, empty state, multi-tenant isolation, soft-delete exclusion and index coverage.

### Dropped (explicit decision)
- A deck selector dropdown on Home. Sprint 9 already covers "see stats for any deck" via Home → `/decks` → deck detail with the shared chart; the dropdown would duplicate that path without adding capability.

## [Sprint 9] Study screen — 2026-09-10

The most fundamental product gap: no screen let the user see a card and rate it. The backend (FSRS review endpoint) existed since Sprint 2; this sprint built the UI, plus password recovery.

### Added
- `CardRepository.find_due(owner_id, deck_id=None, due_before=None)` with an optional, backward-compatible deck filter; `GET /api/v1/cards/?due=true&deck_id=X` accepts both parameters together.
- `StudySessionPage`: loads the deck's due cards once, reveals the back and descriptions on demand, four rating buttons calling `POST /api/v1/cards/{card_id}/review/`, progress badge, empty state and end-of-session summary. Sessions are intentionally not persisted.
- "Study" entry points on deck detail, the deck list and a "Continue studying" action on Home.
- **Password recovery:** `EMAIL_BACKEND` configured (console in dev, Resend SMTP relay in production, key from env). A custom `url_generator` points the e-mail link to the SPA instead of a server-rendered Django page. Branded text/HTML e-mail templates without external images, fonts or tracking. SPA screens for requesting and confirming the reset.
- Home statistics and goal cards redesigned (tokenized chart, accessible summary list, accessible progress bar, `prefers-reduced-motion` support); Lucide icons in the sidebar with accessible names and tooltips when collapsed; semantic rating colors.

### Fixed
- `django.contrib.sites` was never configured, so e-mails said "example.com". A data migration renames the site using `update_or_create` (the default row is created by a `post_migrate` signal, so a plain `update()` would silently do nothing).
- Password-reset endpoints added to `UNAUTHENTICATED_PATHS` so a stale token cannot break them with a 401.
- `ForgotPasswordPage` no longer produces an unhandled promise rejection on failure.

### Validated
- 77 backend tests, 60 frontend tests, `black --check` and `eslint` clean; real reset e-mail delivered through Resend in production.

### Out of scope (explicit decision)
- Global (cross-deck) study sessions, resumable sessions, re-queueing "again" cards within a session, `django-anymail` webhooks, pagination on `/decks`.

## [Architecture] MongoDB driver: Motor (async) → pymongo (sync) — 2026-09-10

No request path actually used async concurrency, yet a dedicated thread with a persistent event loop was required because Motor binds its pool to the loop that created it. Django stays on WSGI; native async belongs to the FastAPI services.

### Changed
- `MongoDBConnectionManager` uses `pymongo.MongoClient` with a lazy connect guarded by a `threading.Lock`.
- All repository interfaces, the five concrete repositories, views, serializers and the Celery purge task are synchronous; the seed command uses `insert_many` batches instead of `asyncio.gather`.

### Removed
- The async bridge (`PersistentAsyncExecutor`), the `motor` dependency and a redundant manual Mongo script.

### Fixed
- The seed password is no longer a hardcoded literal: it comes from `SEED_PASSWORD` (flagged by GitGuardian on the PR).

### Validated
- 68 tests against real Postgres/Mongo/Redis, Docker images rebuilt, end-to-end HTTP flow (login → create card → read back).

## [Infrastructure] `changelog-check` false negative on docs-only PRs — 2026-09-08

### Fixed
- Under `bash -e`, a `grep -v` with no matching lines exits 1 and silently aborted the `RELEVANT=$(...)` assignment. Neutralized with `|| true`; both paths reproduced locally before and after the fix.

## [Infrastructure] Commit `django/poetry.lock` — 2026-09-08

### Fixed
- The lockfile was gitignored, so the release Docker build failed and CI resolved dependencies from scratch on every run. It is now committed, so dev, CI and images resolve the same versions.

## [Infrastructure] SemVer releases via Git tags + GHCR images — 2026-09-08

### Added
- `make patch` / `make minor` / `make major`: compute the next version from the latest `vX.Y.Z` tag and push an annotated tag, guarded by a clean tree, HEAD in sync with `origin/main` and a changed `CHANGELOG.md`.
- `.github/workflows/release.yml`: on `v*.*.*` tags, builds and publishes both images to GHCR (`vX.Y.Z` and `latest`) with OCI version/revision labels.

## [Infrastructure] Mandatory CHANGELOG gate on PRs — 2026-09-08

### Added
- `changelog-check` job: fails a PR that changes anything outside a documentation denylist without updating `CHANGELOG.md`. A denylist (not an allowlist) so new folders are covered by default.

### Changed
- Branch protection on `main`: PR required, `lint` / `backend-test` / `frontend-test` required, branch must be up to date.

## [Sprint 8] Test pipeline and CI — 2026-09-07

### Added
- `.github/workflows/ci.yml` with `lint`, `backend-test` (pytest against real Postgres, MongoDB and Redis service containers) and `frontend-test` jobs, on pull requests and on pushes to `main`.
- `black` (with `force-exclude` for `manage.py` and migrations) and a `pre-commit` hook; CI badge in the README.

## [Sprint 7] Deck and card management (frontend) — 2026-08-29

### Added
- Deck list, creation, detail (inline edit, soft delete) and a dedicated paginated card management page.
- `GET /api/v1/cards/count/?deck_id=...` returning only `{ "count": N }` via `count_documents`.
- Inline category creation from the deck form; a shared `ConfirmDialog` that warns about the 7-day retention window.

### Changed
- Card contract renamed across the monorepo to `front`, `back`, `front_description`, `back_description` (domain, Mongo, API, SPA, seed and document generator).
- The Home chart uses the last studied deck's `rating_distribution` instead of summing recent reviews from every deck.
- Global rate limit raised from 3 to 10 req/s; the 11th request in the window still gets `429`.

## [Sprint 6] Deck/card lifecycle — 2026-08-27

### Added
- Soft delete via a `deleted_at` timestamp on `Deck`, `Card` and `Category`, with a single shared read filter. Deleting a deck cascades to its cards; deleting a category unlinks its decks.
- `purge_soft_deleted`, the first real Celery task, scheduled daily at midnight (`crontab`, `America/Sao_Paulo`) by a new `celery-beat` service, physically removes records soft-deleted more than 7 days ago.
- Full `PATCH` editing and a persisted per-deck `daily_review_goal`.
- The SPA handles `403` with a clear permission message.

### Removed
- Dead repository methods found in a pre-sprint audit.

## [Sprint 5] Cross-cutting foundations: auditing and permissions — 2026-08-23

### Added
- `created_by` / `updated_by` on every Mongo entity, filled from the authenticated request and never accepted from the client.
- `standard_user` group assigned to every user through a `post_save` signal (plus a backfill data migration); a `HasAuthorizedGroup` permission returns 403 for authenticated users outside the group.
- Service-to-service HS256 JWT signed by Django and verified locally by the document generator, with zero-downtime key rotation via a versioned `kid`; a reusable authenticated client (`call_document_generator`).
- First FastAPI test suite (token missing/expired/unknown `kid`/wrong audience/wrong secret, rotation window).

## [Sprint 4] Frontend hardening — 2026-08-21

### Added
- Vitest + React Testing Library + jsdom; a global `ErrorBoundary`; a favicon; dedicated CSS replacing every inline `style`.

### Changed
- PDF export lazy-loads `jsPDF` with a dynamic `import()`, out of the critical path.
- The sidebar auto-collapses at ≤1024px unless the user chose otherwise; Home and Login layouts became fluid.

## [Sprint 3] Frontend base and Home dashboard — 2026-08-11

### Added
- React + Vite SPA with routing, an API client that attaches the JWT and transparently refreshes it (deduplicating concurrent refreshes).
- Design tokens audited from a reference template and documented in `frontend/src/tokens/AUDIT.md`; base components built from scratch.
- Home: last studied deck, study goal, rating distribution chart (Chart.js) and PDF export.
- Login with e-mail/password and Google (OAuth2 "token client" flow).
- `GET /api/v1/reviews/`.

### Fixed
- CORS was never configured; added with an explicit allowlist.
- "Last studied deck" needed a chain of requests that tripped the throttle under StrictMode; fixed by denormalizing `deck_id` onto `CardReview`.
- allauth configuration for e-mail login (`ACCOUNT_LOGIN_METHODS`, list-format `ACCOUNT_SIGNUP_FIELDS`), and seeded users whose password was never actually set.

## [Sprint 2] Decks and cards (core domain) — 2026-08-10

### Added
- MongoDB multi-tenant isolation: `owner_id` required by every repository method and embedded in every query.
- `Category` and `CardReview` entities; FSRS spaced repetition (`fsrs` package) with per-card scheduling fields.
- Versioned REST endpoints for decks, categories, cards and reviews; Mongo indexes defined in a single place.
- Multi-tenant seed command, guarded against production.
- A project exception hierarchy (`AppError` → `DomainValidationError` / `InfrastructureError` → repository errors).

### Fixed
- The Motor client was bound to a closed event loop on the second bridged call (`Event loop is closed`).
- Naive datetimes read back from Mongo broke FSRS on the second review; a `datetime_from_mongo()` helper re-attaches UTC at the schema boundary.

## [Sprint 1] Authentication and multi-tenancy — 2026-08-05

### Added
- Custom user model (`email` as `USERNAME_FIELD`).
- JWT authentication with a Redis-backed refresh-token blocklist (immediate logout) and Google OAuth exposed as a REST endpoint.
- Reusable tenant isolation (`TenantOwnedModel` / `TenantOwnedQuerySet`), audit mixins and per-user rate limiting.
- The project's first automated test suite (pytest + pytest-django).

## [Sprint 0] Architecture foundation — 2026-08-04

### Added
- Migrated an incomplete FastAPI monolith to the target architecture: Django + DRF as the main backend, with satellite FastAPI microservices.
- Deck/card domain and MongoDB repositories, plus a FastAPI document generator exporting `.apkg` files (genanki + gTTS).
- `docker-compose.yml` with Django, PostgreSQL, MongoDB, Redis, RabbitMQ, Celery and the document generator, all running as non-root users.
- Versioned URLs (`/api/v1/...`) with a health check.

### Fixed
- `ObjectId ↔ UUID` conversion that made `save` / `find_by_id` always fail.
