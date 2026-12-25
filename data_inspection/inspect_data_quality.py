
import json
from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "twiggy_genie_v1"


def load_json(filename):
    with open(DATA_DIR / filename, "r", encoding="utf-8") as file:
        return json.load(file)


def inspect_numeric_field(records, field):
    values = [record[field] for record in records if record.get(field) is not None]

    if values:
        print(
            f"{field}: min={min(values)}, "
            f"max={max(values)}, "
            f"average={sum(values) / len(values):.2f}"
        )


def inspect_data_quality():
    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")
    intents = load_json("intents.json")

    print("\n========== RESTAURANT QUALITY ==========")

    print("Open restaurants:", sum(r["is_open"] for r in restaurants))
    print("Closed restaurants:", sum(not r["is_open"] for r in restaurants))

    print("\nCuisine distribution:")
    print(Counter(r["cuisine"] for r in restaurants))

    print("\nRestaurant ratings:")
    inspect_numeric_field(restaurants, "rating")

    print("\n========== DISH QUALITY ==========")

    for field in ["price", "prep_minutes", "rating", "spice_level"]:
        inspect_numeric_field(dishes, field)

    print("\nJain-friendly dishes:",
          sum(d["jain_friendly"] for d in dishes))

    print("Non-Jain-friendly dishes:",
          sum(not d["jain_friendly"] for d in dishes))

    print("\n========== INTENT QUALITY ==========")

    print("Total sample intents:", len(intents))

    for intent in intents:
        print(f"\nIntent {intent['id']}:")
        print("Profile:", intent["profile"])
        print("Request:", intent["text"])
        print("Expected:", intent["expect"])


if __name__ == "__main__":
    inspect_data_quality()
