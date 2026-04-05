# Finance Tracker API

A role-based personal finance tracking backend built with **FastAPI**, **SQLAlchemy**, and **SQLite**.

---

## Tech Stack

| Layer | Choice | Reason |
|---|---|---|
| Framework | FastAPI | Auto-generated OpenAPI docs, Pydantic v2 validation, async-ready |
| ORM | SQLAlchemy 2.x | Typed mapped columns, clean query API |
| Database | SQLite | Zero-setup for evaluation; swap to PostgreSQL by changing `DATABASE_URL` |
| Auth | JWT (python-jose) + bcrypt (passlib) | Stateless, roles embedded in token payload |
| Validation | Pydantic v2 | Schema-level field validators with clear error messages |
| Tests | pytest + FastAPI TestClient | Fast in-memory SQLite, isolated per test |

---

## Project Structure

```
finance_tracker/
├── main.py                    # App entry point, router registration
├── config.py                  # Settings via pydantic-settings (.env support)
├── database.py                # SQLAlchemy engine + session + Base
├── dependencies.py            # JWT auth dependency + role guard factory
├── seed.py                    # Seed script — creates 3 users + sample data
├── tests.py                   # Full test suite (auth, transactions, analytics, admin)
├── requirements.txt
├── models/
│   ├── user.py                # User model + Role enum (viewer/analyst/admin)
│   └── transaction.py         # Transaction model + TransactionType enum
├── schemas/
│   ├── user.py                # UserCreate, UserRead, Token, TokenData
│   ├── transaction.py         # TransactionCreate/Update/Read, PaginatedTransactions
│   └── analytics.py           # Summary, CategoryBreakdown, MonthlyTotal, Dashboard
├── routers/
│   ├── auth.py                # POST /auth/register, /auth/login, GET /auth/me
│   ├── transactions.py        # CRUD + filter + CSV export
│   ├── analytics.py           # Summary, category, monthly, recent, dashboard
│   └── admin.py               # User listing, role update, activate/deactivate
└── services/
    ├── user_service.py        # Password hashing, JWT creation, user CRUD
    ├── transaction_service.py # Transaction CRUD, filtering, pagination, CSV
    └── analytics_service.py   # Aggregation queries (summary, category, monthly)
```

---

## Setup & Running

### 1. Install dependencies

```bash
cd finance_tracker
pip install -r requirements.txt
```

### 2. Seed the database (optional but recommended)

```bash
python seed.py
```

This creates 3 users with ~36 sample transactions each:

| Username | Password | Role |
|---|---|---|
| `admin_user` | `password123` | admin |
| `analyst_user` | `password123` | analyst |
| `viewer_user` | `password123` | viewer |

### 3. Start the server

```bash
uvicorn main:app --reload
```

The API is now live at **http://localhost:8000**

### 4. Explore the interactive docs

Open **http://localhost:8000/docs** — the Swagger UI lets you try every endpoint directly in the browser. Click "Authorize" and paste a JWT token to test authenticated routes.

---

## Running Tests

```bash
pytest tests.py -v
```

The test suite uses an isolated in-memory SQLite database and resets between every test case. Coverage includes:

- Auth: register, duplicate detection, login, wrong password, token validation
- Transactions: CRUD, role enforcement, filters (type, category, date range), pagination, CSV export
- Analytics: summary correctness, category breakdown, monthly totals, role guards
- Admin: user listing, role promotion, account toggle

---

## API Endpoints

### Auth
| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/auth/register` | Public | Register a new user (default role: viewer) |
| POST | `/auth/login` | Public | Login and receive a JWT token |
| GET | `/auth/me` | Any logged-in | Get your own profile |

### Transactions
| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/transactions/` | Admin | Create a transaction |
| GET | `/transactions/` | All roles | List with filters + pagination |
| GET | `/transactions/export` | All roles | Download transactions as CSV |
| GET | `/transactions/{id}` | All roles | Get a single transaction |
| PATCH | `/transactions/{id}` | Admin | Partial update |
| DELETE | `/transactions/{id}` | Admin | Delete |

**Filter query params:** `type`, `category` (partial match), `date_from`, `date_to`, `page`, `per_page`

### Analytics
| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/analytics/summary` | Viewer+ | Total income, expenses, balance, count |
| GET | `/analytics/recent` | Viewer+ | Last N transactions (default 10) |
| GET | `/analytics/by-category` | Analyst+ | Spend breakdown by category with % |
| GET | `/analytics/monthly` | Analyst+ | Month-by-month income/expense/net |
| GET | `/analytics/dashboard` | Analyst+ | All four analytics in one call |

### Admin
| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/admin/users` | Admin | List all users |
| PATCH | `/admin/users/{id}/role` | Admin | Change a user's role |
| PATCH | `/admin/users/{id}/toggle-active` | Admin | Activate/deactivate account |

---

## Role Permissions

```
viewer   →  view own transactions, summary, recent
analyst  →  viewer + category/monthly breakdowns, full dashboard
admin    →  analyst + create/update/delete transactions, manage users
```

Role is embedded in the JWT payload and validated server-side on every request via FastAPI dependency injection. No role can elevate itself.

---

## Design Decisions & Assumptions

1. **Per-user data isolation** — transactions belong to the user who created them. The admin role currently means "can manage transactions in their own account". In a multi-tenant production system, you'd add a separate `owner_id` vs `created_by_id` distinction.

2. **Soft delete not implemented** — `DELETE /transactions/{id}` is a hard delete. A `is_deleted` flag could be added without changing the API surface.

3. **Token expiry** — JWTs expire after 24 hours (configurable via `access_token_expire_minutes` in `config.py`). No refresh token mechanism is included.

4. **Password policy** — minimum 6 characters. In production, use a stronger policy (uppercase, digit, symbol).

5. **SQLite → PostgreSQL migration** — change `database_url` in `config.py` (or set `DATABASE_URL` env var) and remove the `check_same_thread` connect arg in `database.py`. Everything else is ORM-agnostic.

6. **Category is a free-text field**, not a foreign key to a categories table. This keeps the schema simple while still allowing grouping/filtering.

---

## Environment Variables

Create a `.env` file to override defaults:

```env
SECRET_KEY=your-very-long-random-secret
DATABASE_URL=postgresql://user:pass@localhost/finance_db
ACCESS_TOKEN_EXPIRE_MINUTES=60
```
