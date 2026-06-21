import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import stripe

# Load environment variables from .env file
load_dotenv()

# Configuration
CLERK_PUBLISHABLE_KEY = os.environ.get("CLERK_PUBLISHABLE_KEY") or os.environ.get(
    "NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY"
)
CLERK_DOMAIN = os.environ.get(
    "OAUTH_CLERK_DOMAIN", "https://neutral-flounder-99.clerk.accounts.dev"
)

from auth import fetch_clerk_user, fetch_clerk_user_billing, verify_clerk_token

CLERK_SECRET_KEY = os.environ.get("CLERK_SECRET_KEY")

# Stripe config
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY")
CLERK_PRO_PRICE_ID = os.environ.get("CLERK_PRO_PRICE_ID")
stripe.api_key = STRIPE_SECRET_KEY

# Create FastAPI app
app = FastAPI()

# Serve static files
app.mount("/public", StaticFiles(directory="public"), name="public")


PLANS = [
    {
        "id": "free",
        "name": "Free",
        "price": 0,
        "price_label": "$0/mo",
        "features": ["Up to 2 agents", "Standard tools", "Basic support"],
    },
    {
        "id": "pro",
        "name": "Pro",
        "price": 9,
        "price_label": "$9/mo",
        "features": [
            "Unlimited agents",
            "Special agents",
            "Advanced tools",
            "Premium functions",
            "Priority support",
        ],
    },
]


@app.middleware("http")
async def redirect_unauthenticated_chat(request: Request, call_next):
    """Redirect cookieless /chat page loads to the custom login page.

    After Chainlit's client-side logout, the frontend reloads /chat/. Without a
    valid clerk_token cookie the user is logged out, so we send them to
    /?logout=1 where login.html performs the Clerk sign-out and shows the form.
    """
    path = request.url.path
    if path in ("/chat", "/chat/") and request.method == "GET":
        if not request.cookies.get("clerk_token"):
            return RedirectResponse(url="/?logout=1", status_code=302)
    return await call_next(request)


@app.get("/", response_class=HTMLResponse)
async def login_page(request: Request):
    """Serve custom Clerk login page."""
    template_path = Path(__file__).parent / "public" / "login.html"
    html = template_path.read_text(encoding="utf-8")
    # Inject publishable key and domain (strip https:// for script src)
    html = html.replace("{{PUBLISHABLE_KEY}}", CLERK_PUBLISHABLE_KEY or "")
    domain = CLERK_DOMAIN.replace("https://", "") if CLERK_DOMAIN else ""
    html = html.replace("{{CLERK_DOMAIN}}", domain)
    return HTMLResponse(content=html)


@app.get("/api/me")
async def api_me(request: Request):
    """Return authenticated user info from Clerk JWT + Backend API fallback."""
    token = request.cookies.get("clerk_token")
    if not token:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)
    claims = verify_clerk_token(token)
    if not claims:
        return JSONResponse({"error": "Invalid token"}, status_code=401)

    user_id = claims.get("sub")
    email = claims.get("email", "")
    name = claims.get("name", "")
    username = claims.get("username", "")
    picture = claims.get("picture", "")

    # JWT may not include name/email/picture — fall back to Clerk Backend API
    if not name or not email or not picture:
        profile = fetch_clerk_user(user_id)
        if profile:
            email = email or profile.get("email", "")
            name = name or profile.get("name", "")
            picture = picture or profile.get("picture", "")

    # Fetch billing info
    billing = fetch_clerk_user_billing(user_id)

    return {
        "id": user_id,
        "email": email,
        "name": name,
        "username": username or name,
        "picture": picture,
        "org_id": claims.get("org_id"),
        "org_role": claims.get("org_role"),
        "status": "Active",
        "plan": billing.get("plan", "Free"),
        "subscription_status": billing.get("status", "active"),
        "features": billing.get("features", []),
    }


@app.get("/profile", response_class=HTMLResponse)
async def profile_page():
    """Serve user account page."""
    template_path = Path(__file__).parent / "public" / "profile.html"
    return HTMLResponse(content=template_path.read_text(encoding="utf-8"))


@app.get("/pricing", response_class=HTMLResponse)
async def pricing_page():
    """Serve pricing page."""
    template_path = Path(__file__).parent / "public" / "pricing.html"
    return HTMLResponse(content=template_path.read_text(encoding="utf-8"))


@app.get("/favicon.svg")
async def favicon():
    """Serve logo as favicon."""
    logo_path = Path(__file__).parent / "public" / "logo.svg"
    return FileResponse(logo_path, media_type="image/svg+xml")


@app.get("/api/config")
async def api_config():
    """Return public Clerk configuration for frontend."""
    return {
        "clerk_publishable_key": CLERK_PUBLISHABLE_KEY,
        "clerk_domain": CLERK_DOMAIN,
    }


@app.get("/api/plans")
async def api_plans():
    """Return available plans."""
    return {"plans": PLANS}


@app.get("/api/billing")
async def api_billing(request: Request):
    """Return user's billing info from Clerk metadata."""
    token = request.cookies.get("clerk_token")
    if not token:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)
    claims = verify_clerk_token(token)
    if not claims:
        return JSONResponse({"error": "Invalid token"}, status_code=401)

    user_id = claims.get("sub")
    billing = fetch_clerk_user_billing(user_id)
    return billing


@app.post("/api/checkout")
async def api_checkout(request: Request):
    """Create a Stripe Checkout session for Pro plan upgrade."""
    token = request.cookies.get("clerk_token")
    if not token:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)
    claims = verify_clerk_token(token)
    if not claims:
        return JSONResponse({"error": "Invalid token"}, status_code=401)

    if not STRIPE_SECRET_KEY or not CLERK_PRO_PRICE_ID:
        return JSONResponse({"error": "Billing not configured"}, status_code=500)

    user_id = claims.get("sub")
    email = claims.get("email", "")

    try:
        session = stripe.checkout.Session.create(
            customer_email=email or None,
            line_items=[
                {
                    "price": CLERK_PRO_PRICE_ID,
                    "quantity": 1,
                }
            ],
            mode="subscription",
            success_url=f"{os.environ.get('APP_DOMAIN', 'http://localhost:8001')}/profile?checkout=success",
            cancel_url=f"{os.environ.get('APP_DOMAIN', 'http://localhost:8001')}/pricing",
            metadata={"clerk_user_id": user_id},
        )
        return {"checkout_url": session.url}
    except stripe.error.StripeError as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/logout")
async def logout():
    """Clear Clerk token cookie and redirect to login page."""
    response = RedirectResponse(url="/?logout=1")
    response.delete_cookie("clerk_token")
    return response


# Mount Chainlit at /chat
from chainlit.utils import mount_chainlit

mount_chainlit(app=app, target="home.py", path="/chat")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8001)
