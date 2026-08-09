# TugmaAI Evidence

Evidence captured from the final local Docker verification on 2026-08-09. Secrets are intentionally absent. JSON below is pasted from the verified responses; the cost section is explicitly a selected-field excerpt because IDs and timestamps are not relevant to that assertion.

## Definition of Done

- [x] Docker Compose builds and starts PostgreSQL 16 + pgvector, migration, API, and worker.
- [x] Database becomes healthy and Alembic migration exits successfully.
- [x] Batch API accepts a tenant-scoped, idempotent job.
- [x] PostgreSQL worker claims and completes the job.
- [x] Gemini vision and embedding calls are represented in the tenant cost ledger.
- [x] Semantic fox retrieval returns the seeded fox at `1.0`.
- [x] Forced fox-vs-wolf evaluation fails closed on category mismatch.
- [x] Spacecraft retrieval fails closed below similarity `0.75`.
- [x] Deterministic seed/evaluation command reports `2/2`.
- [x] Full test suite, including database integration tests, passes.
- [x] Submission files document setup, architecture, API, schema, guards, evidence, and implementation history.

## Runtime state

Command:

```text
docker compose ps -a
```

Verified final state:

```text
db       Up (healthy)
migrate  Exited (0)
api      Up
worker   Up
```

## Mandatory API probes

All requests used:

```text
X-Tenant-ID: 00000000-0000-4000-8000-000000000001
```

### 1. Submit background batch

```bash
curl -X POST "http://localhost:8000/batch/process-images" -H "Content-Type: application/json" -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" -H "Idempotency-Key: final-gemini-batch-001" -d "{\"images\":[{\"external_id\":\"submission-fox\",\"url\":\"https://images.unsplash.com/photo-1474511320723-9a56873867b5?auto=format&fit=crop&w=1200&q=80\"}]}"
```

```json
{"job_id":"7dcd507e-d391-49bb-ba1c-edefc6382d7a","status":"PENDING"}
```

### 2. Read completed job

```bash
curl -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" "http://localhost:8000/batch/jobs/7dcd507e-d391-49bb-ba1c-edefc6382d7a"
```

```json
{"id":"7dcd507e-d391-49bb-ba1c-edefc6382d7a","status":"COMPLETED","progress":1,"total":1,"attempts":1,"error":null,"created_at":"2026-08-09T14:12:49.763985Z","updated_at":"2026-08-09T14:13:41.116698Z"}
```

### 3. Semantic match

```bash
curl -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" "http://localhost:8000/posts/20000000-0000-4000-8000-000000000001/images"
```

```json
{"status":"SUGGESTED","explanation":"Category fox matched with similarity 1.000","image_id":"10000000-0000-4000-8000-000000000001","score":1.0}
```

### 4. Forced category mismatch

```bash
curl -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" "http://localhost:8000/posts/20000000-0000-4000-8000-000000000002/images?candidate_id=10000000-0000-4000-8000-000000000002"
```

```json
{"status":"REJECTED","reason":"Category mismatch: expected fox, detected wolf"}
```

### 5. Similarity no-match

```bash
curl -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" "http://localhost:8000/posts/20000000-0000-4000-8000-000000000003/images"
```

```json
{"status":"NO_MATCH","reason":"Similarity score below threshold 0.75"}
```

### 6. Cost and token ledger

```bash
curl -H "X-Tenant-ID: 00000000-0000-4000-8000-000000000001" "http://localhost:8000/admin/costs"
```

Selected fields from the direct response (one representative vision row and the current embedding row):

```json
{
  "items": [
    {
      "operation": "vision",
      "model": "gemini-3.6-flash",
      "input_tokens": 1120,
      "output_tokens": 54,
      "cost_usd": 0.0
    },
    {
      "operation": "embedding",
      "model": "gemini-embedding-001",
      "input_tokens": 17,
      "output_tokens": 0,
      "cost_usd": 0.0
    }
  ],
  "total_cost_usd": 0.0,
  "total_calls": 6,
  "total_tokens": 3557
}
```

The total fields are from the complete response; the displayed `items` array is intentionally abbreviated and therefore does not itself sum to all six calls.

## Evaluation

Command:

```text
docker compose exec api python eval.py
```

Direct output:

```text
Top-1 Precision: 2/2 (100.00%)
Total spent: $0.00
```

This is a deterministic two-label smoke metric, not a production benchmark.

## Tests

Command:

```text
docker compose exec -e INTEGRATION_DATABASE_URL=postgresql+asyncpg://tugma:tugma@db:5432/tugma api pytest -q
```

Direct final summary:

```text
26 passed, 1 warning in 2.97s
```
