# Fenmo Expense Tracker

A small full-stack personal-expense tracker built for the Fenmo SDE technical
assessment. The brief explicitly asks for **production-readiness over feature
breadth** under realistic conditions (unreliable networks, browser refreshes,
retries), so the focus is on correctness, separation of concerns, and the
small set of details that matter when this is the kind of code you would
actually maintain over time.

## Live deployments

| | URL |
|---|---|
| Frontend (Streamlit) | https://fenmo-expense-tracker-sandeep.streamlit.app/ |
| Backend (FastAPI)    | https://fenmo-expense-tracker-sk27.onrender.com |
| API docs (Swagger)   | https://fenmo-expense-tracker-sk27.onrender.com/docs |
| Health check         | https://fenmo-expense-tracker-sk27.onrender.com/health |

> Both are on free tiers, so the backend may take ~30 seconds to wake from
> idle on the first request. The Streamlit UI surfaces this with a banner.

## Architecture

```
+--------------------+        HTTPS         +-----------------------+        psycopg2          +-------------------+
|  Streamlit UI      |  ------------------> |  FastAPI service       |  --------------------->  |  Supabase Postgres |
|  (Streamlit Cloud) |   Idempotency-Key    |  (Render free tier)    |   Transaction pooler     |  (free tier)       |
+--------------------+                      +-----------------------+                            +-------------------+
```

Two independently-deployed services in a single repo:

- `backend/` — FastAPI + SQLAlchemy 2.0 + Pydantic v2 service exposing
  `POST /api/v1/expenses` and `GET /api/v1/expenses`.
- `frontend/` — Streamlit app that talks to the backend over HTTPS.
- Persistence — Postgres (Supabase) in production, SQLite in local dev/tests.

## What the brief is really testing (and how each is addressed)

The required CRUD is trivial; the brief calls out specific failure modes that
are easy to skip and expensive to get wrong. These are the core decisions:

### 1. Idempotency on `POST /expenses`

> *"The API should behave correctly even if the client retries the same
> request due to network issues or page reloads."*

The client (Streamlit form) generates a UUID per page-load and sends it as
the `Idempotency-Key` header on every submit. The backend stores it on the
expense row with a unique index. If the same key is seen again, the original
row is returned with `HTTP 200` instead of a fresh `HTTP 201` — no duplicate
is created. The race condition where two concurrent requests with the same
key reach the database simultaneously is handled by catching `IntegrityError`
on commit and re-fetching the existing row.

The key is rotated on the client only after a 2xx response, so a *failed*
submission followed by a manual retry safely reuses the same key.

Tests in `backend/tests/test_idempotency.py` cover replay, distinct keys,
no-key behaviour, and the "same key with different body" semantic (idempotent
operations are identified by their key, not their payload).

### 2. Money handling

> *"Use an appropriate type for real money."*

`amount` is `Decimal` end-to-end:

- Postgres column: `Numeric(12, 2)` — exact, no float drift.
- Pydantic schema: `Decimal` with validators that reject more than two
  decimal places (no silent rounding) and amounts above 10 crore.
- JSON: amounts travel as quoted strings (`"199.50"`) to preserve precision
  through serialization.
- Streamlit total: summed as `Decimal`, formatted as `₹ X.XX` for display.

### 3. Realistic-conditions UX

- The Streamlit form is locked while a submit is in flight (built-in form
  semantics) so click-spamming cannot cause duplicate requests in the same
  render.
- The HTTP client (`frontend/api_client.py`) uses bounded exponential
  backoff with `tenacity`, retrying only on transient connection errors
  (`ConnectError`, `ReadTimeout`, `RemoteProtocolError`). 4xx responses are
  surfaced to the user immediately and never retried.
- Every network call is wrapped in a `with st.spinner(...)` block, and
  failure paths render an actionable error rather than a stack trace.
- The page does a `/health` probe on render and warns the user when the
  free-tier backend is still warming up.

### 4. Validation

Server-authoritative; the client also validates so users get fast feedback.
Rules enforced in `backend/app/schemas/expense.py`:

- `amount` must be positive, ≤ 10 crore, with at most two decimal places.
- `category` and `description` are trimmed and may not be blank.
- `date` may not be in the future.

The error response uses a consistent envelope:

```json
{ "error": { "code": "validation_error", "message": "Invalid request body", "details": [...] } }
```

### 5. Observability and configuration

- Structured JSON logging (`backend/app/core/logging.py`) so logs are
  ingestible by any aggregator without a parser. Each log line carries the
  expense id, idempotency key, etc. as JSON fields rather than being baked
  into a free-text message.
- All configuration (`DATABASE_URL`, `LOG_LEVEL`, `CORS_ORIGINS`,
  `ENVIRONMENT`) flows through a single `pydantic-settings` `Settings`
  object — no `os.getenv` scattered through the code.

## Project layout

