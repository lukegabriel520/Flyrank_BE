# TugmaAI

TugmaAI is a tenant-scoped backend that inspects images, stores structured visual metadata and embeddings, and suggests an image only when both semantic and safety guards pass. **Tugma** is Filipino/Tagalog for a match, fit, or something that corresponds—exactly what the service is designed to find.

## Golden rule

**Fail closed:** TugmaAI never suggests or approves an image unless its vision data is valid, confidence is at least **0.80**, its detected category matches the post concept, and cosine similarity is at least **0.75**. Missing data, invalid AI output, low confidence, category mismatch, missing embeddings, or insufficient similarity produces a rejection or no-match response.

## Architecture

```mermaid
flowchart LR
    C[Client] -->|X-Tenant-ID| API[FastAPI API]
    API -->|enqueue + Idempotency-Key| DB[(PostgreSQL 16 + pgvector)]
    W[SKIP LOCKED worker] -->|claim job| DB
    W -->|HTTPS allowlisted image, max 10 MB| IMG[Image host]
    W -->|vision: Gemini 3.6 Flash| G[Google Gemini]
    W -->|embedding: gemini-embedding-001| G
    W -->|metadata, vectors, costs, progress| DB
    API -->|guarded vector retrieval| DB
    M[Alembic migration] --> DB
```

The API and worker share async SQLAlchemy repositories. The PostgreSQL worker queue uses `FOR UPDATE SKIP LOCKED`, stale-lock recovery, bounded retries, and tenant-scoped idempotency.

## Stack

| Layer | Technology | Purpose |
|---|---|---|
| API and validation | FastAPI, Pydantic v2 | Async HTTP API and strict request/AI-response validation |
| Persistence | SQLAlchemy async, `asyncpg` | Tenant-scoped asynchronous data access |
| Database | PostgreSQL 16, pgvector | Durable records and 768-dimensional cosine retrieval |
| AI | Gemini 3.6 Flash, `gemini-embedding-001` | Structured image understanding and embeddings |
| Jobs | PostgreSQL `SKIP LOCKED` worker | Concurrent-safe background image processing |
| Schema and runtime | Alembic, Docker Compose | Migrations and reproducible local services |

Gemini is the default provider. Set `AI_PROVIDER=fake` for deterministic offline development without external AI calls; this is not a production-quality vision model.

## Decision guards

Forced-candidate evaluation applies this exact order:

| Order | Guard | Fail-closed result |
|---:|---|---|
| 1 | Tenant-scoped post and image exist | `404` |
| 2 | Stored AI result strictly validates as `VisionResult` | `REJECTED: Invalid or incomplete vision schema` |
| 3 | `confidence >= 0.80` and not marked low-confidence | `REJECTED: Image confidence below threshold 0.80` |
| 4 | Normalized detected category matches the post concept | `REJECTED: Category mismatch...` |
| 5 | Post embedding exists | `REJECTED: Post embedding unavailable` |
| 6 | Image embedding exists and cosine similarity is `>= 0.75` | `REJECTED: Similarity score below threshold 0.75` |

Automatic retrieval first loads the tenant post, creates its embedding if absent (subject to budget), ranks the top 10 tenant-scoped image vectors, then evaluates each candidate in this exact predicate order: **similarity `>= 0.75` → valid schema → confidence `>= 0.80` → category match**. If none pass, it returns `NO_MATCH`; it never falls back to an unsafe candidate.

## `VisionResult`

Gemini receives an explicit supported JSON schema, then Pydantic performs strict post-validation with unknown fields forbidden.

| Field | Type | Constraint |
|---|---|---|
| `subject` | string | 1–120 characters |
| `category` | string | 1–120 characters; concise normalized concept |
| `attributes` | array of strings | At most 30 items |
| `caption` | string | 1–1000 characters |
| `confidence` | number | Inclusive range `0.0`–`1.0`; processing threshold `0.80` |

