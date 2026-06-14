# Clerk + Chainlit Auth

Chainlit chat application with Clerk authentication, Stripe billing, a custom themed login page, user profile page, and cookie-based JWT verification.

## How It Works

A FastAPI app serves a custom `login.html` at `/` with an embedded ClerkJS sign-in widget. After authentication, Clerk's session token is stored in a `clerk_token` cookie and passed to Chainlit (mounted at `/chat`) via `header_auth_callback`. On logout, the cookie is cleared and the user is redirected back to the custom login page. A user profile page at `/profile` fetches full user details from the Clerk Backend API.

## 1. Clerk Setup

1. Create a free account at [clerk.com](https://clerk.com)
2. Create a new **Application** in the Clerk dashboard
3. Under **API Keys**, copy:
   - **Publishable key** → `CLERK_PUBLISHABLE_KEY` (starts with `pk_`)
   - **Secret key** → `CLERK_SECRET_KEY` (starts with `sk_`)
4. Under **Domains**, note your **Frontend API** hostname (e.g. `your-app.clerk.accounts.dev`) → `OAUTH_CLERK_DOMAIN`
5. Under **JWT Templates** (optional), you can add custom claims like `name` and `email` to the session token to avoid extra API calls
6. Under **Social Connections**, enable any OAuth providers you want (Google, GitHub, etc.)

## 2. App Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env — required keys:
# CLERK_SECRET_KEY=sk_...
# CLERK_PUBLISHABLE_KEY=pk_...
# CHAINLIT_AUTH_SECRET=any-random-secret-string
# OAUTH_CLERK_DOMAIN=your-app.clerk.accounts.dev  (optional, has default)
# STRIPE_SECRET_KEY=sk_test_...
# CLERK_PRO_PRICE_ID=price_...
# APP_DOMAIN=http://localhost:8001  (optional, defaults to localhost:8001)
```

## 3. Run

```bash
python main.py
```

App runs at `http://localhost:8001`

## 4. Login

1. Navigate to `http://localhost:8001`
2. The custom login page shows the Clerk sign-in widget (email/password + social providers)
3. After sign-in, the page retrieves the Clerk session token, sets a `clerk_token` cookie, and redirects to `/chat`

## 5. Logout

1. Click the logout button in the Chainlit UI
2. Chainlit's frontend calls `POST /chat/logout`
3. The `on_logout` callback clears the `clerk_token` cookie
4. The frontend reloads `/chat/`, which the middleware redirects to `/?logout=1`
5. `login.html` detects `?logout=1`, signs out from Clerk, and shows the login form

## 6. User Profile

- Click **My Account** in the Chainlit header to open `/profile`
- Displays name, username, email, user ID, status, avatar image, **plan**, and **payment method**
- Fetches full profile from Clerk Backend API when JWT claims are incomplete

## 7. Billing

- Navigate to `/pricing` to view plans
- **Free** ($0/mo): up to 2 agents, standard tools, basic support
- **Pro** ($9/mo): unlimited agents, special agents, advanced tools, premium functions, priority support
- Click **Upgrade** on the Pro card to start a Stripe Checkout session
- The profile page shows your current plan, subscription status, and features
- Free users are nudged to upgrade after exceeding their 2-agent limit in chat

### Billing Setup

1. Create a **Pro** plan in your Stripe Dashboard with a $9/mo price and note the Stripe Price ID
2. Set `CLERK_PRO_PRICE_ID` in your `.env` to the Stripe Price ID (e.g. `price_...`)
3. Set `STRIPE_SECRET_KEY` in your `.env` to your Stripe secret key
4. After checkout, subscription info is read from Clerk's Backend API (`/users/{id}/subscriptions`) with a fallback to user `public_metadata`

## Testing

Playwright end-to-end tests cover the login, logout, and redirect flows.

```bash
# Install Playwright browsers (one-time)
playwright install chromium

# Run tests (app must be running on localhost:8001)
pytest tests/test_logout_flow.py -v
```

Tests verify:
- Clerk sign-in widget loads on `/`
- Unauthenticated `/chat` requests redirect to login
- `/logout` clears the `clerk_token` cookie
- Server-side logout forces Clerk sign-out

## Roadmap

| Priority | Feature | Description |
|----------|---------|-------------|
| P1 | **Organizations & Roles** | Use [Clerk Organizations](https://clerk.com/docs/organizations/overview) for multi-user teams. Gate `/chat` access by `org_membership` in `header_auth_callback`. Show `org_id`, `org_role`, and member count on the profile page. |
| ~~P1~~ | ~~**Entitlements (Billing)**~~ | ~~Done — Stripe-powered billing with Free / Pro plans, pricing page, plan display in profile, and chat gating.~~ |
| P2 | **Usage Tracking** | Track messages per user/org per day. Expose `/api/usage` for the frontend. Block requests once the plan limit is reached. |
| P2 | **Invitations & Onboarding** | Add org invite flows via [Clerk Invitations](https://clerk.com/docs/organizations/invitations). Custom `/invite` page styled with CA1. |
| P3 | **Admin Dashboard** | Build `/admin` page for org admins to manage members, view usage, and upgrade/downgrade plans via Clerk metadata updates. |

## Architecture

```
User → / (custom login.html)
         ↓
   ClerkJS sign-in widget
         ↓
   clerk_token cookie set
         ↓
   /chat (Chainlit mounted in FastAPI)
         ↓
   header_auth_callback reads cookie
         ↓
   Verify JWT against Clerk JWKS
   (fallback: Clerk Backend API for name/email/picture/plan)
         ↓
   Authenticated Chainlit session

User → /profile
         ↓
   GET /api/me (FastAPI)
         ↓
   Verify JWT + Clerk Backend API fallback
         ↓
   Profile page (name, email, avatar, status, plan, payment)

User → /pricing
         ↓
   Pricing table (Free vs Pro)
         ↓
   Click Upgrade → POST /api/checkout
         ↓
   Stripe Checkout session created
         ↓
   Redirect to Stripe hosted checkout
         ↓
   Payment complete → Subscription stored in Clerk Backend API / public_metadata
```

## Files

```
chainlit-clerk/
├── main.py                    # FastAPI app: login, Chainlit, /api/me, /profile, /pricing, billing routes
├── home.py                    # Chainlit entry point: auth callbacks, session setup, plan gating
├── auth.py                    # Shared Clerk JWT verification + Backend API fetch + billing helpers
├── requirements.txt           # Python dependencies
├── .env.example               # Environment template
├── chainlit.md                # Chainlit welcome message (empty)
├── .chainlit/
│   └── config.toml            # Chainlit config: theme, logo, avatar, header links, custom JS
├── tests/
│   └── test_logout_flow.py    # Playwright e2e tests for login/logout/redirect flows
└── public/
    ├── login.html             # Custom Clerk login page (CA1 theme)
    ├── profile.html           # User profile page with plan + payment (CA1 theme)
    ├── pricing.html           # Pricing table: Free vs Pro plans (CA1 theme)
    ├── ca1-theme.css          # CA1 design system CSS (shared by all pages)
    ├── ca-theme.css           # Alternate CA theme stylesheet
    ├── custom.css             # Additional custom overrides
    ├── theme.json             # Chainlit Shadcn theme (CA1 colors, light + dark mode)
    ├── chainlit-custom.js     # Chainlit JS overrides: color patch, username → profile nav
    ├── logo.svg               # App logo (used in Chainlit header + favicon)
    ├── avatar.svg             # Default assistant avatar
    ├── user-round.svg         # Header link icon for "My Account"
    └── icon-account.svg       # Thin-stroke account icon
```