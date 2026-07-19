from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel, field_validator
from typing import Optional
import copy

app = FastAPI(
    title="Task API",
    version="1.0",
    description="A simple in-memory CRUD API for managing tasks, "
                 "with filtering, search, pagination, stats and reset."
)


# =========================================================
# Custom error handlers
# (so every error comes back as { "error": "message" }
#  instead of FastAPI's default { "detail": "message" })
# =========================================================

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    first_error = exc.errors()[0]["msg"]
    return JSONResponse(status_code=400, content={"error": first_error})


# =========================================================
# Stage 2: In-memory "database"
# SEED_TASKS is kept untouched so /reset can always restore it.
# =========================================================

SEED_TASKS = [
    {"id": 1, "title": "Buy milk", "done": False},
    {"id": 2, "title": "Walk the dog", "done": False},
    {"id": 3, "title": "Read a book", "done": True},
]

tasks = copy.deepcopy(SEED_TASKS)
next_id = 4


# =========================================================
# Request body models (used for validation)
# =========================================================

class TaskCreate(BaseModel):
    title: str

    @field_validator("title")
    @classmethod
    def title_must_not_be_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("title cannot be empty")
        return v


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    done: Optional[bool] = None


# =========================================================
# Stage 1: Root & health
# =========================================================

@app.get("/", tags=["Info"], summary="API info")
def read_root():
    """Returns basic info about this API."""
    return {
        "name": "Task API",
        "version": "1.0",
        "endpoints": ["/tasks", "/stats", "/reset"]
    }


@app.get("/health", tags=["Info"], summary="Health check")
def health_check():
    """Simple health check endpoint."""
    return {"status": "ok"}


# =========================================================
# Stage 2 + Stretch: Read, filter, search, paginate
#
# All three stretch features (filter, search, pagination) live
# inside the SAME endpoint rather than as separate routes.
# That mirrors how real-world APIs behave: GET /tasks always
# means "give me tasks that match these optional criteria."
# =========================================================

@app.get("/tasks", tags=["Tasks"], summary="List tasks (supports filter, search, pagination)")
def get_tasks(
    done: Optional[bool] = Query(
        None, description="Filter by completion status, e.g. ?done=true"
    ),
    search: Optional[str] = Query(
        None, description="Case-insensitive substring match on title, e.g. ?search=milk"
    ),
    limit: Optional[int] = Query(
        None, ge=1, description="Max number of results to return"
    ),
    offset: int = Query(
        0, ge=0, description="Number of results to skip (for pagination)"
    ),
):
    """
    Returns tasks, optionally filtered by `done`, searched by `search`,
    and paginated with `limit`/`offset`. Filters are applied in order:
    filter -> search -> paginate, so they can be combined freely,
    e.g. GET /tasks?done=false&search=book&limit=5&offset=0
    """
    result = tasks

    if done is not None:
        result = [t for t in result if t["done"] == done]

    if search:
        needle = search.lower()
        result = [t for t in result if needle in t["title"].lower()]

    total_matching = len(result)

    if limit is not None:
        result = result[offset: offset + limit]
    else:
        result = result[offset:]

    return {
        "total": total_matching,
        "limit": limit,
        "offset": offset,
        "tasks": result,
    }


@app.get("/tasks/{task_id}", tags=["Tasks"], summary="Get one task")
def get_task(task_id: int):
    """Returns a single task by id, or 404 if not found."""
    for task in tasks:
        if task["id"] == task_id:
            return task
    raise HTTPException(status_code=404, detail=f"Task {task_id} not found")


# =========================================================
# Stage 3: Create
# =========================================================

@app.post("/tasks", status_code=201, tags=["Tasks"], summary="Create a task")
def create_task(new_task: TaskCreate):
    """Creates a new task with the given title. Returns 201 + the created task."""
    global next_id
    task = {"id": next_id, "title": new_task.title, "done": False}
    tasks.append(task)
    next_id += 1
    return task


# =========================================================
# Stage 4: Update & Delete
# =========================================================

@app.put("/tasks/{task_id}", tags=["Tasks"], summary="Update a task")
def update_task(task_id: int, updates: TaskUpdate):
    """Updates a task's title and/or done status. 404 if not found, 400 if body invalid."""
    for task in tasks:
        if task["id"] == task_id:
            if updates.title is not None:
                if not updates.title.strip():
                    raise HTTPException(status_code=400, detail="title cannot be empty")
                task["title"] = updates.title
            if updates.done is not None:
                task["done"] = updates.done
            return task
    raise HTTPException(status_code=404, detail=f"Task {task_id} not found")


@app.delete("/tasks/{task_id}", status_code=204, tags=["Tasks"], summary="Delete a task")
def delete_task(task_id: int):
    """Deletes a task by id. Returns 204 with no body, or 404 if not found."""
    for i, task in enumerate(tasks):
        if task["id"] == task_id:
            tasks.pop(i)
            return
    raise HTTPException(status_code=404, detail=f"Task {task_id} not found")


# =========================================================
# Stretch: Stats
# =========================================================

@app.get("/stats", tags=["Extras"], summary="Task statistics")
def get_stats():
    """Returns counts of total, done, and open tasks."""
    total = len(tasks)
    done_count = sum(1 for t in tasks if t["done"])
    return {
        "total": total,
        "done": done_count,
        "open": total - done_count,
    }


# =========================================================
# Stretch: Seed & reset
# Handy for demos, and for the "mortality experiment" the
# assignment asks you to try (restart the server and see
# your data disappear -- that's why Week 3 introduces a
# real database).
# =========================================================

@app.post("/reset", tags=["Extras"], summary="Reset tasks to the original 3 seed tasks")
def reset_tasks():
    """Restores the task list back to its original 3 example tasks."""
    global tasks, next_id
    tasks = copy.deepcopy(SEED_TASKS)
    next_id = len(SEED_TASKS) + 1
    return {"message": "Tasks reset to seed data", "tasks": tasks}