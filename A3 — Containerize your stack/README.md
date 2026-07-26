# A3 — Containerize your stack

Same task CRUD API as A1/A2, now backed by **PostgreSQL** in Docker. Endpoints and JSON shapes stay the same. One command starts the whole stack:

```bash
docker compose up
```

## What this is

A FastAPI task API + Postgres database, both containers, wired with Docker Compose. Secrets live in `.env` (git-ignored). A stranger clones, copies `.env.example` → `.env`, runs Compose, and has a working API — no manual Postgres install.

## One-command run

From this folder:

```bash
cp .env.example .env
docker compose up --build
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Then:

- API: http://localhost:8000/
- Docs: http://localhost:8000/docs

Stop with `Ctrl+C`, or in another terminal: `docker compose down` (volume keeps your rows).

## Environment variables

See [`.env.example`](.env.example). Never commit `.env`.

| Variable | Purpose | Local example | Inside Compose |
|----------|---------|---------------|----------------|
| `DATABASE_URL` | Postgres connection string | `postgres://postgres:dev@localhost:5432/tasks` | `postgres://postgres:dev@db:5432/tasks` |

Compose sets `DATABASE_URL` for the `api` service (host is `db`, the service name). `.env` is for running the app on the host against a local Postgres container.

## Endpoints

| Method | Path | What it does | OK status | Error statuses |
|--------|------|--------------|-----------|----------------|
| GET | `/` | Says what this API is | 200 | — |
| GET | `/health` | Checks the server is alive | 200 | — |
| GET | `/tasks` | Lists all tasks from Postgres | 200 | — |
| GET | `/tasks/{id}` | Gets one task by id | 200 | 404 |
| POST | `/tasks` | Creates a task (`{"title":"..."}`) | 201 | 400 |
| PUT | `/tasks/{id}` | Updates title and/or done | 200 | 400, 404 |
| DELETE | `/tasks/{id}` | Deletes a task | 204 | 404 |

## Example `curl -i`

```bash
curl.exe -i http://localhost:8000/tasks
```

```text
HTTP/1.1 200 OK
content-type: application/json

[{"id":1,"title":"Learn FastAPI","done":false},{"id":2,"title":"Build Task API","done":false},{"id":3,"title":"Push to GitHub","done":true},{"id":4,"title":"Persist me","done":false}]
```

## Database screenshot

Inside the Compose network:

```bash
docker compose exec db psql -U postgres -d tasks -c "\dt"
docker compose exec db psql -U postgres -d tasks -c "SELECT * FROM tasks;"
```

![Postgres tasks table via psql](db-psql.png)

## Stage 0 — Postgres only (optional manual path)

```bash
docker run --name taskdb -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=tasks \
  -p 5432:5432 -v taskdata:/var/lib/postgresql/data -d postgres:16
```

Stop it before Compose so port `5432` is free: `docker stop taskdb`.

## Local app without Compose

With Postgres already on `localhost:5432`:

```bash
pip install -r librariesneeded.txt
uvicorn firstapi:app --reload --port 8000
```

## Stack

- Python 3 + FastAPI + Uvicorn
- PostgreSQL 16 (official Docker image)
- `psycopg` + `python-dotenv`
- Docker Compose (`api` + `db`)