```
fenmo-expense-tracker/
├── backend/
│   ├── app/
│   │   ├── main.py                 # app factory, middleware, lifespan
│   │   ├── api/expenses.py         # POST and GET routes
│   │   ├── core/
│   │   │   ├── config.py           # pydantic-settings
│   │   │   ├── database.py         # SQLAlchemy engine and session dependency
│   │   │   └── logging.py          # JSON formatter
│   │   ├── models/expense.py       # ORM model (Numeric(12,2), unique idempotency_key)
│   │   ├── schemas/expense.py      # Pydantic request/response schemas + validators
│   │   ├── services/expense_service.py   # business logic, idempotent create
│   │   └── exceptions.py           # error envelope and handlers
│   ├── tests/
│   │   ├── conftest.py             # per-test isolated SQLite engine
│   │   ├── test_api.py             # validation, filter/sort, totals
│   │   └── test_idempotency.py     # replay, races, distinct keys
│   ├── requirements.txt
│   ├── runtime.txt                 # pins Python 3.11 for Render
│   └── .env.example
└── frontend/
    ├── streamlit_app.py            # entrypoint, health probe, error boundaries
    ├── api_client.py               # httpx + tenacity, retry only on transient errors
    ├── components/
    │   ├── expense_form.py         # idempotency-key handling, validation, spinner
    │   ├── expense_table.py        # formatted dataframe with ₹ column
    │   └── summary.py              # total + per-category breakdown
    ├── .streamlit/config.toml
    └── requirements.txt
```

## Persistence choice

Postgres in production, SQLite in dev and tests. ACID guarantees and the
unique index on `idempotency_key` are what make idempotency correct under
concurrent writes; both engines provide them. Postgres on a managed host
also gives durability across deploys, which a JSON file or SQLite on
Render's ephemeral disk would not.

The same code path runs against both engines because we stay on
SQLAlchemy's portable subset and let the ORM emit the right SQL — no
engine-specific raw queries.

## Run locally

```bash
# 1. backend
python -m venv .venv && source .venv/bin/activate    # PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
cd backend
cp .env.example .env                                   # default uses local SQLite
uvicorn app.main:app --reload --port 8000              # http://localhost:8000/docs

# 2. tests (in a second shell, same venv)
cd backend
pytest -v                                              # 17 tests

# 3. frontend (third shell)
pip install -r frontend/requirements.txt
cd frontend
BACKEND_API_URL=http://localhost:8000 streamlit run streamlit_app.py
```

## Test coverage

```
backend/tests/test_api.py             9 tests   create / validation / list / filter / sort / total / health
backend/tests/test_idempotency.py     4 tests   replay, distinct keys, no-key, same-key-different-body
                                      ─────
                                     13 passing
```

(Additional cases like trim-whitespace and empty-list bring the total to 17.)

## Trade-offs made because of the four-hour timebox

- **No authentication.** The brief describes "my expenses" in the singular;
  treating this as a single-user tool is consistent with the user story. A
  real deploy would put this behind auth and partition rows by user id.
- **No pagination on `GET /expenses`.** Acceptable for a personal tool with
  small datasets; would become a problem at scale. The shape of `ExpenseList`
  (`items` + `total` + `count`) was chosen so adding `limit`/`offset` and a
  separate `?include_total=true` parameter later is non-breaking.
- **No edit or delete.** Out of scope per the assignment; the data model
  supports them when needed.
- **`CORS_ORIGINS=*` in production.** Wide-open for the demo so the public
  Streamlit app can reach the public API; a real deploy would pin this to
  the exact frontend origin.
- **Backend free tier sleeps after ~15 minutes of inactivity.** Cold-start
  is ~30 seconds. The frontend handles this with a health probe and a
  warm-up banner instead of trying to keep the dyno alive.
- **Idempotency dedupe is unbounded in time.** A real implementation would
  scope keys to a 24-hour window or namespace them per user.

## What I deliberately did not build

- Edit, delete, search, or pagination endpoints.
- Authentication, per-user data, audit logs.
- A full-blown design system or styled UI — Streamlit's defaults serve the
  brief's "keep styling simple" guidance.
- A migration tool. `Base.metadata.create_all` is sufficient for a single
  table on first deploy; Alembic would be the next step before any schema
  evolution.
- Async SQLAlchemy. The endpoints are simple, sync I/O against a single
  database is plenty fast at the scale this tool targets, and sync code is
  easier to reason about for the people who will read this in review.

## Decisions log (one-liners)

- **FastAPI over Flask** — automatic OpenAPI, native Pydantic, modern async
  story if needed.
- **SQLAlchemy 2.0 typed style** — reads better in 2024+ Python.
- **Decimal everywhere** — the only correct way to handle currency.
- **JSON logs from day one** — costs nothing to add and pays for itself the
  first time you have to debug a production issue.
- **`Idempotency-Key` header (not body field)** — matches the convention
  used by Stripe, GitHub, etc. Easier to inject at a proxy/middleware layer
  later if needed.
- **201 on create vs 200 on replay** — the response code carries useful
  signal to the client without changing the body shape.
- **Two-service deploy in a monorepo** — separates concerns cleanly while
  keeping the review surface small.
