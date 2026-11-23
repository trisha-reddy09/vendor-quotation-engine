# Hand-off & operations guide (Sprint 15)

## 1. Running the containers

| Service | Image | Port | Notes |
|---|---|---|---|
| `db` | `postgres:16-alpine` | internal only | Data in the `pgdata` volume; `docker compose exec db psql -U postgres` |
| `api` | `vqe-api:1.0.0` (backend/Dockerfile) | 8000 | Runs migrations on start, non-root user, `/health` healthcheck |
| `web` | `vqe-web:1.0.0` (frontend/dashboard/Dockerfile) | 3000 | Next.js standalone server, non-root |
| `ollama` (profile `ai`) | `ollama/ollama` | 11434 | Optional local LLM |

    docker compose up --build -d        # start
    docker compose ps                   # health of each service
    docker compose logs -f api          # API logs (migrations are printed first)
    docker compose down                 # stop (data is kept)
    docker compose down -v              # stop and delete the database volume

Build arguments and settings:

| Variable | Used by | Purpose |
|---|---|---|
| `JWT_SECRET` (required) | api | Signs login tokens |
| `POSTGRES_PASSWORD` | db, api | Database password |
| `SEED_DEMO_DATA` | api | `1` = load demo data + demo users (default), `0` for production |
| `OLLAMA_URL`, `OLLAMA_MODEL` | api | Local LLM for PDF extraction |
| `ERP_WEBHOOK_URL` | api | If set, purchase orders are POSTed here when exported |
| `NEXT_PUBLIC_API_URL` (build arg) | web | API address the browser calls |

## 2. Integrating with the ERP

When an RFQ is awarded, a user with the Enterprise plan sends it from **ERP Hand-off**
(`POST /erp/purchase-orders/{rfq_id}/export`). The ERP receives the payload either:

* **push** – `ERP_WEBHOOK_URL` receives an HTTP POST with the JSON below, or
* **pull** – the ERP polls `GET /erp/exports` (bearer token of a service user).

Each RFQ is exported once (unique per tenant); re-sending returns 409.

```json
{
  "schema": "vqe.purchase_order.v1",
  "po_number": "PO-2026-017",
  "buyer": "Acme Procurement Pvt Ltd",
  "rfq": {"number": "RFQ-2026-017", "title": "Rugged tablets for warehouse", "quotes_compared": 4},
  "supplier": {"name": "Orion Systems Pvt Ltd", "gstin": "27ORNSY9012M1Z8", "email": "...", "address": "Mumbai"},
  "quotation": {"number": "ORN-2026-552", "date": "2026-09-24"},
  "lines": [{"line": 1, "description": "Rugged 10-inch Android tablet, IP67", "quantity": 8, "unit": "nos"}],
  "commercials": {"total_amount_inr": 108900.0, "payment_terms": "NET 45",
                  "expected_delivery": "2026-12-03", "saved_vs_average_quote_inr": 2665.5}
}
```

## 3. Security checklist for go-live

* Set a long random `JWT_SECRET`, a strong `POSTGRES_PASSWORD` and `SEED_DEMO_DATA=0`.
* Create the first real admin: `docker compose exec api python -m scripts.create_user you@company.example "Name" admin`.
* Serve both containers behind HTTPS and set `FRONTEND_ORIGINS` / `NEXT_PUBLIC_API_URL` to the public URLs.
* Tenant isolation relies on the `vqe_app` role and row-level security (migration 009) – do not
  connect the API as a superuser without `SET ROLE` (see `app/security.py:get_tenant_db`).

## 4. Known limitations / next steps

* Payment collection for plan changes is simulated; the ERP's billing gateway should call `PUT /tenant/plan`.
* PDF extraction needs a text layer (no OCR for scanned images yet).
* "50% advance" is scored like full advance payment; partial-advance terms could be modelled.
* Min–max scoring exaggerates small differences when only two quotes are compared.
