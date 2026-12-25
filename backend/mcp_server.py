from contextlib import contextmanager

from fastapi import HTTPException
from mcp.server.fastmcp import Context, FastMCP

from backend.database import SessionLocal
from backend.dependencies import get_current_user
from backend.schemas import CartItemCreate, OrderPlaceRequest

from backend.routers.restaurants import (
    search_restaurants as search_restaurants_api,
    get_restaurant_menu as get_restaurant_menu_api,
)

from backend.routers.cart import (
    get_cart as get_cart_api,
    add_to_cart as add_to_cart_api,
    update_cart_item as update_cart_item_api,
    remove_cart_item as remove_cart_item_api,
)

from backend.routers.orders import (
    preview_order as preview_order_api,
    place_order as place_order_api,
    track_order as track_order_api,
    cancel_order as cancel_order_api,
)

mcp = FastMCP(
    "Twiggy Genie",
    host="127.0.0.1",
    port=8001,
)


# ----------------------------------------
# Shared authentication
# ----------------------------------------

@contextmanager
def authenticated_session(ctx: Context):
    request = ctx.request_context.request

    if request is None:
        raise ValueError("An authenticated HTTP request is required")

    auth = request.headers.get("authorization", "")
    scheme, _, token = auth.partition(" ")

    if scheme.lower() != "bearer" or not token.strip():
        raise ValueError("A bearer token is required")

    with SessionLocal() as db:
        try:
            user = get_current_user(
                token=token.strip(),
                db=db,
            )
            yield user, db

        except HTTPException as exc:
            db.rollback()
            raise ValueError(str(exc.detail)) from exc

        except Exception:
            db.rollback()
            raise


# ----------------------------------------
# Public restaurant tools
# ----------------------------------------

@mcp.tool()
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    veg: bool | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    open_only: bool = True,
) -> dict:
    """Search restaurants by city, cuisine, diet, price and rating."""

    if max_price is not None and max_price < 0:
        raise ValueError("max_price must be non-negative")

    if min_rating is not None and not 0 <= min_rating <= 5:
        raise ValueError("min_rating must be between 0 and 5")

    with SessionLocal() as db:
        return search_restaurants_api(
            city=city,
            cuisine=cuisine,
            veg=veg,
            max_price=max_price,
            min_rating=min_rating,
            open_only=open_only,
            db=db,
        )


@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """Get a restaurant's menu, including prices and allergens."""
    with SessionLocal() as db:
        return get_restaurant_menu_api(
            restaurant_id=restaurant_id,
            db=db,
        )


# ----------------------------------------
# Authenticated cart tools
# ----------------------------------------

@mcp.tool()
def view_cart(ctx: Context) -> dict:
    """View the authenticated user's active cart and total."""
    with authenticated_session(ctx) as (user, db):
        return get_cart_api(
            current_user=user,
            db=db,
        )


@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int,
    ctx: Context,
) -> dict:
    """Add a dish to the cart, respecting diet and allergens."""

    with authenticated_session(ctx) as (user, db):
        item = CartItemCreate(
            dish_id=dish_id,
            quantity=quantity,
        )

        return add_to_cart_api(
            item_data_in=item,
            current_user=user,
            db=db,
        )


@mcp.tool()
def update_cart_item(
    dish_id: str,
    quantity: int,
    ctx: Context,
) -> dict:
    """Set the quantity of an existing cart item."""

    with authenticated_session(ctx) as (user, db):
        return update_cart_item_api(
            dish_id=dish_id,
            quantity=quantity,
            current_user=user,
            db=db,
        )


@mcp.tool()
def remove_cart_item(
    dish_id: str,
    ctx: Context,
) -> dict:
    """Remove a dish from the active cart."""

    with authenticated_session(ctx) as (user, db):
        return remove_cart_item_api(
            dish_id=dish_id,
            current_user=user,
            db=db,
        )


# ----------------------------------------
# Authenticated order tools
# ----------------------------------------

@mcp.tool()
def preview_order(ctx: Context) -> dict:
    """Preview cart items and total. Returns a confirmation ID.
    This does not place an order.
    """

    with authenticated_session(ctx) as (user, db):
        return preview_order_api(
            current_user=user,
            db=db,
        )


@mcp.tool()
def place_order(
    confirmation_id: str,
    ctx: Context,
    high_value_confirmed_total: float | None = None,
) -> dict:
    """Place a previewed order after explicit user approval.

    For totals above INR 2000, ask the user to approve the exact
    total first. Only then pass high_value_confirmed_total.
    Never infer approval from a preview or budget warning.
    """
    with authenticated_session(ctx) as (user, db):
        request = OrderPlaceRequest(
            confirmation_id=confirmation_id,
            high_value_confirmed_total=high_value_confirmed_total,
        )

        return place_order_api(
            request=request,
            current_user=user,
            db=db,
        )

@mcp.tool()
def track_order(
    order_id: int,
    ctx: Context,
) -> dict:
    """Get the status and items of the user's order."""

    with authenticated_session(ctx) as (user, db):
        return track_order_api(
            order_id=order_id,
            current_user=user,
            db=db,
        )


@mcp.tool()
def cancel_order(
    order_id: int,
    ctx: Context,
) -> dict:
    """Cancel an eligible order when the user requests cancellation."""

    with authenticated_session(ctx) as (user, db):
        return cancel_order_api(
            order_id=order_id,
            current_user=user,
            db=db,
        )


if __name__ == "__main__":
    mcp.run(transport="streamable-http")