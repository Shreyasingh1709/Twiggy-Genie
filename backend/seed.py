
import json
from pathlib import Path

from backend.database import SessionLocal
from backend.models import Restaurant, Dish


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "twiggy_genie_v1"


def load_json(filename):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_restaurants(db, restaurants_data):
    for restaurant_data in restaurants_data:
        restaurant = Restaurant(**restaurant_data)
        db.merge(restaurant)

    print(f"Processed {len(restaurants_data)} restaurants.")


def seed_dishes(db, dishes_data):
    for dish_data in dishes_data:
        dish = Dish(**dish_data)
        db.merge(dish)

    print(f"Processed {len(dishes_data)} dishes.")


def seed_database():
    db = SessionLocal()

    try:
        restaurants_data = load_json("restaurants.json")
        dishes_data = load_json("dishes.json")

        print("Starting dataset seeding...")

        seed_restaurants(db, restaurants_data)
        seed_dishes(db, dishes_data)

        db.commit()

        print("\nDataset seeded successfully!")
        print("Restaurants in database:", db.query(Restaurant).count())
        print("Dishes in database:", db.query(Dish).count())

    except Exception as error:
        db.rollback()
        print("\nSeeding failed:", error)
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
