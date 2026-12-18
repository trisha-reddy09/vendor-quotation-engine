# API reference - Vendor Quotation Engine API v1.0.0

Generated from the live OpenAPI schema by `python -m scripts.export_openapi`.
**62 endpoints** in 12 groups.

Interactive docs: `/docs` (Swagger UI) and `/redoc`.

## Health

| Method | Path | Summary |
|---|---|---|
| GET | `/health` | Health Check |

## Authentication

| Method | Path | Summary |
|---|---|---|
| POST | `/auth/login` | Login |
| GET | `/auth/me` | Me |
| GET | `/users` | List Users |
| POST | `/users` | Create User |
| PATCH | `/users/{user_id}` | Update User |

## Tenants & Subscription

| Method | Path | Summary |
|---|---|---|
| GET | `/plans` | List Plans |
| POST | `/signup` | Signup |
| GET | `/tenant` | Current Tenant |
| PUT | `/tenant/plan` | Change Plan |

## Vendors

| Method | Path | Summary |
|---|---|---|
| GET | `/vendors/` | Get Vendors |
| POST | `/vendors/` | Create Vendor |
| GET | `/vendors/{vendor_id}` | Get Vendor |
| PUT | `/vendors/{vendor_id}` | Update Vendor |
| DELETE | `/vendors/{vendor_id}` | Delete Vendor |
| GET | `/vendors/{vendor_id}/quotes` | Get Vendor Quotes |

## Quotes

| Method | Path | Summary |
|---|---|---|
| GET | `/quotes/` | Get Quotes |
| POST | `/quotes/` | Create Quote |
| GET | `/quotes/comparison` | Get Quote Comparison |
| GET | `/quotes/{quote_id}` | Get Quote |
| PUT | `/quotes/{quote_id}` | Update Quote |
| DELETE | `/quotes/{quote_id}` | Delete Quote |

## RFQ Management

| Method | Path | Summary |
|---|---|---|
| GET | `/rfqs/` | List Rfqs |
| POST | `/rfqs/` | Create Rfq |
| GET | `/rfqs/{rfq_id}` | Get Rfq |
| PATCH | `/rfqs/{rfq_id}/status` | Set Status |
| POST | `/rfqs/{rfq_id}/quotes` | Add Rfq Quote |
| GET | `/rfqs/{rfq_id}/ranking` | Rank Rfq |
| POST | `/rfqs/{rfq_id}/award` | Award Rfq |

## Rankings

| Method | Path | Summary |
|---|---|---|
| GET | `/rankings/profiles` | List Profiles |
| POST | `/rankings/profiles` | Create Profile |
| DELETE | `/rankings/profiles/{profile_id}` | Delete Profile |
| GET | `/rankings/weights` | Get Default Weights |
| GET | `/rankings/quotes` | Get Ranked Quotes |
| GET | `/rankings/vendors` | Get Ranked Vendors |

## Vendor Performance

| Method | Path | Summary |
|---|---|---|
| GET | `/performance` | List Performance |
| GET | `/vendors/{vendor_id}/performance` | Vendor Performance |
| GET | `/vendors/{vendor_id}/deliveries` | Vendor Deliveries |
| POST | `/vendors/{vendor_id}/deliveries` | Add Delivery |

## AI Extraction

| Method | Path | Summary |
|---|---|---|
| GET | `/extraction/status` | Llm Status |
| GET | `/extraction/samples` | List Samples |
| POST | `/extraction/pdf` | Extract Uploaded Pdf |
| POST | `/extraction/samples/{filename}` | Extract Sample Pdf |
| GET | `/extraction/logs` | List Logs |
| GET | `/extraction/{log_id}` | Get Log |
| POST | `/extraction/{log_id}/reject` | Reject Extraction |
| POST | `/extraction/{log_id}/save` | Save Extraction |

## RFQ

| Method | Path | Summary |
|---|---|---|
| GET | `/rfq/files` | Get Rfq Files |
| GET | `/rfq/files/{filename}` | Get Rfq File |
| GET | `/rfq/files/{filename}/summary` | Get Rfq Summary |
| GET | `/rfq/files/{filename}/mapped` | Get Rfq Mapped |
| POST | `/rfq/files/{filename}/import` | Import Rfq |

## Analytics & Reports

| Method | Path | Summary |
|---|---|---|
| GET | `/analytics/summary` | Summary |
| GET | `/analytics/spend-by-vendor` | Spend By Vendor |
| GET | `/analytics/monthly` | Monthly |
| GET | `/analytics/savings` | Savings |
| GET | `/reports/quotes.csv` | Quotes Csv |
| GET | `/reports/vendor-performance.csv` | Vendor Performance Csv |
| GET | `/reports/savings.csv` | Savings Csv |

## ERP Hand-off

| Method | Path | Summary |
|---|---|---|
| GET | `/erp/purchase-orders/{rfq_id}` | Preview Purchase Order |
| POST | `/erp/purchase-orders/{rfq_id}/export` | Export Purchase Order |
| GET | `/erp/exports` | List Exports |
