from datetime import datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import (
    Cart,
    Dish,
    Order,
    OrderItem,
    OrderConfirmation,
    Restaurant,
    User,
)
from backend.schemas import OrderPlaceRequest

router = APIRouter(
    prefix="/api/orders",
    tags=["Order Management"],
)

HIGH_VALUE_THRESHOLD = 2000

# Demo timings in seconds since the order was placed.
DEMO_STAGES = (
    (15, "ACCEPTED"),
    (30, "PREPARING"),
    (60, "OUT_FOR_DELIVERY"),
    (90, "DELIVERED"),
)


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def demo_status(order: Order, now: datetime) -> str:
    if order.status in ("CANCELLED", "DELIVERED"):
        return order.status

    if order.created_at is None:
        return order.status

    elapsed = (now - order.created_at).total_seconds()
    status = "PLACED"

    for seconds, stage in DEMO_STAGES:
        if elapsed >= seconds:
            status = stage

    return status


def refresh_order_status(order: Order, db: Session) -> None:
    status = demo_status(order, utc_now())
    if status != order.status:
        order.status = status
        db.commit()


def serialize_order(order: Order, db: Session) -> dict:
    items = list(order.items)
    dish_ids = {item.dish_id for item in items}
    dishes = (
        db.query(Dish).filter(Dish.id.in_(dish_ids)).all()
        if dish_ids else []
    )
    names = {dish.id: dish.name for dish in dishes}

    restaurant_ids = {
        dish.restaurant_id for dish in dishes if dish.restaurant_id
    }
    restaurants = (
        db.query(Restaurant)
        .filter(Restaurant.id.in_(restaurant_ids))
        .all()
        if restaurant_ids else []
    )
    restaurants_by_id = {r.id: r for r in restaurants}

    if len(restaurant_ids) == 1:
        restaurant_id = next(iter(restaurant_ids))
        restaurant = restaurants_by_id.get(restaurant_id)
        restaurant_name = (
            restaurant.name.strip()
            if restaurant and restaurant.name and restaurant.name.strip()
            else None
        )
    elif len(restaurant_ids) > 1:
        restaurant_id = None
        restaurant_names = sorted({
            r.name.strip()
            for r in restaurants
            if r.name and r.name.strip()
        })
        restaurant_name = (
            ", ".join(restaurant_names)
            if restaurant_names else None
        )
    else:
        restaurant_id = None
        restaurant_name = None

    return {
        "order_id": order.id,
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant_name,
        "status": order.status,
        "total": order.total,
        "created_at": (
            order.created_at.isoformat() + "Z"
            if order.created_at else None
        ),
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": names.get(item.dish_id, "Unknown dish"),
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": round(item.quantity * item.unit_price, 2),
            }
            for item in items
        ],
    }


@router.post("/preview")
def preview_order(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.status == "active",
    ).first()

    if not cart or not cart.items:
        raise HTTPException(400, "Your cart is empty")

    cart_snapshot = []
    total = 0

    for cart_item in cart.items:
        dish = cart_item.dish

        if not dish.restaurant.is_open:
            raise HTTPException(
                400,
                f"{dish.restaurant.name} is closed. "
                "Your items will stay in the cart.",
            )

        subtotal = round(dish.price * cart_item.quantity, 2)
        total += subtotal

        cart_snapshot.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": cart_item.quantity,
            "unit_price": dish.price,
            "subtotal": subtotal,
        })

    total = round(total, 2)

    confirmation = OrderConfirmation(
        confirmation_id=str(uuid.uuid4()),
        user_id=current_user.id,
        cart_id=cart.id,
        total=total,
        cart_snapshot=cart_snapshot,
        expires_at=utc_now() + timedelta(minutes=10),
        is_used=False,
    )

    db.add(confirmation)
    db.commit()
    db.refresh(confirmation)

    return {
        "message": "Order preview generated successfully",
        "confirmation_id": confirmation.confirmation_id,
        "expires_at": confirmation.expires_at.isoformat(),
        "items": cart_snapshot,
        "total": total,
        "budget": None,
        "budget_warning": None,
        "requires_high_value_confirmation": total > HIGH_VALUE_THRESHOLD,
        "high_value_threshold": HIGH_VALUE_THRESHOLD,
    }


