# Vendor Quotation Engine

An AI-assisted procurement microservice for the Enterprise Procurement SaaS/ERP. It collects
vendor quotations (typed in, imported from RFQ files or **read from PDFs by a local LLM**),
normalises messy values such as "Net 30 days" or "Rs. 1,20,000/-", **ranks suppliers** on price,
lead time, payment terms, validity and delivery history, and **hands the awarded purchase order
to the ERP**. It is multi-tenant: every subscriber company's data is isolated by PostgreSQL
row-level security, with role-based access and Basic / Professional / Enterprise plans.

Built with a zero-cost, open-source stack: **Python · FastAPI · PostgreSQL · Next.js (React) ·
LangChain + Ollama (Llama 3.2, local) · Docker**.

## Quick start (Docker)

    copy .env.example .env        # then set JWT_SECRET (and POSTGRES_PASSWORD)
    docker compose up --build

| What | URL |
|---|---|
| Dashboard | http://localhost:3000 |
| Swagger UI / ReDoc | http://localhost:8000/docs · http://localhost:8000/redoc |

The API container applies the database migrations on start and, with `SEED_DEMO_DATA=1`
(default), loads demo data and one demo account per role (`admin@vqe.local`,
`procurement@vqe.local`, `sales@vqe.local`, `executive@vqe.local`; password: see
`docs/local-setup.md`). **Set `SEED_DEMO_DATA=0` for any real deployment.**

AI PDF extraction uses an Ollama server on the host (`ollama pull llama3.2:3b`) or the optional
container: `docker compose --profile ai up`. Without it, extraction falls back to rule-based parsing.

## Features by sprint

| Sprint | Feature |
|---|---|
| 1–3 | Environment, PostgreSQL schema, vendor/quote CRUD API, RFQ file normalisation, dashboard scaffold |
| 4 | Dashboard connected to live API data; migrations and seed data |
| 5–6 | Ranking engine (min–max scoring, weights, effective cost) and interactive ranking dashboard |
| 7 | Vendor delivery history, on-time and defect KPIs, reliability criterion |
| 8 | RFQ management: items, invitations, like-for-like ranking, award |
| 9–10 | Local-AI PDF extraction (hybrid LLM + rules, hallucination check), review & save, audit log |
| 11 | JWT authentication and role-based access control |
| 12 | Multi-tenancy with row-level security, signup, subscription plans and feature gating |
| 13 | Spend analytics, CSV reports, ERP purchase-order hand-off |
| 14 | 148 automated tests: PyTest (API on a real DB), Jest, Playwright end-to-end |
| 15 | Docker images, docker compose, OpenAPI export, hand-off documentation |

## Repository layout

    backend/            FastAPI app (app/), scripts (migrate, create_user, export_openapi), tests/
    frontend/dashboard  Next.js dashboard, Jest tests (__tests__/)
    database/           migrations/ (applied in order) and seeds/
    data/               mock RFQ files and sample vendor PDFs
    docs/               setup, testing, API reference, OpenAPI JSON, hand-off guide

## Documentation

* [Local development setup](docs/local-setup.md)
* [API reference](docs/api-reference.md) and [OpenAPI spec](docs/openapi.json)
* [Testing](docs/testing.md)
* [Hand-off & operations guide](docs/handoff.md)
* [Deploying to the cloud (Render + Neon, Railway, AWS)](docs/deployment.md)
* [Development rules](development-rules.md)

## Contributors

Trisha Reddy · Tanmayi Maram
