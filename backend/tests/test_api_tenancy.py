"""Multi-tenant isolation (row-level security) and subscription-plan gating."""
from concurrent.futures import ThreadPoolExecutor

import pytest


@pytest.fixture(scope="module")
def rival(client, password):
    """A second subscriber, created through the public signup endpoint."""
    r = client.post("/signup", json={"company_name": "Rival Traders", "admin_name": "R. Admin",
                                     "email": "admin@rival.example", "password": password})
    assert r.status_code == 201, r.text
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    v = client.post("/vendors/", headers=h, json={"vendor_name": "Rival Only Vendor"})
    assert v.status_code == 201
    return {"headers": h, "vendor_id": v.json()["id"]}


def test_new_tenant_starts_empty_on_a_trial(client, rival):
    t = client.get("/tenant", headers=rival["headers"]).json()
    assert t["status"] == "trial" and t["trial_days_left"] == 14 and t["plan"]["code"] == "professional"
    assert t["usage"]["vendors"] == 1 and t["usage"]["quotes"] == 0


def test_tenants_cannot_see_each_other(client, auth, rival):
    acme_names = {v["vendor_name"] for v in client.get("/vendors/", headers=auth["admin"]).json()}
    rival_names = {v["vendor_name"] for v in client.get("/vendors/", headers=rival["headers"]).json()}
    assert "Rival Only Vendor" not in acme_names
    assert rival_names == {"Rival Only Vendor"}
    assert client.get("/quotes/", headers=rival["headers"]).json() == []
    acme_vendor = client.get("/vendors/", headers=auth["admin"]).json()[0]["id"]
    assert client.get(f"/vendors/{acme_vendor}", headers=rival["headers"]).status_code == 404
    assert client.delete(f"/vendors/{acme_vendor}", headers=rival["headers"]).status_code == 404
    assert client.get(f"/vendors/{rival['vendor_id']}", headers=auth["admin"]).status_code == 404


def test_users_list_is_per_tenant(client, auth, rival):
    emails = {u["email"] for u in client.get("/users", headers=rival["headers"]).json()}
    assert emails == {"admin@rival.example"}


def test_no_leak_under_concurrency(client, auth, rival):
    """Regression for the Sprint 12 pooled-connection leak."""
    expected = {"acme": len(client.get("/vendors/", headers=auth["admin"]).json()), "rival": 1}

    def probe(i):
        who, h = ("acme", auth["admin"]) if i % 2 else ("rival", rival["headers"])
        return client.get("/tenant", headers=h).json()["usage"]["vendors"] == expected[who]

    with ThreadPoolExecutor(8) as ex:
        assert all(ex.map(probe, range(80)))


def test_plan_gating(client, rival):
    h = rival["headers"]
    assert client.get("/extraction/samples", headers=h).status_code == 200      # Professional includes AI
    assert client.get("/analytics/summary", headers=h).status_code == 402       # ...but not analytics
    assert client.put("/tenant/plan", headers=h, json={"plan_code": "basic"}).status_code == 200
    assert client.get("/extraction/samples", headers=h).status_code == 402
    assert client.post("/rankings/profiles", headers=h, json={"name": "x"}).status_code == 402


def test_user_limit_of_basic_plan(client, rival, password):
    h = rival["headers"]
    codes = [client.post("/users", headers=h, json={"email": f"u{i}@rival.example", "full_name": f"User {i}",
                                                    "password": password, "role": "sales"}).status_code
             for i in range(3)]
    assert codes == [201, 201, 402]   # Basic = 3 users including the admin
