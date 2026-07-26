from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from repository import (
    init_db,
    list_tasks as db_list_tasks,
    get_task as db_get_task,
    create_task as db_create_task,
    update_task as db_update_task,
    delete_task as db_delete_task,
)

app = FastAPI(
    title="Task API",
    description="Postgres-backed CRUD API for managing to-do tasks.",
    version="1.0",
)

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
    return db_list_tasks()


@app.get("/tasks/{task_id}", summary="Get one task")
def get_task(task_id: int):
    task = db_get_task(task_id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={"error": "Task not found"},
        )
    return task


@app.post("/tasks", summary="Create task")
async def create_task(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={"error": "Request body must be a valid JSON"},
        )

    title = body.get("title") if isinstance(body, dict) else None
    if title is None or not isinstance(title, str) or title.strip() == "":
        return JSONResponse(
            status_code=400,
            content={"error": "title is required and must be a non-empty string"},
        )

    task = db_create_task(title.strip(), False)
    return JSONResponse(status_code=201, content=task)


@app.put("/tasks/{task_id}", summary="Update task")
async def update_task(task_id: int, request: Request):
    existing = db_get_task(task_id)
    if existing is None:
        return JSONResponse(
            status_code=404,
            content={"error": "Task not found"},
        )

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={"error": "Request body must be a valid JSON"},
        )

    if not isinstance(body, dict) or len(body) == 0:
        return JSONResponse(
            status_code=400,
            content={"error": "Request body must include title and/or done"},
        )

    if "title" not in body and "done" not in body:
        return JSONResponse(
            status_code=400,
            content={"error": "Request body must include title and/or done"},
        )

    title = existing["title"]
    done = existing["done"]

    if "title" in body:
        new_title = body["title"]
        if new_title is None or not isinstance(new_title, str) or new_title.strip() == "":
            return JSONResponse(
                status_code=400,
                content={"error": "title must be a non-empty string"},
            )
        title = new_title.strip()

    if "done" in body:
        new_done = body["done"]
        if not isinstance(new_done, bool):
            return JSONResponse(
                status_code=400,
                content={"error": "done must be a boolean"},
            )
        done = new_done

    return db_update_task(task_id, title, done)


@app.delete("/tasks/{task_id}", summary="Delete task")
def delete_task(task_id: int):
    deleted = db_delete_task(task_id)
    if not deleted:
        return JSONResponse(
            status_code=404,
            content={"error": "Task not found"},
        )
    return Response(status_code=204)
