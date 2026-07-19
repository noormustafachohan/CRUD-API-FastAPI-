# CRUD API — FastAPI

A simple in-memory CRUD API for managing a to-do list, built with **Python + FastAPI** for the FlyRank Backend Internship, Week 2, Assignment A1.

Supports full Create / Read / Update / Delete on tasks, plus bonus filtering, search, pagination, stats, and reset — all documented and testable through Swagger UI.

## Tech stack

- Python 3.10+
- FastAPI
- Uvicorn (ASGI server)

## How to run

```bash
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

- API: http://localhost:8000
- Interactive Swagger docs: **http://localhost:8000/docs**

## Endpoints

| Method | Path | Description | Success | Error |
|--------|------|-------------|---------|-------|
| GET | `/` | API info | 200 | — |
| GET | `/health` | Health check | 200 | — |
| GET | `/tasks` | List tasks (supports `?done=`, `?search=`, `?limit=`, `?offset=`) | 200 | — |
| GET | `/tasks/{id}` | Get one task | 200 | 404 |
| POST | `/tasks` | Create a task (`{"title": "..."}`) | 201 | 400 |
| PUT | `/tasks/{id}` | Update a task's title/done | 200 | 400 / 404 |
| DELETE | `/tasks/{id}` | Delete a task | 204 | 404 |
| GET | `/stats` | Task counts: total, done, open | 200 | — |
| POST | `/reset` | Restore the 3 original seed tasks | 200 | — |

## Example request

```
curl -i -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d '{"title":"Buy milk"}'

HTTP/1.1 201 Created
content-type: application/json

{"id":4,"title":"Buy milk","done":false}
```

## Bonus features

- **Filtering**: `GET /tasks?done=true`
- **Search**: `GET /tasks?search=milk`
- **Pagination**: `GET /tasks?limit=2&offset=0`
- All three can be combined in a single request, e.g. `GET /tasks?done=false&search=book&limit=5&offset=0`
- **Stats**: `GET /stats` → `{"total": 3, "done": 1, "open": 2}`
- **Reset**: `POST /reset` restores the original 3 seed tasks

## The mortality experiment

Data is stored only in a Python list in memory. Stopping and restarting the server (`Ctrl+C`, then `uvicorn main:app --reload`) wipes all changes back to the 3 original seed tasks. This is intentional for Week 2 — it's the exact motivation for Week 3, where a real database is introduced so data survives restarts.

## Full submission report

A detailed PDF report — with endpoint reference, terminal test evidence, Swagger UI screenshots, and an independent AI code review — is included in this repo: [`Task_API_Assignment_Report.pdf`](./Task_API_Assignment_Report.pdf)

## Author

Noor Mustafa — noormustafa.nmc@gmail.com