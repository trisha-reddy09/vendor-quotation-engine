import os

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import analytics, auth, extraction, performance, quotes, rankings, rfq, rfqs, tenants, vendors
from app.security import APPROVER_ROLES, WRITE_ROLES, authorize, require_feature

app = FastAPI(
    title="Vendor Quotation Engine API",
    version="0.13.0",
    description=(
        "Intelligent Procurement microservice: vendors, quotes, RFQs, vendor ranking and local-AI PDF "
        "extraction.\n\nSign in with **POST /auth/login** (or the Authorize button) - every endpoint except "
        "`/health` and `/auth/login` needs a bearer token. Any role may read; `admin` and `procurement` may "
        "change data; `admin` and `executive` may award RFQs; only `admin` manages users.\n\n"
        "**Multi-tenant:** each subscriber company only ever sees its own data (PostgreSQL row-level "
        "security). Features depend on the subscription plan - see `GET /plans`."
    ),
)

# The Next.js dashboard runs on another port, so the browser needs CORS
# permission to call this API. Extra origins can be added via FRONTEND_ORIGINS.
FRONTEND_ORIGINS = os.getenv(
    "FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in FRONTEND_ORIGINS if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok"}


# Read for every signed-in user; create/update/delete only for WRITE_ROLES.
protected = [Depends(authorize(WRITE_ROLES))]

app.include_router(auth.router)
app.include_router(tenants.router)
app.include_router(vendors.router, dependencies=protected)
app.include_router(quotes.router, dependencies=protected)
app.include_router(rfq.router, dependencies=protected)
app.include_router(rankings.router, dependencies=protected)
app.include_router(performance.router, dependencies=protected)
app.include_router(rfqs.router, dependencies=protected)
app.include_router(rfqs.approvals, dependencies=[Depends(authorize(APPROVER_ROLES))])
app.include_router(extraction.router, dependencies=protected + [Depends(require_feature("ai_extraction"))])
app.include_router(analytics.analytics, dependencies=protected + [Depends(require_feature("analytics"))])
app.include_router(analytics.reports, dependencies=protected + [Depends(require_feature("analytics"))])
app.include_router(analytics.erp, dependencies=protected + [Depends(require_feature("erp_export"))])
