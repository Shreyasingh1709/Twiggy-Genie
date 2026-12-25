# System Architecture

## Components

- React frontend: cart, chat, checkout confirmation and order history.
- FastAPI backend: authentication, restaurant and dish APIs, cart and orders.
- Genie: Gemini-powered conversational orchestration using LangChain.
- MCP server: authenticated tools exposed over Streamable HTTP.
- SQLite: users, restaurants, dishes, carts, orders and checkout confirmations.

## Component diagram

```mermaid
flowchart TD
    U[User] --> UI[React frontend]
    UI --> API[FastAPI REST API]
    UI --> Chat[Genie chat endpoint]
    Chat --> LLM[Gemini / LangChain]
    Chat --> MCP[Authenticated MCP server]
    Client[External AI assistant] --> MCP
    MCP --> API
    API --> DB[(SQLite)]
```

## Chat flow

1. The user sends a message.
2. Genie interprets the request and selects an available tool.
3. The chat guard checks applicable allergy restrictions before cart mutations.
4. The MCP tool invokes the corresponding backend operation.
5. Genie reports the result to the user.

## Checkout flow

1. The user requests a preview of the current cart.
2. The backend creates a time-limited confirmation associated with the cart snapshot.
3. The user explicitly confirms through the interface.
4. The backend validates the confirmation and current cart before creating an order.
5. On success, the confirmation is consumed and the cart is cleared.

## Safety and limitations

- A chat message requesting an order is not explicit interface confirmation.
- Saved profile restrictions and chat-only allergy restrictions are separate.
- Chat-only restrictions depend on the available conversation history.
- Allergen data may be incomplete and cannot establish absence of cross-contact.
- The chat guard is not a substitute for backend enforcement across all clients.
```