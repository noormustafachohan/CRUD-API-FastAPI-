import sqlite3
from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel, field_validator
from typing import Optional

app = FastAPI(
    title="Task API",
    version="2.0",
    description="A SQLite-backed CRUD API for managing tasks, "
                 "with filtering, search, pagination, stats and reset."
)


# Custom error handlers
# (so every error comes back as { "error": "message" }
#  instead of FastAPI's default { "detail": "message" })


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    first_error = exc.errors()[0]["msg"]
    return JSONResponse(status_code=400, content={"error": first_error})


# Stage 0: SQLite database setup
#
# DB_FILE is a single file on disk -- opening it creates it if it
# doesn't already exist. SEED_TASKS is only used once, the very
# first time the table is empty, so restarting the server never
# duplicates them.

DB_FILE = "tasks.db"

SEED_TASKS = [
    ("Buy milk", 0),
    ("Walk the dog", 0),
    ("Read a book", 1),
]


def get_connection():
    """Open a fresh connection to tasks.db for this request/operation."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row  # lets us access columns by name, e.g. row["title"]
    return conn


def init_db():
    """Create the tasks table if missing, and seed it only if empty."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0
        )
    """)
    cur.execute("SELECT COUNT(*) FROM tasks")
    count = cur.fetchone()[0]
    if count == 0:
        cur.executemany(
            "INSERT INTO tasks (title, done) VALUES (?, ?)", SEED_TASKS
        )
    conn.commit()
    conn.close()


def row_to_task(row):
    """Convert a sqlite Row into the same JSON shape the API used to return."""
    return {"id": row["id"], "title": row["title"], "done": bool(row["done"])}


# Run once when the app starts up.
init_db()


# Request body models (used for validation)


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


# Stage 1: Root & health


@app.get("/", tags=["Info"], summary="API info")
def read_root():
    """Returns basic info about this API."""
    return {
        "name": "Task API",
        "version": "2.0",
        "endpoints": ["/tasks", "/stats", "/reset"]
    }


@app.get("/health", tags=["Info"], summary="Health check")
def health_check():
    """Simple health check endpoint."""
    return {"status": "ok"}


# Stage 1 + Stretch: Read, filter, search, paginate
#
# Filtering, searching and pagination now happen inside the SQL
# query itself (WHERE / LIKE / LIMIT / OFFSET) instead of with
# Python list slicing -- the database does the work.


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
    and paginated with `limit`/`offset`. All filters run as SQL clauses
    against tasks.db.
    """
    conn = get_connection()
    cur = conn.cursor()

    where_clauses = []
    params = []

    if done is not None:
        where_clauses.append("done = ?")
        params.append(1 if done else 0)

    if search:
        where_clauses.append("title LIKE ?")
        params.append(f"%{search}%")

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    # total_matching counts ALL rows that match the filters, ignoring pagination
    cur.execute(f"SELECT COUNT(*) FROM tasks {where_sql}", params)
    total_matching = cur.fetchone()[0]

    query = f"SELECT * FROM tasks {where_sql} ORDER BY id"
    if limit is not None:
        query += " LIMIT ? OFFSET ?"
        params += [limit, offset]
    else:
        query += " LIMIT -1 OFFSET ?"  # SQLite: -1 means "no limit"
        params += [offset]

    cur.execute(query, params)
    rows = cur.fetchall()
    conn.close()

    return {
        "total": total_matching,
        "limit": limit,
        "offset": offset,
        "tasks": [row_to_task(r) for r in rows],
    }


@app.get("/tasks/{task_id}", tags=["Tasks"], summary="Get one task")
def get_task(task_id: int):
    """Returns a single task by id, or 404 if not found."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    row = cur.fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return row_to_task(row)


# Stage 2: Create


@app.post("/tasks", status_code=201, tags=["Tasks"], summary="Create a task")
def create_task(new_task: TaskCreate):
    """Creates a new task with the given title. Returns 201 + the created task."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO tasks (title, done) VALUES (?, ?)", (new_task.title, 0)
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return {"id": new_id, "title": new_task.title, "done": False}


# Stage 3: Update & Delete


@app.put("/tasks/{task_id}", tags=["Tasks"], summary="Update a task")
def update_task(task_id: int, updates: TaskUpdate):
    """Updates a task's title and/or done status. 404 if not found, 400 if body invalid."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    row = cur.fetchone()
    if row is None:
        conn.close()
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    new_title = row["title"]
    if updates.title is not None:
        if not updates.title.strip():
            conn.close()
            raise HTTPException(status_code=400, detail="title cannot be empty")
        new_title = updates.title

    new_done = row["done"]
    if updates.done is not None:
        new_done = 1 if updates.done else 0

    cur.execute(
        "UPDATE tasks SET title = ?, done = ? WHERE id = ?",
        (new_title, new_done, task_id),
    )
    conn.commit()
    conn.close()
    return {"id": task_id, "title": new_title, "done": bool(new_done)}


@app.delete("/tasks/{task_id}", status_code=204, tags=["Tasks"], summary="Delete a task")
def delete_task(task_id: int):
    """Deletes a task by id. Returns 204 with no body, or 404 if not found."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM tasks WHERE id = ?", (task_id,))
    row = cur.fetchone()
    if row is None:
        conn.close()
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    cur.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    return


# Stretch: Stats


@app.get("/stats", tags=["Extras"], summary="Task statistics")
def get_stats():
    """Returns counts of total, done, and open tasks -- computed by SQL."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM tasks")
    total = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM tasks WHERE done = 1")
    done_count = cur.fetchone()[0]
    conn.close()
    return {
        "total": total,
        "done": done_count,
        "open": total - done_count,
    }


# Stretch: Seed & reset
#
# Wipes the table and re-inserts the 3 original seed tasks, wrapped
# as a single transaction so it's all-or-nothing.


@app.post("/reset", tags=["Extras"], summary="Reset tasks to the original 3 seed tasks")
def reset_tasks():
    """Deletes all tasks and restores the original 3 example tasks."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM tasks")
    cur.executemany(
        "INSERT INTO tasks (title, done) VALUES (?, ?)", SEED_TASKS
    )
    conn.commit()
    cur.execute("SELECT * FROM tasks ORDER BY id")
    rows = cur.fetchall()
    conn.close()
    return {"message": "Tasks reset to seed data", "tasks": [row_to_task(r) for r in rows]}