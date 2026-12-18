# Deploying the Vendor Quotation Engine

The application is three parts: a PostgreSQL database, the FastAPI API and the
Next.js dashboard. Both application parts are Docker images, so any host that
runs containers can serve them.

The recommended free set-up, about 20 minutes of clicking and no card:

| Part | Host | Free tier |
|---|---|---|
| Database | [Neon](https://neon.tech) | 0.5 GB PostgreSQL, does not expire |
| API + dashboard | [Render](https://render.com) | 2 web services, sleep after 15 minutes idle |

## Before you start: what works differently in the cloud

* **AI PDF extraction uses the rule-based extractor.** Free servers have 512 MB of
  memory; the Llama 3.2 model needs about 3 GB. The page says which method was used.
  To keep the LLM, run Ollama on a bigger server and set `OLLAMA_URL`.
* **Free services sleep.** The first request after 15 idle minutes takes 30–60 s.
  Open the site a minute before a presentation.
* **Demo accounts need your own password.** The default demo password is visible in
  this repository, so on a public server the demo users (`admin@vqe.local`,
  `procurement@vqe.local`, `sales@vqe.local`, `executive@vqe.local`) are only created
  when you set `DEMO_PASSWORD`. Choose one that is not used anywhere else.
* The code must be on GitHub on the branch you deploy (normally `main`, after the
  sprint pull request is merged).

## 1. Create the database (Neon)

1. Sign up at neon.tech (sign in with GitHub works) and create a project, e.g.
   `vendor-quotation-engine`, region **AWS Asia Pacific (Singapore)**, PostgreSQL 16 or 17.
2. On the project dashboard click **Connect**, choose the default role, and copy the
   connection string. It looks like
   `postgresql://neondb_owner:...@ep-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`.
   Keep it private: it contains the database password.

You do not need to create tables: the API container runs all migrations on start.

## 2. Create the API and dashboard (Render)

1. Sign up at render.com with your GitHub account and allow Render to read the
   `vendor-quotation-engine` repository.
2. **New → Blueprint**, pick the repository and branch. Render reads `render.yaml`
   and shows two services, `vqe-api` and `vqe-web`.
3. Fill in the values it asks for:

   | Service | Variable | Value |
   |---|---|---|
   | vqe-api | `DATABASE_URL` | the Neon connection string |
   | vqe-api | `DEMO_PASSWORD` | a password of your choice (10+ characters) |
   | vqe-api | `FRONTEND_ORIGINS` | `https://vqe-web.onrender.com` |
   | vqe-web | `NEXT_PUBLIC_API_URL` | `https://vqe-api.onrender.com` |

   If Render says a name is taken it adds a suffix (e.g. `vqe-api-x1y2`). The real
   URLs are shown at the top of each service page; if they differ, update the two
   URL variables in step 4.
4. Click **Apply**. The first build takes 5–10 minutes. When both services show
   **Live**, open each service page, check the URL, and if it differs from what you
   entered: change `FRONTEND_ORIGINS` (API) or `NEXT_PUBLIC_API_URL` (dashboard),
   then **Manual Deploy → Clear build cache & deploy** on the dashboard service
   (the API address is built into the dashboard, so it must be rebuilt).

## 3. Check it works

1. `https://<api>.onrender.com/health` shows `{"status":"ok"}`.
2. In the API service **Logs** you should see
   `Migrations applied: 001_initial_schema.sql ... 011_app_role_membership.sql`,
   `Seeds loaded: ...` and four `user ... ready` lines.
3. `https://<api>.onrender.com/docs` opens Swagger UI.
4. Open `https://<web>.onrender.com`, sign in as `procurement@vqe.local` with your
   `DEMO_PASSWORD`, and check the dashboard, Vendor Rankings and RFQs pages show data.
5. Try **Start a free trial** on the login page: a new company should see an empty
   workspace (tenant isolation works).

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Dashboard says "Cannot reach the API at http://localhost:8000" | `NEXT_PUBLIC_API_URL` was empty at build time. Set it on `vqe-web`, then **Clear build cache & deploy**. |
| Browser console shows a CORS error | `FRONTEND_ORIGINS` on `vqe-api` must be exactly the dashboard URL, `https://` included, no trailing slash. |
| API logs: `permission denied to create role` | The database user cannot create roles. Neon's default owner can; on other hosts use the admin/master user. |
| API logs: `Could not grant vqe_app` | Run `GRANT vqe_app TO <api user>;` as the database owner (see migration 011). |
| Sign-in fails for demo users | Logs say "Demo users NOT created": set `DEMO_PASSWORD` on `vqe-api` and redeploy. |
| First page load is very slow | The free service was asleep; it wakes in 30–60 s. |

## Other hosts

* **Railway:** create a project from the GitHub repo, add a PostgreSQL plugin, and add two
  services with the Dockerfiles above (root directory `/` for the API with Dockerfile path
  `backend/Dockerfile`; root directory `frontend/dashboard` for the dashboard). Set the same
  variables; Railway's database user may create roles, so no Neon is needed.
* **AWS (production):** push both images to ECR, run them on App Runner or ECS Fargate,
  and use RDS PostgreSQL 16 with the master user for migrations. Put the API behind HTTPS,
  store `JWT_SECRET` and `DATABASE_URL` in Secrets Manager, and set `SEED_DEMO_DATA=0`.
  See the go-live checklist in `docs/handoff.md`.

## Environment variables (API)

| Variable | Required | Meaning |
|---|---|---|
| `DATABASE_URL` | yes | PostgreSQL connection string |
| `JWT_SECRET` | yes | Long random secret that signs login tokens |
| `FRONTEND_ORIGINS` | yes | Dashboard URL(s), comma separated, allowed to call the API |
| `PORT` | set by host | Port to listen on (default 8000) |
| `WEB_CONCURRENCY` | no | Uvicorn workers (default 2; use 1 on 512 MB instances) |
| `SEED_DEMO_DATA` | no | `1` loads demo vendors, quotes and RFQs |
| `DEMO_PASSWORD` | for demo users | Password for the four demo accounts |
| `OLLAMA_URL`, `OLLAMA_MODEL` | no | Local LLM for PDF extraction |
| `ERP_WEBHOOK_URL` | no | Where purchase orders are POSTed on export |
| `ACCESS_TOKEN_MINUTES` | no | Session length (default 480) |