## API contract

Every data endpoint requires `X-Tenant-ID: <UUID>`. This header selects the isolation context; it is not authentication. Batch submission additionally requires a non-empty `Idempotency-Key` (maximum 255 characters). Reusing that key within one tenant returns the existing job.

| Method | Endpoint | Purpose | Success |
|---|---|---|---|
| `GET` | `/health` | Liveness check | `200 {"status":"ok"}` |
| `POST` | `/batch/process-images` | Queue 1–100 unique external image IDs | `202`, job ID and `PENDING` |
| `GET` | `/batch/jobs/{job_id}` | Read tenant-scoped job state and progress | `200` |
| `GET` | `/posts/{post_id}/images` | Find the first safe semantic match | `SUGGESTED` or `NO_MATCH` |
| `GET` | `/posts/{post_id}/images?candidate_id={image_id}` | Force evaluation of one candidate | `APPROVED` or `REJECTED` |
| `POST` | `/posts/{post_id}/images/{image_id}/evaluate` | Force evaluation with path parameters | `APPROVED` or `REJECTED` |
| `GET` | `/admin/costs` | Tenant-scoped AI token/call ledger | Totals and rows |

Batch body:

```json
{
  "images": [
    {
      "external_id": "submission-fox",
      "url": "https://images.unsplash.com/photo-1474511320723-9a56873867b5?auto=format&fit=crop&w=1200&q=80"
    }
  ]
}
```

Only HTTPS images from `images.unsplash.com` and `images.pexels.com` are accepted. Credentials, custom ports, and redirects are rejected. MIME types are limited to JPEG, PNG, and WebP, and both declared and streamed size are capped at **10 MB**.

## Database

| Table | Role |
|---|---|
| `images` | Tenant image URL, normalized vision result, confidence, and low-confidence flag |
| `tags` | Image attributes/tags |
| `embeddings` | 768-dimensional image vectors with an HNSW cosine index |
| `posts` | Post text, expected category, and optional vector |
| `suggestions` | Idempotent post/image score and decision state |
| `approvals_rejections` | Append-only decision evidence |
| `ai_cost_logs` | Provider, operation, model, tokens, and configured cost |
| `jobs` | Idempotent queue payload, state, progress, locks, attempts, and retry timing |

All application queries use `tenant_id`; uniqueness constraints also include tenant scope where required.

## Project structure

```text
Capstone/
├── app/
│   ├── api/             # Routes and tenant/provider dependencies
│   ├── core/            # Settings and error handling
│   ├── db/              # Async session and SQLAlchemy models
│   ├── providers/       # Gemini and deterministic fake providers
│   ├── repositories/    # Tenant-scoped persistence and queue operations
│   ├── schemas/         # Pydantic API and VisionResult schemas
│   ├── services/        # Image fetch, pipeline, budgets, and matching guards
│   ├── main.py          # FastAPI application
│   └── worker.py        # SKIP LOCKED worker loop
├── alembic/             # Database migration
├── scripts/             # Deterministic fixtures and seed command
├── tests/               # Unit/API/integration tests
├── eval.py              # Seeded retrieval smoke evaluation
├── docs/                # Verification screenshots for README gallery
├── compose.yaml
├── Dockerfile
├── capstone.yaml
├── EVIDENCE.md
└── BUILDLOG.md
```

## Setup

Requirements: Docker with Compose and a Google Gemini API key.

1. Create the local environment file:

   ```bash
   copy .env.example .env
   ```

2. Open `.env` and manually set:

   ```dotenv
   GEMINI_API_KEY=your_key_here
   ```

   Keep `AI_PROVIDER=gemini` for the real provider. For offline development only, set `AI_PROVIDER=fake`.

3. Build, migrate, and start PostgreSQL, API, and worker:

   ```bash
   docker compose up -d --build
   ```

