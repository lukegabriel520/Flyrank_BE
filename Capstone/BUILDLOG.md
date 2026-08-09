# TugmaAI Build Log

## Build approach

The initial project structure and implementation were AI-assisted. Requirements, generated code, migrations, Docker behavior, API responses, database state, Gemini integration, failure paths, tests, and final evidence were then manually reviewed and runtime-verified.

| Phase | Work completed | Verification |
|---|---|---|
| Scaffold | FastAPI/Pydantic API, async SQLAlchemy models and repositories, Alembic migration, Docker services | Imports, migration, and container startup |
| Processing | URL-safe image fetch, strict vision schema, embeddings, cost ledger, budgets | Provider/unit tests and a live Gemini batch |
| Retrieval | Tenant-scoped pgvector ranking and fail-closed confidence/category/similarity guards | Seeded semantic, mismatch, and no-match probes |
| Jobs | Idempotent enqueue, PostgreSQL `SKIP LOCKED` claims, retries, stale-lock recovery | Completed live batch with one attempt |
| Submission | Deterministic seed/eval, integration suite, documentation and evidence | `2/2` eval and `26 passed` |

## Issues found and fixed

| Issue | Root cause | Fix |
|---|---|---|
| Legacy Gemini 2.5 model unavailable | The configured model was not available to the runtime account/API | Updated vision configuration to `gemini-3.6-flash` |
| `additionalProperties` rejected by `generateContent` | Pydantic's `extra="forbid"` JSON Schema includes a keyword outside Gemini's supported schema subset | Sent an explicit supported response schema, then immediately applied strict Pydantic `VisionResult` post-validation |
| Worker retry failed after rollback | SQLAlchemy ORM job attributes expired after transaction rollback | Copied tenant ID, job ID, attempts, and max attempts to scalar values before rollback |
| Embedding usage had no token count | The embedding response did not provide token usage | Called Gemini `count_tokens` before embedding and recorded that input count |

Failed retries occurred only during test-time integration diagnosis. No Gemini API key was committed or copied into documentation/log evidence, and worker errors redact configured secrets.

## Reproducibility

- The seed is deterministic: one tenant, 50 images, three posts, and fixed 768-dimensional vectors.
- The evaluation is deterministic and spends `$0.00`.
- Docker Compose gates migration on a healthy database and API/worker startup on migration success.
- Gemini is the default runtime provider; `AI_PROVIDER=fake` supports offline development.

## Known limitations

- The evaluation set has only two labels, so `100%` is a smoke metric, not a production quality claim.
- The 48 generic seeded entries are fixtures, not a production benchmark or representative corpus.
- `X-Tenant-ID` is an isolation context, not authenticated identity.
- There is no dead-letter dashboard or operator retry interface.
- Cost defaults assume a free tier (`$0.00`); real billing requires model pricing configuration.
- Retrieval quality, taxonomy normalization, authentication, monitoring, and corpus-scale performance need production evaluation.