@router.post("/place")
def place_order(
    request: OrderPlaceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.confirmation_id == request.confirmation_id,
        OrderConfirmation.user_id == current_user.id,
    ).first()

    if not confirmation:
        raise HTTPException(404, "Confirmation not found")

    if confirmation.is_used:
        raise HTTPException(409, "Confirmation already used")

    if confirmation.expires_at <= utc_now():
        raise HTTPException(400, "Confirmation expired")

    if confirmation.total > HIGH_VALUE_THRESHOLD:
        if request.high_value_confirmed_total is None:
            raise HTTPException(
                400,
                f"Ask the user to explicitly confirm "
                f"₹{confirmation.total:g} before placing the order.",
            )

        if round(request.high_value_confirmed_total, 2) != round(
            confirmation.total, 2
        ):
            raise HTTPException(
                400, "Confirmed amount does not match preview total"
            )

    cart = db.query(Cart).filter(
        Cart.id == confirmation.cart_id,
        Cart.user_id == current_user.id,
        Cart.status == "active",
    ).first()

    if not cart or not cart.items:
        raise HTTPException(400, "Active cart is empty or missing")

    current_snapshot = []

    for item in cart.items:
        dish = item.dish

        if not dish.restaurant.is_open:
            raise HTTPException(
                400,
                f"{dish.restaurant.name} is closed. "
                "Your items will stay in the cart.",
            )

        current_snapshot.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": dish.price,
            "subtotal": round(dish.price * item.quantity, 2),
        })

    if sorted(current_snapshot, key=lambda x: x["dish_id"]) != sorted(
        confirmation.cart_snapshot, key=lambda x: x["dish_id"]
    ):
        raise HTTPException(409, "Cart changed. Preview again.")

    try:
        claimed = db.query(OrderConfirmation).filter(
            OrderConfirmation.id == confirmation.id,
            OrderConfirmation.user_id == current_user.id,
            OrderConfirmation.is_used.is_(False),
            OrderConfirmation.expires_at > utc_now(),
        ).update(
            {OrderConfirmation.is_used: True},
            synchronize_session=False,
        )

        if claimed != 1:
            raise HTTPException(
                409, "Confirmation expired or already used"
            )

        order = Order(
            user_id=current_user.id,
            status="PLACED",
            total=confirmation.total,
            confirmation_id=confirmation.confirmation_id,
            created_at=utc_now(),
        )
        db.add(order)
        db.flush()

        for item in current_snapshot:
            db.add(OrderItem(
                order_id=order.id,
                dish_id=item["dish_id"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
            ))

        cart.status = "ordered"
        db.commit()
        db.refresh(order)

    except Exception:
        db.rollback()
        raise

    return {
        "message": "Order placed successfully",
        **serialize_order(order, db),
    }


# Static routes must appear before /{order_id}.
@router.get("/latest")
def latest_order(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(
        Order.user_id == current_user.id,
    ).order_by(Order.id.desc()).first()

    if not order:
        return {"order": None}

    refresh_order_status(order, db)
    return {"order": serialize_order(order, db)}


@router.get("/history")
def order_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = db.query(Order).filter(
        Order.user_id == current_user.id,
    ).order_by(Order.created_at.desc(), Order.id.desc()).all()

    result = []
    for order in orders:
        refresh_order_status(order, db)
        result.append(serialize_order(order, db))

    return {"orders": result}


@router.get("/active")
def active_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = db.query(Order).filter(
        Order.user_id == current_user.id,
        Order.status.in_([
            "PLACED",
            "ACCEPTED",
            "PREPARING",
            "OUT_FOR_DELIVERY",
        ]),
    ).order_by(Order.id.desc()).all()

    active = []
    for order in orders:
        refresh_order_status(order, db)
        if order.status not in ("DELIVERED", "CANCELLED"):
            active.append(serialize_order(order, db))

    return {"orders": active}


@router.get("/{order_id}")
def track_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id,
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    refresh_order_status(order, db)
    return serialize_order(order, db)


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == current_user.id,
        ).first()

        if not order:
            raise HTTPException(404, "Order not found")

        if demo_status(order, utc_now()) not in ("PLACED", "ACCEPTED"):
            raise HTTPException(409, "Order can no longer be cancelled")

        updated = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == current_user.id,
            Order.status.in_(["PLACED", "ACCEPTED"]),
        ).update(
            {Order.status: "CANCELLED"},
            synchronize_session=False,
        )

        if updated != 1:
            raise HTTPException(409, "Order can no longer be cancelled")

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "order_id": order_id,
        "status": "CANCELLED",
    }