# CRUD API — FastAPI

A CRUD API for managing a to-do list, built with **Python + FastAPI**, backed by a **SQLite database**, for the FlyRank Backend Internship.

- **Week 2 (A1):** in-memory storage — a Python list that reset every time the server restarted.
- **Week 3 (A2 — this version):** the same API, now backed by a real SQLite database (`tasks.db`), so data survives a restart.

Supports full Create / Read / Update / Delete on tasks, plus bonus filtering, search, pagination, stats, and reset — all documented and testable through Swagger UI.

## Tech stack

- Python 3.10+
- FastAPI
- Uvicorn (ASGI server)
- SQLite (via Python's built-in `sqlite3` module — no separate install)

## Why SQLite?

SQLite was chosen because it needs no separate server or setup — the entire database is a single file (`tasks.db`) that's created automatically the first time the app runs. That makes it perfect for a small project like this: zero configuration, and the data still survives a server restart, which is the whole point of this assignment.

## How to run

```
# 1. Clone this repo
git clone https://github.com/noormustafachohan/CRUD-API-FastAPI-.git
cd CRUD-API-FastAPI-

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the server
uvicorn main:app --reload
```

- API: <http://localhost:8000>
- Interactive Swagger docs: **<http://localhost:8000/docs>**
- On first run, `tasks.db` is created automatically in the project folder, with a `tasks` table seeded with 3 example tasks. Restarting the server never duplicates the seed data — only an empty table gets seeded.

## Where the database lives

- File: `tasks.db`, created automatically in the project root the first time the app starts.
- It is git-ignored (see `.gitignore`), so every fresh clone starts with a clean, auto-seeded database rather than inheriting someone else's data.
- You can open `tasks.db` directly with [DB Browser for SQLite](https://sqlitebrowser.org/) to inspect or edit rows by hand while the API is running — both read/write the same file, so changes show up instantly on either side.

## Endpoints

| Method | Path          | Description                                                       | Success | Error     |
| ------ | ------------- | ----------------------------------------------------------------- | ------- | --------- |
| GET    | `/`           | API info                                                          | 200     | —         |
| GET    | `/health`     | Health check                                                      | 200     | —         |
| GET    | `/tasks`      | List tasks (supports `?done=`, `?search=`, `?limit=`, `?offset=`) | 200     | —         |
| GET    | `/tasks/{id}` | Get one task                                                      | 200     | 404       |
| POST   | `/tasks`      | Create a task (`{"title": "..."}`)                                | 201     | 400       |
| PUT    | `/tasks/{id}` | Update a task's title/done                                        | 200     | 400 / 404 |
| DELETE | `/tasks/{id}` | Delete a task                                                     | 204     | 404       |
| GET    | `/stats`      | Task counts: total, done, open (computed with SQL `COUNT`)        | 200     | —         |
| POST   | `/reset`      | Restore the 3 original seed tasks                                 | 200     | —         |

All endpoints, request/response shapes, and status codes are unchanged from A1 — only the storage underneath is different.

## Example request

```
curl -i -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d '{"title":"Buy milk"}'

HTTP/1.1 201 Created
content-type: application/json

{"id":4,"title":"Buy milk","done":false}
```

## Example SQL query (Stage 4)

Run directly in DB Browser for SQLite, on the "Execute SQL" tab:

```sql
SELECT * FROM tasks WHERE done = 1;
```

This returned every task currently marked complete — the same rows `GET /tasks?done=true` returns through the API, since both read the same `tasks.db` file.

## Bonus features

- **Filtering**: `GET /tasks?done=true` → SQL `WHERE done = ?`
- **Search**: `GET /tasks?search=milk` → SQL `WHERE title LIKE ?`
- **Pagination**: `GET /tasks?limit=2&offset=0` → SQL `LIMIT ? OFFSET ?`
- All three can be combined in a single request, e.g. `GET /tasks?done=false&search=book&limit=5&offset=0`
- **Stats**: `GET /stats` → `{"total": 3, "done": 1, "open": 2}`, computed with `SELECT COUNT(*)`
- **Reset**: `POST /reset` restores the original 3 seed tasks

## Persistence (the fix for the Week 2 "mortality experiment")

In A1, data lived only in a Python list, so restarting the server wiped everything back to the 3 seed tasks. In this version:

1. Create a task, or mark one done, via the API.
2. Stop the server (`Ctrl+C`) and start it again (`uvicorn main:app --reload`).
3. Run `GET /tasks` — your changes are still there, because they were written to `tasks.db` on disk, not held in memory.

You can verify this two ways: through the API (`GET /tasks`) and by opening `tasks.db` directly in DB Browser for SQLite.

## Security note — parameterized queries

Every SQL query in this project uses `?` placeholders, with values passed separately (e.g. `cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))`). User input is never glued directly into a SQL string — this is what prevents SQL injection.



## Author

Noor Mustafa — <noormustafa.nmc@gmail.com>
