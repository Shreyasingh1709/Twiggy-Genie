from sqlalchemy import inspect
from backend.database import engine

def migrate_database():
    inspector = inspect(engine)

    columns = [
        column["name"]
        for column in inspector.get_columns("order_confirmations")
    ]

    if "cart_snapshot" in columns:
        print("cart_snapshot column already exists.")
        return

    with engine.begin() as conn:
        conn.exec_driver_sql(
            "ALTER TABLE order_confirmations "
            "ADD COLUMN cart_snapshot JSON NOT NULL DEFAULT '[]'"
        )

    print("cart_snapshot column added successfully.")

if __name__ == "__main__":
    migrate_database()