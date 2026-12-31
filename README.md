# PlanSense AI

PlanSense AI turns a requirements document into a task plan, and says plainly whether the team can finish by the date promised to the client.

**Status: in development.** You can sign in, invite your team, upload a requirements document (PDF or Word) and see it split into sections. Turning those sections into tasks comes next.

## Start it

You need [Docker](https://docs.docker.com/get-started/get-docker/).

```bash
docker compose up --build
```

| Open | What it is |
|---|---|
| http://localhost:5173 | The web app |
| http://localhost:8025 | Every email the app sends. None leave your computer |
| http://localhost:5173/status | Whether every part is running |
| http://localhost:8000/docs | The API, with a page to try each call |
| http://localhost:6333/dashboard | Qdrant, the search database |

Sign in with `manager@example.com`, `developer@example.com` or `tester@example.com`. The password is `plansense-local`. These accounts exist only on your own computer.

Changes in `backend/app` and `frontend/src` appear without a restart, except in the worker: run `docker compose restart worker`. The `--build` part installs new packages, so use it after every `git pull`. To stop, press Ctrl+C. To also delete all local data, run `docker compose down --volumes`.

If a port is already in use, copy `.env.example` to `.env` and change it there.

## Folders

| Folder | What is inside |
|---|---|
| `backend/` | FastAPI app, database tables and migrations |
| `frontend/` | React and TypeScript web app |
| `evals/` | Tests that measure how well the AI reads real documents |
| `docs/` | [How the foundation works](docs/foundation.md), [how upload and reading work](docs/upload.md), and [how sign in works](docs/sign-in.md) |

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
