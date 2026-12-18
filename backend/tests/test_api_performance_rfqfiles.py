"""Vendor performance (Sprint 7) and the original mock RFQ file import (Sprint 2)."""


def _vendor_id(client, auth, name):
    return next(v["id"] for v in client.get("/vendors/", headers=auth["admin"]).json() if v["vendor_name"] == name)


def test_performance_kpis(client, auth):
    rows = {r["vendor_name"]: r for r in client.get("/performance", headers=auth["sales"]).json()}
    sigma = rows["Sigma Networks"]
    assert sigma["deliveries"] == 4 and sigma["on_time_rate"] == 0.25
    assert rows["Bharat IT Hardware"]["reliability_index"] > sigma["reliability_index"]


def test_delivery_history_and_new_delivery_updates_kpis(client, auth):
    vid = _vendor_id(client, auth, "Orion Systems Pvt Ltd")
    before = client.get(f"/vendors/{vid}/performance", headers=auth["sales"]).json()
    history = client.get(f"/vendors/{vid}/deliveries", headers=auth["sales"]).json()
    assert {d["status"] for d in history} <= {"on_time", "late", "open"}

    r = client.post(f"/vendors/{vid}/deliveries", headers=auth["procurement"], json={
        "po_number": "PO-T-1", "order_date": "2026-09-01", "promised_date": "2026-09-10",
        "delivered_date": "2026-09-09", "units_ordered": 20, "units_defective": 0})
    assert r.status_code == 201, r.text
    after = client.get(f"/vendors/{vid}/performance", headers=auth["sales"]).json()
    assert after["deliveries"] == before["deliveries"] + 1
    assert after["on_time_rate"] > before["on_time_rate"]


def test_delivery_validation(client, auth):
    vid = _vendor_id(client, auth, "Orion Systems Pvt Ltd")
    bad_dates = {"po_number": "PO-T-2", "order_date": "2026-09-10", "promised_date": "2026-09-01", "units_ordered": 5}
    assert client.post(f"/vendors/{vid}/deliveries", headers=auth["procurement"], json=bad_dates).status_code == 422
    too_many = {"po_number": "PO-T-3", "order_date": "2026-09-01", "promised_date": "2026-09-05",
                "units_ordered": 5, "units_defective": 9}
    assert client.post(f"/vendors/{vid}/deliveries", headers=auth["procurement"], json=too_many).status_code == 422
    dup = {"po_number": "PO-T-1", "order_date": "2026-09-01", "promised_date": "2026-09-05", "units_ordered": 5}
    assert client.post(f"/vendors/{vid}/deliveries", headers=auth["procurement"], json=dup).status_code == 409
    assert client.get("/vendors/999999/deliveries", headers=auth["sales"]).status_code == 404


def test_rfq_file_preview_and_import(client, auth):
    h = auth["procurement"]
    files = client.get("/rfq/files", headers=h).json()
    assert "rfq_001.json" in files
    assert client.get("/rfq/files/rfq_001.json/summary", headers=h).json()["vendor_name"] == "ABC Technologies"
    mapped = client.get("/rfq/files/rfq_001.json/mapped", headers=h).json()
    assert float(mapped["quote"]["total_amount"]) == 120000 and mapped["quote"]["lead_time_days"] == 14
    # ABC Technologies exists in the demo seed: the first import works, a second is a duplicate.
    first = client.post("/rfq/files/rfq_001.json/import", headers=h)
    assert first.status_code == 201, first.text
    assert first.json()["quote"]["quote_number"] == "Q-101"
    assert client.post("/rfq/files/rfq_001.json/import", headers=h).status_code == 409


def test_rfq_file_path_traversal_is_blocked(client, auth):
    assert client.get("/rfq/files/..%2F..%2F.env", headers=auth["procurement"]).status_code == 404
