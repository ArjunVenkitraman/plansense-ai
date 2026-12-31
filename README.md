# PlanSense AI

PlanSense AI turns a requirements document into a task plan, and says plainly whether the team can finish by the date promised to the client.

**Status: in development.** The foundation is ready: the database, the API, the web app shell and the automatic checks. Reading documents and making plans come next.

## Start it

You need [Docker](https://docs.docker.com/get-started/get-docker/).

```bash
docker compose up
```

| Open | What it is |
|---|---|
| http://localhost:5173 | The web app. For now it shows whether every part is running |
| http://localhost:8000/docs | The API, with a page to try each call |
| http://localhost:6333/dashboard | Qdrant, the search database |

Changes in `backend/app` and `frontend/src` appear without a restart. After adding a package, run `docker compose up --build`. To stop, press Ctrl+C. To also delete all local data, run `docker compose down --volumes`.

If a port is already in use, copy `.env.example` to `.env` and change it there.

## Folders

| Folder | What is inside |
|---|---|
| `backend/` | FastAPI app, database tables and migrations |
| `frontend/` | React and TypeScript web app |
| `evals/` | Tests that measure how well the AI reads real documents |
| `docs/` | [How the foundation works, and why](docs/foundation.md) |

## Work on it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and Node.js 22.22.2 or newer.

```bash
# the databases, needed by the backend tests
docker compose up -d --wait postgres redis qdrant

# backend
cd backend
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check . && uv run mypy app tests

# frontend
cd frontend
npm ci
npm test
npm run lint && npm run build
```

GitHub runs the same checks on every pull request.

**After changing a table** in `backend/app/db/models.py`, create a migration and read it before you commit it:

```bash
cd backend
uv run alembic revision --autogenerate -m "what changed"
uv run alembic upgrade head
```

**After changing the API,** update the frontend's types:

```bash
(cd backend && uv run python -m app.export_openapi)
(cd frontend && npm run types)
```
