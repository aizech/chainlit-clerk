"""Chainlit entry point with Clerk cookie-based login via login.html."""

from typing import Optional

import chainlit as cl

from auth import (
    fetch_clerk_user,
    fetch_clerk_user_billing,
    parse_cookie,
    verify_clerk_token,
)


@cl.header_auth_callback
def header_auth_callback(headers: dict) -> Optional[cl.User]:
    """Verify Clerk token from cookie and return Chainlit user."""
    cookie = headers.get("cookie", "")
    token = parse_cookie(cookie, "clerk_token")

    if not token:
        return None

    claims = verify_clerk_token(token)
    if not claims:
        return None

    user_id = claims.get("sub", "unknown")
    email = claims.get("email", "")
    name = claims.get("name", "")

    # JWT may not include name/email — fall back to Clerk Backend API
    if not name or not email:
        profile = fetch_clerk_user(user_id)
        if profile:
            name = name or profile.get("name", "")
            email = email or profile.get("email", "")

    # Fetch billing plan info
    billing = fetch_clerk_user_billing(user_id)

    return cl.User(
        identifier=email or user_id,
        metadata={
            "name": name,
            "email": email,
            "provider": "clerk",
            "clerk_user_id": user_id,
            "plan": billing.get("plan", "Free"),
            "features": billing.get("features", []),
        },
    )


@cl.on_logout
def on_logout(request, response):
    """Delete the clerk_token cookie so the next /chat load is unauthenticated.

    The frontend calls this via fetch and parses the result as JSON, then reloads
    /chat/. The main.py middleware then redirects that cookieless load to
    /?logout=1, where login.html performs the Clerk sign-out.
    """
    response.delete_cookie("clerk_token", path="/")
    return {"success": True}


@cl.on_chat_resume
async def on_chat_resume(thread):
    """Restore user info on WebSocket reconnect — do not re-send welcome."""
    user = cl.user_session.get("user")
    if user:
        cl.user_session.set("name", user.metadata.get("name") or user.identifier)
        cl.user_session.set("email", user.metadata.get("email", ""))


@cl.on_chat_start
async def on_chat_start():
    """Initialize session — no welcome message."""
    user = cl.user_session.get("user")
    if not user:
        return

    name = user.metadata.get("name") or user.identifier
    email = user.metadata.get("email", "")
    cl.user_session.set("name", name)
    cl.user_session.set("email", email)
    cl.user_session.set("plan", user.metadata.get("plan", "Free"))
    cl.user_session.set("agent_count", 0)


@cl.on_message
async def on_message(message: cl.Message):
    """Process chat messages."""
    user = cl.user_session.get("user")

    if not user:
        await cl.Message(content="Authentication required").send()
        return

    plan = user.metadata.get("plan", "Free")

    if plan == "Free":
        count = cl.user_session.get("agent_count", 0) + 1
        cl.user_session.set("agent_count", count)
        if count > 2:
            nudge = (
                "You've reached your Free plan limit of 2 agents. "
                "**[Upgrade to Pro](/pricing)** for unlimited agents, "
                "special tools, and premium functions."
            )
            await cl.Message(content=nudge).send()
            return

    response = f"Hello {user.metadata.get('name', 'User')}! You said: {message.content}"
    await cl.Message(content=response).send()
