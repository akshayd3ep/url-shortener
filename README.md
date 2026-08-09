# URL Shortener — Production-Ready FastAPI Service

A production-grade URL shortening service built with FastAPI, async SQLAlchemy 2.0,
PostgreSQL, and Redis. Designed around the real-world traffic shape of a URL
shortener: reads (redirects) vastly outnumber writes (link creation), so the
system is optimized accordingly.

## Features

- Shorten URLs anonymously or as a registered user
- Custom aliases (`/my-launch` instead of a random code)
- Optional link expiry (TTL in days)
- JWT auth (access + refresh tokens) for managing your own links
- Per-link analytics: total clicks, 7-day clicks, top referrers, device breakdown
- Redis-backed cache-aside redirect path (sub-millisecond for hot links)
- Redis-backed distributed rate limiting (works correctly across multiple instances)
- Structured JSON logging (ready for Loki/ELK/CloudWatch)
- Async Alembic migrations, run automatically on container start
- Multi-stage Docker build, non-root runtime user, healthcheck
- docker-compose for one-command local spin-up (API + Postgres + Redis)
- Pytest suite (in-memory SQLite + fake Redis, no external services needed to run tests)
- GitHub Actions CI (lint, type-check, test, Docker build)

## System Design

### Request flow

```
                         ┌──────────────┐
        write path       │   FastAPI    │       read path (redirect)
   POST /api/v1/urls      │  (uvicorn,   │      GET /{short_code}
   ─────────────────────▶ │  N workers)  │ ◀─────────────────────────
                         └──────┬───────┘
                                │
                 ┌──────────────┼───────────────┐
                 ▼                              ▼
          ┌─────────────┐               ┌──────────────┐
          │  PostgreSQL │◀──cache-aside──│    Redis     │
          │ (source of  │   populate/    │ (short_code  │
          │   truth)    │   invalidate   │  → long_url) │
          └─────────────┘               └──────────────┘
```

### Why random codes instead of encoding an auto-increment ID

A common naive design is `short_code = base62(auto_increment_id)`. This was
deliberately avoided:

