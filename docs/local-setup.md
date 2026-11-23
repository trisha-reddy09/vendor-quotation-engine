# Local Setup Guide
 
Written after the Day 16 environment problems. Follow this in order.
 
## 1. One virtual environment only
The project uses `venv` (no dot). If a `.venv` folder appears,
delete it - having both causes "No module named sqlalchemy" errors
even though the package is installed.
 
    venv\Scripts\activate          # prompt should read (venv)
 
## 2. Install dependencies
 
    python -m pip install -r backend/requirements.txt
 
## 3. PostgreSQL driver
This project uses psycopg3, not psycopg2. The DATABASE_URL must say
`postgresql+psycopg://` so SQLAlchemy loads the right driver.
 
## 4. Create your .env in the PROJECT ROOT (not in backend/)
 
    DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/vendor_quotation_db
 
Check your real port in pgAdmin (Properties > Connection). It is
usually 5432. Never commit this file.
 
## 5. Confirm the password works before blaming the code
 
    psql -h localhost -p 5432 -U postgres -d vendor_quotation_db -c "SELECT count(*) FROM vendors;"
 
If psql works but the API says "password authentication failed",
the password in .env is wrong or has a stray space.
 
## 6. Run the server FROM the backend folder
 
    cd backend
    uvicorn app.main:app --reload
 
Running it from the project root fails with "No module named app".
 
## 7. Select the right interpreter in VS Code
Ctrl+Shift+P > Python: Select Interpreter > the one inside
vendor-quotation-engine\venv. If VS Code shows "Import could not be
resolved" warnings while the terminal runs fine, this is the cause.
 
## 8. Reading errors
Swagger only ever says "Internal Server Error". The real traceback is
in the uvicorn terminal - always read its LAST line first. To capture it:
 
    uvicorn app.main:app 2>&1 | Tee-Object -FilePath error.log
 
Start the server, make the failing request in Swagger, THEN stop the
server and read error.log. Stopping it first captures nothing.

## 9. Database migrations and demo data (Sprint 4)
Schema changes now live in `database/migrations/NNN_name.sql` and are applied
once each, in order, by a small runner that records them in `schema_migrations`:

    cd backend
    python -m scripts.migrate          # apply new migrations
    python -m scripts.migrate --seed   # also load database/seeds/*.sql (safe to re-run)

## 10. Running the dashboard against the API
1. Start the API (step 6). CORS allows http://localhost:3000 by default;
   set `FRONTEND_ORIGINS` in .env to allow other origins.
2. In `frontend/dashboard`, copy `.env.example` to `.env.local` if the API is
   not on http://localhost:8000, then run `npm run dev`.

## 11. Signing in (Sprint 11)
Every API endpoint except `/health` and `/auth/login` needs a bearer token.

1. Put a random `JWT_SECRET` in `.env` (see `.env.example`).
2. Create accounts, from the backend folder:

       python -m scripts.create_user --demo                       # one local demo user per role
       python -m scripts.create_user you@company.example "Your Name" admin   # real user, asks for a password

   The demo accounts are `admin@vqe.local`, `procurement@vqe.local`, `sales@vqe.local` and
   `executive@vqe.local`. Their password is `DEFAULT_DEMO_PASSWORD` in
   `backend/scripts/create_user.py` unless you set `DEMO_PASSWORD`. **Local development only -
   never create the demo accounts on a shared server.**
3. In Swagger UI click **Authorize** and sign in with email + password.

| Role | May read | May change |
|---|---|---|
| admin | everything | everything, users |
| procurement | everything | vendors, quotes, deliveries, RFQs, AI extraction, ranking profiles |
| executive | everything | award RFQs |
| sales | everything | nothing (read-only) |

## 12. Multi-tenancy (Sprint 12)
Each subscriber company is a **tenant**. Every business table has `tenant_id`, and
PostgreSQL row-level security policies only return rows whose `tenant_id` matches the
session setting `app.tenant_id`. API requests run as the restricted role `vqe_app`
(superusers bypass RLS), on a connection pinned for the whole request.

* New companies sign up at `/signup` (14-day Professional trial).
* Plans live in the `plans` table; features are enforced with `require_feature()`
  (402 Payment Required when the plan lacks a feature, or when a trial has ended).
* Seeds load into tenant 1 (`python -m scripts.migrate --seed`).
