from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.mcp_server import mcp
from backend.routers import (
    restaurants,
    auth,
    cart,
    orders,
    eval as eval_router,
)
from backend.routers import chat

mcp_app = mcp.streamable_http_app()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Commerce API",
    description="Backend API for the Twiggy Genie food ordering system",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
    "http://localhost:5173",
    "https://twiggy-genie-frontend-kihv.onrender.com",
],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(chat.router)
app.include_router(restaurants.router)
app.include_router(auth.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(eval_router.router)


@app.get("/")
def root():
    return {
        "message": "Welcome to Twiggy Commerce API",
        "status": "running"
    }


# Mount after all FastAPI routes so /mcp serves Streamable HTTP without
# shadowing API routes or root/docs endpoints.
app.mount("/", mcp_app)