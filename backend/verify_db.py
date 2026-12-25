
from backend.database import SessionLocal
from backend.models import Restaurant, Dish


def verify_database():
    db = SessionLocal()

    try:
        print("\n========== DATABASE VERIFICATION ==========")

        # 1. Total records
        print("\nTotal restaurants:", db.query(Restaurant).count())
        print("Total dishes:", db.query(Dish).count())

        # 2. Verify a specific restaurant
        restaurant = db.query(Restaurant).filter(
            Restaurant.id == "R001"
        ).first()

        print("\n========== RESTAURANT R001 ==========")
        print("Name:", restaurant.name)
        print("City:", restaurant.city)
        print("Cuisine:", restaurant.cuisine)

        # 3. Verify dishes belonging to R001
        dishes = db.query(Dish).filter(
            Dish.restaurant_id == "R001"
        ).all()

        print("\nDishes belonging to R001:", len(dishes))

        for dish in dishes[:5]:
            print(
                dish.id,
                "|",
                dish.name,
                "| ₹",
                dish.price
            )

        # 4. Verify a specific dish
        dish = db.query(Dish).filter(
            Dish.id == "D0001"
        ).first()

        print("\n========== DISH D0001 ==========")
        print("Name:", dish.name)
        print("Restaurant ID:", dish.restaurant_id)
        print("Diet:", dish.veg_type)
        print("Price:", dish.price)

        # 5. Check foreign-key integrity
        invalid_dishes = db.query(Dish).outerjoin(
            Restaurant,
            Dish.restaurant_id == Restaurant.id
        ).filter(
            Restaurant.id.is_(None)
        ).count()

        print("\nInvalid restaurant references:", invalid_dishes)

    finally:
        db.close()


if __name__ == "__main__":
    verify_database()
