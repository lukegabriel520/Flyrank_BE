# A2 — Connecting your CRUD to the database

Same task CRUD API as Assignment 1, now backed by **SQLite** instead of an in-memory list. Endpoints and JSON shapes stay the same; data lives in `tasks.db` and survives server restarts.

## Why SQLite?

SQLite is a single file on disk with zero separate database server to install or run. Perfect for this assignment: open the file, store rows, restart the API, and the tasks are still there. No cloud account, no Postgres setup — just `tasks.db` next to the app.

## Where the database lives

- File: `tasks.db` in **this folder**
- Created automatically the first time you start the app (`init_db()` opens the file and creates the `tasks` table if needed)
- Three example tasks are seeded **only when the table is empty** (restarts do not duplicate them)
- `tasks.db` is **gitignored** so each clone starts fresh — strangers get a new database when they run the app

## Install & run

Open a terminal in **this folder**, then run:

```bash
pip install -r librariesneeded.txt
uvicorn firstapi:app --reload --port 8000
```

That is the only start command you need. On first run, `tasks.db` appears automatically and `GET /tasks` returns the three seeded tasks.

Then open:

- API home: http://localhost:8000/
- Interactive docs (Swagger UI): http://localhost:8000/docs

### Clean start check

Delete `tasks.db` (if it exists), run the command above again, then:

```bash
curl.exe -i http://localhost:8000/tasks
```

You should see exactly three example tasks and a new `tasks.db` file.

## Endpoints

Same CRUD surface as A1 — storage is SQL underneath.

| Method | Path | What it does | OK status | Error statuses |
|--------|------|--------------|-----------|----------------|
| GET | `/` | Says what this API is | 200 | — |
| GET | `/health` | Checks the server is alive | 200 | — |
| GET | `/tasks` | Lists all tasks from SQLite | 200 | — |
| GET | `/tasks/{id}` | Gets one task by id | 200 | 404 |
| POST | `/tasks` | Creates a task (`{"title":"..."}`) | 201 | 400 |
| PUT | `/tasks/{id}` | Updates title and/or done | 200 | 400, 404 |
| DELETE | `/tasks/{id}` | Deletes a task | 204 | 404 |

## Example `curl` output

```text
HTTP/1.1 200 OK
content-type: application/json

{"id":1,"title":"Learn FastAPI","done":false}
```

```bash
curl.exe -i http://localhost:8000/tasks/1
```

On Windows PowerShell, use `curl.exe` (not `curl`) so you get real curl. For POST/PUT JSON bodies, prefer Swagger at `/docs` or `Invoke-RestMethod` if quoting gets messy.

## Database in DB Browser

Open `tasks.db` in [DB Browser for SQLite](https://sqlitebrowser.org/). The `tasks` table is the same data the API serves — there is no separate sync step.

![Tasks table open in DB Browser for SQLite](db-browser.png)

`db-browser.png`

## Example SQL (Stage 4)

Ran in DB Browser → Execute SQL:

```sql
SELECT COUNT(*) FROM tasks;
```

Returned the number of rows currently in the table (for example `4`). After changing data in DB Browser (e.g. `UPDATE tasks SET done = 1;`), `GET /tasks` showed the new values immediately with no server restart — API and DB Browser read the same `tasks.db` file.

## Stack

- Python 3 + FastAPI + Uvicorn
- SQLite via the standard library (`sqlite3`) — nothing extra to install for the database
