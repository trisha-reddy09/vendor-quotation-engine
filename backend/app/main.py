import os

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from fastapi.middleware.cors import CORSMiddleware

from app.routes import analytics, auth, extraction, performance, quotes, rankings, rfq, rfqs, tenants, vendors
from app.security import APPROVER_ROLES, WRITE_ROLES, authorize, require_feature

OPENAPI_TAGS = [
    {"name": "Health", "description": "Liveness probe used by Docker."},
    {"name": "Authentication", "description": "Sign in (OAuth2 password flow) and user management (admin)."},
    {"name": "Tenants & Subscription", "description": "Self-service signup, plans and the current subscription."},
    {"name": "Vendors", "description": "Supplier master data."},
    {"name": "Quotes", "description": "Quotations received from vendors."},
    {"name": "RFQ Management", "description": "Requests for quotation: items, invitations, quotes, ranking, award."},
    {"name": "Rankings", "description": "The scoring engine: weights, ranked quotes and vendors, saved profiles."},
    {"name": "Vendor Performance", "description": "Delivery history and the reliability KPIs derived from it."},
    {"name": "AI Extraction", "description": "Read vendor PDF quotations with a local LLM, review and save them."},
    {"name": "RFQ", "description": "Import of the original mock RFQ response files (Sprint 2)."},
    {"name": "Analytics & Reports", "description": "Spend and savings analytics, CSV downloads (Enterprise)."},
    {"name": "ERP Hand-off", "description": "Purchase orders for awarded RFQs, for the main ERP (Enterprise)."},
]

app = FastAPI(
    title="Vendor Quotation Engine API",
    version="1.0.0",
    contact={"name": "Intern pod - Trisha Reddy, Tanmayi Maram",
             "url": "https://github.com/trisha-reddy09/vendor-quotation-engine"},
    license_info={"name": "Internal - licensed to ERP subscribers"},
    openapi_tags=OPENAPI_TAGS,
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


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    """Safety net: a database constraint the API did not check first becomes a
    409 Conflict instead of a 500 error (Sprint 14 - found by the test suite)."""
    constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
    return JSONResponse(status_code=409, content={"detail": {
        "error": "conflict", "constraint": constraint,
        "message": "This change conflicts with existing data" + (f" ({constraint})" if constraint else "")}})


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