4. Seed deterministic fixtures:

   ```bash
   docker compose exec api python -m scripts.seed
   ```

5. Run the deterministic evaluation:

   ```bash
   docker compose exec api python eval.py
   ```

6. Run all tests, including database integration tests:

   ```bash
   docker compose exec -e INTEGRATION_DATABASE_URL=postgresql+asyncpg://tugma:tugma@db:5432/tugma api pytest -q
   ```

API base URL: `http://localhost:8000`. Interactive OpenAPI documentation is at `http://localhost:8000/docs`.

## Verification gallery

Screenshots live in [`docs/`](docs/). Each image maps to one requirement probe or quality gate.

### Documentation index

| # | File | Proves | Used in README |
|---:|---|---|---|
| 1 | [`01-docker-services.png`](docs/01-docker-services.png) | Compose build + `db` healthy + `migrate` exit 0 + `api`/`worker` up | Yes |
| 2 | [`02-seed-and-eval.png`](docs/02-seed-and-eval.png) | 50 seeded images + eval `2/2 (100%)` + `$0.00` | Yes |
| 3 | [`03-tests-passed.png`](docs/03-tests-passed.png) | Full suite `26 passed` with pgvector integration | Yes |
| 4 | [`04-swagger-overview.png`](docs/04-swagger-overview.png) | All mandatory endpoints exposed in OpenAPI | Yes |
| 5 | [`05-swagger-health.png`](docs/05-swagger-health.png) | `/health` returns `200 {"status":"ok"}` | Yes |
| 6 | [`06-probe-semantic-match.png`](docs/06-probe-semantic-match.png) | Probe 2: fox post → `SUGGESTED` score `1.0` | Yes |
| 7 | [`07-probe-mismatch-guard.png`](docs/07-probe-mismatch-guard.png) | Probe 3: wolf forced → exact category rejection | Yes |
| 8 | [`08-probe-no-match.png`](docs/08-probe-no-match.png) | Probe 4: spacecraft post → `NO_MATCH` below `0.75` | Yes |
| 9 | [`09-batch-completed.png`](docs/09-batch-completed.png) | Probe 1: background job `COMPLETED` `1/1` | Yes |
| 10 | [`10-cost-audit-totals.png`](docs/10-cost-audit-totals.png) | Probe 6: `total_cost_usd: 0.0`, calls, tokens | Yes |
| 11 | [`11-cost-audit-items.png`](docs/11-cost-audit-items.png) | Probe 6 detail: per-call vision + embedding rows | Yes |
| — | `Screenshot 2026-08-09 222843.png` | Extra cost scroll (duplicate) | No |
| — | `Screenshot 2026-08-09 222852.png` | Extra cost scroll (duplicate) | No |
| — | `Screenshot 2026-08-09 211054.png` | Unrelated TESDA center popup | No |
| — | `Screenshot 2026-08-09 211103.png` | Unrelated TESDA center popup | No |
| — | `Screenshot 2026-08-09 215359.png` | Credential wallet (submission portal) | Portal only |

### Infrastructure and quality gates

| Area | Screenshot | Expected signal |
|---|---|---|
| Docker stack | ![Docker services running](docs/01-docker-services.png) | `db` healthy, `migrate` exited 0, `api`/`worker` up |
| Seed + eval | ![Seed and evaluation output](docs/02-seed-and-eval.png) | 50 images seeded, Top-1 `2/2`, `$0.00` spent |
| Test suite | ![Pytest summary](docs/03-tests-passed.png) | `26 passed` |

### API surface

| Area | Screenshot | Expected signal |
|---|---|---|
| OpenAPI routes | ![Swagger endpoint list](docs/04-swagger-overview.png) | Batch, match, evaluate, costs endpoints visible |
| Health probe | ![Swagger health check](docs/05-swagger-health.png) | `GET /health` → `{"status":"ok"}` |

### Mandatory evaluation probes

