import argparse

from backend.database import SessionLocal
from backend.models import Order

NEXT_STATUS = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}


def advance_order(order_id: int) -> None:
    with SessionLocal.begin() as db:
        order = db.get(Order, order_id)
        if order is None:
            print(f"Order {order_id} not found.")
            return

        next_status = NEXT_STATUS.get(order.status)
        if next_status is None:
            print(f"Order {order_id}: no transition from {order.status}.")
            return

        previous = order.status
        updated = db.query(Order).filter(
            Order.id == order_id,
            Order.status == previous
        ).update(
            {Order.status: next_status},
            synchronize_session=False
        )

        if updated != 1:
            print(f"Order {order_id} changed. Check its status again.")
            return

    print(f"Order {order_id}: {previous} -> {next_status}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("order_id", type=int)
    args = parser.parse_args()
    advance_order(args.order_id)