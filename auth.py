"""Shared Clerk authentication utilities."""

import os
from typing import Optional

from dotenv import load_dotenv
from jose import jwt, JWTError
from jose.constants import ALGORITHMS
import requests

load_dotenv()

CLERK_SECRET_KEY = os.environ.get("CLERK_SECRET_KEY")
CLERK_JWKS_URL = os.environ.get("CLERK_JWKS_URL", "https://api.clerk.com/v1/jwks")


def _clerk_get(path: str) -> Optional[dict]:
    """Make an authenticated GET request to the Clerk Backend API."""
    if not CLERK_SECRET_KEY:
        return None
    try:
        response = requests.get(
            f"https://api.clerk.com/v1{path}",
            headers={"Authorization": f"Bearer {CLERK_SECRET_KEY}"},
            timeout=10,
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()
    except requests.RequestException:
        return None


def get_jwks() -> dict:
    """Fetch Clerk JWKS for token verification."""
    response = requests.get(
        CLERK_JWKS_URL,
        headers={"Authorization": f"Bearer {CLERK_SECRET_KEY}"},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def verify_clerk_token(token: str) -> Optional[dict]:
    """Verify Clerk JWT token against JWKS."""
    try:
        jwks = get_jwks()
        headers = jwt.get_unverified_header(token)
        kid = headers.get("kid")
        if not kid:
            return None
        key = next((k for k in jwks["keys"] if k["kid"] == kid), None)
        if not key:
            return None
        claims = jwt.decode(
            token,
            key,
            algorithms=[ALGORITHMS.RS256],
            options={"verify_signature": True, "verify_aud": False},
        )
        return claims
    except (JWTError, requests.RequestException, KeyError):
        return None


def fetch_clerk_user(user_id: str) -> Optional[dict]:
    """Fetch full user profile from Clerk Backend API."""
    data = _clerk_get(f"/users/{user_id}")
    if data is None:
        return None
    first_name = data.get("first_name") or ""
    last_name = data.get("last_name") or ""
    name = f"{first_name} {last_name}".strip()
    email = ""
    email_addresses = data.get("email_addresses", [])
    primary_id = data.get("primary_email_address_id")
    for ea in email_addresses:
        if ea.get("id") == primary_id:
            email = ea.get("email_address", "")
            break
    if not email and email_addresses:
        email = email_addresses[0].get("email_address", "")
    return {
        "name": name,
        "email": email,
        "picture": data.get("image_url"),
    }


def fetch_clerk_user_billing(user_id: str) -> dict:
    """Fetch user billing (subscription + payment methods) from Clerk.

    Returns a dict with ``plan``, ``status``, ``payment_method``,
    and ``features`` even if the user has never subscribed.
    """
    default = {
        "plan": "Free",
        "status": "active",
        "payment_method": None,
        "features": ["basic_agents", "standard_tools"],
    }
    if not CLERK_SECRET_KEY:
        return default

    # Fetch subscription
    sub = _clerk_get(f"/users/{user_id}/subscriptions")
    plan = "Free"
    status = "active"
    features = default["features"]

    if sub and isinstance(sub, list) and len(sub) > 0:
        active = sub[0]
        plan_obj = active.get("plan", {})
        plan = plan_obj.get("name", "Free") if plan_obj else "Free"
        status = active.get("status", "active")
        # Features from the plan object
        features = plan_obj.get("features", features) if plan_obj else features

    # Fallback: read plan from publicMetadata if no subscription found
    if plan == "Free":
        user = _clerk_get(f"/users/{user_id}")
        if user:
            meta = user.get("public_metadata", {})
            plan = meta.get("plan", "Free")
            features = meta.get("features", features)

    # Fetch payment methods
    payment_method = None
    pms = _clerk_get(f"/users/{user_id}/payment_methods")
    if pms and isinstance(pms, list) and len(pms) > 0:
        pm = pms[0]
        card = pm.get("card", {})
        payment_method = {
            "brand": card.get("brand", ""),
            "last4": card.get("last4", ""),
            "exp_month": card.get("exp_month", ""),
            "exp_year": card.get("exp_year", ""),
        }

    return {
        "plan": plan,
        "status": status,
        "payment_method": payment_method,
        "features": features,
    }


def parse_cookie(cookie_str: str, name: str) -> Optional[str]:
    """Parse a specific cookie value from Cookie header."""
    for cookie in cookie_str.split(";"):
        cookie = cookie.strip()
        if cookie.startswith(f"{name}="):
            return cookie[len(name) + 1 :]
    return None
