from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

app = FastAPI()

tasks = [
    {"id": 1, "title": "Learn FastAPI", "done": False},
    {"id": 2, "title": "Build Task API", "done": False},
    {"id": 3, "title": "Push to GitHub", "done": True},
]

next_id = 4

@app.get("/")
def root():
    return {
        "name": "Task API", 
        "version": "1.0",
        "endpoints": ["/tasks"], 
    }

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/tasks")
def list_tasks():
    return tasks

@app.get("/tasks/{task_id}")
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

@app.post("/tasks")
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