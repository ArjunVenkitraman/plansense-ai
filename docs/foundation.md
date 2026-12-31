# How the foundation works, and why

## The parts

```mermaid
flowchart LR
  Browser --> Web[React app]
  Web -->|/api| API[FastAPI]
  API --> PG[(PostgreSQL)]
  API --> Redis[(Redis)]
  API --> Qdrant[(Qdrant)]
```

| Part | Its job |
|---|---|
| PostgreSQL | The source of truth. Every fact the app knows is stored here |
| Redis | Holds the queue of slow jobs, such as reading a 100-page document |
| Qdrant | Will search document text by meaning. It can always be rebuilt from PostgreSQL |
| FastAPI | Checks each request, applies the rules and talks to the stores |
| React | The screens |

Qdrant is running and checked, but no feature uses it yet. [Feature 1](upload.md) explains the queue and the worker that reads documents.

## The first five tables

```mermaid
erDiagram
  organizations ||--o{ users : has
  organizations ||--o{ projects : owns
  projects ||--o{ documents : has
  documents ||--o{ sections : "is split into"
```

A task in the finished plan will link back through `sections` to `documents`. That link is how the app will answer "Why is this task here?" with the exact sentence and page.

## Decisions worth explaining

**Every project belongs to an organization from day one.** One company must never see another company's data. Adding `org_id` later would mean changing every table and every query.

**The database enforces the important rules.** It refuses a deadline before the start date, two accounts with the same email, or a page range that ends before it starts. Code can have bugs or be bypassed by a script, but a database rule applies to everything.

**A section can have no page number.** A PDF has fixed pages. A Word file does not, because its pages depend on the screen and the printer. The columns can be empty, but only both together.

**IDs are UUIDv7.** Like any UUID, an ID in a web address does not reveal how many customers exist. Version 7 also starts with the time, so new rows sit together in the index and inserts stay fast. PostgreSQL 18 creates them itself.

**Replacing a file adds a version.** The old version stays, so an approved plan can still show the text it was based on.

**Database code is synchronous.** FastAPI runs these functions in threads, and the background worker is synchronous too, so both can share one simple style. Async helps with thousands of open connections, which this app does not have.

**Migrations describe each change to the tables.** Alembic runs them in order, so every computer ends up with the same tables. One test fails if a table changes in code without a migration.

**The frontend's API types are generated.** FastAPI describes itself in `backend/openapi.json`, and a tool turns that into TypeScript. If the backend renames a field, the frontend stops compiling instead of breaking for a user.

**Two health checks.** `/api/v1/health` says the API is running. `/api/v1/health/ready` says it can reach every store, and names the one that is down.

**Design values live in one file.** `frontend/src/theme.css` holds the colours, glass effect and corners from the design mockup. Screens use the names, such as `--acc`, so the look can change in one place.

## What runs on every pull request

| Check | What it catches |
|---|---|
| Ruff, ESLint, Prettier | Common mistakes and uneven formatting |
| mypy, TypeScript | Wrong types, before the code runs |
| pytest | Broken rules, tested on a real PostgreSQL and not a fake one |
| Vitest | Screens that show the wrong thing |
| API types | A backend change the frontend has not picked up |
| Start | `docker compose up` no longer starting the whole app |
