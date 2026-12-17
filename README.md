# UserManagement

## What this is

UserManagement is the admin API plus admin web app for managing users and invites for Elaiz apps. This repository is a skeleton only at this stage: a health endpoint and a hello page.

## Login

Auth0 is the only production identity provider. We will not build our own password store. `AUTH_MODE=dev` is for local development only (DevAuth arrives in USM-8 and is not implemented here).

Claim, role, and app-id contract: [docs/auth0-claims.md](docs/auth0-claims.md).

## Scope

This site does not host other desktop apps. It only manages users and access. Desktop apps such as MultiProcessor2 are separate.

## Configuration

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

| Variable | Purpose |
|----------|---------|
| `AUTH_MODE` | `dev` for local development only |
| `API_PORT` | API port (default `8100`) |
| `AUTH0_DOMAIN` | Auth0 tenant domain (empty until configured) |
| `AUTH0_AUDIENCE` | Auth0 API audience |

## Run the API

Requires [uv](https://docs.astral.sh/uv/). Python 3.13 is pinned in `.python-version`; run `uv python install 3.13` if uv cannot find it.

```powershell
cd services/user-admin-service
uv sync
uv run user-admin-service      # listens on 127.0.0.1:8100
curl.exe http://localhost:8100/v1/health   # {"status":"ok"}
uv run pytest
```

## Run the web app

Requires Node.js and npm.

```powershell
cd apps/admin-web
npm install
npm run dev      # http://localhost:5174 (5173 is reserved for MUL)
npm run build
```

## Repo layout

```
.env.example
.gitignore
docs/
services/
  user-admin-service/      FastAPI admin API (src layout, uv)
    src/user_admin_service/
      api/                 app factory, routers, uvicorn entry
      application/         use cases and ports (later)
      domain/              entities (later)
      adapters/            Auth0 and in-memory adapters (later)
    tests/
apps/
  admin-web/               React 19 + Vite + Tailwind v4 + shadcn/ui
```