- It leaks information (sequential codes reveal creation order and total
  link volume — `/000001` vs `/548213` tells a competitor how many links
  you've created).
- It requires a round-trip to get the ID before you can compute the code,
  which couples code generation to a single writable primary DB.
- It doesn't parallelize cleanly across multiple app instances without a
  centralized ID generator (Snowflake, DB sequence, etc.).

Instead, codes are generated randomly from a 56-character alphabet (visually
ambiguous characters `0/O/1/l/I` removed) at 7 characters by default. That's
a keyspace of 56⁷ ≈ 1.7 × 10¹², so even at 10M stored links the chance of a
collision on any single insert is roughly 0.0006% — handled by a cheap
retry loop (`ShortenerService.create_short_url`, max 5 attempts) backed by a
unique DB index as the real correctness guarantee. This makes writes
stateless and horizontally scalable: any app instance can mint a code
without coordinating with any other.

### Why the redirect path is cache-aside, not write-through

Link click volume follows a power-law distribution — a small number of
links receive the overwhelming majority of clicks. A cache-aside strategy
(check Redis, fall back to Postgres, populate Redis on miss) means:

- Hot links are served from Redis in well under a millisecond after the
  first hit.
- Cold/rarely-used links don't permanently occupy cache memory.
- Unknown codes are **negative-cached** for 30s, which blunts naive
  enumeration/scraping attacks from hammering Postgres with 404s.

### Why click logging is async and denormalized

`short_urls.click_count` is incremented directly for O(1) dashboard reads,
while detailed click events (referrer, device type, timestamp) are written
to a separate append-only `click_events` table. Both writes happen in a
FastAPI `BackgroundTask` *after* the redirect response has already been
sent to the browser — so analytics logging adds zero latency to the
redirect itself, which is the path users actually feel.

### Why IPs are hashed, not stored raw

Client IPs are SHA-256 hashed (salted with `SECRET_KEY`) before being
persisted in `click_events.ip_hash`. This still allows rough
uniqueness/abuse analysis (e.g., detecting one IP hammering a link) without
retaining PII — friendlier to GDPR-style privacy requirements and reduces
what a DB breach would expose.

### Data model

- **`users`** — accounts (email + bcrypt hash). Anonymous shortening is
  supported; `short_urls.owner_id` is nullable.
- **`short_urls`** — the core mapping. Surrogate UUID primary key (not
  `short_code` itself) so a link's code could be rotated/aliased in the
  future without cascading FK changes. Unique index on `short_code` for
  O(1) lookups; composite index on `(owner_id, created_at)` for the "my
  links" dashboard query.
- **`click_events`** — append-only click log, kept separate from
  `short_urls` so a high write-rate table never locks or bloats the row
  that the hot redirect path reads.

### Scaling this further

- **Horizontal**: the app is fully stateless (JWT auth, no server-side
  sessions) — run as many uvicorn/gunicorn workers or container replicas as
  needed behind a load balancer.
- **Database**: add a read replica and route `GET` analytics/list queries
  to it once write load on the primary grows; the redirect path barely
  touches Postgres anyway thanks to the Redis cache.
- **Redis**: move to Redis Cluster if the working set of hot links exceeds
  a single node's memory.
- **Rate limiting**: already Redis-backed via `slowapi`, so limits are
  correctly enforced across all instances, not just per-process.

## Project Layout

```
app/
├── api/
│   ├── deps.py            # shared FastAPI dependencies (auth, db, redis)
│   ├── redirect.py        # GET /{short_code} — the hot path
│   └── v1/                # versioned JSON API (auth, urls, analytics)
├── core/                  # config, security, logging, exceptions, rate limiter
├── db/                    # async SQLAlchemy engine/session, Redis pool
├── models/                # ORM models (User, ShortURL, ClickEvent)
├── schemas/                # Pydantic request/response models
├── services/               # business logic (shortener, auth, analytics)
├── utils/                  # base62 code generator, IP hashing
└── main.py                 # app factory, middleware, router wiring
alembic/                    # async-aware migrations
tests/                      # pytest suite (SQLite + fake Redis, no external deps)
docker/entrypoint.sh        # runs migrations, then starts uvicorn
Dockerfile                  # multi-stage, non-root, healthcheck
docker-compose.yml          # API + Postgres + Redis for local dev
```

## Getting Started

### Option A — Docker Compose (recommended)

```bash
cp .env.example .env
# Edit .env and set a real SECRET_KEY:
python -c "import secrets; print(secrets.token_urlsafe(48))"

docker compose up --build
```

The API will be available at `http://localhost:8000`. Migrations run
automatically on container start (see `docker/entrypoint.sh`). Interactive
docs at `http://localhost:8000/docs` (disabled automatically when
`ENVIRONMENT=production`).

### Option B — Local Python environment

Requires a running PostgreSQL and Redis (or point `DATABASE_URL` /
`REDIS_URL` at hosted instances).

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements-dev.txt

cp .env.example .env
# edit .env: DATABASE_URL, REDIS_URL, SECRET_KEY

alembic upgrade head

uvicorn app.main:app --reload
```

### Running tests

Tests use an in-memory SQLite database and a fake in-memory Redis stub, so
no external services are required:

```bash
pytest
```

## API Overview

| Method | Path                        | Auth      | Description                          |
|--------|-----------------------------|-----------|---------------------------------------|
| POST   | `/api/v1/auth/register`     | —         | Create an account                     |
| POST   | `/api/v1/auth/login`        | —         | Get access + refresh tokens           |
| POST   | `/api/v1/auth/refresh`      | —         | Rotate an access token                |
| POST   | `/api/v1/urls`               | optional  | Shorten a URL (anonymous or owned)    |
| GET    | `/api/v1/urls`               | required  | List your own links (paginated)       |
| DELETE | `/api/v1/urls/{code}`        | required  | Deactivate a link you own             |
| GET    | `/api/v1/analytics/{code}`   | required  | Click stats for a link you own        |
| GET    | `/{short_code}`              | —         | Redirect to the original URL          |
| GET    | `/health`                    | —         | Liveness/readiness check              |

Full interactive schema at `/docs` (Swagger UI) or `/redoc`.

### Example: shorten a URL

```bash
curl -X POST http://localhost:8000/api/v1/urls \
  -H "Content-Type: application/json" \
  -d '{"long_url": "https://example.com/some/very/long/path", "custom_alias": "my-link"}'
```

```json
{
  "short_code": "my-link",
  "short_url": "http://localhost:8000/my-link",
  "long_url": "https://example.com/some/very/long/path",
  "created_at": "2026-08-09T10:00:00Z",
  "expires_at": null,
  "click_count": 0,
  "is_active": true
}
```

## Configuration

All configuration is via environment variables (see `.env.example` for the
full list with defaults). Nothing is hardcoded, so the same Docker image
can be promoted across environments unchanged.

| Variable                     | Purpose                                         |
|-------------------------------|--------------------------------------------------|
| `SECRET_KEY`                  | JWT signing key — must be ≥32 chars, keep secret |
| `DATABASE_URL`                | Async Postgres DSN (`postgresql+asyncpg://...`)  |
| `REDIS_URL`                   | Redis DSN for cache + rate limiting              |
| `BASE_HOST`                   | Public base URL used to build `short_url` in responses |
| `SHORT_CODE_LENGTH`           | Length of generated codes (default 7)            |
| `RATE_LIMIT_CREATE`           | Rate limit on link creation (default `20/minute`)|
| `ENVIRONMENT`                 | `local` / `staging` / `production` / `test`      |

## Deploying to Production

1. Build and push the image: `docker build -t your-registry/url-shortener:1.0.0 .`
2. Set `ENVIRONMENT=production` (disables `/docs` and `/redoc`).
3. Point `DATABASE_URL` / `REDIS_URL` at managed instances (RDS/Cloud SQL,
   ElastiCache/Memorystore, etc.).
4. Run behind a reverse proxy / load balancer that terminates TLS.
5. Migrations run automatically on container start via `docker/entrypoint.sh`
   — for zero-downtime deploys with multiple replicas, consider running
   `alembic upgrade head` as a separate release-phase job instead so N
   replicas don't race to migrate simultaneously.
6. Ship logs (JSON, stdout) to your log aggregator of choice.

## License

MIT — use this freely as a portfolio project or a starting point for your
own service.
