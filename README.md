# Twiggy Genie

An AI-powered food ordering platform built for the Accio India AI Open Round 2 challenge. Users can discover dishes, manage their cart, and review orders through a conversational assistant or an authenticated MCP integration.

## Features

- Restaurant and dish discovery with dietary, budget and allergen filters.
- Genie conversational assistant for searching and managing the cart.
- Authenticated remote MCP server using Streamable HTTP.
- User authentication with JWT.
- Cart management, checkout previews and order history.
- Explicit order confirmation through the interface.
- Protection against stale and reused checkout confirmations.
- Chat-based peanut-allergy checks in addition to saved profile preferences.

## Tech stack

- Backend: Python, FastAPI, SQLAlchemy, SQLite
- AI: LangChain, Gemini
- MCP: Streamable HTTP
- Frontend: React, Vite
- Authentication: JWT

## Run locally

Use Python 3.10 and Node.js with npm. Run commands from the project root.

### Backend

Activate the Python virtual environment, install the backend dependencies, and configure the required environment variables, including the Gemini API key. Do not commit secrets.

```powershell
python -m uvicorn backend.main:app --reload
```

Open `http://localhost:8000/docs` for the API documentation.

### Frontend

```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```

Open the local URL printed by Vite.

### MCP server

In a separate terminal, activate the same Python virtual environment and run:

```powershell
python -m backend.mcp_server
```

The server listens on `http://127.0.0.1:8001`. The default FastMCP endpoint is `/mcp`. For authenticated cart and order tools, send the user's JWT in the `Authorization: Bearer &lt;token&gt;` header.

This configuration is local-only. An external AI assistant needs a reachable, securely hosted endpoint.

## Demo

1. Sign in and browse dishes.
2. Ask Genie to add Rava Upma to the cart.
3. Disclose a peanut allergy and request a peanut-containing dish. Genie should refuse.
4. Request a checkout preview.
5. Confirm the order in the interface.
6. Verify that the cart is empty and the order appears in history.

## Validation

The manual flow has been exercised for cart updates, allergy refusal, checkout previews and successful order placement. Stale and duplicate confirmation attempts should also be verified at the API level, even if the interface prevents those attempts.

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for the component diagram, request flows and safety boundaries.