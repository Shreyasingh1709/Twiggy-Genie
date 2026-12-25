
import json
from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "twiggy_genie_v1"


def load_json(filename):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def inspect_relationships():
    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    restaurant_ids = {r["id"] for r in restaurants}
    dish_restaurant_ids = {d["restaurant_id"] for d in dishes}

    print("\n" + "=" * 60)
    print("DATA RELATIONSHIP INSPECTION")
    print("=" * 60)

    # 1. Check unique IDs
    restaurant_id_list = [r["id"] for r in restaurants]
    dish_id_list = [d["id"] for d in dishes]

    print("\n1. ID Validation")
    print("Unique restaurant IDs:", len(set(restaurant_id_list)))
    print("Unique dish IDs:", len(set(dish_id_list)))
    print("Duplicate restaurant IDs:",
          len(restaurant_id_list) - len(set(restaurant_id_list)))
    print("Duplicate dish IDs:",
          len(dish_id_list) - len(set(dish_id_list)))

    # 2. Check foreign-key relationship
    invalid_restaurant_ids = dish_restaurant_ids - restaurant_ids

    print("\n2. Restaurant-Dish Relationship")
    print("Restaurants:", len(restaurants))
    print("Dishes:", len(dishes))
    print("Restaurants referenced by dishes:", len(dish_restaurant_ids))
    print("Invalid restaurant references:", invalid_restaurant_ids)

    # 3. Distribution analysis
    print("\n3. Restaurants by City")
    for city, count in Counter(
        r["city"] for r in restaurants
    ).items():
        print(f"{city}: {count}")

    print("\n4. Dish Diet Distribution")
    for diet, count in Counter(
        d["veg_type"] for d in dishes
    ).items():
        print(f"{diet}: {count}")

    print("\n5. Allergen Distribution")
    allergen_counts = Counter(
        allergen
        for dish in dishes
        for allergen in dish["allergens"]
    )

    for allergen, count in allergen_counts.items():
        print(f"{allergen}: {count}")


if __name__ == "__main__":
    inspect_relationships()
