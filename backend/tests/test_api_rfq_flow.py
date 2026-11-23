"""The main business flow end to end: RFQ -> quotes -> ranking -> award -> ERP hand-off."""
import pytest


@pytest.fixture(scope="module")
def rfq(client, auth):
    h = auth["procurement"]
    vendors = {v["vendor_name"]: v["id"] for v in client.get("/vendors/", headers=h).json()}
    r = client.post("/rfqs/", headers=h, json={
        "rfq_number": "rfq-test-001", "title": "Thin clients for call centre",
        "items": [{"description": "Thin client", "quantity": 10, "target_price": 9000}],
        "vendor_ids": [vendors["TechNova Distributors"], vendors["Sigma Networks"], vendors["Bharat IT Hardware"]],
    })
    assert r.status_code == 201, r.text
    return {"id": r.json()["id"], "vendors": vendors}


def test_rfq_number_is_upper_cased_and_unique(client, auth, rfq):
    detail = client.get(f"/rfqs/{rfq['id']}", headers=auth["sales"]).json()
    assert detail["rfq_number"] == "RFQ-TEST-001" and float(detail["target_value"]) == 90000
    dup = client.post("/rfqs/", headers=auth["procurement"], json={
        "rfq_number": "RFQ-TEST-001", "title": "dup", "items": [{"description": "Duplicate", "quantity": 1}]})
    assert dup.status_code == 409


def test_only_invited_vendors_may_quote(client, auth, rfq):
    r = client.post(f"/rfqs/{rfq['id']}/quotes", headers=auth["procurement"], json={
        "vendor_id": rfq["vendors"]["Orion Systems Pvt Ltd"], "quote_number": "OR-1", "total_amount": 80000})
    assert r.status_code == 400


def test_quotes_rank_and_award(client, auth, rfq):
    h, v = auth["procurement"], rfq["vendors"]
    quotes = [("TechNova Distributors", "TN-TC-1", 92000, "Net 30", 5), ("Sigma Networks", "SN-TC-1", 86000, "advance", 25),
              ("Bharat IT Hardware", "BIT-TC-1", 89500, "net-45", 8)]
    for name, no, amount, terms, lead in quotes:
        r = client.post(f"/rfqs/{rfq['id']}/quotes", headers=h, json={
            "vendor_id": v[name], "quote_number": no, "total_amount": amount, "payment_terms": terms,
            "lead_time_days": lead, "validity_days": 30})
        assert r.status_code == 201, r.text
    assert r.json()["payment_terms"] == "NET 45"          # normalised on entry

    ranking = client.get(f"/rfqs/{rfq['id']}/ranking", headers=h).json()
    order = [x["vendor_name"] for x in ranking["results"]]
    assert order[0] == "Bharat IT Hardware"              # cheapest is Sigma, but slow + advance + unreliable
    assert order[0] != "Sigma Networks"                   # lowest price alone does not win
    best = ranking["recommended"]["id"]

    assert client.post(f"/rfqs/{rfq['id']}/award", headers=auth["procurement"], json={"quote_id": best}).status_code == 403
    awarded = client.post(f"/rfqs/{rfq['id']}/award", headers=auth["executive"], json={"quote_id": best})
    assert awarded.status_code == 200 and awarded.json()["status"] == "awarded"

    late = client.post(f"/rfqs/{rfq['id']}/quotes", headers=h, json={
        "vendor_id": v["TechNova Distributors"], "quote_number": "TN-TC-2", "total_amount": 1})
    assert late.status_code == 400                       # awarded RFQs are closed for quotes


def test_purchase_order_export_is_idempotent(client, auth, rfq):
    h = auth["procurement"]
    po = client.get(f"/erp/purchase-orders/{rfq['id']}", headers=h).json()
    assert po["schema"] == "vqe.purchase_order.v1" and po["supplier"]["name"] == "Bharat IT Hardware"
    assert po["commercials"]["payment_terms"] == "NET 45" and po["lines"][0]["quantity"] == 10
    first = client.post(f"/erp/purchase-orders/{rfq['id']}/export", headers=h)
    assert first.status_code == 201 and first.json()["po_number"] == "PO-TEST-001"
    assert client.post(f"/erp/purchase-orders/{rfq['id']}/export", headers=h).status_code == 409


def test_analytics_include_the_award(client, auth, rfq):
    savings = {s["rfq_number"]: s for s in client.get("/analytics/savings", headers=auth["admin"]).json()}
    s = savings["RFQ-TEST-001"]
    assert s["awarded_amount"] == 89500 and s["average_quote"] == pytest.approx((92000 + 86000 + 89500) / 3)
    csv_text = client.get("/reports/savings.csv", headers=auth["admin"]).text
    assert "RFQ-TEST-001" in csv_text.splitlines()[-1] or "RFQ-TEST-001" in csv_text
