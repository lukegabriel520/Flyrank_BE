from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

app = FastAPI(
    title="Task API",
    description="In-memory CRUD API for managing to-do tasks.",
    version="1.0",
)

tasks = [
    {"id": 1, "title": "Learn FastAPI", "done": False},
    {"id": 2, "title": "Build Task API", "done": False},
    {"id": 3, "title": "Push to GitHub", "done": True},
]

next_id = 4

def find_task(task_id: int):
    for task in tasks:
        if task["id"] == task_id:
            return task
    return None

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
    return tasks

@app.get("/tasks/{task_id}", summary="Get one task")
def get_task(task_id: int):
    for task in tasks:
        if task["id"] == task_id:
                return task
    return JSONResponse(
        status_code=404,
        content={
            "error": f"Task {task_id} not found",
        }
    )

@app.post("/tasks", summary="Create task")
async def create_task(request: Request):
    global next_id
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

    task = {"id": next_id, "title": title.strip(), "done": False}
    next_id += 1
    tasks.append(task) 
    return JSONResponse(
        status_code=201,
        content=task,
    )

@app.put("/tasks/{task_id}", summary="Update task")
async def update_task(task_id: int, request: Request):
    task = find_task(task_id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={
                "error": f"Task {task_id} not found"},
        )

    try:
        body = await request.json()
    except Exception as e:
        return JSONResponse(
            status_code=400,
            content={
                "error": "Request body must be a valid JSON"},
        )

    if not isinstance(body, dict) or len(body) == 0:
        return JSONResponse(
            status_code=400,
            content={
                "error": "Request body must include title and/or done"},
        )

    if "title" not in body and "done" not in body:
        return JSONResponse(
            status_code=400,
            content={
                "error": "Request body must include title and/or done"},
        )

    if "title" in body:
        title = body["title"]
        if title is None or not isinstance(title, str) or title.strip() == "":
            return JSONResponse(
                status_code=400,
                content={
                    "error": "title must be a non-empty string"},
            )
        task["title"] = title.strip()
    
    if "done" in body:
        done = body["done"]
        if not isinstance(done, bool):
            return JSONResponse(
                status_code=400,
                content={"error": "done must be a boolean"},
            )
        task["done"] = done

    return task

@app.delete("/tasks/{task_id}", summary="Delete task")
def delete_task(task_id: int):
    task = find_task(task_id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={
                "error": f"Task {task_id} not found"},
        )
    tasks.remove(task)
    return Response(status_code=204)