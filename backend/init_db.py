from sqlalchemy import inspect, text

from backend.database import engine, Base
from backend import models


def initialize_database():
    print("Creating database tables...")

    Base.metadata.create_all(bind=engine)

    with engine.begin() as connection:
        columns = {
            column["name"]
            for column in inspect(connection).get_columns("orders")
        }

        if "created_at" not in columns:
            connection.execute(
                text("ALTER TABLE orders ADD COLUMN created_at DATETIME")
            )
            print("Added orders.created_at")

        # Older orders have no recorded creation time.
        # Use the migration time as a fallback.
        connection.execute(
            text(
                "UPDATE orders SET created_at = CURRENT_TIMESTAMP "
                "WHERE created_at IS NULL"
            )
        )

    print("Database tables initialized successfully!")

    print("\nTables:")
    for table_name in Base.metadata.tables:
        print("-", table_name)


if __name__ == "__main__":
    initialize_database()