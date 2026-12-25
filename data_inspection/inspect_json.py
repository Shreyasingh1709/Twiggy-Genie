
import json
from pathlib import Path

# Resolve the dataset directory relative to this file.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "twiggy_genie_v1"


def inspect_json(filename):
    """Inspect the structure and sample records of a JSON file."""

    file_path = DATA_DIR / filename

    if not file_path.exists():
        print(f"File not found: {file_path}")
        return

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    print("\n" + "=" * 60)
    print(f"FILE: {filename}")
    print("=" * 60)

    print("Data type:", type(data).__name__)

    if isinstance(data, dict):
        print("Top-level keys:", list(data.keys()))

        for key, value in data.items():
            print(f"\nSection: {key}")
            print("Type:", type(value).__name__)

            if isinstance(value, list):
                print("Number of records:", len(value))

                if value:
                    print("First record:", value[0])

            elif isinstance(value, dict):
                print("Keys:", list(value.keys()))

    elif isinstance(data, list):
        print("Total records:", len(data))

        if data:
            print("First record:", data[0])


if __name__ == "__main__":
    files = [
        "restaurants.json",
        "dishes.json",
        "intents.json"
    ]

    for filename in files:
        inspect_json(filename)
