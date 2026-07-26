from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
import sqlite3

app = FastAPI(
    title="Task API",
    description="SQLite-backed CRUD API for managing to-do tasks.",
    version="1.0",
)

DB_PATH = "tasks.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def row_to_task(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "done": bool(row["done"]),
    }

def init_db():
    conn = get_db()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    count = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
    if count == 0:
            conn.executemany(
        "INSERT INTO tasks (title, done) VALUES (?, ?)",
        [
            ("Learn FastAPI", 0),
            ("Build Task API", 0),
            ("Push to GitHub", 1),
        ],
    )
    conn.commit()
    conn.close()

init_db()

@app.get("/", summary="API info")
def root():
    return {
        "name": "Task API", 
        "version": "1.0",
        "endpoints": ["/tasks"], 
    }

@app.get("/health", summary="Health check")
def health():
    return {"status": "ok"}

@app.get("/tasks", summary="List tasks")
def list_tasks():
    conn = get_db()
    rows = conn.execute("SELECT * FROM tasks").fetchall()
    conn.close()
    return [row_to_task(row) for row in rows]

@app.get("/tasks/{task_id}", summary="Get one task")
def get_task(task_id: int):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM tasks WHERE id = ?",
        (task_id,),
    ).fetchone()
    conn.close()
    if row is None:
        return JSONResponse(
            status_code=404,
            content={"error": f"Task {task_id} not found"},
        )
    return row_to_task(row)

@app.post("/tasks", summary="Create task")
async def create_task(request: Request):
    try: 
        body = await request.json()
    except Exception as e:
        return JSONResponse(
            status_code=400,
            content={
                "error": "Request body must be a valid JSON"},
        )

    title = body.get("title") if isinstance(body, dict) else None
    if title is None or not isinstance(title, str) or title.strip() == "":
        return JSONResponse(
            status_code=400,
            content={
                "error": "title is required and must be a non-empty string"},
        )

    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO tasks (title, done) VALUES (?, ?)",
        (title.strip(), 0),
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()

    task = {
        "id": new_id,
        "title": title.strip(),
        "done": False,
    }

    return JSONResponse(
        status_code=201,
        content=task,
    )

@app.put("/tasks/{task_id}", summary="Update task")
async def update_task(task_id: int, request: Request):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM tasks WHERE id = ?",
        (task_id,),
    ).fetchone()

    if row is None:
        conn.close()
        return JSONResponse(
            status_code=404,
            content={"error": f"Task {task_id} not found"},
        )

    try:
        body = await request.json()
    except Exception as e:
        conn.close()
        return JSONResponse(
            status_code=400,
            content={"error": "Request body must be a valid JSON"},
        )

    if not isinstance(body, dict) or len(body) == 0:
        conn.close()
        return JSONResponse(
            status_code=400,
            content={"error": "Request body must include title and/or done"},
        )

    if "title" not in body and "done" not in body:
        conn.close()
        return JSONResponse(
            status_code=400,
            content={"error": "Request body must include title and/or done"},
        )

    title = row["title"]
    done = bool(row["done"])

    if "title" in body:
        new_title = body["title"]
        if new_title is None or not isinstance(new_title, str) or new_title.strip() == "":
            conn.close()
            return JSONResponse(
                status_code=400,
                content={"error": "title must be a non-empty string"},
            )
        title = new_title.strip()

    if "done" in body:
        new_done = body["done"]
        if not isinstance(new_done, bool):
            conn.close()
            return JSONResponse(
                status_code=400,
                content={"error": "done must be a boolean"},
            )
        done = new_done

    conn.execute(
        "UPDATE tasks SET title = ?, done = ? WHERE id = ?",
        (title, 1 if done else 0, task_id),
    )
    conn.commit()
    conn.close()

    return {"id": task_id, "title": title, "done": done}

@app.delete("/tasks/{task_id}", summary="Delete task")
def delete_task(task_id: int):
    conn = get_db()
    cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()

    if cursor.rowcount == 0:
        return JSONResponse(
            status_code=404,
            content={
                "error": f"Task {task_id} not found"},
        )
    return Response(status_code=204)