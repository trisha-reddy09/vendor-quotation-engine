"""Authentication and role-based access control, through the real API."""
import jwt
import pytest


def test_health_is_public(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_login_and_me(client, auth):
    me = client.get("/auth/me", headers=auth["procurement"]).json()
    assert me["role"] == "procurement" and me["tenant_name"] == "Acme Procurement Pvt Ltd"


@pytest.mark.parametrize("email, pw", [("admin@test.example", "wrong-password"), ("nobody@test.example", "x" * 12)])
def test_bad_login_gives_same_401(client, email, pw):
    r = client.post("/auth/login", data={"username": email, "password": pw})
    assert r.status_code == 401
    assert r.json()["detail"]["message"] == "Incorrect email or password"


def test_requests_without_or_with_forged_token_are_rejected(client, auth):
    assert client.get("/vendors/").status_code == 401
    forged = jwt.encode({"sub": "1", "role": "admin", "exp": 9999999999}, "guessed-secret", algorithm="HS256")
    assert client.get("/vendors/", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


# (method, path, body, roles allowed). 404/422 still prove the request got past authorisation.
MATRIX = [
    ("GET", "/vendors/", None, {"admin", "procurement", "sales", "executive"}),
    ("POST", "/vendors/", {"vendor_name": "RBAC Test Vendor"}, {"admin", "procurement"}),
    ("POST", "/rankings/profiles", {"name": "RBAC profile"}, {"admin", "procurement"}),
    ("POST", "/rfqs/1/award", {"quote_id": 999999}, {"admin", "executive"}),
    ("GET", "/users", None, {"admin"}),
]


@pytest.mark.parametrize("method, path, body, allowed", MATRIX)
@pytest.mark.parametrize("role", ["admin", "procurement", "sales", "executive"])
def test_rbac_matrix(client, auth, method, path, body, allowed, role):
    if method == "POST" and path == "/vendors/":
        body = {"vendor_name": f"RBAC Vendor {role}"}
    if method == "POST" and path == "/rankings/profiles":
        body = {"name": f"RBAC profile {role}"}
    r = client.request(method, path, json=body, headers=auth[role])
    if role in allowed:
        assert r.status_code not in (401, 403), (role, path, r.text)
    else:
        assert r.status_code == 403, (role, path, r.text)
