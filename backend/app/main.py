import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import extraction, performance, quotes, rankings, rfq, rfqs, vendors

app = FastAPI(
    title="Vendor Quotation Engine API",
    version="0.9.0",
    description="Intelligent Procurement microservice: vendors, quotes, RFQ ingestion and vendor ranking.",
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


app.include_router(vendors.router)
app.include_router(quotes.router)
app.include_router(rfq.router)
app.include_router(rankings.router)
app.include_router(performance.router)
app.include_router(rfqs.router)
app.include_router(extraction.router)
