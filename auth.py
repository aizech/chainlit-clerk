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


def get_jwks() -> dict:
    """Fetch Clerk JWKS for token verification."""
    response = requests.get(
        CLERK_JWKS_URL,
        headers={"Authorization": f"Bearer {CLERK_SECRET_KEY}"},
        timeout=30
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
            options={"verify_signature": True, "verify_aud": False}
        )
        return claims
    except (JWTError, requests.RequestException, KeyError):
        return None


def fetch_clerk_user(user_id: str) -> Optional[dict]:
    """Fetch full user profile from Clerk Backend API."""
    if not CLERK_SECRET_KEY:
        return None
    try:
        response = requests.get(
            f"https://api.clerk.com/v1/users/{user_id}",
            headers={"Authorization": f"Bearer {CLERK_SECRET_KEY}"},
            timeout=10
        )
        response.raise_for_status()
        data = response.json()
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
    except requests.RequestException:
        return None


def parse_cookie(cookie_str: str, name: str) -> Optional[str]:
    """Parse a specific cookie value from Cookie header."""
    for cookie in cookie_str.split(";"):
        cookie = cookie.strip()
        if cookie.startswith(f"{name}="):
            return cookie[len(name) + 1:]
    return None
