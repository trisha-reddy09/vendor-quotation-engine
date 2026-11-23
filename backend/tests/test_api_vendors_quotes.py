"""Vendor and quote CRUD with validation, through the real API."""


def test_vendor_crud_round_trip(client, auth):
    h = auth["procurement"]
    created = client.post("/vendors/", headers=h, json={
        "vendor_name": "  Kaveri   Tech  Supplies ", "contact_email": "sales@kaveri.example",
        "gst_number": "29aaacK1234M1Z5"})
    assert created.status_code == 201, created.text
    v = created.json()
    assert v["vendor_name"] == "Kaveri Tech Supplies"      # whitespace cleaned
    assert v["gst_number"] == "29AAACK1234M1Z5"            # upper-cased

    assert client.get(f"/vendors/{v['id']}", headers=h).json()["vendor_name"] == "Kaveri Tech Supplies"
    upd = client.put(f"/vendors/{v['id']}", headers=h, json={**v, "address": "Mysuru"})
    assert upd.status_code == 200 and upd.json()["address"] == "Mysuru"
    assert client.delete(f"/vendors/{v['id']}", headers=h).status_code == 200
    assert client.get(f"/vendors/{v['id']}", headers=h).status_code == 404


def test_duplicate_vendor_name_is_409(client, auth):
    r = client.post("/vendors/", headers=auth["procurement"], json={"vendor_name": "sigma networks"})
    assert r.status_code == 409


def test_duplicate_gst_number_is_rejected(client, auth):
    """Migration 007: one GSTIN, one vendor."""
    h = auth["procurement"]
    sigma_gst = next(v for v in client.get("/vendors/", headers=h).json() if v["vendor_name"] == "Sigma Networks")["gst_number"]
    r = client.post("/vendors/", headers=h, json={"vendor_name": "Sigma Clone", "gst_number": sigma_gst})
    assert r.status_code == 409, r.text


def test_vendor_validation_errors(client, auth):
    r = client.post("/vendors/", headers=auth["procurement"], json={"vendor_name": "X", "contact_email": "not-an-email"})
    assert r.status_code == 422
    fields = {e["loc"][-1] for e in r.json()["detail"]}
    assert {"vendor_name", "contact_email"} <= fields


def test_quote_create_update_and_rules(client, auth):
    h = auth["procurement"]
    vendor_id = client.get("/vendors/", headers=h).json()[0]["id"]
    q = client.post("/quotes/", headers=h, json={"vendor_id": vendor_id, "quote_number": " q-test-1 ",
                                                 "total_amount": 1000, "lead_time_days": 5})
    assert q.status_code == 201 and q.json()["quote_number"] == "Q-TEST-1"
    qid = q.json()["id"]
    assert client.post("/quotes/", headers=h, json={"vendor_id": vendor_id, "quote_number": "Q-TEST-1"}).status_code == 409
    assert client.post("/quotes/", headers=h, json={"vendor_id": 999999, "quote_number": "Z"}).status_code == 404
    assert client.post("/quotes/", headers=h, json={"vendor_id": vendor_id, "quote_number": "Z",
                                                    "total_amount": -5}).status_code == 422
    assert client.put(f"/quotes/{qid}", headers=h, json={}).status_code == 400
    assert client.put(f"/quotes/{qid}", headers=h, json={"lead_time_days": 9}).json()["lead_time_days"] == 9
    assert client.delete(f"/quotes/{qid}", headers=h).status_code == 200


def test_comparison_joins_vendor_names(client, auth):
    rows = client.get("/quotes/comparison", headers=auth["sales"]).json()
    assert rows and all(r["vendor_name"] for r in rows)
    amounts = [float(r["total_amount"]) for r in rows]
    assert amounts == sorted(amounts)
