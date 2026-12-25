# System Architecture

## Components

- **React frontend:** restaurant discovery, chat, cart, checkout confirmation and order history.
- **FastAPI backend:** authentication, restaurant and dish APIs, cart and order operations.
- **Genie:** Gemini-powered conversational orchestration using LangChain.
- **MCP server:** authenticated tools exposed over Streamable HTTP, mounted in FastAPI at `/mcp`.
- **Database:** PostgreSQL on Render; SQLite for local development.

## Component diagram

```mermaid
flowchart TD
    U[User] --> UI[React frontend]
    UI --> API[FastAPI REST endpoints]
    UI --> Chat[Genie chat endpoint]
    Chat --> LLM[Gemini via LangChain]
    Chat --> Guard[Chat allergy guard]
    Guard --> MCP[MCP tools at /mcp]
    Client[External AI assistant] -->|User JWT| MCP
    API --> Logic[Backend operations]
    MCP --> Logic
    Logic --> DB[(PostgreSQL on Render / SQLite locally)]
```

## Data model

```mermaid
erDiagram
    USER ||--o{ CART : owns
    USER ||--o{ ORDER : places
    RESTAURANT ||--o{ DISH : serves
    CART ||--o{ CART_ITEM : contains
    DISH ||--o{ CART_ITEM : identifies
    ORDER ||--o{ ORDER_ITEM : contains
    DISH ||--o{ ORDER_ITEM : identifies
    USER ||--o{ ORDER_CONFIRMATION : receives
    CART ||--o{ ORDER_CONFIRMATION : snapshots
```

This is a conceptual relationship diagram, not a full database schema. Checkout confirmations record the cart snapshot, total, expiry and whether the confirmation has been used.

## Chat flow

1. The user sends a message to the chat endpoint.
2. Genie uses Gemini to interpret the request and select an allowed tool.
3. The chat guard checks applicable allergy restrictions before cart changes.
4. Genie calls the MCP tool with the user's JWT.
5. The tool performs the backend operation, and Genie reports the result.

## Checkout flow

1. The user requests a preview of the current cart.
2. The backend creates a time-limited confirmation tied to the cart snapshot.
3. The user explicitly confirms the order in the interface.
4. The backend checks the confirmation and current cart before creating the order.
5. On success, the confirmation is consumed and the cart is cleared.

## Design trade-offs

- **Explicit confirmation over autonomous ordering:** Genie can prepare a checkout preview, but the user must confirm in the interface. This adds a step but reduces the risk of unintended orders.
- **MCP over chat-only integration:** The same tools can serve Genie and external AI assistants. This requires authentication and consistent validation across clients.
- **PostgreSQL in production, SQLite locally:** PostgreSQL supports the hosted deployment, while SQLite keeps local setup lightweight. Database-specific behavior still needs testing.
- **Chat-only allergy context:** Users can disclose an allergy during a conversation without editing their profile. This depends on available chat history and is not a substitute for backend enforcement across all clients.

## Safety and limitations

- Saved profile restrictions and chat-only restrictions are separate.
- Allergen data may be incomplete and cannot establish the absence of cross-contact.
- Stale and reused checkout confirmations are intended to be rejected; API-level validation is still pending.
```