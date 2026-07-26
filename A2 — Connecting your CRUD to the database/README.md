# A1 — Build your first CRUD API

A small to-do list API. You can create tasks, read them, update them, and delete them (CRUD). Built with Python and FastAPI. Data lives in memory only — restart the server and the list goes back to the three starter tasks.

## Install & run

Open a terminal in **this folder**, then run:

```bash
pip install -r librariesneeded.txt
uvicorn firstapi:app --reload --port 8000
```

Then open:

- API home: http://localhost:8000/
- Interactive docs (Swagger UI): http://localhost:8000/docs

## Endpoints

| Method | Path | What it does | OK status | Error statuses |
|--------|------|--------------|-----------|----------------|
| GET | `/` | Says what this API is | 200 | — |
| GET | `/health` | Checks the server is alive | 200 | — |
| GET | `/tasks` | Lists all tasks | 200 | — |
| GET | `/tasks/{id}` | Gets one task by id | 200 | 404 |
| POST | `/tasks` | Creates a task (`{"title":"..."}`) | 201 | 400 |
| PUT | `/tasks/{id}` | Updates title and/or done | 200 | 400, 404 |
| DELETE | `/tasks/{id}` | Deletes a task | 204 | 404 |

## Example `curl -i` output

```text
HTTP/1.1 200 OK
date: Sat, 25 Jul 2026 22:50:28 GMT
server: uvicorn
content-length: 45
content-type: application/json

{"id":1,"title":"Learn FastAPI","done":false}
```

Command used:

```bash
curl -i http://localhost:8000/tasks/1
```

## Swagger UI

Swagger UI is a web page that lists every endpoint and lets you try them with a button (no curl needed). Open http://localhost:8000/docs while the server is running.

![Swagger UI showing all Task API endpoints](swagger-screenshot.png)
