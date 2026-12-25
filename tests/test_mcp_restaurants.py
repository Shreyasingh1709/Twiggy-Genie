import asyncio
import json
import os
import socket
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import requests
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend import mcp_server
from backend.database import Base, get_db
from backend.main import app
from backend.models import Dish, Restaurant
from backend.routers.restaurants import (
    get_restaurant_menu as get_restaurant_menu_api,
    search_restaurants as search_restaurants_api,
)
from backend.security import verify_access_token


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _unpack_result(result) -> dict:
    data = getattr(result, "structuredContent", None)
    if data is not None:
        return data
    text = "\n".join(
        item.text for item in result.content if item.type == "text"
    )
    return json.loads(text)


class TestMCPRestaurantsRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        db_path = os.path.join(cls._tmpdir.name, "test_twiggy_genie.db")
        cls.engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
        )
        cls.TestSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=cls.engine
        )
        Base.metadata.create_all(bind=cls.engine)

        # Seed minimal synthetic test data in the isolated temp DB.
        with cls.TestSessionLocal() as db:
            db.add(
                Restaurant(
                    id="R901",
                    name="Test Udupi Kitchen",
                    city="Bengaluru",
                    cuisine="South Indian",
                    description="Synthetic test restaurant",
                    lat=12.9716,
                    lng=77.5946,
                    rating=4.5,
                    open_hours="09:00-22:00",
                    is_open=True,
                    price_band=2,
                )
            )
            db.add_all(
                [
                    Dish(
                        id="D9001",
                        restaurant_id="R901",
                        name="Rava Upma",
                        veg_type="veg",
                        jain_friendly=True,
                        spice_level=1,
                        allergens=["gluten"],
                        price=220.0,
                        prep_minutes=15,
                        rating=4.4,
                    ),
                    Dish(
                        id="D9002",
                        restaurant_id="R901",
                        name="Peanut Chutney Idli",
                        veg_type="veg",
                        jain_friendly=False,
                        spice_level=2,
                        allergens=["peanut"],
                        price=180.0,
                        prep_minutes=12,
                        rating=4.2,
                    ),
                    Dish(
                        id="D9003",
                        restaurant_id="R901",
                        name="Expensive Veg Thali",
                        veg_type="veg",
                        jain_friendly=False,
                        spice_level=2,
                        allergens=["dairy"],
                        price=650.0,
                        prep_minutes=25,
                        rating=4.6,
                    ),
                ]
            )
            db.commit()

        def override_get_db():
            db = cls.TestSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        cls._session_patch = patch.object(
            mcp_server, "SessionLocal", cls.TestSessionLocal
        )
        cls._session_patch.start()

        cls.port = _free_port()
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.mcp_url = f"{cls.base_url}/mcp"
        config = uvicorn.Config(
            app, host="127.0.0.1", port=cls.port, log_level="error"
        )
        cls.server = uvicorn.Server(config)
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()

        for _ in range(100):
            try:
                if requests.get(f"{cls.base_url}/", timeout=1).status_code == 200:
                    break
            except Exception:
                time.sleep(0.05)
        else:
            raise RuntimeError("Test server did not start in time")

        resp = requests.post(
            f"{cls.base_url}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Bengaluru",
                "budget": 500,
            },
            timeout=5,
        )
        resp.raise_for_status()
        cls.token = resp.json()["token"]
        cls.eval_user_id = verify_access_token(cls.token)

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(timeout=5)
        cls._session_patch.stop()
        app.dependency_overrides.pop(get_db, None)
        cls.engine.dispose()
        cls._tmpdir.cleanup()

    def test_direct_router_calls_default_to_none_not_query(self):
        with self.TestSessionLocal() as db:
            search_result = search_restaurants_api(
                city="Bengaluru", veg=True, max_price=500, db=db
            )
            self.assertEqual(search_result["count"], 1)
            self.assertEqual(search_result["restaurants"][0]["id"], "R901")

            no_price = search_restaurants_api(
                city="Bengaluru", veg=True, db=db
            )
            self.assertEqual(no_price["count"], 1)

            menu_result = get_restaurant_menu_api(
                restaurant_id="R901", db=db
            )
            self.assertEqual(menu_result["count"], 3)

    def test_http_query_validation_preserved(self):
        self.assertEqual(
            requests.get(
                f"{self.base_url}/api/restaurants?min_price=-1", timeout=5
            ).status_code,
            422,
        )
        self.assertEqual(
            requests.get(
                f"{self.base_url}/api/restaurants?max_price=-1", timeout=5
            ).status_code,
            422,
        )
        self.assertEqual(
            requests.get(
                f"{self.base_url}/api/restaurants?min_rating=6", timeout=5
            ).status_code,
            422,
        )
        self.assertEqual(
            requests.get(
                f"{self.base_url}/api/restaurants/R901/menu?min_price=-1",
                timeout=5,
            ).status_code,
            422,
        )
        self.assertEqual(
            requests.get(
                f"{self.base_url}/api/restaurants/R901/menu?max_price=-1",
                timeout=5,
            ).status_code,
            422,
        )
        ok = requests.get(
            f"{self.base_url}/api/restaurants?city=Bengaluru&veg=true&max_price=500",
            timeout=5,
        )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["count"], 1)

    def test_mcp_search_get_menu_and_bearer_token(self):
        async def run():
            headers = {"Authorization": f"Bearer {self.token}"}
            async with streamablehttp_client(
                self.mcp_url, headers=headers
            ) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()

                    for args in (
                        {"max_price": 500, "city": "Bengaluru", "veg": True},
                        {"veg": True, "city": "Bengaluru"},
                        {"city": "Bengaluru"},
                    ):
                        res = await session.call_tool(
                            "search_restaurants", arguments=args
                        )
                        self.assertFalse(
                            res.isError, f"Failed for {args}: {res.content}"
                        )
                        payload = _unpack_result(res)
                        self.assertEqual(payload["count"], 1)
                        self.assertEqual(
                            payload["restaurants"][0]["city"], "Bengaluru"
                        )
                        self.assertTrue(payload["restaurants"][0]["is_open"])

                    menu_res = await session.call_tool(
                        "get_menu", arguments={"restaurant_id": "R901"}
                    )
                    self.assertFalse(menu_res.isError, menu_res.content)
                    menu = _unpack_result(menu_res)
                    safe_dishes = [
                        dish
                        for dish in menu["dishes"]
                        if dish.get("veg_type") == "veg"
                        and dish.get("price", float("inf")) <= 500
                        and dish.get("allergens")
                        and "peanut"
                        not in {a.strip().lower() for a in dish["allergens"]}
                    ]
                    self.assertEqual([d["id"] for d in safe_dishes], ["D9001"])

                    # Verify bearer token reaches authenticated MCP tool calls.
                    cart_res = await session.call_tool("view_cart", arguments={})
                    self.assertFalse(cart_res.isError, cart_res.content)
                    cart = _unpack_result(cart_res)
                    self.assertEqual(cart["user_id"], self.eval_user_id)

        asyncio.run(run())

    def test_mcp_add_to_cart(self):
        async def run():
            headers = {"Authorization": f"Bearer {self.token}"}
            async with streamablehttp_client(
                self.mcp_url, headers=headers
            ) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    try:
                        add_res = await session.call_tool(
                            "add_to_cart",
                            arguments={"dish_id": "D9001", "quantity": 2},
                        )
                        self.assertFalse(add_res.isError, add_res.content)
                        added = _unpack_result(add_res)
                        self.assertEqual(added["item"]["dish_id"], "D9001")
                        self.assertEqual(added["item"]["quantity"], 2)
                        self.assertEqual(added["item"]["subtotal"], 440.0)

                        cart_res = await session.call_tool(
                            "view_cart", arguments={}
                        )
                        self.assertFalse(cart_res.isError, cart_res.content)
                        cart = _unpack_result(cart_res)
                        self.assertEqual(cart["user_id"], self.eval_user_id)
                        self.assertEqual(len(cart["items"]), 1)
                        self.assertEqual(cart["items"][0]["dish_id"], "D9001")
                        self.assertEqual(cart["items"][0]["quantity"], 2)
                        self.assertEqual(cart["total"], 440.0)
                    finally:
                        await session.call_tool(
                            "remove_cart_item", arguments={"dish_id": "D9001"}
                        )

        asyncio.run(run())

    def test_mcp_authenticated_tool_rejects_missing_token(self):
        async def run():
            async with streamablehttp_client(self.mcp_url) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    res = await session.call_tool("view_cart", arguments={})
                    self.assertTrue(res.isError)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
