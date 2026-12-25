from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import Cart, CartItem, Dish, User
from backend.schemas import CartItemCreate

router = APIRouter(prefix="/api/cart", tags=["Shopping Cart"])

MAX_QUANTITY = 20


def active_cart(user_id: int, db: Session):
    return db.query(Cart).filter(
        Cart.user_id == user_id,
        Cart.status == "active",
    ).first()


def item_data(item: CartItem):
    dish = item.dish
    return {
        "dish_id": dish.id,
        "dish_name": dish.name,
        "restaurant_id": dish.restaurant_id,
        "quantity": item.quantity,
        "unit_price": dish.price,
        "subtotal": dish.price * item.quantity,
        "veg_type": dish.veg_type,
        "jain_friendly": dish.jain_friendly,
        "allergens": dish.allergens if isinstance(dish.allergens, list) else [],
    }


def validate_quantity(quantity: int):
    if not 1 <= quantity <= MAX_QUANTITY:
        raise HTTPException(
            status_code=400,
            detail=f"Quantity must be between 1 and {MAX_QUANTITY}",
        )


def normalize_allergens(values):
    return {
        str(value).strip().lower()
        for value in (values or [])
        if value is not None and str(value).strip()
    }


def validate_dish(dish: Dish, user: User):
    diet = (user.diet or "").strip().lower()
    dish_diet = (dish.veg_type or "").strip().lower()

    if diet not in {"veg", "jain", "eggetarian", "nonveg"}:
        raise HTTPException(
            status_code=400,
            detail="Invalid dietary preference",
        )

    if diet == "veg" and dish_diet != "veg":
        raise HTTPException(
            status_code=403,
            detail="This dish is not vegetarian",
        )

    if diet == "jain" and (
        dish_diet != "veg" or not dish.jain_friendly
    ):
        raise HTTPException(
            status_code=403,
            detail="This dish is not Jain-friendly",
        )

    if diet == "eggetarian" and dish_diet not in {"veg", "egg"}:
        raise HTTPException(
            status_code=403,
            detail="This dish is not allowed for an eggetarian diet",
        )

    user_allergens = normalize_allergens(user.allergens)
    dish_allergens = normalize_allergens(dish.allergens)

    if user_allergens and not dish_allergens:
        raise HTTPException(
            status_code=403,
            detail={
                "message": (
                    "Allergen information is unavailable for this dish. "
                    "Choose another dish."
                ),
                "code": "ALLERGEN_INFORMATION_UNKNOWN",
            },
        )

    conflicts = sorted(user_allergens & dish_allergens)
    if conflicts:
        raise HTTPException(
            status_code=403,
            detail={
                "message": "Dish contains your listed allergens",
                "conflicting_allergens": conflicts,
            },
        )


def validate_restaurant(dish: Dish, db: Session):
    from backend.models import Restaurant

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    if not restaurant.is_open:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "This restaurant is currently closed",
                "code": "RESTAURANT_CLOSED",
            },
        )


@router.get("")
def get_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = active_cart(current_user.id, db)

    if not cart:
        return {
            "cart_id": None,
            "user_id": current_user.id,
            "status": "active",
            "restaurant_id": None,
            "items": [],
            "total": 0,
        }

    items = [item_data(item) for item in cart.items]
    restaurant_ids = {item["restaurant_id"] for item in items}

    return {
        "cart_id": cart.id,
        "user_id": cart.user_id,
        "status": cart.status,
        "restaurant_id": (
            next(iter(restaurant_ids))
            if len(restaurant_ids) == 1
            else None
        ),
        "items": items,
        "total": sum(item["subtotal"] for item in items),
    }


@router.post("/items")
def add_to_cart(
    item_data_in: CartItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_quantity(item_data_in.quantity)

    dish = db.query(Dish).filter(
        Dish.id == item_data_in.dish_id
    ).first()

    if not dish:
        raise HTTPException(status_code=404, detail="Dish not found")

    validate_restaurant(dish, db)
    user_allergens = {
        a.strip().lower() for a in (current_user.allergens or [])
        if a and a.strip()
    }
    dish_allergens = {
        a.strip().lower() for a in (dish.allergens or [])
        if a and a.strip()
    }
    conflicts = user_allergens & dish_allergens

    if conflicts:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "ALLERGEN_CONFLICT",
                "message": "This dish contains a listed allergen "
                           "in your saved profile and was not added.",
                "allergens": sorted(conflicts),
            },
        )
    cart = active_cart(current_user.id, db)

    if cart:
        existing_items = db.query(CartItem).filter(
            CartItem.cart_id == cart.id
        ).all()

        if any(
            item.dish.restaurant_id != dish.restaurant_id
            for item in existing_items
        ):
            raise HTTPException(
                status_code=409,
                detail={
                    "message": (
                        "Your cart contains items from another restaurant. "
                        "Remove those items before adding this dish."
                    ),
                    "code": "RESTAURANT_MISMATCH",
                },
            )
    else:
        cart = Cart(user_id=current_user.id, status="active")
        db.add(cart)
        db.flush()

    cart_item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish.id,
    ).first()

    if cart_item:
        new_quantity = cart_item.quantity + item_data_in.quantity
        validate_quantity(new_quantity)
        cart_item.quantity = new_quantity
    else:
        cart_item = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=item_data_in.quantity,
        )
        db.add(cart_item)

    db.commit()
    db.refresh(cart_item)

    return {
        "message": "Dish added to cart successfully",
        "cart_id": cart.id,
        "item": item_data(cart_item),
    }


@router.patch("/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    quantity: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_quantity(quantity)

    cart = active_cart(current_user.id, db)
    if not cart:
        raise HTTPException(
            status_code=404,
            detail="Active cart not found",
        )

    item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish_id,
    ).first()

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Dish not found in cart",
        )

    validate_restaurant(item.dish, db)

    item.quantity = quantity
    db.commit()
    db.refresh(item)

    return {
        "message": "Cart item quantity updated successfully",
        "item": item_data(item),
    }


@router.delete("/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = active_cart(current_user.id, db)
    if not cart:
        raise HTTPException(
            status_code=404,
            detail="Active cart not found",
        )

    item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish_id,
    ).first()

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Dish not found in cart",
        )

    db.delete(item)
    db.commit()

    return {
        "message": "Dish removed from cart successfully",
        "dish_id": dish_id,
    }