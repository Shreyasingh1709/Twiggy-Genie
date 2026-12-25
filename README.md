# Twiggy Genie

An AI-powered food ordering platform built for the Accio India AI Open Round 2 challenge. Users can discover dishes, manage their cart, and review orders through a conversational assistant or an authenticated MCP integration.

**Live demo:** [Open Twiggy Genie](https://twiggy-genie-frontend-kihv.onrender.com)  
**API docs:** [FastAPI Swagger UI](https://twiggy-genie-byq5.onrender.com/docs)

## Features

- Restaurant and dish discovery with dietary, budget, and allergen filters.
- Genie conversational assistant for searching and managing the cart.
- Authenticated remote MCP server using Streamable HTTP.
- JWT-based user authentication.
- Cart management, checkout previews, and order history.
- Explicit order confirmation through the interface.
- Protection against stale and reused checkout confirmations.
- Chat-based peanut-allergy checks in addition to saved profile preferences.

## Tech stack

- Backend: Python, FastAPI, SQLAlchemy
- Database: PostgreSQL on Render, SQLite for local development
- AI: LangChain, Gemini
- MCP: Streamable HTTP
- Frontend: React, Vite
- Authentication: JWT

## Run locally

Use Python 3.10 and Node.js with npm. Run commands from the project root.

### Backend

Create and activate a virtual environment in PowerShell:

```powershell
py -3.10 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set `JWT_SECRET_KEY` and `GOOGLE_API_KEY`. See the environment variables below. Do not commit `.env`.

Initialize and seed the database, then start the API:

```powershell
python -m backend.init_db
python -m backend.seed
python -m uvicorn backend.main:app --reload
```

Open [local API docs](http://localhost:8000/docs).

### Environment variables

Copy `.env.example` to `.env` and fill in the required values:

| Variable | Purpose |
| --- | --- |
| `JWT_SECRET_KEY` | Secret used to sign JWTs. Set a strong, unique value. |
| `JWT_ALGORITHM` | JWT signing algorithm; default is `HS256`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access token lifetime in minutes. |
| `GOOGLE_API_KEY` | API key for Gemini. |
| `DATABASE_URL` | Optional for local SQLite; set to a PostgreSQL connection URL for PostgreSQL. |
| `MCP_URL` | Optional override for the MCP endpoint. By default, Genie uses `127.0.0.1` and the `PORT` value, or port `8000` locally. |

Keep real credentials in `.env` locally or in the hosting provider's environment settings.

### Frontend

In a second terminal:

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

Open the local URL printed by Vite. For a different API host, set `VITE_API_URL` in `frontend/.env` before starting or building the frontend.

### MCP endpoint

The FastAPI backend serves MCP at `/mcp`. Genie connects to this endpoint using Streamable HTTP. For authenticated cart and order tools, send the user's JWT in the `Authorization: Bearer <token>` header.

## Reviewer access

Open the [live demo](https://twiggy-genie-frontend-kihv.onrender.com) and select **Create an account**. No shared test login is required.

## Demo

1. Sign in and browse dishes.
2. Ask Genie to add Rava Upma to the cart.
3. Tell Genie you have a peanut allergy and request a peanut-containing dish. Genie should refuse to add it.
4. Request a checkout preview.
5. Confirm the order in the interface.
6. Verify that the cart is empty and the order appears in history.

## Feature status and validation

| Feature | Status |
| --- | --- |
| Restaurant search and menu filters | Working; manually checked |
| Registration and sign-in | Working |
| Genie search and cart management | Working |
| Peanut-allergy refusal | Manually checked |
| Cart updates, checkout preview, order placement and history | Manually checked |
| Stale and reused checkout confirmations | Protection implemented; API-level validation still pending |

## AI usage log

- **ChatGPT:** Helped review code, troubleshoot deployment and MCP connection errors, and draft documentation. I checked the suggested changes against the project and tested the deployed flows.
- **Gemini:** Powers the Genie assistant, which uses MCP tools for restaurant discovery and cart operations. I manually checked cart actions and allergy refusal.

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for the component diagram, data model, request flows, and safety boundaries.