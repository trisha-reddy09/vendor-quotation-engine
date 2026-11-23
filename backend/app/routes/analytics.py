"""Spend analytics, CSV reports and the ERP hand-off (Sprint 13).

Everything here reads through the tenant-scoped session, so each subscriber's
figures come only from its own rows (row-level security).
"""

import csv
import io
import json
import os
from datetime import date, timedelta
from typing import Iterable

import httpx
from fastapi import APIRouter, Depends, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.errors import bad_request, conflict, not_found
from app.security import get_current_user, get_tenant_db
from app.services.normalizer import normalize_payment_terms

analytics = APIRouter(prefix="/analytics", tags=["Analytics & Reports"])
reports = APIRouter(prefix="/reports", tags=["Analytics & Reports"])
erp = APIRouter(prefix="/erp", tags=["ERP Hand-off"])

# Optional: the ERP's inbound webhook. When unset, exports wait for the ERP to pull them.
ERP_WEBHOOK_URL = os.getenv("ERP_WEBHOOK_URL")

AWARDED_SQL = """
    SELECT r.id AS rfq_id, r.rfq_number, r.title, r.awarded_at,
           q.id AS quote_id, q.total_amount AS awarded_amount, v.id AS vendor_id, v.vendor_name,
           (SELECT COALESCE(SUM(i.quantity * i.target_price), 0) FROM rfq_items i WHERE i.rfq_id = r.id) AS target_value,
           (SELECT MIN(x.total_amount) FROM quotes x WHERE x.rfq_id = r.id) AS lowest_quote,
           (SELECT AVG(x.total_amount) FROM quotes x WHERE x.rfq_id = r.id) AS average_quote,
           (SELECT MAX(x.total_amount) FROM quotes x WHERE x.rfq_id = r.id) AS highest_quote,
           (SELECT COUNT(*) FROM quotes x WHERE x.rfq_id = r.id) AS quote_count
    FROM rfqs r
    JOIN quotes q ON q.id = r.awarded_quote_id
    JOIN vendors v ON v.id = q.vendor_id
    WHERE r.status = 'awarded'
"""


def _f(x):
    return None if x is None else round(float(x), 2)


@analytics.get("/summary")
def summary(db: Session = Depends(get_tenant_db)):
    """Headline numbers for the analytics dashboard.

    Savings are measured against the average quote received for the same RFQ:
    that is what a buyer would pay on average without comparing quotations.
    """
    totals = db.execute(text("""
        SELECT (SELECT COUNT(*) FROM vendors) AS vendors,
               (SELECT COUNT(*) FROM quotes) AS quotes,
               (SELECT COALESCE(SUM(total_amount), 0) FROM quotes) AS quoted_value,
               (SELECT AVG(lead_time_days) FROM quotes) AS avg_lead_time,
               (SELECT COUNT(*) FROM quotes WHERE source = 'ai_pdf') AS ai_quotes
    """)).mappings().first()
    status_counts = dict(db.execute(text("SELECT status, COUNT(*) FROM rfqs GROUP BY status")).all())
    awarded = db.execute(text(AWARDED_SQL)).mappings().all()
    spend = sum(float(a["awarded_amount"]) for a in awarded)
    saved = sum(float(a["average_quote"]) - float(a["awarded_amount"]) for a in awarded)
    return {
        "vendors": totals["vendors"],
        "quotes": totals["quotes"],
        "quoted_value": _f(totals["quoted_value"]),
        "avg_lead_time_days": _f(totals["avg_lead_time"]),
        "ai_import_share": round(totals["ai_quotes"] / totals["quotes"], 3) if totals["quotes"] else 0,
        "rfqs_by_status": status_counts,
        "awarded_rfqs": len(awarded),
        "awarded_spend": round(spend, 2),
        "savings_vs_average": round(saved, 2),
        "savings_pct": round(saved / (spend + saved) * 100, 1) if spend + saved else 0,
    }


@analytics.get("/spend-by-vendor")
def spend_by_vendor(db: Session = Depends(get_tenant_db)):
    """Awarded value and quote activity per vendor, largest spend first."""
    rows = db.execute(text("""
        SELECT v.id AS vendor_id, v.vendor_name,
               COUNT(q.id) AS quotes,
               COALESCE(SUM(q.total_amount) FILTER (WHERE r.awarded_quote_id = q.id), 0) AS awarded_value,
               COUNT(*) FILTER (WHERE r.awarded_quote_id = q.id) AS awards
        FROM vendors v
        LEFT JOIN quotes q ON q.vendor_id = v.id
        LEFT JOIN rfqs r ON r.id = q.rfq_id
        GROUP BY v.id, v.vendor_name
        ORDER BY awarded_value DESC, quotes DESC, v.vendor_name
    """)).mappings().all()
    return [{**r, "awarded_value": _f(r["awarded_value"])} for r in rows]