| Probe | Endpoint | Screenshot | Expected response |
|---:|---|---|---|
| 1 Batch | `POST /batch/process-images` + job poll | ![Batch job completed](docs/09-batch-completed.png) | `COMPLETED`, `progress: 1`, `attempts: 1` |
| 2 Semantic | `GET /posts/{fox}/images` | ![Semantic fox match](docs/06-probe-semantic-match.png) | `SUGGESTED`, score `1.0` |
| 3 Guard | `GET /posts/{fox}/images?candidate_id={wolf}` | ![Category mismatch rejection](docs/07-probe-mismatch-guard.png) | `REJECTED`, fox vs wolf reason |
| 4 No match | `GET /posts/{spacecraft}/images` | ![Similarity no match](docs/08-probe-no-match.png) | `NO_MATCH`, threshold reason |
| 5 Eval | `python eval.py` | See seed/eval screenshot above | `2/2 (100.00%)`, `$0.00` |
| 6 Costs | `GET /admin/costs` | ![Cost audit totals](docs/10-cost-audit-totals.png) | `total_cost_usd: 0.0` |
| 6 Costs (detail) | same endpoint | ![Cost audit item rows](docs/11-cost-audit-items.png) | vision + embedding token rows |

## Seeded IDs and exact probes

| Fixture | ID |
|---|---|
| Tenant | `00000000-0000-4000-8000-000000000001` |
| Fox image | `10000000-0000-4000-8000-000000000001` |
| Wolf image | `10000000-0000-4000-8000-000000000002` |
| Semantic fox post | `20000000-0000-4000-8000-000000000001` |
| Forced fox-vs-wolf post | `20000000-0000-4000-8000-000000000002` |
| Zero-match spacecraft post | `20000000-0000-4000-8000-000000000003` |

The seed contains 50 images: fox, wolf, and 48 deterministic generic fixtures.

```bash
curl -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" "http://localhost:8000/posts/20000000-0000-4000-8000-000000000001/images"
curl -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" "http://localhost:8000/posts/20000000-0000-4000-8000-000000000002/images?candidate_id=10000000-0000-4000-8000-000000000002"
curl -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" "http://localhost:8000/posts/20000000-0000-4000-8000-000000000003/images"
curl -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" "http://localhost:8000/admin/costs"
```

Batch submission:

```bash
curl -X POST "http://localhost:8000/batch/process-images" -H "Content-Type: application/json" -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" -H "Idempotency-Key: final-gemini-batch-001" -d "{\"images\":[{\"external_id\":\"submission-fox\",\"url\":\"https://images.unsplash.com/photo-1474511320723-9a56873867b5?auto=format&fit=crop&w=1200&q=80\"}]}"
curl -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" "http://localhost:8000/batch/jobs/0267732d-13d1-4d53-b7e4-23845ef9548b"
```

## Security and operational behavior

- Tenant IDs scope reads, writes, idempotency, budgets, vectors, and cost records.
- URL validation runs at request time and fetch time; outbound redirects are disabled to reduce SSRF risk.
- AI call and token budgets fail with `429` when their configured limits are reached.
- Worker errors redact the Gemini key and database URL before storage.
- Job claims are concurrent-safe; failed jobs use bounded exponential retry and stale locks can be reclaimed.
- Secrets belong only in `.env`; never place a real key in source, examples, evidence, or logs.

## Limitations

- `X-Tenant-ID` is an isolation context, not authenticated identity; deploy behind real authentication and authorization.
- The evaluation has only two labels, so 100% is a smoke metric, not a quality benchmark.
- The 48 generic seeded entries are deterministic fixtures, not a production retrieval corpus.
- There is no dead-letter dashboard or operator retry UI.
- Cost rows default to `$0.00` (free-tier assumption). Configure real model pricing before using the ledger for billing.
- The allowlist intentionally excludes arbitrary image hosts, redirects, GIF, SVG, and other formats.
