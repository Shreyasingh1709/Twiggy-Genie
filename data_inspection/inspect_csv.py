
import csv
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "twiggy_genie_v1"


def inspect_csv(filename):
    """Inspect CSV columns, record count, and sample records."""

    file_path = DATA_DIR / filename

    if not file_path.exists():
        print(f"File not found: {file_path}")
        return

    with open(file_path, "r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        records = list(reader)

    print("\n" + "=" * 60)
    print(f"FILE: {filename}")
    print("=" * 60)

    print("Columns:", reader.fieldnames)
    print("Total records:", len(records))

    if records:
        print("\nFirst record:")
        print(records[0])

        print("\nSecond record:")
        if len(records) > 1:
            print(records[1])


if __name__ == "__main__":
    inspect_csv("restaurants.csv")
    inspect_csv("dishes.csv")
