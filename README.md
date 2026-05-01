# Fenmo Expense Tracker

A small full-stack personal-expense tracker built for the Fenmo SDE technical
assessment. The brief asks for production-readiness over feature breadth, so
the focus here is on **correctness under realistic conditions** (retries,
refreshes, slow networks) and on **clean separation of concerns**.

> Status: work in progress — README will be expanded with deployment links,
> trade-offs, and architectural notes.

## Repository layout

```
fenmo-expense-tracker/
├── backend/      FastAPI service (REST API + Postgres/SQLite persistence)
└── frontend/    Streamlit UI that talks to the API
```

The two services are deployed independently:
- Backend → Render (free tier)
- Frontend → Streamlit Community Cloud
- Database → Supabase Postgres (free tier)

Detailed instructions follow in the next commits.
