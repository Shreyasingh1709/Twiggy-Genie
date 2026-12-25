
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import Restaurant, Dish

router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"]
)


SUPPORTED_DIETS = {"all", "veg", "nonveg", "jain", "egg"}


def normalize_diet(diet: str | None) -> str | None:
    if diet is None:
        return None
    cleaned = diet.strip().lower()
    if not cleaned:
        return None
    if cleaned not in SUPPORTED_DIETS:
        raise HTTPException(
            status_code=400,
            detail="Invalid diet filter. Use all, veg, nonveg, jain, or egg.",
        )
    return cleaned


def validate_price_range(
    min_price: float | None,
    max_price: float | None,
) -> None:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=400,
            detail="Minimum price cannot be greater than maximum price.",
        )


def normalize_allergens(values) -> set[str]:
    if not isinstance(values, (list, tuple, set)):
        return set()
    return {
        str(value).strip().lower()
        for value in values
        if value is not None and str(value).strip()
    }


def dish_matches_diet(dish: Dish, diet: str | None) -> bool:
    if not diet or diet == "all":
        return True
    dish_diet = (dish.veg_type or "").strip().lower()
    if diet == "jain":
        return dish_diet == "veg" and bool(dish.jain_friendly)
    return dish_diet == diet


@router.get("")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    veg: bool | None = None,
    diet: str | None = None,
    min_price: Annotated[float | None, Query(ge=0)] = None,
    max_price: Annotated[float | None, Query(ge=0)] = None,
    min_rating: Annotated[float | None, Query(ge=0, le=5)] = None,
    open_only: bool = True,
    db: Session = Depends(get_db)
):
    normalized_diet = normalize_diet(diet)
    validate_price_range(min_price, max_price)

    query = db.query(Restaurant)

    # Filter by city
    if city:
        query = query.filter(Restaurant.city.ilike(city))

    # Filter by cuisine
    if cuisine:
        query = query.filter(Restaurant.cuisine.ilike(cuisine))

    # Only show open restaurants by default
    if open_only:
        query = query.filter(Restaurant.is_open.is_(True))

    # Filter by minimum restaurant rating
    if min_rating is not None:
        query = query.filter(Restaurant.rating >= min_rating)

    # Filter restaurants that have at least one dish matching ALL active dish filters
    active_diet = normalized_diet if normalized_diet and normalized_diet != "all" else None
    needs_dish_join = (
        active_diet is not None
        or (normalized_diet is None and veg is not None)
        or min_price is not None
        or max_price is not None
    )

    if needs_dish_join:
        query = query.join(Dish)

        if active_diet == "veg":
            query = query.filter(Dish.veg_type == "veg")
        elif active_diet == "nonveg":
            query = query.filter(Dish.veg_type == "nonveg")
        elif active_diet == "egg":
            query = query.filter(Dish.veg_type == "egg")
        elif active_diet == "jain":
            query = query.filter(
                Dish.veg_type == "veg",
                Dish.jain_friendly.is_(True),
            )
        elif normalized_diet is None:
            if veg is True:
                query = query.filter(Dish.veg_type == "veg")
            elif veg is False:
                query = query.filter(Dish.veg_type == "nonveg")

        if min_price is not None:
            query = query.filter(Dish.price >= min_price)

        if max_price is not None:
            query = query.filter(Dish.price <= max_price)

        query = query.distinct()

    restaurants = query.all()

    return {
        "count": len(restaurants),
        "restaurants": [
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "rating": r.rating,
                "is_open": r.is_open,
                "price_band": r.price_band
            }
            for r in restaurants
        ]
    }


@router.get("/allergens")
def list_allergens(db: Session = Depends(get_db)):
    rows = db.query(Dish.allergens).all()
    allergens = set()
    for (values,) in rows:
        allergens.update(normalize_allergens(values))
    return {"allergens": sorted(allergens)}


@router.get("/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    diet: str | None = None,
    min_price: Annotated[float | None, Query(ge=0)] = None,
    max_price: Annotated[float | None, Query(ge=0)] = None,
    exclude_allergens: str | None = None,
    db: Session = Depends(get_db)
):
    normalized_diet = normalize_diet(diet)
    validate_price_range(min_price, max_price)

    excluded = normalize_allergens(
        exclude_allergens.split(",") if exclude_allergens else []
    )

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    dishes = []
    hidden_unknown_allergens = 0

    for dish in restaurant.dishes:
        if not dish_matches_diet(dish, normalized_diet):
            continue
        if min_price is not None and dish.price < min_price:
            continue
        if max_price is not None and dish.price > max_price:
            continue
        dish_allergens = normalize_allergens(dish.allergens)
        if excluded:
            if not dish_allergens:
                hidden_unknown_allergens += 1
                continue
            if dish_allergens & excluded:
                continue
        dishes.append(dish)

    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "rating": restaurant.rating,
            "is_open": restaurant.is_open
        },
        "count": len(dishes),
        "hidden_unknown_allergen_count": hidden_unknown_allergens,
        "dishes": [
            {
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens if isinstance(dish.allergens, list) else [],
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating
            }
            for dish in dishes
        ]
    }