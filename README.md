# Expedition Management

A **FastAPI** service for managing expeditions: **chief** and **member** roles, invitations, status transitions, and **WebSocket** notifications.

## Requirements

- Python **3.11+**
- [uv](https://github.com/astral-sh/uv) (recommended) or another environment manager
- **PostgreSQL 15** (local or via Docker)

---

## Environment files: `.env` and `.env.docker`

The repo ships two templates:

- **`.env.example`** — copy to **`.env`** for local API, Alembic, `create_user`, and **pytest** (`DB_HOST=127.0.0.1`).
- **`.env.docker.example`** — copy to **`.env.docker`** for **Docker Compose** (`api`, `migrate`; `DB_HOST=postgres`).

| File | Template | `DB_HOST` |
|------|------------|-----------|
| **`.env`** | `.env.example` | `127.0.0.1` (or `localhost`) |
| **`.env.docker`** | `.env.docker.example` | Postgres **service** name on the Compose network — **`postgres`** |

```bash
cp .env.example .env
cp .env.docker.example .env.docker
```

In `docker-compose.yaml` the database service is named `postgres`; that hostname is what containers use on the Compose network (not the same as `container_name`).

Values in **`.env.example`** / **`.env.docker.example`** match what the app reads via **`app.core.config.Settings`** (loaded from **`.env`** for local tooling; Compose injects **`.env.docker`** into `api` / `migrate`). Apart from **`DB_HOST`**, the two templates are intended to stay aligned.

### What each variable does

| Variable | Purpose |
|----------|---------|
| **`DB_USER`** | PostgreSQL username; part of async SQLAlchemy URLs (`DATABASE_URL`, `TEST_DATABASE_URL`). |
| **`DB_PASSWORD`** | PostgreSQL password for that user. |
| **`DB_HOST`** | PostgreSQL hostname or IP. Use `127.0.0.1` on the host, `postgres` inside the default Compose network (see templates). |
| **`DB_NAME`** | Primary database the API and Alembic use for runtime data and migrations. Must exist (Compose `POSTGRES_DB` is often the same value, e.g. `postgres`). |
| **`DB_PORT`** | PostgreSQL port (typically `5432`). |
| **`DEBUG`** | If `true`, enables SQLAlchemy **`echo`** on the async engine (`app/core/database.py`) for SQL logging. |
| **`SECRET_KEY`** | HMAC secret for signing and verifying JWT access tokens (`app/core/security.py`). Use a long random value in real deployments. |
| **`ALGORITHM`** | JWT algorithm name passed to **python-jose** (default `HS256`). |
| **`ACCESS_TOKEN_EXPIRE_MINUTES`** | How long issued access tokens remain valid (`create_access_token` / `decode_token`). |
| **`TEST_DB_NAME`** | Name of the **separate logical database** pytest creates and uses on the same Postgres instance as `DB_HOST` (`tests/conftest.py`). Ignored by normal API startup but should be set when running tests. |

Only **`DB_HOST`** must differ between local **`.env`** and **`.env.docker`** for the usual Docker Compose layout; DB user/password/name/port should match how Postgres is configured (e.g. `docker-compose.yaml` `POSTGRES_*`).

---

## Docker

### Setup

1. Create **`.env.docker`** from **`.env.docker.example`** (see above).
2. Build and start services:

```bash
docker compose up --build -d
```

This starts **PostgreSQL**, the **`migrate`** service (runs **`uv run alembic upgrade head`** once, then exits), and the **API** on port **8000** — so **migrations are applied as part of that command** (no extra step in the default flow). To confirm they ran, check **`docker compose logs migrate`** or inspect the DB (e.g. `alembic_version` / tables).

To **re-run** migrations later (e.g. after pulling new code), you can still use:

```bash
docker compose run --rm migrate
```

That uses the same **`.env.docker`** as the API.

If you start **only** selected services (for example `docker compose up -d postgres api`), the **`migrate`** container is skipped — then run **`docker compose run --rm migrate`** once.

### Useful commands

```bash
docker compose logs -f api
docker compose down
```

---

## Local run (API not in Docker)

1. Start PostgreSQL (e.g. only the DB with Compose):

```bash
docker compose up -d postgres
```

2. Create **`.env`** from **`.env.example`** (port `5432` must be reachable from the host).

3. Install dependencies and apply migrations:

```bash
uv sync
uv run alembic upgrade head
```

4. Run the server:

```bash
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

OpenAPI UI: `http://localhost:8000/docs`.

---

## CLI tools (`create_user`, `ws_listener`)

### How `.env` applies

- **`create_user`** loads `app.core.config.Settings`, which reads **`.env`** by default (not `.env.docker`). Use **`.env`** with `DB_HOST=127.0.0.1` when talking to Postgres on the host.
- **`ws_listener`** does not load app settings: it only needs the API URL and credentials (see `--base-url`). It does not use a project `.env` file.

### Create user

```bash
uv run python -m app.commands.create_user
```

Typer will prompt for **email**, **role** (`chief` or `member`), and **password** (or pass `--email`, `--role`, `--password`). Ensure **`.env`** points at a running database and migrations have been applied.

### WebSocket listener (event stream)

Uses **`httpx`** and **`websockets`** (declared in `pyproject.toml`; `uv sync` installs them). Start:

```bash
uv run python -m app.commands.ws_listener
```

Flags: `--email`, `--password`, optional **`--base-url`** (default `http://localhost:8000`). The script logs in via `POST /v1/auth/login`, connects to `ws://.../v1/ws/`, sends a JSON payload with `token`, and prints messages from the server.

---

## Tests

Install dev dependencies:

```bash
uv sync --group dev
```

Run:

```bash
uv run pytest
```

With coverage (if configured in `pyproject.toml` / pytest):

```bash
uv run pytest --cov=app
```

### Test database behavior

- The **same PostgreSQL instance** as in `DATABASE_URL` is used, but a separate **logical database** named **`TEST_DB_NAME`** (typically `test_db`).
- At the start of the test session: connect to the administrative `postgres` database, check if `test_db` exists, **`CREATE DATABASE`** if missing.
- Then **`Base.metadata.create_all`** is applied on that DB (schema from SQLAlchemy models, **not** Alembic).
- After the session, tables are dropped with `drop_all`; between tests, tables are truncated.

For pytest, **`.env`** must have a valid **`DB_HOST`** (usually `127.0.0.1`) and credentials that can create databases (or an existing `test_db`).

---

## API: endpoints and role rules

API version prefix: **`/v1`**. Additionally: **`GET /health`** — liveness check (no auth).

### Auth

| Method & path | Description |
|---------------|-------------|
| `POST /v1/auth/login` | OAuth2 form (`username` = email, `password`) → JWT `access_token` |

Access: **everyone** (no token).

### Expeditions

| Method & path | Description |
|---------------|-------------|
| `POST /v1/expeditions/` | Create expedition (title, start time, capacity, description) |
| `GET /v1/expeditions/` | List expeditions where the user is **chief or member** (per DB relations) |
| `POST /v1/expeditions/{id}/expedition_members/` | Invite a **member** by email; background WebSocket notifications |
| `PATCH /v1/expeditions/{id}/` | Update **status only**; notifications on status change |

Restrictions:

- **`POST /v1/expeditions/`**, **`POST .../expedition_members/`**, **`PATCH /v1/expeditions/{id}/`** — **`chief`** only (for `PATCH`, the expedition must belong to that chief).
- **`GET /v1/expeditions/`** — any **authenticated** user (`chief` or `member`): expeditions where they are chief or appear as members.

### Expedition members

| Method & path | Description |
|---------------|-------------|
| `GET /v1/expedition_members/` | Invitations / rows for the current user as member |
| `PATCH /v1/expedition_members/{id}/` | Update **invitation state only** (e.g. confirm); notifications |

Restrictions:

- Both routes — **`member`** only; for `PATCH`, `expedition_member_id` must belong to that member.

### WebSocket

| Path | Description |
|------|-------------|
| `WS /v1/ws/` | After `accept`, expect JSON with a **`token`** (JWT); the connection is keyed by `user.id` for targeted events |

Access: token must be valid (same idea as HTTP auth).

---

## Project layout

```text
.
├── main.py                 # Uvicorn entry (re-exports app)
├── app/
│   ├── app.py              # FastAPI app, /health, mounts v1
│   ├── api/v1/             # Routers: auth, expedition, expedition_member, ws
│   ├── core/               # config, database, security, websocket manager
│   ├── models/             # SQLAlchemy models
│   ├── schemas/            # Pydantic schemas
│   ├── repos/              # Data access
│   ├── services/           # Business logic, auth, notifications
│   └── commands/           # Typer CLI: create_user, ws_listener
├── alembic/                # DB migrations (env.py uses settings from .env)
├── tests/                  # pytest, conftest with test DB
├── .env.example
├── .env.docker.example
├── docker-compose.yaml
├── Dockerfile
├── pyproject.toml
└── uv.lock
```

---

## Backlog / follow-ups

- [ ] Optional: make **`api`** wait until **`migrate`** has finished (or run migrations in the API entrypoint) so the API never starts against an unmigrated schema if `api` wins the race with `migrate`.
- [ ] Broaden **pytest** coverage (status edge cases, WebSocket, validation errors).
- [ ] Add **CI** (lint, tests, Docker build).
- [ ] Apply the **Alembic migration** path when preparing the test database (e.g. `alembic upgrade head` against `TEST_DB_NAME`) instead of **`Base.metadata.create_all`** in `tests/conftest.py`, so the test schema matches production migrations.

---

## Alembic

The `alembic/` folder holds the standard migration setup; `alembic/README` is only the generic single-database blurb. The DB URL is injected from **`app.core.config.settings`** (your **`.env`** when running `alembic` locally).