@analytics.get("/monthly")
def monthly(db: Session = Depends(get_tenant_db)):
    """Quotations received per month (by quote date)."""
    rows = db.execute(text("""
        SELECT TO_CHAR(DATE_TRUNC('month', quote_date), 'YYYY-MM') AS month,
               COUNT(*) AS quotes, SUM(total_amount) AS value
        FROM quotes WHERE quote_date IS NOT NULL
        GROUP BY 1 ORDER BY 1
    """)).mappings().all()
    return [{**r, "value": _f(r["value"])} for r in rows]


@analytics.get("/savings")
def savings(db: Session = Depends(get_tenant_db)):
    """Per awarded RFQ: what was paid against target, lowest, average and highest quote."""
    out = []
    for a in db.execute(text(AWARDED_SQL + " ORDER BY r.awarded_at DESC NULLS LAST")).mappings():
        row = {k: (_f(v) if k in ("awarded_amount", "target_value", "lowest_quote", "average_quote", "highest_quote")
                   else v) for k, v in a.items()}
        row["saved_vs_average"] = round(row["average_quote"] - row["awarded_amount"], 2)
        row["saved_vs_highest"] = round(row["highest_quote"] - row["awarded_amount"], 2)
        row["vs_target_pct"] = (round((row["awarded_amount"] / row["target_value"] - 1) * 100, 1)
                                if row["target_value"] else None)
        out.append(row)
    return out


# ---------- CSV reports ----------

def _csv(filename: str, header: list[str], rows: Iterable[Iterable]) -> StreamingResponse:
    buf = io.StringIO()
    buf.write("﻿")  # BOM so Excel opens UTF-8 (e.g. Rs. names) correctly
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@reports.get("/quotes.csv")
def quotes_csv(db: Session = Depends(get_tenant_db)):
    rows = db.execute(text("""
        SELECT q.quote_number, v.vendor_name, r.rfq_number, q.quote_date, q.total_amount, q.payment_terms,
               q.lead_time_days, q.validity_days, q.source,
               CASE WHEN r.awarded_quote_id = q.id THEN 'yes' ELSE '' END
        FROM quotes q JOIN vendors v ON v.id = q.vendor_id LEFT JOIN rfqs r ON r.id = q.rfq_id
        ORDER BY r.rfq_number NULLS LAST, q.total_amount
    """)).all()
    return _csv(f"quotes_{date.today()}.csv",
                ["Quote", "Vendor", "RFQ", "Date", "Amount (INR)", "Payment terms", "Lead time (days)",
                 "Validity (days)", "Source", "Awarded"], rows)


@reports.get("/vendor-performance.csv")
def vendor_performance_csv(db: Session = Depends(get_tenant_db)):
    rows = db.execute(text("""
        SELECT vendor_name, deliveries, ROUND(on_time_rate * 100, 1), avg_delay_days, ROUND(defect_rate * 100, 2)
        FROM vendor_performance ORDER BY vendor_name
    """)).all()
    return _csv(f"vendor_performance_{date.today()}.csv",
                ["Vendor", "Deliveries", "On-time %", "Average delay (days)", "Defect %"], rows)


@reports.get("/savings.csv")
def savings_csv(db: Session = Depends(get_tenant_db)):
    rows = [(s["rfq_number"], s["title"], s["vendor_name"], s["quote_count"], s["target_value"], s["lowest_quote"],
             s["average_quote"], s["awarded_amount"], s["saved_vs_average"]) for s in savings(db)]
    return _csv(f"savings_{date.today()}.csv",
                ["RFQ", "Title", "Awarded vendor", "Quotes", "Target (INR)", "Lowest (INR)", "Average (INR)",
                 "Awarded (INR)", "Saved vs average (INR)"], rows)


# ---------- ERP hand-off ----------

