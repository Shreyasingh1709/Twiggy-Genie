import asyncio
import json
import os

import requests
import streamlit as st
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from genie.agent import mcp_session, call_agent_tool, place_approved_order

load_dotenv()
API = "http://127.0.0.1:8000"
CHAT_TOOLS = {
    "search_restaurants", "get_menu", "view_cart",
    "add_to_cart", "update_cart_item", "remove_cart_item", "track_order",
}

st.set_page_config(page_title="Twiggy Genie")
st.title("Twiggy Genie")


def unpack(result):
    data = getattr(result, "structuredContent", None)
    if data is not None:
        return data
    text = "\n".join(
        item.text for item in result.content if item.type == "text"
    )
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


async def tool_call(token, name, args):
    async with mcp_session(token) as session:
        return unpack(await call_agent_tool(session, name, args))


async def chat_turn(token, history, prompt):
    model = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        temperature=0,
    )
    messages = [
        SystemMessage(content=(
            "You are a food ordering assistant. Use tools for real data. "
            "Respect dietary restrictions and allergies. Never claim an order "
            "was placed. Tell the user to use the preview and approval buttons."
        ))
    ]
    for role, content in history:
        messages.append(
            HumanMessage(content=content) if role == "user"
            else AIMessage(content=content)
        )
    messages.append(HumanMessage(content=prompt))

    async with mcp_session(token) as session:
        tools = (await session.list_tools()).tools
        specs = [
            {
                "name": t.name,
                "description": t.description or t.name,
                "parameters": t.inputSchema,
            }
            for t in tools if t.name in CHAT_TOOLS
        ]
        agent = model.bind_tools(specs)
        for _ in range(8):
            reply = await agent.ainvoke(messages)
            messages.append(reply)
            if not reply.tool_calls:
                return reply.text
            for call in reply.tool_calls:
                name = call["name"]
                if name not in CHAT_TOOLS:
                    output = {"error": "Tool not allowed"}
                else:
                    try:
                        output = unpack(await call_agent_tool(
                            session, name, call["args"]
                        ))
                    except Exception as exc:
                        output = {"error": str(exc)}
                messages.append(ToolMessage(
                    content=json.dumps(output, default=str),
                    tool_call_id=call["id"],
                ))
    return "Tool limit reached. Please narrow your request."


async def place(token, preview, high_value):
    async with mcp_session(token) as session:
        return unpack(await place_approved_order(
            session, preview, approved=True,
            high_value_approved=high_value,
        ))


async def cancel(token, order_id):
    async with mcp_session(token) as session:
        result = await session.call_tool("cancel_order", {"order_id": order_id})
        if result.isError:
            raise RuntimeError(str(unpack(result)))
        return unpack(result)


s = st.session_state
if "history" not in s:
    s.history = []
if "preview" not in s:
    s.preview = None

if not s.get("token"):
    with st.form("login"):
        username = st.text_input("Username or email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login")
    if submitted:
        try:
            response = requests.post(
                f"{API}/api/auth/token",
                data={"username": username, "password": password},
                timeout=15,
            )
            response.raise_for_status()
            s.token = response.json()["access_token"]
            st.rerun()
        except (requests.RequestException, KeyError, ValueError):
            st.error("Login failed. Check credentials and the FastAPI server.")
    st.stop()

token = s.token
if st.sidebar.button("Log out"):
    s.clear()
    st.rerun()

st.sidebar.caption("Cart and order controls")
if st.sidebar.button("View cart"):
    try:
        st.sidebar.json(asyncio.run(tool_call(token, "view_cart", {})))
    except Exception as exc:
        st.sidebar.error(str(exc))

with st.sidebar.form("cart_edit"):
    dish_id = st.text_input("Dish ID")
    quantity = st.number_input("Quantity", min_value=1, max_value=100, value=1)
    action = st.selectbox("Action", ["Add", "Update", "Remove"])
    edit = st.form_submit_button("Apply")
if edit:
    name = {"Add": "add_to_cart", "Update": "update_cart_item",
            "Remove": "remove_cart_item"}[action]
    args = {"dish_id": dish_id.strip()}
    if action != "Remove":
        args["quantity"] = int(quantity)
    s.preview = None
    try:
        st.sidebar.json(asyncio.run(tool_call(token, name, args)))
    except Exception as exc:
        st.sidebar.error(str(exc))

if st.sidebar.button("Preview order"):
    s.preview = None
    try:
        s.preview = asyncio.run(tool_call(token, "preview_order", {}))
    except Exception as exc:
        st.sidebar.error(str(exc))

if s.preview:
    p = s.preview
    st.subheader("Order preview")
    st.json(p)
    high = p.get("requires_high_value_confirmation", False)
    confirmed = False
    if high:
        confirmed = st.checkbox(
            f"I approve the high-value total of ₹{p['total']}"
        )
    if st.button("Place this order", disabled=high and not confirmed):
        try:
            result = asyncio.run(place(token, p, confirmed))
            s.preview = None
            st.success("Order placed")
            st.json(result)
        except Exception as exc:
            st.error(str(exc))

with st.sidebar.form("order_actions"):
    order_id = st.number_input("Order ID", min_value=1, step=1)
    order_action = st.selectbox("Order action", ["Track", "Cancel"])
    cancel_confirm = st.checkbox("Confirm cancellation if selected")
    submit_order = st.form_submit_button("Run order action")
if submit_order:
    try:
        if order_action == "Track":
            result = asyncio.run(tool_call(
                token, "track_order", {"order_id": int(order_id)}
            ))
        elif cancel_confirm:
            result = asyncio.run(cancel(token, int(order_id)))
        else:
            raise ValueError("Confirm cancellation first.")
        st.sidebar.json(result)
    except Exception as exc:
        st.sidebar.error(str(exc))

for role, content in s.history:
    with st.chat_message(role):
        st.write(content)

if prompt := st.chat_input("Ask Genie about food"):
    s.preview = None
    with st.chat_message("user"):
        st.write(prompt)
    try:
        answer = asyncio.run(chat_turn(token, s.history, prompt))
        s.history.extend([("user", prompt), ("assistant", answer)])
        with st.chat_message("assistant"):
            st.write(answer)
    except Exception as exc:
        st.error(str(exc))