def build_purchase_order(db: Session, rfq_id: int, tenant_name: str) -> dict:
    """The purchase order payload the ERP receives for an awarded RFQ."""
    a = db.execute(text(AWARDED_SQL + " AND r.id = :id"), {"id": rfq_id}).mappings().first()
    if a is None:
        if db.execute(text("SELECT 1 FROM rfqs WHERE id = :id"), {"id": rfq_id}).first() is None:
            raise not_found("RFQ", rfq_id)
        raise bad_request("Only awarded RFQs can be sent to the ERP")
    q = db.execute(text("""SELECT q.quote_number, q.quote_date, q.payment_terms, q.lead_time_days,
                                  v.vendor_name, v.gst_number, v.contact_email, v.address
                           FROM quotes q JOIN vendors v ON v.id = q.vendor_id WHERE q.id = :id"""),
                   {"id": a["quote_id"]}).mappings().first()
    items = db.execute(text("SELECT description, quantity, unit, target_price FROM rfq_items "
                            "WHERE rfq_id = :id ORDER BY id"), {"id": rfq_id}).mappings().all()
    awarded_on = (a["awarded_at"] or date.today())
    awarded_on = awarded_on.date() if hasattr(awarded_on, "date") else awarded_on
    return jsonable_encoder({
        "schema": "vqe.purchase_order.v1",
        "po_number": f"PO-{a['rfq_number'].replace('RFQ-', '')}",
        "buyer": tenant_name,
        "rfq": {"number": a["rfq_number"], "title": a["title"], "quotes_compared": a["quote_count"]},
        "supplier": {"name": q["vendor_name"], "gstin": q["gst_number"], "email": q["contact_email"],
                     "address": q["address"]},
        "quotation": {"number": q["quote_number"], "date": q["quote_date"]},
        "lines": [{"line": n, "description": i["description"], "quantity": i["quantity"], "unit": i["unit"]}
                  for n, i in enumerate(items, start=1)],
        "commercials": {
            "total_amount_inr": _f(a["awarded_amount"]),
            "payment_terms": normalize_payment_terms(q["payment_terms"]),
            "expected_delivery": (awarded_on + timedelta(days=q["lead_time_days"] or 0)).isoformat(),
            "saved_vs_average_quote_inr": round(float(a["average_quote"]) - float(a["awarded_amount"]), 2),
        },
    })


@erp.get("/purchase-orders/{rfq_id}")
def preview_purchase_order(rfq_id: int, user: dict = Depends(get_current_user), db: Session = Depends(get_tenant_db)):
    """Preview the purchase order that would be sent for an awarded RFQ."""
    return build_purchase_order(db, rfq_id, user["tenant_name"])


@erp.post("/purchase-orders/{rfq_id}/export", status_code=status.HTTP_201_CREATED)
def export_purchase_order(rfq_id: int, user: dict = Depends(get_current_user), db: Session = Depends(get_tenant_db)):
    """Record the hand-off. If ERP_WEBHOOK_URL is set the payload is POSTed there;
    otherwise it waits (status 'ready') for the ERP to pull it from GET /erp/exports."""
    if db.execute(text("SELECT 1 FROM erp_exports WHERE rfq_id = :id"), {"id": rfq_id}).first():
        raise conflict("This RFQ has already been sent to the ERP")
    po = build_purchase_order(db, rfq_id, user["tenant_name"])
    state, note = "ready", "Waiting for the ERP to collect it (GET /erp/exports)"
    if ERP_WEBHOOK_URL:
        try:
            r = httpx.post(ERP_WEBHOOK_URL, json=po, timeout=10)
            state = "delivered" if r.is_success else "failed"
            note = f"Webhook answered {r.status_code}"
        except httpx.HTTPError as exc:
            state, note = "failed", f"Webhook error: {exc}"[:300]
    quote_id = db.execute(text("SELECT awarded_quote_id FROM rfqs WHERE id = :id"), {"id": rfq_id}).scalar_one()
    row = db.execute(
        text("""INSERT INTO erp_exports (rfq_id, quote_id, po_number, payload, status, delivery_note, exported_by)
                VALUES (:r, :q, :po, CAST(:p AS JSONB), :s, :n, :u)
                RETURNING id, rfq_id, po_number, status, delivery_note, exported_at"""),
        {"r": rfq_id, "q": quote_id, "po": po["po_number"], "p": json.dumps(po), "s": state, "n": note, "u": user["id"]},
    ).mappings().first()
    db.commit()
    return {**row, "payload": po}


@erp.get("/exports")
def list_exports(db: Session = Depends(get_tenant_db)):
    """Purchase orders handed off to the ERP (the ERP can poll this endpoint)."""
    return db.execute(text("""
        SELECT e.id, e.po_number, e.status, e.delivery_note, e.exported_at, r.rfq_number, r.title,
               e.payload -> 'supplier' ->> 'name' AS supplier,
               (e.payload -> 'commercials' ->> 'total_amount_inr')::numeric AS total_amount_inr,
               u.full_name AS exported_by, e.payload
        FROM erp_exports e JOIN rfqs r ON r.id = e.rfq_id LEFT JOIN users u ON u.id = e.exported_by
        ORDER BY e.exported_at DESC
    """)).mappings().all()
